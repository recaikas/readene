"""Klasör tarama ve SHA-256 ile birebir kopya tespiti."""
from __future__ import annotations

import hashlib
import os
import threading
import time
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Callable, Iterable

from . import winapi
from .cache import HashCache, Hashes, stamp_of
from .formats import HEADER_BYTES, PHOTO, has_media_signature, is_ts, kind_of
from .util import error_text, is_inside, norm, sys_path

CHUNK = 1024 * 1024
PARTIAL_BLOCK = 64 * 1024
PARTIAL_MIN_SIZE = 4 * 1024 * 1024
HEADER_UNITS = 64 * 1024  # ilerleme çubuğunda bir başlık okumasının ağırlığı

SKIP_DIRS = {"$recycle.bin", "system volume information", "$windows.~bt", "$windows.~ws"}


class Cancelled(Exception):
    pass


@dataclass(slots=True, eq=False)
class FileEntry:
    path: str
    kind: str
    size: int
    mtime_ns: int
    stamp: str = ""

    @property
    def name(self) -> str:
        return os.path.basename(self.path)


@dataclass(slots=True, eq=False)
class Group:
    kind: str
    sha256: str
    size: int
    files: list[FileEntry]

    @property
    def wasted(self) -> int:
        return self.size * (len(self.files) - 1)


@dataclass(slots=True)
class Problem:
    path: str
    message: str


@dataclass
class ScanOptions:
    roots: list[str]
    excludes: list[str] = field(default_factory=list)
    check_headers: bool = True


