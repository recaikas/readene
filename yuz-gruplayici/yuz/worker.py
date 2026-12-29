"""Yüz analizi ayrı süreçlerde yapılır.

Bozuk bir dosya kod çözücüyü çökertse bile ana program ve kayıtlar etkilenmez;
süreç yeniden başlatılır, dosya hata listesine yazılır.
"""
from __future__ import annotations

import multiprocessing
import time
from dataclasses import dataclass, field

from .util import IS_WINDOWS, PHOTO, error_text

CPU = 0  # cv2.dnn.DNN_TARGET_CPU
PHOTO_TIMEOUT = 120
VIDEO_SILENCE = 180  # videodan bu kadar saniye haber gelmezse süreç yenilenir


@dataclass
class Job:
    path: str
    kind: str
    interval: float = 2.0
    detail: bool = False
    state: dict | None = None


@dataclass
class Found:
    """Veritabanına yazılacak bir yüz."""
    box: tuple
    score: float
    quality: float
    flags: list
    embedding: bytes
    thumb: bytes
    time: float | None = None
    spans: list = field(default_factory=list)


def _found(face, time=None, spans=(), embedding=None) -> Found:
    vector = face.embedding if embedding is None else embedding
    return Found(tuple(face.box), face.score, face.quality, face.flags, vector.tobytes(), face.thumb, time, list(spans))


def _be_gentle() -> None:
    import os

    try:
        if IS_WINDOWS:
            import ctypes

            k32 = ctypes.windll.kernel32
            k32.GetCurrentProcess.restype = ctypes.c_void_p
            k32.SetPriorityClass(ctypes.c_void_p(k32.GetCurrentProcess()), 0x4000)  # BELOW_NORMAL
        else:
            os.nice(5)
    except OSError:
        pass


def serve(conn, target: int, threads: int, pause, stop) -> None:
    _be_gentle()
    import cv2

    cv2.setNumThreads(threads)
    if target == cv2.dnn.DNN_TARGET_CPU:
        cv2.ocl.setUseOpenCL(False)
    analyzer = None
    while True:
        try:
            message = conn.recv()
            if message is None:
                return
            if message == "probe":
                from .hardware import probe_gpu

                conn.send(("probe", probe_gpu()))
                continue
            if isinstance(message, tuple):
                conn.send(("view", _view(*message)))
                continue
            if analyzer is None:
                from .analyze import Analyzer

                analyzer = Analyzer(target)
            _analyze(conn, analyzer, message, pause, stop)
        except (EOFError, BrokenPipeError, KeyboardInterrupt):
            return
        except Exception as exc:  # bozuk medya her türlü istisnayı doğurabilir
            try:
                conn.send(("error", error_text(exc)))
            except OSError:
                return


def _analyze(conn, analyzer, job: Job, pause, stop) -> None:
    from .analyze import read_image
    from .video import scan_video

    if job.kind == PHOTO:
        faces = analyzer.analyze(read_image(job.path), job.detail)
        conn.send(("done", 0.0, [_found(f) for f in faces]))
        return
    last_step = last_save = time.monotonic()

    def state(position, tracks):
        return {"position": position, "tracks": [t.dump() for t in tracks]}

    def on_step(position, total, tracks) -> bool:
        nonlocal last_step, last_save
        now = time.monotonic()
        waiting = pause.is_set() and not stop.is_set()
        if waiting or now - last_save > 10:  # ara kayıt: elektrik kesilse de kaldığı yerden sürer
            conn.send(("state", position, total, len(tracks), state(position, tracks)))
            last_step = last_save = now
        elif now - last_step > 0.3:
            conn.send(("step", position, total, len(tracks)))
            last_step = now
        while pause.is_set() and not stop.is_set():
            time.sleep(0.1)
            if time.monotonic() - last_step > 5:
                conn.send(("step", position, total, len(tracks)))
                last_step = time.monotonic()
        return not stop.is_set()

    finished, position, total, tracks = scan_video(
        analyzer, job.path, job.interval, job.detail, job.state, on_step)
    if finished:
        conn.send(("done", total, [_found(t.best, t.time, t.spans, t.embedding) for t in tracks]))
    else:
        conn.send(("stopped", position, total, len(tracks), state(position, tracks)))


def _view(path: str, kind: str, box: tuple, at: float | None) -> bytes:
    """Seçilen yüzün özgün fotoğraftaki / video karesindeki yeri, çerçeveli."""
    import cv2

    from .analyze import read_image
    from .video import frames

    image = read_image(path) if kind == PHOTO else next(frames(path, 1.0, max(0.0, at or 0.0), exact=True))[2]
    scale = min(1.0, 1100 / max(image.shape[:2]))
    if scale < 1:
        image = cv2.resize(image, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    x, y, w, h = (int(v * scale) for v in box)
    cv2.rectangle(image, (x, y), (x + w, y + h), (255, 255, 255), 5)
    cv2.rectangle(image, (x, y), (x + w, y + h), (107, 62, 122), 3)
    return cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 88])[1].tobytes()


class Worker:
    """Bir analiz sürecinin ana programdaki ucu."""

    def __init__(self, target: int = 0, threads: int = 2):
        self.context = multiprocessing.get_context("spawn")
        self.args = (target, threads)
        self.pause, self.stop = self.context.Event(), self.context.Event()
        self.process = self.conn = None

    def _ensure(self) -> None:
        if self.process is None or not self.process.is_alive():
            self.kill()
            self.conn, child = self.context.Pipe()
            self.process = self.context.Process(
                target=serve, args=(child, *self.args, self.pause, self.stop), daemon=True)
            self.process.start()
            child.close()

    def call(self, message, timeout: float, on_step=None) -> tuple:
        """Son yanıtı döner; ara bildirimler on_step'e gider. Süreç ölürse ("error", neden)."""
        try:
            self._ensure()
            self.conn.send(message)
            while True:
                if not self.conn.poll(timeout):
                    self.kill()
                    return ("error", "İşlem zaman aşımına uğradı")
                answer = self.conn.recv()
                if answer[0] in ("step", "state"):
                    if on_step:
                        on_step(answer)
                    continue
                return answer
        except (EOFError, OSError):
            self.kill()
            return ("error", "Kod çözücü bu dosyada çöktü (dosya bozuk olabilir)")

    def run(self, job: Job, on_step=None) -> tuple:
        timeout = PHOTO_TIMEOUT if job.kind == PHOTO else VIDEO_SILENCE
        answer = self.call(job, timeout, on_step)
        if answer[0] == "error" and self.args[0] != CPU:
            # Sorun dosyada mı ekran kartında mı: işlemciyle başarılırsa kart bırakılır.
            gpu, self.args = self.args, (CPU, self.args[1])
            self.kill()
            answer = self.call(job, timeout, on_step)
            if answer[0] == "error":
                self.kill()
                self.args = gpu
        return answer

    def kill(self) -> None:
        process, self.process = self.process, None
        if process is not None:
            process.kill()
            process.join(3)
