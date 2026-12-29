from __future__ import annotations

import html

from PySide6.QtCore import QSize, Qt, QThread, Signal
from PySide6.QtGui import QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton, QSplitter,
    QVBoxLayout, QWidget,
)

from ..db import Database, FaceRow, GroupRow
from ..report import spans_text
from ..util import VIDEO, number, open_file, show_in_folder
from ..worker import Worker
from . import theme
from .player import PlayerDialog
from .widgets import ElidedLabel, RowView, describe_face, describe_group

SIMILAR_FLOOR = 0.33


class SourceLoader(QThread):
    """Seçilen yüzün özgün karesini ayrı süreçte hazırlar."""

    ready = Signal(int, bytes, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.worker = Worker()
        self.wanted: FaceRow | None = None

    def show(self, face: FaceRow) -> None:
        self.wanted = face
        if not self.isRunning():
            self.start()

    def run(self) -> None:
        shown = None
        while (face := self.wanted) is not None and face is not shown:
            answer = self.worker.call((face.path, face.kind, face.box, face.time), 60)
            shown = face
            if answer[0] == "view":
                self.ready.emit(face.id, answer[1], "")
            else:
                self.ready.emit(face.id, b"", answer[1])

    def close(self) -> None:
        self.wanted = None
        self.worker.kill()
        self.wait(3000)


class SourcePanel(QWidget):
    """Seçili yüzün kaynağı: özgün görüntü, yol, zaman ve açma düğmeleri."""

    def __init__(self):
        super().__init__()
        self.face: FaceRow | None = None
        self.loader = SourceLoader(self)
        self.loader.ready.connect(self._loaded)
        self.pixmap = QPixmap()
        self.image = QLabel(objectName="thumb", alignment=Qt.AlignmentFlag.AlignCenter)
        self.image.setMinimumSize(240, 200)
        self.image.setWordWrap(True)
        self.path = ElidedLabel()
        self.info = QLabel(objectName="muted", wordWrap=True)
        self.info.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.play = QPushButton("Bu Anı Oynat")
        self.play.clicked.connect(self._play)
        self.open = QPushButton("Dosyayı Aç")
        self.open.clicked.connect(lambda: self._try(open_file))
        self.folder = QPushButton("Klasörde Göster")
        self.folder.clicked.connect(lambda: self._try(show_in_folder))
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 0, 0, 0)
        layout.addWidget(self.image, 1)
        layout.addWidget(self.path)
        layout.addWidget(self.info)
        layout.addWidget(self.play)
        row = QHBoxLayout()
        row.addWidget(self.open)
        row.addWidget(self.folder)
        layout.addLayout(row)
        self.show_face(None)

    def show_face(self, face: FaceRow | None, note: str = "") -> None:
        same = face and self.face and face.id == self.face.id
        self.face = face
        for button in (self.open, self.folder):
            button.setEnabled(face is not None)
        self.play.setVisible(face is not None and face.kind == VIDEO)
        if face is None:
            self.pixmap = QPixmap()
            self.image.setPixmap(QPixmap())
            self.image.setText("Özgün görüntüyü görmek için bir yüz seçin.")
            self.path.set("")
            self.info.setText("")
            return
        self.path.set(face.path)
        lines = [note, f"Benzerlik %{face.similarity * 100:.0f}, kalite %{face.quality * 100:.0f}"]
        if face.kind == VIDEO:
            lines.append(f"Göründüğü anlar: {_short(spans_text(face.spans))}")
        if face.flags:
            lines.append(", ".join(face.flags))
        self.info.setText("\n".join(filter(None, lines)))
        if not same:
            self.pixmap = QPixmap()
            self.image.setPixmap(QPixmap())
            self.image.setText("Yükleniyor…")
            self.loader.show(face)

    def _loaded(self, face_id: int, data: bytes, error: str) -> None:
        if self.face is None or self.face.id != face_id:
            return
        if error:
            self.image.setText(f"Görüntü açılamadı: {error}")
            return
        self.pixmap.loadFromData(data)
        self._fit()

    def _fit(self) -> None:
        if not self.pixmap.isNull():
            ratio = self.devicePixelRatioF()
            fitted = self.pixmap.scaled(self.image.size() * ratio, Qt.AspectRatioMode.KeepAspectRatio,
                                        Qt.TransformationMode.SmoothTransformation)
            fitted.setDevicePixelRatio(ratio)
            self.image.setPixmap(fitted)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._fit()

    def _play(self) -> None:
        import os

        if not os.path.exists(self.face.path):
            QMessageBox.warning(self, "Açılamadı", f"Dosya bulunamadı:\n{self.face.path}")
            return
        PlayerDialog(self.face.path, max(0.0, (self.face.time or 0) - 0.5), self).show()

    def _try(self, action) -> None:
        try:
            action(self.face.path)
        except OSError as exc:
            QMessageBox.warning(self, "Açılamadı", f"{self.face.path}\n\n{exc.strerror or exc}")