@dataclass
class Progress:
    stage: str  # "listing" | "comparing"
    photos: int = 0
    videos: int = 0
    done: int = 0
    total: int = 0
    current: str = ""

    @property
    def percent(self) -> int:
        return min(100, self.done * 100 // self.total) if self.total else 0


@dataclass
class ScanResult:
    photos: int = 0
    videos: int = 0
    groups: list[Group] = field(default_factory=list)
    problems: list[Problem] = field(default_factory=list)
    cancelled: bool = False
    seconds: float = 0.0
    bytes_read: int = 0


def hash_file(
    path: str,
    cancel: threading.Event | None = None,
    on_bytes: Callable[[int], None] | None = None,
) -> str:
    """Dosyanın tamamının SHA-256 değeri; dosya 1 MB'lık parçalarla okunur."""
    digest = hashlib.sha256()
    buffer = bytearray(CHUNK)
    view = memoryview(buffer)
    with open(sys_path(path), "rb", buffering=0) as handle:
        while True:
            if cancel is not None and cancel.is_set():
                raise Cancelled
            count = handle.readinto(buffer)
            if not count:
                return digest.hexdigest()
            digest.update(view[:count])
            if on_bytes:
                on_bytes(count)


def partial_hash(path: str, size: int) -> str:
    """Baş, orta ve sondan örnek. Yalnızca farklı dosyaları elemek içindir."""
    digest = hashlib.sha256()
    with open(sys_path(path), "rb", buffering=0) as handle:
        for offset in (0, size // 2, size - PARTIAL_BLOCK):
            handle.seek(offset)
            digest.update(handle.read(PARTIAL_BLOCK))
    return digest.hexdigest()


class Scanner:
    def __init__(
        self,
        options: ScanOptions,
        cache: HashCache | None = None,
        cancel: threading.Event | None = None,
        on_progress: Callable[[Progress], None] | None = None,
        workers: int | None = None,
    ):
        self.options = options
        self.cache = cache
        self.cancel = cancel or threading.Event()
        self.on_progress = on_progress
        self.workers = workers
        self.result = ScanResult()
        self.progress = Progress("listing")
        self._lock = threading.Lock()
        self._last_report = 0.0
        self._not_video = 0

    # -- genel akış ---------------------------------------------------------
    def run(self) -> ScanResult:
        started = time.monotonic()
        result = self.result
        try:
            files = self._list_files()
            if self.workers is None:
                self.workers = winapi.recommended_workers(self.options.roots)
            self._compare(files, result.groups)
        except Cancelled:
            result.cancelled = True
        finally:
            if self.cache:
                self.cache.flush()
        if self._not_video:
            self._problem("—", f"{self._not_video} adet .ts dosyası video olmadığı için atlandı")
        result.photos, result.videos = self.progress.photos, self.progress.videos
        result.groups.sort(key=lambda g: (-g.wasted, g.files[0].path))
        result.problems.sort(key=lambda p: p.path)
        result.seconds = time.monotonic() - started
        self._report(force=True)
        return result

    # -- listeleme ----------------------------------------------------------
    def _roots(self) -> list[str]:
        """İç içe veya yinelenen kökleri teke indirir."""
        kept: list[str] = []
        for root in sorted({os.path.abspath(r) for r in self.options.roots}, key=len):
            if not any(is_inside(norm(root), norm(k)) for k in kept):
                kept.append(root)
        return kept

    def _list_files(self) -> list[FileEntry]:
        excludes = [norm(e) for e in self.options.excludes]
        found: list[FileEntry] = []
        stack = list(reversed(self._roots()))
        while stack:
            folder = stack.pop()
            self._check_cancel()
            if any(is_inside(norm(folder), e) for e in excludes):
                continue
            self.progress.current = folder
            try:
                with os.scandir(sys_path(folder)) as it:
                    entries = sorted(it, key=lambda e: e.name)
            except OSError as exc:
                self._problem(folder, f"Klasör açılamadı: {error_text(exc)}")
                continue
            subfolders = []
            for entry in entries:
                self._check_cancel()
                path = os.path.join(folder, entry.name)
                try:
                    # Bağlantılar izlenmez: aynı dosyaya iki yoldan ulaşıp
                    # onu kendi kopyası sanmak veri kaybına yol açardı.
                    if entry.is_symlink() or entry.is_junction():
                        continue
                    if entry.is_dir(follow_symlinks=False):
                        if entry.name.lower() not in SKIP_DIRS:
                            subfolders.append(path)
                        continue
                    kind = kind_of(entry.name)
                    if kind is None or not entry.is_file(follow_symlinks=False):
                        continue
                    st = entry.stat(follow_symlinks=False)
                except OSError as exc:
                    self._problem(path, error_text(exc))
                    continue
                self._count(kind, 1)
                if winapi.is_cloud_only(st):
                    self._problem(path, "Yalnızca bulutta duruyor, bilgisayara indirilmemiş; atlandı")
                elif st.st_size == 0:
                    self._problem(path, "Boş dosya (0 bayt)")
                else:
                    found.append(FileEntry(path, kind, st.st_size, st.st_mtime_ns))
                self._report()
            stack.extend(reversed(subfolders))
        return found

    # -- karşılaştırma ------------------------------------------------------
    def _compare(self, files: list[FileEntry], groups: list[Group]) -> None:
        to_check = [f for f in files if self.options.check_headers or is_ts(f.path)]
        candidates = _same_size(files)
        self.progress.stage = "comparing"
        self.progress.total = len(to_check) * HEADER_UNITS + sum(f.size for f in candidates)
        self._report(force=True)

        rejected: set[FileEntry] = set()
        self._parallel(to_check, lambda f: self._check_header(f, rejected))

        if rejected:
            self._advance(sum(f.size for f in candidates if f in rejected))
            candidates = [f for f in candidates if f not in rejected]

        ready = self._stat_candidates(candidates)
        large = [f for f in ready if f.size >= PARTIAL_MIN_SIZE]
        partials: dict[FileEntry, str] = {}
        self._parallel(large, lambda f: self._partial(f, partials))

        # Boyutu ve örneği aynı olanların tamamı okunur.
        buckets: dict[tuple, list[FileEntry]] = defaultdict(list)
        for f in ready:
            if f.size < PARTIAL_MIN_SIZE:
                buckets[f.kind, f.size, ""].append(f)
            elif f in partials:
                buckets[f.kind, f.size, partials[f]].append(f)
        suspects: list[FileEntry] = []
        for bucket in buckets.values():
            if len(bucket) > 1:
                suspects += bucket
            else:
                self._advance(bucket[0].size)

        digests: dict[FileEntry, str] = {}
        try:
            self._parallel(suspects, lambda f: self._full(f, partials.get(f), digests))
        finally:
            # Durdurulsa bile o ana kadar doğrulanan gruplar gösterilir.
            same: dict[tuple, list[FileEntry]] = defaultdict(list)
            for f in suspects:
                if f in digests:
                    same[f.kind, f.size, digests[f]].append(f)
            groups += [Group(k, d, s, g) for (k, s, d), g in same.items() if len(g) > 1]

    def _check_header(self, f: FileEntry, rejected: set[FileEntry]) -> None:
        ok = self.cache.get_header(f.path, f.size, f.mtime_ns) if self.cache else None
        try:
            if ok is None:
                with open(sys_path(f.path), "rb", buffering=0) as handle:
                    ok = has_media_signature(handle.read(HEADER_BYTES))
                if self.cache:
                    self.cache.put_header(f.path, f.size, f.mtime_ns, ok)
            if not ok:
                if is_ts(f.path):  # TypeScript vb. metin dosyaları
                    with self._lock:
                        self._not_video += 1
                        rejected.add(f)
                    self._count(f.kind, -1)
                else:
                    self._problem(f.path, "Bozuk veya tanınmayan dosya içeriği")
        except OSError as exc:
            self._problem(f.path, error_text(exc))
            with self._lock:
                rejected.add(f)
        self._advance(HEADER_UNITS, f.path)

    def _stat_candidates(self, candidates: list[FileEntry]) -> list[FileEntry]:
        ready, seen = [], {}
        for f in candidates:
            self._check_cancel()
            try:
                st = os.stat(sys_path(f.path))
            except OSError as exc:
                self._problem(f.path, error_text(exc))
                self._advance(f.size)
                continue
            if st.st_size != f.size:
                self._problem(f.path, "Dosya tarama sırasında değişti")
                self._advance(f.size)
                continue
            identity = (st.st_dev, st.st_ino)
            if st.st_ino and identity in seen:
                self._problem(f.path, f"Şununla aynı fiziksel dosya (sabit bağlantı), kopya sayılmadı: {seen[identity]}")
                self._advance(f.size)
                continue
            seen[identity] = f.path
            f.mtime_ns = st.st_mtime_ns
            f.stamp = stamp_of(st)
            ready.append(f)
        return ready

    def _partial(self, f: FileEntry, partials: dict[FileEntry, str]) -> None:
        cached = self.cache.get_hashes(f.path, f.stamp) if self.cache else Hashes()
        value = cached.partial
        if value is None:
            try:
                value = partial_hash(f.path, f.size)
            except OSError as exc:
                self._problem(f.path, error_text(exc))
                self._advance(f.size)
                return
            if self.cache:
                self.cache.put_hashes(f.path, f.stamp, Hashes(value, cached.sha256))
        with self._lock:
            partials[f] = value

    def _full(self, f: FileEntry, partial: str | None, digests: dict[FileEntry, str]) -> None:
        cached = self.cache.get_hashes(f.path, f.stamp) if self.cache else Hashes()
        if cached.sha256:
            with self._lock:
                digests[f] = cached.sha256
            self._advance(f.size, f.path)
            return
        read = 0

        def on_bytes(count: int) -> None:
            nonlocal read
            read += count
            self._advance(count, f.path)

        try:
            value = hash_file(f.path, self.cancel, on_bytes)
            after = stamp_of(os.stat(sys_path(f.path)))
        except OSError as exc:
            self._problem(f.path, error_text(exc))
        else:
            if after != f.stamp or read != f.size:
                self._problem(f.path, "Dosya tarama sırasında değişti")
            else:
                if self.cache:
                    self.cache.put_hashes(f.path, f.stamp, Hashes(partial, value))
                with self._lock:
                    digests[f] = value
        with self._lock:
            self.result.bytes_read += read
        self._advance(f.size - read)

    # -- yardımcılar --------------------------------------------------------
    def _parallel(self, items: list[FileEntry], work: Callable[[FileEntry], None]) -> None:
        """Öğeleri sırayla dağıtır; iş parçacığı sayısı diske göre seçilir."""
        queue = iter(items)
        queue_lock = threading.Lock()
        failures: list[BaseException] = []

        def loop() -> None:
            while not self.cancel.is_set() and not failures:
                with queue_lock:
                    item = next(queue, None)
                if item is None:
                    return
                try:
                    work(item)
                except Cancelled:
                    return
                except BaseException as exc:  # programlama hatası: gizleme
                    failures.append(exc)

        threads = [
            threading.Thread(target=loop, daemon=True)
            for _ in range(min(self.workers or 2, len(items)))
        ]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        if failures:
            raise failures[0]
        self._check_cancel()

    def _check_cancel(self) -> None:
        if self.cancel.is_set():
            raise Cancelled

    def _problem(self, path: str, message: str) -> None:
        with self._lock:
            self.result.problems.append(Problem(path, message))

    def _count(self, kind: str, delta: int) -> None:
        with self._lock:
            if kind == PHOTO:
                self.progress.photos += delta
            else:
                self.progress.videos += delta

    def _advance(self, units: int, current: str = "") -> None:
        with self._lock:
            self.progress.done += units
            if current:
                self.progress.current = current
        self._report()

    def _report(self, force: bool = False) -> None:
        if not self.on_progress:
            return
        with self._lock:
            now = time.monotonic()
            if not force and now - self._last_report < 0.1:
                return
            self._last_report = now
            p = self.progress
            snapshot = Progress(p.stage, p.photos, p.videos, p.done, p.total, p.current)
        self.on_progress(snapshot)


def _same_size(files: Iterable[FileEntry]) -> list[FileEntry]:
    by_size: dict[tuple[str, int], list[FileEntry]] = defaultdict(list)
    for f in files:
        by_size[f.kind, f.size].append(f)
    return [f for bucket in by_size.values() if len(bucket) > 1 for f in bucket]
