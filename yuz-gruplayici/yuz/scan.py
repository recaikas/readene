"""Tarama yöneticisi: klasörleri dolaşır, işleri analiz süreçlerine dağıtır, sonuçları kaydeder."""
from __future__ import annotations

import os
import threading
import time
from collections import deque
from dataclasses import dataclass, field

from .db import Database
from .hardware import Hardware
from .util import PHOTO, SKIP_DIRS, VIDEO, error_text, is_cloud_only, kind_of, sys_path
from .worker import Job, Worker

LIVE_GROUPING_LIMIT = 6000  # bundan fazla yüzde gruplama yalnızca duraklatınca ve bitince yapılır


@dataclass
class Options:
    roots: list[str]
    photos: bool = True
    videos: bool = True
    interval: float = 2.0
    detail: bool = False
    threshold: float = 0.45


@dataclass
class Status:
    phase: str = "Dosyalar listeleniyor"
    total: int = 0
    done: int = 0
    skipped: int = 0
    current: dict[int, str] = field(default_factory=dict)
    part: dict[int, float] = field(default_factory=dict)
    elapsed: float = 0.0
    faces: int = 0
    groups: int = 0
    errors: int = 0
    paused: bool = False
    finished: bool = False
    stopped: bool = False
    failure: str = ""

    @property
    def percent(self) -> float:
        return min(100.0, 100 * (self.done + sum(self.part.values())) / self.total) if self.total else 0.0


def walk(roots: list[str], skip: str, stop: threading.Event):
    """(yol, tür, boyut, değişme zamanı) üretir; okunamayan klasörler ("error") olarak bildirilir."""
    skip = os.path.normcase(os.path.abspath(skip))
    seen: set[str] = set()
    stack = [os.path.abspath(r) for r in reversed(roots)]
    while stack and not stop.is_set():
        folder = stack.pop()
        key = os.path.normcase(folder)
        if key in seen or key == skip:
            continue
        seen.add(key)
        try:
            entries = sorted(os.scandir(sys_path(folder)), key=lambda e: e.name.lower())
        except OSError as exc:
            yield folder, "error", error_text(exc), 0
            continue
        folders = []
        for entry in entries:
            path = os.path.join(folder, entry.name)
            try:
                if entry.is_symlink() or getattr(entry, "is_junction", bool)():
                    continue
                if entry.is_dir(follow_symlinks=False):
                    if entry.name.lower() not in SKIP_DIRS:
                        folders.append(path)
                elif (kind := kind_of(entry.name)) and entry.is_file(follow_symlinks=False):
                    st = entry.stat(follow_symlinks=False)
                    if is_cloud_only(st):
                        yield path, "error", "Yalnızca bulutta duruyor; taramak için önce bilgisayara indirin", 0
                    else:
                        yield path, kind, st.st_size, st.st_mtime_ns
            except OSError as exc:
                yield path, "error", error_text(exc), 0
        stack += reversed(folders)