def _short(text: str, limit: int = 180) -> str:
    return text if len(text) <= limit else text[:limit].rsplit(",", 1)[0] + " …"


class GroupPicker(QDialog):
    def __init__(self, db: Database, title: str, exclude: int | None = None, parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(420, 560)
        self.groups = [g for g in db.groups() if g.id != exclude]
        self.search = QLineEdit(placeholderText="Ad veya numara ara")
        self.search.textChanged.connect(self._filter)
        self.view = RowView(db, describe_group, 56)
        self.view.setSelectionMode(RowView.SelectionMode.SingleSelection)
        self.view.doubleClicked.connect(self.accept)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        ok = buttons.button(QDialogButtonBox.StandardButton.Ok)
        ok.setText("Taşı")
        ok.setEnabled(False)
        layout = QVBoxLayout(self)
        layout.addWidget(self.search)
        layout.addWidget(self.view, 1)
        layout.addWidget(buttons)
        self._filter("")
        self.view.selectionModel().selectionChanged.connect(lambda: ok.setEnabled(bool(self.view.selected())))

    def _filter(self, text: str) -> None:
        text = text.casefold().strip()
        self.view.refill([g for g in self.groups if text in g.title.casefold()])

    def chosen(self) -> int | None:
        rows = self.view.selected()
        return rows[0].id if rows else None


class FacePage(QWidget):
    """Gruplar ve belirsiz yüzler ekranlarının ortak davranışı."""

    changed = Signal()

    def __init__(self, db: Database):
        super().__init__()
        self.db = db
        self.faces = RowView(db, describe_face, 104, QSize(124, 144))
        self.faces.selectionModel().selectionChanged.connect(self._selection)
        self.source = SourcePanel()
        self.move_button = QPushButton("Başka Gruba Taşı…")
        self.move_button.clicked.connect(self.move_faces)
        self.new_button = QPushButton("Yeni Grup Yap")
        self.new_button.clicked.connect(self.new_group)

    def _note(self, face: FaceRow) -> str:
        return ""

    def _buttons(self) -> list[QPushButton]:
        return [self.move_button, self.new_button]

    def _selection(self) -> None:
        chosen = self.faces.selected()
        for button in self._buttons():
            button.setEnabled(bool(chosen))
        self.source.show_face(chosen[0] if chosen else None, self._note(chosen[0]) if chosen else "")

    def _ids(self) -> list[int]:
        return [f.id for f in self.faces.selected()]

    def move_faces(self) -> None:
        dialog = GroupPicker(self.db, "Hangi gruba taşınsın?", getattr(self, "group_id", None), self)
        if dialog.exec() and dialog.chosen():
            self.db.move(self._ids(), dialog.chosen())
            self.changed.emit()

    def new_group(self) -> None:
        self.db.move(self._ids(), None)
        self.changed.emit()


class GroupsPage(FacePage):
    def __init__(self, db: Database):
        super().__init__(db)
        self.group_id: int | None = None
        self.search = QLineEdit(placeholderText="Grup ara")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.refresh)
        self.list = RowView(db, describe_group, 64)
        self.list.selectionModel().selectionChanged.connect(self._group_selected)
        self.merge_button = QPushButton("Seçili Grupları Birleştir")
        self.merge_button.setToolTip("Ctrl ile birden fazla grup seçin")
        self.merge_button.clicked.connect(self.merge)
        left = QWidget()
        column = QVBoxLayout(left)
        column.setContentsMargins(0, 0, 8, 0)
        column.addWidget(self.search)
        column.addWidget(self.list, 1)
        column.addWidget(self.merge_button)

        self.name = QLineEdit(placeholderText="Gruba isim verin")
        self.name.setMaxLength(80)
        self.name.returnPressed.connect(self.rename)
        self.save = QPushButton("İsmi Kaydet")
        self.save.setToolTip("İsim verilen grup onaylanmış sayılır")
        self.save.clicked.connect(self.rename)
        self.summary = QLabel(objectName="muted")
        self.similar = QLabel(objectName="muted", wordWrap=True)
        self.similar.setToolTip("Bir gruba tıklayınca ikisi birden seçilir; aynı kişiyse birleştirebilirsiniz")
        self.similar.linkActivated.connect(self._select_with)
        self.confirm_button = QPushButton("Grubu Onayla")
        self.confirm_button.setToolTip("Bütün yüzlerin doğru olduğunu kaydeder; eşik değişse de grup bozulmaz")
        self.confirm_button.clicked.connect(self.confirm)
        self.new_button.setText("Seçilenleri Ayrı Grup Yap")
        self.new_button.setToolTip("Grubu böler")
        self.aside = QPushButton("Bu Gruptan Çıkar")
        self.aside.setToolTip("Seçilen yüzleri belirsizlere alır; bu gruba kendiliğinden geri eklenmezler")
        self.aside.clicked.connect(self.set_aside)
        middle = QWidget()
        column = QVBoxLayout(middle)
        column.setContentsMargins(0, 0, 0, 0)
        row = QHBoxLayout()
        row.addWidget(self.name, 1)
        row.addWidget(self.save)
        row.addWidget(self.confirm_button)
        column.addLayout(row)
        column.addWidget(self.summary)
        column.addWidget(self.similar)
        column.addWidget(self.faces, 1)
        row = QHBoxLayout()
        for button in (self.new_button, self.move_button, self.aside):
            row.addWidget(button)
        column.addLayout(row)

        split = QSplitter()
        for widget, stretch in ((left, 0), (middle, 1), (self.source, 0)):
            split.addWidget(widget)
            split.setStretchFactor(split.count() - 1, stretch)
        split.setSizes([270, 560, 330])
        split.setChildrenCollapsible(False)
        layout = QVBoxLayout(self)
        layout.addWidget(split)
        QShortcut(QKeySequence.StandardKey.Delete, self.faces, self.set_aside,
                  context=Qt.ShortcutContext.WidgetShortcut)
        self._group_selected()

    def _buttons(self) -> list[QPushButton]:
        return [self.move_button, self.new_button, self.aside]

    def _note(self, face: FaceRow) -> str:
        return "Onaylı" if face.pinned else ""

    def refresh(self, *_args, select: int | None = None) -> None:
        groups = self.db.groups()
        text = self.search.text().casefold().strip()
        shown = [g for g in groups if text in g.title.casefold()]
        keep = {select} if select else {g.id for g in self.list.selected()}
        if shown and not keep & {g.id for g in shown}:
            keep = {shown[0].id}
        self.list.refill(shown, keep)
        if select:
            self.list.scrollTo(self.list.currentIndex())
        self._group_selected()

    def _group_selected(self) -> None:
        chosen: list[GroupRow] = self.list.selected()
        self.merge_button.setEnabled(len(chosen) > 1)
        single = chosen[0] if len(chosen) == 1 else None
        for widget in (self.name, self.save, self.confirm_button):
            widget.setEnabled(single is not None)
        changed = self.group_id != (single.id if single else None)
        self.group_id = single.id if single else None
        if single:
            if changed or not self.name.hasFocus():
                self.name.setText(single.name)
            self.summary.setText(f"Grup {single.id}: {number(single.faces)} yüz, {number(single.photos)} fotoğraf, "
                                 f"{number(single.videos)} video")
            names = {g.id: g.title for g in self.db.groups()}
            links = [f'<a href="{g}" style="color:{theme.ACCENT}">{html.escape(names[g])} (%{s * 100:.0f})</a>'
                     for g, s in self.db.similar_groups(single.id, SIMILAR_FLOOR) if g in names]
            self.similar.setText("Aynı kişi olabilir: " + ", ".join(links) if links else "")
            rows = self.db.group_faces(single.id)
        else:
            self.similar.clear()
            self.name.clear()
            self.summary.setText(f"{len(chosen)} grup seçili" if chosen else "Henüz grup yok. Önce tarama yapın.")
            rows = []
        self.similar.setVisible(bool(self.similar.text()))
        self.faces.refill(rows)
        self._selection()

    def _select_with(self, other: str) -> None:
        both = {self.group_id, int(other)}
        self.search.clear()
        self.list.refill(self.db.groups(), both)
        self._group_selected()

    def rename(self) -> None:
        if self.group_id:
            self.db.rename(self.group_id, self.name.text())
            self.changed.emit()

    def confirm(self) -> None:
        self.db.confirm(self.group_id)
        self.changed.emit()

    def merge(self) -> None:
        chosen = self.list.selected()
        if len(chosen) < 2:
            return
        names = "\n".join(f"• {g.title} ({number(g.faces)} yüz)" for g in chosen[:12])
        box = QMessageBox(QMessageBox.Icon.Question, "Grupları birleştir",
                          f"Bu {len(chosen)} grup aynı kişi olarak birleştirilsin mi?\n\n{names}", parent=self)
        yes = box.addButton("Birleştir", QMessageBox.ButtonRole.AcceptRole)
        box.addButton("Vazgeç", QMessageBox.ButtonRole.RejectRole)
        box.exec()
        if box.clickedButton() is yes:
            target = self.db.merge([g.id for g in chosen])
            self.refresh(select=target)
            self.changed.emit()

    def set_aside(self) -> None:
        if ids := self._ids():
            self.db.set_aside(ids)
            self.changed.emit()


