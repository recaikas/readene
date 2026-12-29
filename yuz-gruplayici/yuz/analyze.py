"""YuNet ile yüz tespiti, SFace ile yüz özelliği ve kalite ölçümü (OpenCV DNN)."""
from __future__ import annotations

from dataclasses import dataclass, field

import cv2
import numpy as np

from .util import resource, sys_path

DETECTOR = "face_detection_yunet_2023mar.onnx"
RECOGNIZER = "face_recognition_sface_2021dec.onnx"
SCORE_MIN = 0.65
SURE_SCORE = 0.82
UNCERTAIN = "Kısmen kapalı veya yüz değil"
THUMB = 160


@dataclass
class Face:
    box: tuple[int, int, int, int]  # x, y, genişlik, yükseklik (özgün görüntüde piksel)
    score: float
    embedding: np.ndarray  # 128 boyutlu birim vektör
    quality: float  # 0..1
    flags: list[str] = field(default_factory=list)
    thumb: bytes = b""


def read_image(path: str) -> np.ndarray:
    data = np.fromfile(sys_path(path), np.uint8)
    if not data.size:
        raise ValueError("Boş dosya")
    image = cv2.imdecode(data, cv2.IMREAD_COLOR)  # EXIF yönünü uygular
    if image is None:
        import io

        from PIL import Image, ImageOps

        try:
            with Image.open(io.BytesIO(data.tobytes())) as raw:
                image = cv2.cvtColor(np.asarray(ImageOps.exif_transpose(raw).convert("RGB")), cv2.COLOR_RGB2BGR)
        except Exception as exc:
            raise ValueError("Bozuk veya tanınmayan görüntü") from exc
    return image


def _iou(a: np.ndarray, b: np.ndarray) -> float:
    x = min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0])
    y = min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1])
    if x <= 0 or y <= 0:
        return 0.0
    return float(x * y / (a[2] * a[3] + b[2] * b[3] - x * y))


def _ramp(value: float, low: float, high: float) -> float:
    return float(np.clip((value - low) / (high - low), 0, 1))