class Scan(threading.Thread):
    def __init__(self, db: Database, options: Options, hardware: Hardware, work_dir: str):
        super().__init__(daemon=True)
        self.db, self.options, self.hardware, self.work_dir = db, options, hardware, work_dir
        self.status = Status()
        self.problems: list[tuple[str, str]] = []
        self._halt, self._pause = threading.Event(), threading.Event()
        self._lock = threading.Lock()
        self._jobs: deque[Job] = deque()
        self._workers = [Worker(hardware.target, hardware.threads) for _ in range(hardware.workers)]
        self._clock = time.monotonic()
        self._regroup_due = False

    # -- denetim ------------------------------------------------------------
    def pause(self) -> None:
        self._pause.set()
        for w in self._workers:
            w.pause.set()
        self._tick()
        self.status.paused = True
        self._regroup_due = True

    def resume(self) -> None:
        self._tick()
        self.status.paused = False
        self._pause.clear()
        for w in self._workers:
            w.pause.clear()

    def stop(self) -> None:
        self._halt.set()
        for w in self._workers:
            w.stop.set()

    def snapshot(self) -> Status:
        self._tick()
        return self.status

    def _tick(self) -> None:
        with self._lock:
            now = time.monotonic()
            if not self.status.paused and not self.status.finished:
                self.status.elapsed += now - self._clock
            self._clock = now

    # -- iş akışı -----------------------------------------------------------
    def run(self) -> None:
        try:
            self._list()
            self.status.phase = "Taranıyor"
            threads = [threading.Thread(target=self._consume, args=(n, w), daemon=True)
                       for n, w in enumerate(self._workers[:max(1, len(self._jobs))])]
            for t in threads:
                t.start()
            last, known = time.monotonic(), -1
            while any(t.is_alive() for t in threads):
                time.sleep(0.2)
                faces = self.status.faces
                live = faces <= LIVE_GROUPING_LIMIT and time.monotonic() - last > 15 and not self.status.paused
                if faces != known and (self._regroup_due or live):
                    self._regroup_due = False
                    self.db.regroup(self.options.threshold)
                    self._count()
                    last, known = time.monotonic(), faces
            self.status.phase = "Yüzler gruplanıyor"
            self.db.regroup(self.options.threshold)
            self._count()
        except Exception as exc:
            self.status.failure = error_text(exc)
        finally:
            for w in self._workers:
                w.kill()
            self._tick()
            self.status.stopped = self._halt.is_set()
            self.status.phase = "Durduruldu" if self.status.stopped else "Tamamlandı"
            self.status.finished = True

    def _list(self) -> None:
        o = self.options
        known = self.db.files()
        by_name: dict[tuple, list[tuple[str, int]]] = {}
        for path, row in known.items():
            by_name.setdefault((os.path.basename(path), row[1], row[2]), []).append((path, row[0]))
        queued, seen = [], set()
        for path, kind, size, mtime in walk(o.roots, self.work_dir, self._halt):
            if kind == "error":
                self.problems.append((path, size))
                continue
            if path in seen or not (o.photos if kind == PHOTO else o.videos):
                continue
            seen.add(path)
            row = known.get(path)
            if row is None:
                # Klasörü değiştirilen dosya: eski kaydı ve düzeltmeleri korunur.
                for old, file_id in by_name.get((os.path.basename(path), size, mtime), []):
                    if old not in seen and not os.path.exists(sys_path(old)):
                        self.db.relocate(file_id, path)
                        row = known[path] = known.pop(old)
                        break
            resume = False
            if row and row[1:3] == (size, mtime):
                same = row[5] == int(o.detail) and (kind == PHOTO or row[4] == o.interval)
                finer = (o.detail and not row[5]) or (kind == VIDEO and o.interval < (row[4] or 0))
                if row[3] == "done" and not finer:
                    self.status.skipped += 1
                    continue
                resume = row[3] == "wait" and same
            queued.append((path, kind, size, mtime, resume))
            self.status.total = len(queued)
        self.db.queue(queued, o.interval, o.detail)
        self.status.total = len(queued)
        # Fotoğraflar önce: ilk sonuçlar hızlı görünür.
        for path, kind, *_ in sorted(queued, key=lambda q: q[1] != PHOTO):
            self._jobs.append(Job(path, kind, o.interval, o.detail))
        self._count()

    def _count(self) -> None:
        totals = self.db.totals()
        self.status.faces, self.status.groups, self.status.errors = totals["faces"], totals["groups"], totals["errors"]

    def _consume(self, n: int, worker: Worker) -> None:
        while not self._halt.is_set():
            if self._pause.is_set():
                time.sleep(0.1)
                continue
            try:
                job = self._jobs.popleft()
            except IndexError:
                break
            self.status.current[n] = job.path
            if job.kind == VIDEO:
                job.state = self.db.state(job.path)

            def on_step(message, job=job):
                position, total = message[1:3]
                self.status.part[n] = min(0.99, position / total) if total else 0.0
                if message[0] == "state":
                    self.db.save_state(job.path, message[4])

            try:
                answer = worker.run(job, on_step)
                if answer[0] == "done":
                    self.db.save_faces(job.path, answer[1], answer[2])
                elif answer[0] == "stopped":
                    self.db.save_state(job.path, answer[4])
                    break
                else:
                    self.db.fail(job.path, answer[1])
                    self.problems.append((job.path, answer[1]))
                with self._lock:
                    self.status.done += 1
                    if answer[0] == "done":
                        self.status.faces += len(answer[2])
                    else:
                        self.status.errors += 1
            finally:
                self.status.part.pop(n, None)
                self.status.current.pop(n, None)
