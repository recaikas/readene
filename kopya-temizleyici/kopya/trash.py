"""Geri Dönüşüm Kutusu.

Qt'nin moveToTrash çağrısı Windows'ta IFileOperation'ı FOFX_RECYCLEONDELETE ile
kullanır ve kabuk dosyayı kalıcı silecekse işlemi iptal eder. RecycleGuard aynı
durumları ayrıca önceden eler.
"""
from __future__ import annotations

import os

from PySide6.QtCore import QFile

from .deleter import TrashError
from .util import sys_path
from .winapi import RecycleGuard


class Trash:
    def __init__(self) -> None:
        self._guard = RecycleGuard()

    def __call__(self, path: str, size: int) -> str | None:
        reason = self._guard.reserve(path, size)
        if reason:
            raise TrashError(reason)
        file = QFile(path)
        moved = file.moveToTrash()
        if os.path.lexists(sys_path(path)):
            detail = file.errorString() if not moved else ""
            raise TrashError("Geri Dönüşüm Kutusu'na gönderilemedi" + (f": {detail}" if detail else ""))
        location = file.fileName()
        if not moved or not location or location == path or not os.path.lexists(sys_path(location)):
            return "Dosya kaldırıldı ancak Geri Dönüşüm Kutusu'ndaki yeri doğrulanamadı; kutuyu kontrol edin"
        return None
