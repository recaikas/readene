from __future__ import annotations

import json
import os
import threading
import traceback

from PySide6.QtCore import QSettings, Qt, QThread, Signal
from PySide6.QtWidgets import (
    QAbstractItemView, QCheckBox, QDialog, QFileDialog, QGridLayout, QHBoxLayout, QHeaderView, QLabel, QListWidget,
    QMainWindow, QMenu, QMessageBox, QProgressBar, QProgressDialog, QPushButton, QTableWidget, QTableWidgetItem,
    QTabWidget, QVBoxLayout, QWidget,
)

from .. import APP_NAME
from ..cache import HashCache
from ..deleter import DeleteResult, delete_files
from ..formats import PHOTO, VIDEO
from ..report import summary_rows, write_csv, write_txt
from ..scanner import Problem, Progress, Scanner, ScanOptions, ScanResult
from ..selection import Selection
from ..trash import Trash
from ..util import data_dir, error_text, human_count, human_duration, human_size
from .dialogs import ConfirmDialog, DeleteResultDialog
from .group_tab import GroupTab
from .previews import PreviewStore
from .widgets import ElidedLabel, StatTile

MAX_PROBLEM_ROWS = 5000


class Task(QThread):
    """Uzun işleri arayüzden ayrı çalıştırır."""

    progress = Signal(object)
    succeeded = Signal(object)
    failed = Signal(str)

    def __init__(self, work, parent=None):
        super().__init__(parent)
        self._work = work
        self.cancel = threading.Event()

    def run(self) -> None:
        try:
            result = self._work(self.cancel, self.progress.emit)
        except Exception:
            self.failed.emit(traceback.format_exc())
        else:
            self.succeeded.emit(result)


class FolderList(QWidget):
    def __init__(self, title: str, add_text: str, dialog_title: str):
        super().__init__()
        self.dialog_title = dialog_title
        self.list = QListWidget()
        self.list.setFixedHeight(84)
        self.list.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.list.setAccessibleName(title)
        self.add = QPushButton(add_text)
        self.add.clicked.connect(self._choose)
        self.remove = QPushButton("Kaldır")
        self.remove.setEnabled(False)
        self.remove.clicked.connect(lambda: self.list.takeItem(self.list.currentRow()))
        self.list.currentRowChanged.connect(lambda row: self.remove.setEnabled(row >= 0))
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(5)
        layout.addWidget(QLabel(title, objectName="section"))
        layout.addWidget(self.list)
        row = QHBoxLayout()
        row.addWidget(self.add, 1)
        row.addWidget(self.remove)
        layout.addLayout(row)

    def paths(self) -> list[str]:
        return [self.list.item(i).text() for i in range(self.list.count())]

    def add_path(self, path: str) -> None:
        path = os.path.normpath(path)
        if path not in self.paths():
            self.list.addItem(path)
            self.list.item(self.list.count() - 1).setToolTip(path)

    def _choose(self) -> None:
        path = QFileDialog.getExistingDirectory(self, self.dialog_title)
        if path:
            self.add_path(path)


