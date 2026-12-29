"""Fotoğraf / video sonuç sekmesi: solda gruplar, sağda seçili grubun kopyaları."""
from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import QAbstractListModel, QModelIndex, QRect, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPixmap
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QFrame, QHBoxLayout, QLabel, QListView, QPushButton, QScrollArea,
    QSplitter, QStackedWidget, QStyle, QStyledItemDelegate, QVBoxLayout, QWidget,
)

from .. import winapi
from ..formats import PHOTO, VIDEO
from ..scanner import FileEntry, Group
from ..selection import Selection
from ..util import error_text, human_count, human_duration, human_size
from . import theme
from .player import PlayerDialog
from .previews import PreviewStore
from .widgets import ElidedLabel, FlowLayout, placeholder

SORTS = {
    "En çok yer açan": lambda g: (-g.wasted, g.files[0].path),
    "En büyük dosya": lambda g: (-g.size, g.files[0].path),
    "Kopya sayısı": lambda g: (-len(g.files), -g.wasted),
    "Dosya adı": lambda g: g.files[0].name.casefold(),
}
CARDS_PER_STEP = 40
THUMB = QSize(236, 168)


class GroupModel(QAbstractListModel):
    GroupRole = Qt.ItemDataRole.UserRole

    def __init__(self) -> None:
        super().__init__()
        self.groups: list[Group] = []
        self._rows: dict[str, int] = {}

    def rowCount(self, parent=QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self.groups)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        group = self.groups[index.row()]
        if role == self.GroupRole:
            return group
        if role in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.AccessibleTextRole):
            return f"{group.files[0].name}, {len(group.files)} kopya, {human_size(group.size)}"
        return None

    def reset(self, groups: list[Group]) -> None:
        self.beginResetModel()
        self.groups = groups
        self._rows = {g.sha256: i for i, g in enumerate(groups)}
        self.endResetModel()

    def refresh(self, sha256: str) -> None:
        row = self._rows.get(sha256)
        if row is not None:
            self.dataChanged.emit(self.index(row), self.index(row))


