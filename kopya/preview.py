"""Önizleme üretimi.

Çözme işlemi ayrı bir süreçte yapılır: bozuk bir dosya kod çözücüyü çökertse ya
da kilitlese bile ana program etkilenmez, süreç yeniden başlatılır.
"""
from __future__ import annotations

import io
import multiprocessing
import threading
from dataclasses import dataclass
from typing import Callable

from .formats import PHOTO
from .util import sys_path

THUMB_SIZE = 480
TIMEOUT_SECONDS = 25


@dataclass
class Preview:
    image: bytes | None = None
    width: int = 0
    height: int = 0
    duration: float | None = None
    error: str | None = None


def _encode(image) -> bytes:
    image.thumbnail((THUMB_SIZE, THUMB_SIZE))
    out = io.BytesIO()
    if image.mode in ("RGBA", "LA", "PA", "P"):
        image.convert("RGBA").save(out, "PNG")
    else:
        image.convert("RGB").save(out, "JPEG", quality=85)
    return out.getvalue()


def _photo(path: str) -> Preview:
    from PIL import Image, ImageOps

    with Image.open(path) as image:
        width, height = image.size
        if image.getexif().get(0x0112) in (5, 6, 7, 8):
            width, height = height, width
        image.draft("RGB", (THUMB_SIZE * 2, THUMB_SIZE * 2))
        if image.mode.startswith("I;16") or image.mode == "I":
            image = image.point(lambda v: v / 256).convert("L")
        return Preview(_encode(ImageOps.exif_transpose(image)), width, height)


def _video(path: str) -> Preview:
    from pathlib import Path

    import av

    # Path: adında "%d" veya ":" geçen dosyalar kalıp/protokol sanılmasın.
    # Yalnızca yerel dosya: içinde ağ adresi geçen listeler internete çıkamaz.
    with av.open(Path(path), options={"protocol_whitelist": "file"}) as container:
        stream = next((s for s in container.streams.video), None)
        if stream is None:
            raise ValueError("Dosyada görüntü akışı yok")
        duration = container.duration / av.time_base if container.duration else None
        if duration is None and stream.duration and stream.time_base:
            duration = float(stream.duration * stream.time_base)
        info = Preview(None, stream.codec_context.width, stream.codec_context.height, duration)
        try:
            stream.thread_type = "AUTO"
            if duration and duration > 2:
                container.seek(int(duration * 0.1 * av.time_base) + (container.start_time or 0))
            frame = next(container.decode(stream), None)
            if frame is None:
                container.seek(0)
                frame = next(container.decode(stream))
            info.image = _encode(frame.to_image().rotate(getattr(frame, "rotation", 0) or 0, expand=True))
            if (getattr(frame, "rotation", 0) or 0) % 180:
                info.width, info.height = info.height, info.width
        except (av.error.FFmpegError, StopIteration, ValueError) as exc:
            info.error = f"Görüntü karesi çözülemedi: {exc}"
        return info


def make_preview(path: str, kind: str) -> Preview:
    try:
        return _photo(sys_path(path)) if kind == PHOTO else _video(sys_path(path))
    except Exception as exc:  # bozuk medya her türlü istisnayı doğurabilir
        return Preview(error=str(exc) or type(exc).__name__)


def _worker(conn) -> None:
    from PIL import Image

    Image.MAX_IMAGE_PIXELS = 400_000_000
    try:
        import pillow_heif

        pillow_heif.register_heif_opener()
    except ImportError:
        pass
    try:
        import av

        av.logging.set_level(None)
    except Exception:
        pass
    while True:
        try:
            job = conn.recv()
        except (EOFError, OSError, KeyboardInterrupt):
            return
        if job is None:
            return
        conn.send(make_preview(*job))


class PreviewService:
    """Son istenen önce işlenir: kullanıcının baktığı grup beklemez."""

    def __init__(self, on_ready: Callable[[str, Preview], None]):
        self._on_ready = on_ready
        self._jobs: dict[str, tuple[str, str]] = {}
        self._wake = threading.Condition()
        self._stopping = False
        self._paused = False
        self._busy = False
        self._process = None
        self._conn = None
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def request(self, key: str, path: str, kind: str) -> None:
        with self._wake:
            self._jobs.pop(key, None)
            self._jobs[key] = (path, kind)
            self._wake.notify_all()

    def clear(self) -> None:
        with self._wake:
            self._jobs.clear()

    def pause(self, patience: float = 3) -> None:
        """Dönünce hiçbir dosya açık değildir; silme öncesinde çağrılır."""
        with self._wake:
            self._paused = True
            idle = self._wake.wait_for(lambda: not self._busy, patience)
        if not idle:
            self._kill()
            with self._wake:
                self._wake.wait_for(lambda: not self._busy, patience)

    def resume(self) -> None:
        with self._wake:
            self._paused = False
            self._wake.notify_all()

    def stop(self) -> None:
        with self._wake:
            self._stopping = True
            self._jobs.clear()
            self._wake.notify_all()
        self._kill()
        self._thread.join(5)

    def _loop(self) -> None:
        while True:
            with self._wake:
                while (self._paused or not self._jobs) and not self._stopping:
                    self._wake.wait()
                if self._stopping:
                    return
                key, job = self._jobs.popitem()
                self._busy = True
            preview = self._run(job)
            with self._wake:
                self._busy = False
                self._wake.notify_all()
            if self._stopping:
                return
            self._on_ready(key, preview)

    def _run(self, job: tuple[str, str]) -> Preview:
        try:
            if self._process is None or not self._process.is_alive():
                self._start()
            self._conn.send(job)
            if self._conn.poll(TIMEOUT_SECONDS):
                return self._conn.recv()
            error = "Önizleme zaman aşımına uğradı"
        except (EOFError, OSError):
            error = "Önizleme sırasında kod çözücü çöktü (dosya bozuk olabilir)"
        self._kill()
        return Preview(error=error)

    def _start(self) -> None:
        self._kill()
        context = multiprocessing.get_context("spawn")
        self._conn, child = context.Pipe()
        self._process = context.Process(target=_worker, args=(child,), daemon=True)
        self._process.start()
        child.close()

    def _kill(self) -> None:
        process, self._process = self._process, None
        if process is not None:
            process.kill()
            process.join(3)