class MainWindow(QMainWindow):
    def __init__(self, folder: str | None = None, trash_factory=Trash):
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.resize(1320, 840)
        self.setMinimumSize(980, 640)
        self.folder = folder or data_dir()
        self.trash_factory = trash_factory
        self.settings = QSettings(os.path.join(self.folder, "ayarlar.ini"), QSettings.Format.IniFormat)
        self.cache = HashCache(os.path.join(self.folder, "onbellek.db"))
        self.selection = Selection()
        self.result = ScanResult()
        self.previews = PreviewStore(self)
        self.previews.failed.connect(self._preview_failed)
        self.task: Task | None = None

        root = QWidget(objectName="page")
        layout = QHBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self._build_sidebar())
        layout.addWidget(self._build_results(), 1)
        self.setCentralWidget(root)
        self._show_results("Taranacak klasörü seçip taramayı başlatın.")

    # -- yerleşim -----------------------------------------------------------
    def _build_sidebar(self) -> QWidget:
        side = QWidget(objectName="sidebar")
        side.setFixedWidth(290)
        self.roots = FolderList("Taranacak klasörler", "Klasör Seç…", "Taranacak klasörü seçin")
        self.excludes = FolderList("Tarama dışında kalacaklar", "Hariç Tut…", "Tarama dışında bırakılacak klasörü seçin")
        for widget, key in ((self.roots, "klasorler"), (self.excludes, "haric")):
            for path in self._saved_paths(key):
                widget.add_path(path)
        self.use_cache = QCheckBox("Önbellek kullan")
        self.use_cache.setToolTip("Değişmemiş dosyaların SHA-256 değerini yeniden hesaplamaz")
        self.use_cache.setChecked(True)
        self.check_headers = QCheckBox("Bozuk dosyaları da denetle")
        self.check_headers.setToolTip("Her dosyanın başlığını okur; ilk taramada mekanik disklerde süreyi uzatır")
        self.check_headers.setChecked(True)
        self.start_button = QPushButton("Taramayı Başlat", objectName="primary")
        self.start_button.clicked.connect(self.start_scan)
        self.stop_button = QPushButton("Taramayı Durdur")
        self.stop_button.setEnabled(False)
        self.stop_button.clicked.connect(self.stop_scan)
        self.bar = QProgressBar()
        self.bar.setValue(0)
        self.status = QLabel("Hazır")
        self.status.setWordWrap(True)
        self.current = ElidedLabel(objectName="muted")
        self.clear_cache = QPushButton("Önbelleği Temizle")
        self.clear_cache.clicked.connect(self._clear_cache)

        layout = QVBoxLayout(side)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(9)
        layout.addWidget(QLabel(APP_NAME, objectName="title"))
        layout.addSpacing(4)
        for widget in (self.roots, self.excludes, self.check_headers, self.use_cache,
                       self.start_button, self.stop_button, self.bar, self.status, self.current):
            layout.addWidget(widget)
        layout.addStretch()
        layout.addWidget(self.clear_cache)
        return side

    def _build_results(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        body = QVBoxLayout()
        body.setContentsMargins(16, 14, 16, 10)

        grid = QGridLayout()
        grid.setSpacing(8)
        labels = [label for label, _ in summary_rows(self.result, self.selection)]
        self.tiles = [StatTile(label, strong=i == len(labels) - 1) for i, label in enumerate(labels)]
        for i, tile in enumerate(self.tiles[:-1]):
            grid.addWidget(tile, i // 4, i % 4)
        grid.addWidget(self.tiles[-1], 0, 4, 2, 1)
        for column in range(5):
            grid.setColumnStretch(column, 1)
        body.addLayout(grid)

        self.tabs = QTabWidget()
        self.group_tabs = {k: GroupTab(k, self.previews, self.selection) for k in (PHOTO, VIDEO)}
        for tab in self.group_tabs.values():
            tab.changed.connect(self._update_summary)
            tab.message.connect(lambda text: self.notice.setText(text))
            self.tabs.addTab(tab, "")
        self.problem_table = QTableWidget(0, 2)
        self.problem_table.setHorizontalHeaderLabels(["Dosya veya klasör", "Sorun"])
        self.problem_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.problem_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.problem_table.verticalHeader().hide()
        self.problem_table.setShowGrid(False)
        self.problem_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.problem_table.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        self.tabs.addTab(self.problem_table, "")
        self.tabs.currentChanged.connect(lambda _: self._update_buttons())
        body.addWidget(self.tabs, 1)
        layout.addLayout(body, 1)

        footer = QWidget(objectName="footer")
        row = QHBoxLayout(footer)
        row.setContentsMargins(16, 10, 16, 10)
        self.selected = QLabel(objectName="section")
        self.notice = QLabel(objectName="muted")
        self.bulk_button = QPushButton("Toplu İşaretle", objectName="menu")
        menu = QMenu(self)
        for text, rule in (
            ("Her grupta en eski dosyayı koru", "oldest"),
            ("Her grupta en yeni dosyayı koru", "newest"),
            ("Her grupta yolu en kısa dosyayı koru", "shortest"),
        ):
            menu.addAction(text, lambda rule=rule: self.bulk_mark(rule))
        menu.addSeparator()
        menu.addAction("Bu sekmedeki işaretleri kaldır", lambda: self.bulk_mark(None))
        self.bulk_button.setMenu(menu)
        self.report_button = QPushButton("Raporu Kaydet…")
        self.report_button.clicked.connect(self._save_report)
        self.delete_button = QPushButton("Seçilenleri Sil…", objectName="danger")
        self.delete_button.clicked.connect(self.confirm_delete)
        row.addWidget(self.selected)
        row.addSpacing(12)
        row.addWidget(self.notice, 1)
        for button in (self.bulk_button, self.report_button, self.delete_button):
            row.addWidget(button)
        layout.addWidget(footer)
        return page

    def _saved_paths(self, key: str) -> list[str]:
        try:
            paths = json.loads(self.settings.value(key, "[]"))
        except (TypeError, ValueError):
            return []
        return [p for p in paths if isinstance(p, str)] if isinstance(paths, list) else []

    # -- tarama -------------------------------------------------------------
    def start_scan(self) -> None:
        if self.task:
            return
        roots = self.roots.paths()
        if not roots:
            QMessageBox.information(self, APP_NAME, "Önce taranacak klasörü seçin.")
            return
        excludes = self.excludes.paths()
        # JSON: QSettings tek öğeli listeyi düz metin olarak geri verir.
        self.settings.setValue("klasorler", json.dumps(roots))
        self.settings.setValue("haric", json.dumps(excludes))
        self.previews.reset()
        self.selection.clear()
        self.result = ScanResult()
        self._show_results("Taranıyor…")
        options = ScanOptions(roots, excludes, self.check_headers.isChecked())
        cache = self.cache if self.use_cache.isChecked() else None
        self.bar.setRange(0, 0)
        self.status.setText("Dosyalar listeleniyor…")
        self._run(
            lambda cancel, report: Scanner(options, cache, cancel, report).run(),
            self._scan_progress, self._scan_done,
        )
        self.stop_button.setEnabled(True)

    def stop_scan(self) -> None:
        if self.task:
            self.task.cancel.set()
            self.stop_button.setEnabled(False)
            self.status.setText("Durduruluyor…")

    def _scan_progress(self, p: Progress) -> None:
        if self.task is None or self.task.cancel.is_set():
            return
        counts = f"{human_count(p.photos)} fotoğraf, {human_count(p.videos)} video"
        if p.stage == "listing":
            self.status.setText(f"Dosyalar listeleniyor…\n{counts}")
        else:
            self.bar.setRange(0, 100)
            self.bar.setValue(p.percent)
            self.status.setText(f"İçerikler karşılaştırılıyor… %{p.percent}\n{counts}")
        self.current.set(p.current)
        self.tiles[0].set(human_count(p.photos))
        self.tiles[1].set(human_count(p.videos))

    def _scan_done(self, result: ScanResult) -> None:
        self.result = result
        self.bar.setRange(0, 100)
        self.current.set("")
        if result.cancelled:
            self.status.setText("Tarama durduruldu; sonuçlar eksik olabilir")
        else:
            self.bar.setValue(100)
            self.status.setText(f"Tarama tamamlandı ({human_duration(result.seconds)})")
        self._show_results("Tarama durduruldu." if result.cancelled else "Birebir kopya bulunamadı.")

    # -- sonuçlar -----------------------------------------------------------
    def _show_results(self, empty_text: str) -> None:
        for kind, tab in self.group_tabs.items():
            tab.set_groups([g for g in self.result.groups if g.kind == kind], empty_text)
        self._show_problems()
        self._update_summary()

    def _show_problems(self) -> None:
        problems = self.result.problems
        shown = problems[:MAX_PROBLEM_ROWS]
        self.problem_table.setRowCount(len(shown))
        for row, p in enumerate(shown):
            for column, text in enumerate((p.path, p.message)):
                item = QTableWidgetItem(text)
                item.setToolTip(text)
                self.problem_table.setItem(row, column, item)
        self.tabs.setTabText(2, f"Hata Raporu ({human_count(len(problems))})")

    def _preview_failed(self, path: str, reason: str) -> None:
        self.result.problems.append(Problem(path, f"Önizleme oluşturulamadı, dosya bozuk olabilir: {reason}"))
        self._show_problems()

    def _update_summary(self) -> None:
        rows = summary_rows(self.result, self.selection)
        for tile, (_, value) in zip(self.tiles, rows):
            tile.set(value)
        self.tabs.setTabText(0, f"Fotoğraflar ({rows[2][1]})")
        self.tabs.setTabText(1, f"Videolar ({rows[3][1]})")
        count = sum(self.selection.totals(k)[0] for k in (PHOTO, VIDEO))
        self.selected.setText(f"{human_count(count)} dosya seçildi · {rows[-1][1]}" if count else "Seçili dosya yok")
        self.notice.clear()
        self._update_buttons()

    def _update_buttons(self) -> None:
        idle = self.task is None
        tab = self.tabs.currentWidget()
        self.start_button.setEnabled(idle)
        self.clear_cache.setEnabled(idle)
        self.roots.setEnabled(idle)
        self.excludes.setEnabled(idle)
        self.delete_button.setEnabled(idle and bool(self.selection.plan()))
        self.report_button.setEnabled(idle and bool(self.result.photos or self.result.videos or self.result.problems))
        self.bulk_button.setEnabled(idle and isinstance(tab, GroupTab) and bool(tab.model.groups))

    def bulk_mark(self, rule: str | None) -> None:
        tab = self.tabs.currentWidget()
        if not isinstance(tab, GroupTab):
            return
        if rule:
            self.selection.apply_rule(tab.model.groups, rule)
        else:
            self.selection.clear(tab.model.groups)
        tab.refresh_marks()
        self._update_summary()

    # -- silme --------------------------------------------------------------
    def confirm_delete(self) -> None:
        plan = self.selection.plan()
        if self.task or not plan:
            return
        dialog = ConfirmDialog(plan, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.delete(plan, dialog.verify.isChecked())

    def delete(self, plan, verify: bool) -> None:
        box = QProgressDialog("Dosyalar doğrulanıyor ve gönderiliyor…", "Durdur", 0, 100, self)
        box.setWindowTitle("Siliniyor")
        box.setWindowModality(Qt.WindowModality.WindowModal)
        box.setMinimumDuration(300)
        box.setMinimumWidth(460)
        box.setAutoClose(False)
        box.setAutoReset(False)

        def progress(state) -> None:
            done, total, path = state
            box.setValue(done * 100 // max(1, total))
            name = self.fontMetrics().elidedText(path, Qt.TextElideMode.ElideMiddle, 420)
            box.setLabelText(f"{human_count(done)} / {human_count(total)}\n{name}")

        def work(cancel, report) -> DeleteResult:
            self.previews.pause()
            return delete_files(plan, trash, verify, cancel, lambda *state: report(state))

        def failed() -> None:
            box.close()
            self.previews.resume()

        def done(result: DeleteResult) -> None:
            box.close()
            self.previews.resume()
            self._apply_deletion(plan, result)
            DeleteResultDialog(result, self).exec()

        trash = self.trash_factory()
        self._run(work, progress, done, on_error=failed)
        box.canceled.connect(self.task.cancel.set)

    def _apply_deletion(self, plan, result: DeleteResult) -> None:
        gone = set(result.deleted)
        for group, _ in plan:
            group.files = [f for f in group.files if f not in gone]
        self.selection.clear()
        self.result.groups = [g for g in self.result.groups if len(g.files) > 1]
        self.result.problems += result.problems
        self._show_results("Kopya kalmadı.")

    # -- diğer --------------------------------------------------------------
    def _save_report(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "Raporu kaydet", "kopya-raporu.csv", "CSV dosyası (*.csv);;Metin dosyası (*.txt)")
        if not path:
            return
        try:
            (write_txt if path.lower().endswith(".txt") else write_csv)(path, self.result, self.selection)
        except OSError as exc:
            QMessageBox.warning(self, APP_NAME, f"Rapor kaydedilemedi: {error_text(exc)}")
        else:
            self.notice.setText("Rapor kaydedildi")

    def _clear_cache(self) -> None:
        self.cache.clear()
        self.notice.setText("Önbellek temizlendi")

    def _run(self, work, on_progress, on_done, on_error=None) -> None:
        task = self.task = Task(work, self)

        def finish(handler, value) -> None:
            task.wait()
            task.deleteLater()
            self.task = None
            self.stop_button.setEnabled(False)
            handler(value)
            self._update_buttons()

        def error(text: str) -> None:
            if on_error:
                on_error()
            self.bar.setRange(0, 100)
            self.status.setText("İşlem beklenmeyen bir hatayla durdu")
            box = QMessageBox(QMessageBox.Icon.Warning, APP_NAME, "İşlem beklenmeyen bir hatayla durdu.", parent=self)
            box.setDetailedText(text)
            box.exec()

        task.progress.connect(on_progress)
        task.succeeded.connect(lambda value: finish(on_done, value))
        task.failed.connect(lambda text: finish(error, text))
        self._update_buttons()
        task.start()

    def closeEvent(self, event) -> None:
        if self.task:
            self.task.cancel.set()
            self.task.wait()
        self.previews.stop()
        self.cache.close()
        super().closeEvent(event)