class GroupDelegate(QStyledItemDelegate):
    def __init__(self, previews: PreviewStore, selection: Selection, parent=None):
        super().__init__(parent)
        self.previews, self.selection = previews, selection
        self._icons = {k: placeholder(k, QSize(56, 56)) for k in (PHOTO, VIDEO)}

    def sizeHint(self, option, index) -> QSize:
        return QSize(220, 74)

    def paint(self, painter: QPainter, option, index) -> None:
        group: Group = index.data(GroupModel.GroupRole)
        rect: QRect = option.rect.adjusted(4, 2, -4, -2)
        painter.save()
        painter.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        painter.setPen(Qt.PenStyle.NoPen)
        if option.state & QStyle.StateFlag.State_Selected:
            painter.setBrush(QColor(theme.ACCENT_SOFT))
            painter.drawRoundedRect(rect, 6, 6)
        elif option.state & QStyle.StateFlag.State_MouseOver:
            painter.setBrush(QColor("#F0F5F2"))
            painter.drawRoundedRect(rect, 6, 6)

        thumb = QRect(rect.x() + 7, rect.y() + 7, 56, 56)
        image = self.previews.image(group)
        if image and not image.isNull():
            side = min(image.width(), image.height())
            source = QRect((image.width() - side) // 2, (image.height() - side) // 2, side, side)
            painter.drawPixmap(thumb, image, source)
        else:
            painter.drawPixmap(thumb, self._icons[group.kind])

        text = QRect(thumb.right() + 11, rect.y() + 8, rect.right() - thumb.right() - 19, 18)
        bold = QFont(option.font)
        bold.setWeight(QFont.Weight.DemiBold)
        painter.setFont(bold)
        painter.setPen(QColor(theme.TEXT))
        name = painter.fontMetrics().elidedText(group.files[0].name, Qt.TextElideMode.ElideMiddle, text.width())
        painter.drawText(text, Qt.AlignmentFlag.AlignVCenter, name)
        painter.setFont(option.font)
        painter.setPen(QColor(theme.MUTED))
        text.translate(0, 19)
        painter.drawText(text, Qt.AlignmentFlag.AlignVCenter, f"{len(group.files)} kopya · {human_size(group.size)}")
        text.translate(0, 19)
        marked = len(self.selection.marked(group))
        painter.setPen(QColor(theme.DANGER if marked else theme.ACCENT_DARK))
        painter.drawText(
            text, Qt.AlignmentFlag.AlignVCenter,
            f"{marked} silinecek · {human_size(marked * group.size)}" if marked
            else f"En fazla {human_size(group.wasted)} açılır",
        )
        painter.restore()


class FileCard(QFrame):
    marked = Signal(object, bool)
    keep_only = Signal(object)
    message = Signal(str)

    def __init__(self, file: FileEntry, parent=None):
        super().__init__(parent, objectName="card")
        self.file = file
        self.setFixedWidth(260)
        self.thumb = QLabel(objectName="thumb", alignment=Qt.AlignmentFlag.AlignCenter)
        self.thumb.setFixedSize(THUMB)
        self.thumb.setPixmap(placeholder(file.kind, THUMB))
        self.badge = QLabel(objectName="badge")
        name = ElidedLabel(file.name, objectName="section")
        when = datetime.fromtimestamp(file.mtime_ns / 1e9) if file.mtime_ns > 0 else None
        self.facts = QLabel()
        self._facts = [human_size(file.size), f"Değişiklik: {when:%d.%m.%Y %H:%M}" if when else "Değişiklik: bilinmiyor"]
        path = QLabel(file.path.replace("\\", "\\\u200b").replace("/", "/\u200b"), objectName="muted")
        path.setTextFormat(Qt.TextFormat.PlainText)
        path.setWordWrap(True)
        path.setToolTip(file.path)

        self.check = QCheckBox("Silinecek olarak işaretle")
        self.check.toggled.connect(lambda on: self.marked.emit(self.file, on))
        keep = QPushButton("Yalnızca bunu koru")
        keep.setToolTip("Bu gruptaki diğer bütün kopyaları işaretler")
        keep.clicked.connect(lambda: self.keep_only.emit(self.file))

        layout = QVBoxLayout(self)
        layout.setContentsMargins(11, 11, 11, 11)
        layout.setSpacing(6)
        layout.addWidget(self.thumb)
        layout.addWidget(self.badge, alignment=Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(name)
        layout.addWidget(self.facts)
        layout.addWidget(path)
        layout.addStretch()
        layout.addWidget(self.check)
        layout.addWidget(keep)
        first, second = QHBoxLayout(), QHBoxLayout()
        self.play = None
        if file.kind == VIDEO:
            self.play = self._button(first, "Oynat", self._play)
            self._button(first, "Videoyu Aç", lambda: self._try(winapi.open_file))
        else:
            self._button(first, "Fotoğrafı Aç", lambda: self._try(winapi.open_file))
        self._button(second, "Klasörü Aç", lambda: self._try(winapi.show_in_folder))
        self._button(second, "Dosya Yolunu Kopyala", self._copy, stretch=1)
        layout.addLayout(first)
        layout.addLayout(second)
        self.show_preview(None, None)

    @staticmethod
    def _button(row: QHBoxLayout, text: str, action, stretch: int = 0) -> QPushButton:
        button = QPushButton(text)
        button.setStyleSheet("padding: 5px 6px;")
        button.clicked.connect(action)
        row.addWidget(button, stretch)
        return button

    def show_preview(self, info, image: QPixmap | None) -> None:
        facts = list(self._facts)
        if info:
            if info.width:
                facts.insert(1, f"Çözünürlük: {info.width} × {info.height}")
            if self.file.kind == VIDEO:
                facts.insert(1, f"Süre: {human_duration(info.duration)}")
            if info.error:
                facts.append("Önizleme oluşturulamadı")
        self.facts.setText("\n".join(facts))
        if self.play:  # yalnızca çözülebildiği görülen dosya uygulama içinde oynatılır
            self.play.setEnabled(bool(info and info.width))
        if image and not image.isNull():
            self.thumb.setPixmap(image.scaled(
                THUMB, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))

    def show_mark(self, on: bool) -> None:
        self.check.blockSignals(True)
        self.check.setChecked(on)
        self.check.blockSignals(False)
        self.badge.setText("Silinecek" if on else "Korunacak")
        for widget in (self, self.badge):
            widget.setProperty("marked", on)
            widget.style().unpolish(widget)
            widget.style().polish(widget)

    def _copy(self) -> None:
        QApplication.clipboard().setText(self.file.path)
        self.message.emit("Dosya yolu kopyalandı")

    def _play(self) -> None:
        PlayerDialog(self.file.path, self.window()).open()

    def _try(self, action) -> None:
        try:
            action(self.file.path)
        except OSError as exc:
            self.message.emit(f"Açılamadı: {error_text(exc)}")


class GroupTab(QWidget):
    changed = Signal()
    message = Signal(str)

    def __init__(self, kind: str, previews: PreviewStore, selection: Selection):
        super().__init__()
        self.kind, self.previews, self.selection = kind, previews, selection
        self.group: Group | None = None
        self.cards: list[FileCard] = []
        self.model = GroupModel()

        self.sort = QComboBox()
        self.sort.addItems(list(SORTS))
        self.sort.currentTextChanged.connect(lambda _: self.set_groups(self.model.groups))
        self.view = QListView()
        self.view.setModel(self.model)
        self.view.setItemDelegate(GroupDelegate(previews, selection, self.view))
        self.view.setUniformItemSizes(True)
        self.view.setMouseTracking(True)
        self.view.setVerticalScrollMode(QListView.ScrollMode.ScrollPerPixel)
        self.view.selectionModel().currentChanged.connect(lambda index, _: self._open(index))
        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)
        sort_row = QHBoxLayout()
        sort_row.addWidget(QLabel("Sırala"))
        sort_row.addWidget(self.sort, 1)
        left_layout.addLayout(sort_row)
        left_layout.addWidget(self.view, 1)

        self.heading = QLabel(objectName="section")
        self.heading.setWordWrap(True)
        self.flow_host = QWidget(objectName="detail")
        self.flow = FlowLayout(self.flow_host)
        self.more = QPushButton()
        self.more.clicked.connect(self._add_cards)
        inner = QWidget(objectName="detail")
        inner_layout = QVBoxLayout(inner)
        inner_layout.setContentsMargins(2, 0, 6, 6)
        inner_layout.addWidget(self.heading)
        inner_layout.addWidget(self.flow_host)
        inner_layout.addWidget(self.more, alignment=Qt.AlignmentFlag.AlignLeft)
        inner_layout.addStretch()
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setMinimumWidth(300)
        self.scroll.setWidget(inner)

        splitter = QSplitter()
        splitter.addWidget(left)
        splitter.addWidget(self.scroll)
        splitter.setSizes([310, 800])
        splitter.setStretchFactor(1, 1)
        splitter.setChildrenCollapsible(False)
        splitter.setHandleWidth(12)
        self.empty = QLabel(objectName="muted", alignment=Qt.AlignmentFlag.AlignCenter)
        self.empty.setWordWrap(True)
        self.stack = QStackedWidget()
        self.stack.addWidget(self.empty)
        self.stack.addWidget(splitter)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 10, 0, 0)
        layout.addWidget(self.stack)
        previews.arrived.connect(self._preview_arrived)

    def set_groups(self, groups: list[Group], empty_text: str | None = None) -> None:
        current = self.group
        self.model.reset(sorted(groups, key=SORTS[self.sort.currentText()]))
        if empty_text is not None:
            self.empty.setText(empty_text)
        self.stack.setCurrentIndex(1 if groups else 0)
        self.group = None
        if groups:
            row = self.model.groups.index(current) if current in self.model.groups else 0
            self.view.setCurrentIndex(self.model.index(row))
        else:
            self._clear_cards()

    def refresh_marks(self) -> None:
        for card in self.cards:
            card.show_mark(self.selection.is_marked(self.group, card.file))
        self.view.viewport().update()

    def _open(self, index: QModelIndex) -> None:
        self._clear_cards()
        self.group = index.data(GroupModel.GroupRole) if index.isValid() else None
        if self.group is None:
            return
        g = self.group
        self.heading.setText(
            f"{len(g.files)} birebir aynı {'fotoğraf' if self.kind == PHOTO else 'video'} · her biri {human_size(g.size)}"
        )
        self.heading.setToolTip(f"SHA-256: {g.sha256}")
        self._add_cards()
        self.scroll.verticalScrollBar().setValue(0)
        if self.previews.image(g) is None and self.previews.info(g) is None:
            self.previews.request(g)  # kuyruğun önüne al

    def _add_cards(self) -> None:
        info, image = self.previews.info(self.group), self.previews.image(self.group)
        start = len(self.cards)
        for file in self.group.files[start:start + CARDS_PER_STEP]:
            card = FileCard(file)
            card.marked.connect(self._mark)
            card.keep_only.connect(self._keep_only)
            card.message.connect(self.message)
            card.show_preview(info, image)
            card.show_mark(self.selection.is_marked(self.group, file))
            self.cards.append(card)
            self.flow.addWidget(card)
        rest = len(self.group.files) - len(self.cards)
        self.more.setVisible(rest > 0)
        self.more.setText(f"{human_count(rest)} kopya daha göster")

    def _clear_cards(self) -> None:
        for card in self.cards:
            self.flow.removeWidget(card)
            card.hide()
            card.deleteLater()
        self.cards.clear()

    def _mark(self, file: FileEntry, on: bool) -> None:
        if not self.selection.mark(self.group, file, on):
            self.message.emit("Her grupta en az bir dosya korunmalı; son kopya işaretlenemez")
        self.refresh_marks()
        self.changed.emit()

    def _keep_only(self, file: FileEntry) -> None:
        self.selection.keep_only(self.group, file)
        self.refresh_marks()
        self.changed.emit()

    def _preview_arrived(self, sha256: str) -> None:
        self.model.refresh(sha256)
        if self.group and self.group.sha256 == sha256:
            for card in self.cards:
                card.show_preview(self.previews.info(self.group), self.previews.image(self.group))
