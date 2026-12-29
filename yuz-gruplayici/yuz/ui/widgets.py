from __future__ import annotations

from collections import OrderedDict

from PySide6.QtCore import QAbstractListModel, QModelIndex, QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import QAbstractItemView, QFrame, QLabel, QListView, QSizePolicy, QVBoxLayout

from ..db import Database, FaceRow, GroupRow
from ..util import VIDEO, clock, number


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


class Thumbs:
    """Yüz kırpımlarını veritabanından okur, son kullanılanları bellekte tutar."""

    def __init__(self, db: Database, size: int, limit: int = 1500):
        self.db, self.size, self.limit = db, size, limit
        self._cache: OrderedDict[tuple, QIcon] = OrderedDict()

    def icon(self, face_id: int, video: bool = False) -> QIcon:
        key = (face_id, video)
        if key in self._cache:
            self._cache.move_to_end(key)
            return self._cache[key]
        source = QPixmap()
        source.loadFromData(self.db.thumb(face_id))
        side = self.size * 2
        canvas = QPixmap(side, side)
        canvas.fill(Qt.GlobalColor.transparent)
        painter = QPainter(canvas)
        painter.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        shape = QPainterPath()
        shape.addRoundedRect(0, 0, side, side, 14, 14)
        painter.setClipPath(shape)
        painter.fillRect(canvas.rect(), QColor("#F0ECF2"))
        if not source.isNull():
            fit = source.scaled(side, side, Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                                Qt.TransformationMode.SmoothTransformation)
            painter.drawPixmap((side - fit.width()) // 2, (side - fit.height()) // 2, fit)
        if video:
            mark = side // 5
            painter.fillRect(side - mark - 8, side - mark - 8, mark, mark, QColor(43, 36, 48, 200))
            play = QPainterPath()
            x, y = side - mark - 8 + mark * 0.32, side - mark - 8 + mark * 0.22
            play.moveTo(x, y)
            play.lineTo(x + mark * 0.44, y + mark * 0.28)
            play.lineTo(x, y + mark * 0.56)
            play.closeSubpath()
            painter.fillPath(play, QColor("white"))
        painter.end()
        canvas.setDevicePixelRatio(2)
        icon = QIcon(canvas)
        icon.addPixmap(canvas, QIcon.Mode.Selected)
        self._cache[key] = icon
        if len(self._cache) > self.limit:
            self._cache.popitem(last=False)
        return icon


class RowModel(QAbstractListModel):
    def __init__(self, thumbs: Thumbs, describe, parent=None):
        super().__init__(parent)
        self.thumbs, self.describe, self.rows = thumbs, describe, []

    def rowCount(self, parent=QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self.rows)

    def data(self, index: QModelIndex, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or index.row() >= len(self.rows):
            return None
        row = self.rows[index.row()]
        if role in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.AccessibleTextRole):
            return self.describe(row)
        if role == Qt.ItemDataRole.DecorationRole:
            if isinstance(row, GroupRow):
                return self.thumbs.icon(row.cover)
            return self.thumbs.icon(row.id, row.kind == VIDEO)
        if role == Qt.ItemDataRole.ToolTipRole and isinstance(row, FaceRow):
            return row.path
        return None

    def reset(self, rows: list) -> None:
        self.beginResetModel()
        self.rows = rows
        self.endResetModel()


class RowView(QListView):
    """Çoklu seçimli, yenilenince seçimini koruyan liste."""

    def __init__(self, db: Database, describe, icon: int, grid: QSize | None = None):
        super().__init__()
        self.source = RowModel(Thumbs(db, icon), describe, self)
        self.setModel(self.source)
        self.setIconSize(QSize(icon, icon))
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.setUniformItemSizes(True)
        if grid:
            self.setViewMode(QListView.ViewMode.IconMode)
            self.setResizeMode(QListView.ResizeMode.Adjust)
            self.setMovement(QListView.Movement.Static)
            self.setGridSize(grid)
            self.setWordWrap(True)

    def selected(self) -> list:
        rows = sorted(i.row() for i in self.selectionModel().selectedIndexes())
        return [self.source.rows[r] for r in rows]

    def refill(self, rows: list, keep: set[int] | None = None) -> None:
        keep = {r.id for r in self.selected()} if keep is None else keep
        scroll = self.verticalScrollBar().value()
        self.selectionModel().blockSignals(True)
        self.source.reset(rows)
        self.selectionModel().blockSignals(False)
        chosen = [i for i, r in enumerate(rows) if r.id in keep]
        for i in chosen[:500]:
            self.selectionModel().select(self.source.index(i), self.selectionModel().SelectionFlag.Select)
        if chosen:
            self.selectionModel().setCurrentIndex(
                self.source.index(chosen[0]), self.selectionModel().SelectionFlag.NoUpdate)
        self.verticalScrollBar().setValue(scroll)


def describe_group(g: GroupRow) -> str:
    media = " · ".join(filter(None, [f"{number(g.photos)} fotoğraf" if g.photos else "",
                                     f"{number(g.videos)} video" if g.videos else ""]))
    return f"{g.title}\n{number(g.faces)} yüz\n{media}"


def describe_face(f: FaceRow) -> str:
    return f"%{f.similarity * 100:.0f}" + (f" · {clock(f.time)}" if f.kind == VIDEO else "")
