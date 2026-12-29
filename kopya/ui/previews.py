from __future__ import annotations

from collections import OrderedDict
from dataclasses import replace

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QPixmap

from ..preview import Preview, PreviewService
from ..scanner import Group


class PreviewStore(QObject):
    """Bir gruptaki dosyalar bayt bayt aynı olduğundan grup başına tek önizleme yeterlidir."""

    arrived = Signal(str)  # sha256
    failed = Signal(str, str)  # dosya yolu, neden
    _raw = Signal(str, object)

    KEEP_IMAGES = 300

    def __init__(self, parent: QObject | None = None):
        super().__init__(parent)
        self._info: dict[str, Preview] = {}
        self._images: OrderedDict[str, QPixmap] = OrderedDict()
        self._paths: dict[str, str] = {}
        self._raw.connect(self._store)
        self._service = PreviewService(self._raw.emit)

    def info(self, group: Group) -> Preview | None:
        return self._info.get(group.sha256)

    def image(self, group: Group) -> QPixmap | None:
        key = group.sha256
        if key in self._images:
            self._images.move_to_end(key)
            return self._images[key]
        info = self._info.get(key)
        if key not in self._paths and not (info and info.error):
            self.request(group)
        return None

    def request(self, group: Group) -> None:
        self._paths[group.sha256] = group.files[0].path
        self._service.request(group.sha256, group.files[0].path, group.kind)

    def _store(self, key: str, preview: Preview) -> None:
        path = self._paths.pop(key, None)
        if path is None:
            return  # eski taramadan kalan yanıt
        if preview.image:
            pixmap = QPixmap()
            pixmap.loadFromData(preview.image)
            self._images[key] = pixmap
            while len(self._images) > self.KEEP_IMAGES:
                self._images.popitem(last=False)
        first = key not in self._info
        self._info[key] = replace(preview, image=None)
        if preview.error and first:
            self.failed.emit(path, preview.error)
        self.arrived.emit(key)

    def reset(self) -> None:
        self._service.clear()
        self._paths.clear()
        self._images.clear()
        self._info.clear()

    def pause(self) -> None:
        self._service.pause()

    def resume(self) -> None:
        """Bekleyen istekler silinmiş yolları gösterebilir; ekran yeniden ister."""
        self._service.clear()
        self._paths.clear()
        self._service.resume()

    def stop(self) -> None:
        self._service.stop()
