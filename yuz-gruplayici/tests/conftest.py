import os
import sys

import numpy as np
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.dirname(os.path.abspath(__file__))]
if sys.platform != "win32":
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from yuz.db import Database  # noqa: E402
from yuz.hardware import plan  # noqa: E402


@pytest.fixture
def db(tmp_path):
    database = Database(str(tmp_path / "iş" / "yuzler.db"))
    yield database
    database.close()


@pytest.fixture(scope="session")
def hardware():
    return plan(0, "CPU", "")


@pytest.fixture(scope="session")
def media(tmp_path_factory):
    import make_media

    folder = tmp_path_factory.mktemp("medya")
    make_media.make(str(folder))
    return str(folder)


class People:
    """Bilinen benzerlikte yapay yüz özellikleri üretir."""

    def __init__(self, seed=0):
        self.rng = np.random.default_rng(seed)
        self.centers = np.linalg.qr(self.rng.normal(size=(128, 128)))[0].astype(np.float32)

    def face(self, person: int, similarity: float = 0.75) -> np.ndarray:
        """Aynı kişinin iki örneği arasında beklenen benzerlik = similarity."""
        noise = self.rng.normal(size=128)
        center = self.centers[person]
        noise -= center * (noise @ center)
        v = center * similarity ** 0.5 + noise / np.linalg.norm(noise) * (1 - similarity) ** 0.5
        return v.astype(np.float32)


@pytest.fixture
def people():
    return People()
