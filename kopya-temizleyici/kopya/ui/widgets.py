from __future__ import annotations

from PySide6.QtCore import QPoint, QPointF, QRect, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPixmap, QPolygonF
from PySide6.QtWidgets import QFrame, QLabel, QLayout, QSizePolicy, QVBoxLayout, QWidget

from ..formats import PHOTO


class FlowLayout(QLayout):
    """Kartları satıra sığdığı kadar yan yana dizer."""

    def __init__(self, parent: QWidget | None = None, spacing: int = 12):
        super().__init__(parent)
        self._items: list = []
        self.setSpacing(spacing)

    def addItem(self, item) -> None:
        self._items.append(item)

    def count(self) -> int:
        return len(self._items)

    def itemAt(self, index: int):
        return self._items[index] if 0 <= index < len(self._items) else None

    def takeAt(self, index: int):
        return self._items.pop(index) if 0 <= index < len(self._items) else None

    def expandingDirections(self):
        return Qt.Orientation(0)

    def hasHeightForWidth(self) -> bool:
        return True

    def heightForWidth(self, width: int) -> int:
        return self._arrange(QRect(0, 0, width, 0), dry=True)

    def setGeometry(self, rect: QRect) -> None:
        super().setGeometry(rect)
        self._arrange(rect, dry=False)

    def sizeHint(self) -> QSize:
        return self.minimumSize()

    def minimumSize(self) -> QSize:
        size = QSize()
        for item in self._items:
            size = size.expandedTo(item.minimumSize())
        return size

    def _arrange(self, rect: QRect, dry: bool) -> int:
        x, y, row = rect.x(), rect.y(), []
        gap = self.spacing()

        def height_of(item) -> int:
            hint = item.sizeHint()
            return item.heightForWidth(hint.width()) if item.hasHeightForWidth() else hint.height()

        def place() -> int:
            height = max((height_of(item) for item, _ in row), default=0)
            if not dry:
                for item, left in row:
                    item.setGeometry(QRect(QPoint(left, y), QSize(item.sizeHint().width(), height)))
            return height

        for item in self._items:
            width = item.sizeHint().width()
            if row and x + width > rect.right() + 1:
                y += place() + gap
                x, row = rect.x(), []
            row.append((item, x))
            x += width + gap
        return y + place() - rect.y()


class StatTile(QFrame):
    def __init__(self, label: str, strong: bool = False):
        super().__init__(objectName="tile")
        self.setProperty("strong", strong)
        self.value = QLabel("0", objectName="tileValue")
        caption = QLabel(label, objectName="tileLabel")
        caption.setWordWrap(True)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 7, 12, 7)
        layout.setSpacing(0)
        layout.addWidget(self.value)
        layout.addWidget(caption)
        self.setAccessibleName(label)

    def set(self, text: str) -> None:
        self.value.setText(text)


class ElidedLabel(QLabel):
    """Sığmayan metnin ortasını kısaltır; tamamı ipucunda görünür."""

    def __init__(self, text: str = "", **kwargs):
        super().__init__(**kwargs)
        self._full = ""
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.set(text)

    def set(self, text: str) -> None:
        self._full = text
        self.setToolTip(text)
        self._update()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._update()

    def _update(self) -> None:
        self.setText(self.fontMetrics().elidedText(self._full, Qt.TextElideMode.ElideMiddle, max(0, self.width() - 2)))


def placeholder(kind: str, size: QSize) -> QPixmap:
    """Önizleme yokken gösterilen fotoğraf / video simgesi."""
    pixmap = QPixmap(size)
    pixmap.fill(QColor("#EDF1EE"))
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor("#9DB3A8"))
    side = min(size.width(), size.height()) * 0.5
    x, y = (size.width() - side) / 2, (size.height() - side) / 2
    path = QPainterPath()
    path.setFillRule(Qt.FillRule.OddEvenFill)
    path.addRoundedRect(QRectF(x, y + side * 0.1, side, side * 0.8), side * 0.1, side * 0.1)
    if kind == PHOTO:
        path.addEllipse(QRectF(x + side * 0.16, y + side * 0.22, side * 0.18, side * 0.18))
        path.addPolygon(QPolygonF([
            QPointF(x + side * 0.12, y + side * 0.78), QPointF(x + side * 0.4, y + side * 0.48),
            QPointF(x + side * 0.53, y + side * 0.6), QPointF(x + side * 0.7, y + side * 0.38),
            QPointF(x + side * 0.9, y + side * 0.78),
        ]))
    else:
        path.addPolygon(QPolygonF([
            QPointF(x + side * 0.38, y + side * 0.3), QPointF(x + side * 0.7, y + side * 0.5),
            QPointF(x + side * 0.38, y + side * 0.7),
        ]))
    painter.drawPath(path)
    painter.end()
    return pixmap