class Analyzer:
    def __init__(self, target: int = cv2.dnn.DNN_TARGET_CPU, models: str | None = None):
        import os

        folder = models or resource("models")
        paths = [os.path.join(folder, name) for name in (DETECTOR, RECOGNIZER)]
        # Bellekten yükleme: OpenCV, Türkçe karakterli Windows yollarını açamayabilir.
        blobs = [np.fromfile(sys_path(p), np.uint8) for p in paths]
        empty = np.empty(0, np.uint8)
        backend = cv2.dnn.DNN_BACKEND_OPENCV
        self.detector = cv2.FaceDetectorYN.create(
            "onnx", blobs[0], empty, (320, 320), SCORE_MIN, 0.3, 5000, backend, target)
        self.recognizer = cv2.FaceRecognizerSF.create("onnx", blobs[1], empty, backend, target)

    def detect(self, image: np.ndarray, detail: bool = False) -> list[np.ndarray]:
        """Küçük yüzler için büyük, yakın çekim yüzler için küçük ölçekte ayrı ayrı arar."""
        longest = max(image.shape[:2])
        sizes = [640, 1600] + ([2880] if detail else [])
        scales = sorted({min(1.0, size / longest) for size in sizes})
        found: list[np.ndarray] = []
        for scale in scales:
            view = image if scale == 1 else cv2.resize(image, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
            if min(view.shape[:2]) < 16:
                continue
            self.detector.setInputSize((view.shape[1], view.shape[0]))
            _, faces = self.detector.detect(view)
            for row in faces if faces is not None else ():
                row = row.copy()
                row[:14] /= scale
                found.append(row)
        kept: list[np.ndarray] = []
        for row in sorted(found, key=lambda r: -r[14]):
            if row[2] >= 12 and row[3] >= 12 and all(_iou(row, k) < 0.4 for k in kept):
                kept.append(row)
        return kept

    def analyze(self, image: np.ndarray, detail: bool = False, mirror: bool = True) -> list[Face]:
        """mirror: özelliği yüzün aynadaki haliyle ortalar; videoda kareler zaten ortalandığı için gerekmez."""
        return [self._describe(image, row, mirror) for row in self.detect(image, detail)]

    def _describe(self, image: np.ndarray, row: np.ndarray, mirror: bool) -> Face:
        aligned = self.recognizer.alignCrop(image, row)
        vector = self.recognizer.feature(aligned).ravel().copy()
        if mirror:
            vector += self.recognizer.feature(cv2.flip(aligned, 1)).ravel()
        vector = vector / max(1e-9, float(np.linalg.norm(vector)))
        quality, flags = self._quality(aligned, row)
        height, width = image.shape[:2]
        x, y, w, h = row[:4]
        left, top = int(np.clip(x, 0, width - 1)), int(np.clip(y, 0, height - 1))
        box = (left, top, int(min(w + min(x, 0), width - left)), int(min(h + min(y, 0), height - top)))
        return Face(box, float(row[14]), vector.astype(np.float32), quality, flags, _thumb(image, row))

    @staticmethod
    def _quality(aligned: np.ndarray, row: np.ndarray) -> tuple[float, list[str]]:
        gray = cv2.cvtColor(aligned, cv2.COLOR_BGR2GRAY)
        inner = gray[16:104, 16:96]
        spread = float(inner.std())
        light = float(inner.mean())
        # Kontrasttan bağımsız keskinlik: aynı ölçek her yüzde karşılaştırılabilir.
        sharp = float(cv2.Laplacian(inner, cv2.CV_32F).std()) / max(spread, 8.0)
        eyes = (row[4:6] + row[6:8]) / 2
        mouth = (row[10:12] + row[12:14]) / 2
        axis = row[6:8] - row[4:6]
        distance = max(1e-6, float(np.linalg.norm(axis)))
        axis = axis / distance
        # Burnun göz-ağız orta çizgisinden sapması: yana dönüklük.
        turn = abs(float(np.dot(row[8:10] - (eyes + mouth) / 2, axis))) / distance
        narrow = distance / max(1.0, float(row[2]))
        size = float(min(row[2], row[3]))
        score = float(row[14])
        parts = {
            "Küçük / düşük çözünürlük": _ramp(size, 18, 70),
            "Bulanık": _ramp(sharp, 0.08, 0.32),
            "Yana dönük": min(1 - _ramp(turn, 0.18, 0.55), _ramp(narrow, 0.16, 0.34)),
            "Karanlık": _ramp(light, 22, 65),
            "Aşırı parlak": 1 - _ramp(light, 215, 250),
            UNCERTAIN: _ramp(score, 0.72, 0.90),
        }
        # Net yüzlerin tespit puanı 0,88 ve üzeridir; altındakiler gruba temel olamaz.
        ceiling = 0.3 if score < SURE_SCORE else 1.0
        flags = [name for name, value in parts.items() if value < 0.4 or (name == UNCERTAIN and score < SURE_SCORE)]
        weakest = min(parts.values())
        mean = float(np.exp(np.mean(np.log(np.maximum(list(parts.values()), 0.02)))))
        return round(min(ceiling, 0.5 * weakest + 0.5 * mean), 3), flags


def _thumb(image: np.ndarray, row: np.ndarray) -> bytes:
    x, y, w, h = row[:4]
    half = max(w, h) * 0.72
    cx, cy = x + w / 2, y + h / 2
    height, width = image.shape[:2]
    x0, x1 = int(max(0, cx - half)), int(min(width, cx + half))
    y0, y1 = int(max(0, cy - half)), int(min(height, cy + half))
    crop = image[y0:y1, x0:x1]
    if not crop.size:
        return b""
    scale = THUMB / max(crop.shape[:2])
    crop = cv2.resize(crop, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA if scale < 1 else cv2.INTER_CUBIC)
    ok, data = cv2.imencode(".jpg", crop, [cv2.IMWRITE_JPEG_QUALITY, 88])
    return data.tobytes() if ok else b""