class UnsurePage(FacePage):
    FILTERS = ("Tümü", "Emin olunamadı", "Düşük kalite", "Eşi bulunamadı", "Siz ayırdınız")

    def __init__(self, db: Database):
        super().__init__(db)
        self.filter = QComboBox()
        self.filter.addItems(self.FILTERS)
        self.filter.currentIndexChanged.connect(self.refresh)
        self.summary = QLabel(objectName="muted")
        self.accept_button = QPushButton("Önerilen Gruba Ekle")
        self.accept_button.clicked.connect(self.accept_suggestion)
        self.new_button.setText("Seçilenleri Yeni Grup Yap")
        self.move_button.setText("Gruba Ekle…")
        main = QWidget()
        column = QVBoxLayout(main)
        column.setContentsMargins(0, 0, 0, 0)
        row = QHBoxLayout()
        row.addWidget(self.filter)
        row.addWidget(self.summary, 1)
        column.addLayout(row)
        column.addWidget(self.faces, 1)
        row = QHBoxLayout()
        for button in (self.accept_button, self.move_button, self.new_button):
            row.addWidget(button)
        column.addLayout(row)
        split = QSplitter()
        split.addWidget(main)
        split.addWidget(self.source)
        split.setStretchFactor(0, 1)
        split.setSizes([800, 340])
        split.setChildrenCollapsible(False)
        layout = QVBoxLayout(self)
        layout.addWidget(split)
        self.names: dict[int, str] = {}
        self._selection()

    def _buttons(self) -> list[QPushButton]:
        return [self.move_button, self.new_button]

    def _note(self, face: FaceRow) -> str:
        if face.suggestion in self.names:
            return f"{face.reason}. En yakın grup: {self.names[face.suggestion]}"
        return face.reason

    def _selection(self) -> None:
        super()._selection()
        self.accept_button.setEnabled(any(f.suggestion in self.names for f in self.faces.selected()))

    def refresh(self, *_args) -> None:
        self.names = {g.id: g.title for g in self.db.groups()}
        rows = self.db.unsure_faces()
        if self.filter.currentIndex():
            rows = [f for f in rows if f.reason == self.filter.currentText()]
        self.faces.refill(rows)
        self.summary.setText(f"{number(len(rows))} yüz")
        self._selection()

    def accept_suggestion(self) -> None:
        targets: dict[int, list[int]] = {}
        for face in self.faces.selected():
            if face.suggestion in self.names:
                targets.setdefault(face.suggestion, []).append(face.id)
        for group, faces in targets.items():
            self.db.move(faces, group)
        self.changed.emit()
