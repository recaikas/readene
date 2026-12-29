"""Donanım denetimi: GPU gerçekten çalışıyor ve daha hızlıysa kullanılır, yoksa CPU."""
from __future__ import annotations

import ctypes
import os
import time
from dataclasses import dataclass

import cv2
import numpy as np

from .util import IS_WINDOWS


@dataclass
class Hardware:
    cores: int
    memory_gb: float
    target: int
    device: str
    workers: int
    threads: int
    notes: list[str]


def memory_gb() -> tuple[float, float]:
    """(toplam, boş) bellek."""
    if IS_WINDOWS:
        class Status(ctypes.Structure):
            _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [
                (n, ctypes.c_ulonglong) for n in ("total", "free", "tp", "fp", "tv", "fv", "xv")]

        status = Status(length=ctypes.sizeof(Status))
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status))
        return status.total / 1024**3, status.free / 1024**3
    page = os.sysconf("SC_PAGE_SIZE") / 1024**3
    return os.sysconf("SC_PHYS_PAGES") * page, os.sysconf("SC_AVPHYS_PAGES") * page


def _benchmark(target: int) -> tuple[float, np.ndarray]:
    from .analyze import Analyzer

    analyzer = Analyzer(target)
    rng = np.random.default_rng(1)
    image = cv2.resize(rng.integers(0, 255, (60, 80, 3), np.uint8), (1280, 960), interpolation=cv2.INTER_CUBIC)
    crop = image[:112, :112].copy()
    analyzer.detector.setInputSize((1280, 960))
    analyzer.detector.detect(image)
    vector = analyzer.recognizer.feature(crop).ravel()
    start = time.perf_counter()
    for _ in range(3):
        analyzer.detector.detect(image)
        for _ in range(3):
            analyzer.recognizer.feature(crop)
    return time.perf_counter() - start, vector / np.linalg.norm(vector)


def probe_gpu() -> tuple[int, str]:
    """Ayrı süreçte çağrılır; sorunlu bir ekran kartı sürücüsü programı çökertemez."""
    dnn = cv2.dnn
    cpu_time, reference = _benchmark(dnn.DNN_TARGET_CPU)
    name = ""
    try:
        cuda = cv2.cuda.getCudaEnabledDeviceCount()
    except cv2.error:
        cuda = 0
    note = f"CUDA aygıtı: {cuda}" if cuda > 0 else "CUDA: bu OpenCV paketinde veya bilgisayarda yok"
    if cv2.ocl.haveOpenCL():
        cv2.ocl.setUseOpenCL(True)
        device = cv2.ocl.Device.getDefault()
        # 4: ayrık/tümleşik GPU türü; CPU üzerindeki OpenCL hızlandırma sayılmaz.
        if device.available() and device.type() & 4:
            name = device.name()
            try:
                gpu_time, vector = _benchmark(dnn.DNN_TARGET_OPENCL)
                if float(vector @ reference) > 0.999 and gpu_time < cpu_time * 0.8:
                    return dnn.DNN_TARGET_OPENCL, f"GPU: {name} (OpenCL)|{note}"
                note += f"; {name} denendi, CPU daha hızlı veya daha doğru"
            except cv2.error:
                note += f"; {name} modelleri çalıştıramadı"
    return dnn.DNN_TARGET_CPU, f"CPU|{note}"


def plan(target: int, device: str, note: str) -> Hardware:
    cores = os.cpu_count() or 2
    total, free = memory_gb()
    by_memory = max(1, int((free - 1.0) / 0.9))
    by_cores = 1 if target != cv2.dnn.DNN_TARGET_CPU else max(1, (cores - 1) // 2)
    workers = max(1, min(4, by_memory, by_cores))
    threads = max(1, min(4, (cores - 1) // workers))
    return Hardware(cores, total, target, device, workers, threads, [note])
