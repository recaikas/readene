from __future__ import annotations

import json
import os
import traceback
from datetime import datetime

from PySide6.QtCore import QSettings, Qt, QThread, QTimer, Signal
from PySide6.QtWidgets import (
    QCheckBox, QDoubleSpinBox, QFileDialog, QGridLayout, QHBoxLayout, QLabel, QListWidget, QMainWindow, QMenu,
    QMessageBox, QPlainTextEdit, QProgressBar, QPushButton, QSlider, QTabWidget, QVBoxLayout, QWidget,
)

from .. import APP_ID, APP_NAME
from ..cluster import DEFAULT_THRESHOLD
from ..db import Database
from ..hardware import Hardware, plan
from ..report import WRITERS
from ..scan import Options, Scan
from ..util import IS_WINDOWS, clock, default_work_dir, error_text, number, open_file
from ..worker import Worker
from .groups import GroupsPage, UnsurePage
from .widgets import ElidedLabel, StatTile


class Task(QThread):
    succeeded = Signal(object)
    failed = Signal(str)

    def __init__(self, work, parent=None):
        super().__init__(parent)
        self.work = work

    def run(self) -> None:
        try:
            self.succeeded.emit(self.work())
        except Exception as exc:
            traceback.print_exc()
            self.failed.emit(error_text(exc))


def probe() -> Hardware:
    worker = Worker(threads=max(1, (os.cpu_count() or 2) // 2))
    try:
        answer = worker.call("probe", 90)
    finally:
        worker.kill()
    if answer[0] != "probe":
        return plan(0, "CPU", "Ekran kartı denemesi tamamlanamadı, CPU kullanılıyor")
    target, text = answer[1]
    return plan(target, *text.split("|", 1))


def settings_dir() -> str:
    base = os.environ.get("LOCALAPPDATA") if IS_WINDOWS else os.path.expanduser("~/.local/share")
    return os.path.join(base or os.path.expanduser("~"), APP_ID)


class MainWindow(QMainWindow):
    def __init__(self, config: str | None = None, work_dir: str | None = None, hardware: Hardware | None = None):
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.resize(1280, 820)
        self.setMinimumSize(1000, 640)
        self.settings = QSettings(os.path.join(config or settings_dir(), "ayarlar.ini"), QSettings.Format.IniFormat)
        self.work_dir = work_dir or self.settings.value("calisma_klasoru", "") or default_work_dir()
        self.db = Database(os.path.join(self.work_dir, "yuzler.db"))
        self.scan: Scan | None = None
        self.task: Task | None = None
        self.hardware = hardware
        self._stale = False

        self.groups = GroupsPage(self.db)
        self.unsure = UnsurePage(self.db)
        for page in (self.groups, self.unsure):
            page.changed.connect(self._edited)
        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_scan(), "Tarama")
        self.tabs.addTab(self.groups, "Gruplar")
        self.tabs.addTab(self.unsure, "Belirsiz Yüzler")
        self.tabs.currentChanged.connect(lambda _: self.refresh())
        root = QWidget(objectName="page")
        layout = QVBoxLayout(root)
        layout.setContentsMargins(16, 10, 16, 12)
        layout.addWidget(self.tabs)
        self.setCentralWidget(root)
        self.timer = QTimer(self, interval=300)
        self.timer.timeout.connect(self._poll)

        self._load_settings()
        self._show_state()
        self.refresh()
        if hardware:
            self._hardware_ready(hardware)
        else:
            self.start_button.setEnabled(False)
            self.probe = Task(probe, self)
            self.probe.succeeded.connect(self._hardware_ready)
            self.probe.start()

    # -- tarama ekranı --------------------------------------------------------
    def _build_scan(self) -> QWidget:
        page = QWidget()
        self.folders = QListWidget()
        self.folders.setFixedHeight(104)
        self.folders.setAccessibleName("Taranacak klasörler")
        add = QPushButton("Klasör Seç…")
        add.clicked.connect(self._choose_folder)
        self.remove = QPushButton("Kaldır")
        self.remove.setEnabled(False)
        self.remove.clicked.connect(lambda: self.folders.takeItem(self.folders.currentRow()))
        self.folders.currentRowChanged.connect(lambda r: self.remove.setEnabled(r >= 0))
        self.photos = QCheckBox("Fotoğraf taraması")
        self.videos = QCheckBox("Video taraması")
        self.interval = QDoubleSpinBox(decimals=1, minimum=0.2, maximum=60, singleStep=0.5, suffix=" saniyede bir")
        self.interval.setPrefix("Her ")
        self.interval.setAccessibleName("Video kare aralığı")
        self.detail = QCheckBox("Ayrıntılı tarama")
        self.detail.setToolTip("Çok küçük yüzleri de arar ve videoda her aralığı kesin zamanında çözer; "
                               "birkaç kat uzun sürer")
        self.options_box = QWidget()
        form = QGridLayout(self.options_box)
        form.setContentsMargins(0, 0, 0, 0)
        form.setHorizontalSpacing(24)
        form.addWidget(QLabel("Taranacak klasörler", objectName="section"), 0, 0)
        form.addWidget(self.folders, 1, 0, 3, 1)
        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        buttons.addWidget(add)
        buttons.addWidget(self.remove)
        buttons.addStretch()
        form.addLayout(buttons, 4, 0)
        form.addWidget(QLabel("Neler taransın", objectName="section"), 0, 1)
        form.addWidget(self.photos, 1, 1)
        row = QHBoxLayout()
        row.addWidget(self.videos)
        row.addWidget(self.interval)
        row.addStretch()
        form.addLayout(row, 2, 1)
        form.addWidget(self.detail, 3, 1)
        form.setColumnStretch(0, 3)
        form.setColumnStretch(1, 2)

        self.start_button = QPushButton("Başlat", objectName="primary")
        self.start_button.clicked.connect(self.start)
        self.pause_button = QPushButton("Duraklat")
        self.pause_button.clicked.connect(self.toggle_pause)
        self.stop_button = QPushButton("Durdur")
        self.stop_button.clicked.connect(self.stop)
        controls = QHBoxLayout()
        for button in (self.start_button, self.pause_button, self.stop_button):
            button.setMinimumWidth(130)
            controls.addWidget(button)
        controls.addStretch()
        self.device = QLabel("Donanım denetleniyor…", objectName="muted")
        controls.addWidget(self.device)

        self.bar = QProgressBar(maximum=1000, textVisible=False)
        self.message = ElidedLabel()
        self.tiles = {key: StatTile(label) for key, label in (
            ("percent", "İlerleme"), ("files", "Taranan dosya"), ("faces", "Bulunan yüz"), ("groups", "Oluşan grup"),
            ("unsure", "Belirsiz yüz"), ("elapsed", "Geçen süre"))}
        tiles = QHBoxLayout()
        for tile in self.tiles.values():
            tiles.addWidget(tile)

        self.threshold = QSlider(Qt.Orientation.Horizontal, minimum=30, maximum=70)
        self.threshold.setAccessibleName("Benzerlik eşiği")
        self.threshold_text = QLabel()
        self.threshold.valueChanged.connect(self._threshold_label)
        self.regroup_button = QPushButton("Yeniden Grupla")
        self.regroup_button.setToolTip("Dosyaları yeniden taramadan yeni eşikle gruplar; onayladığınız yüzler değişmez")
        self.regroup_button.clicked.connect(self.regroup)
        reset = QPushButton("Varsayılan")
        reset.clicked.connect(lambda: self.threshold.setValue(round(DEFAULT_THRESHOLD * 100)))
        accuracy = QHBoxLayout()
        accuracy.addWidget(QLabel("Benzerlik eşiği", objectName="section"))
        accuracy.addWidget(self.threshold, 1)
        accuracy.addWidget(self.threshold_text)
        accuracy.addWidget(reset)
        accuracy.addWidget(self.regroup_button)

        self.export_button = QPushButton("Rapor Kaydet", objectName="menu")
        menu = QMenu(self.export_button)
        for kind, label in (("xlsx", "Excel (XLSX)"), ("csv", "CSV"), ("json", "JSON"), ("html", "HTML")):
            menu.addAction(label, lambda kind=kind: self.export(kind))
        self.export_button.setMenu(menu)
        folder = QPushButton("Çalışma Klasörünü Aç")
        folder.clicked.connect(lambda: open_file(self.work_dir))
        self.change_dir = QPushButton("Çalışma Klasörünü Değiştir…")
        self.change_dir.clicked.connect(self._change_work_dir)
        self.clean = QPushButton("Silinmiş Dosyaların Kayıtlarını Temizle")
        self.clean.setToolTip("Diskte artık bulunmayan dosyaların yüz kayıtlarını listeden çıkarır")
        self.clean.clicked.connect(self._forget_missing)
        tools = QHBoxLayout()
        for button in (self.export_button, folder, self.change_dir, self.clean):
            tools.addWidget(button)
        tools.addStretch()

        self.problems = QPlainTextEdit(readOnly=True)
        self.problems.setPlaceholderText("Okunamayan dosya olursa burada listelenir.")
        self.problems.setMaximumBlockCount(5000)
        layout = QVBoxLayout(page)
        layout.setSpacing(12)
        layout.addWidget(self.options_box)
        layout.addLayout(controls)
        layout.addWidget(self.bar)
        layout.addWidget(self.message)
        layout.addLayout(tiles)
        layout.addLayout(accuracy)
        layout.addLayout(tools)
        layout.addWidget(QLabel("Okunamayan dosyalar", objectName="section"))
        layout.addWidget(self.problems, 1)
        return page

    def _threshold_label(self, value: int) -> None:
        note = "daha çok birleştirir" if value < 42 else "daha temkinli" if value > 50 else "dengeli"
        self.threshold_text.setText(f"{value / 100:.2f}".replace(".", ",") + f"  {note}")

    def _choose_folder(self) -> None:
        if path := QFileDialog.getExistingDirectory(self, "Taranacak klasörü seçin"):
            self.add_folder(path)

    def add_folder(self, path: str) -> None:
        path = os.path.normpath(path)
        if path not in self.folder_paths():
            self.folders.addItem(path)

    def folder_paths(self) -> list[str]:
        return [self.folders.item(i).text() for i in range(self.folders.count())]

    # -- ayarlar ------------------------------------------------------------
    def _load_settings(self) -> None:
        try:
            saved = json.loads(self.settings.value("tarama", "{}"))
        except (TypeError, ValueError):
            saved = {}
        for path in saved.get("klasorler", []):
            self.add_folder(str(path))
        self.photos.setChecked(saved.get("fotograf", True))
        self.videos.setChecked(saved.get("video", True))
        self.interval.setValue(saved.get("aralik", 2.0))
        self.detail.setChecked(saved.get("ayrintili", False))
        self.threshold.setValue(saved.get("esik", round(DEFAULT_THRESHOLD * 100)))
        self._threshold_label(self.threshold.value())
        self.problems.setPlainText("\n".join(f"{p}: {e}" for p, e in self.db.errors()))

    def _save_settings(self) -> None:
        self.settings.setValue("tarama", json.dumps({
            "klasorler": self.folder_paths(), "fotograf": self.photos.isChecked(), "video": self.videos.isChecked(),
            "aralik": self.interval.value(), "ayrintili": self.detail.isChecked(), "esik": self.threshold.value()}))
        self.settings.sync()

    def _hardware_ready(self, hardware: Hardware) -> None:
        self.hardware = hardware
        self.device.setText(f"{hardware.device}, {hardware.cores} çekirdek, {hardware.memory_gb:.0f} GB bellek, "
                            f"{hardware.workers} paralel işlem")
        self.device.setToolTip("\n".join(hardware.notes))
        self._show_state()

    # -- tarama -------------------------------------------------------------
    @property
    def scanning(self) -> bool:
        return self.scan is not None and not self.scan.status.finished

    def _show_state(self) -> None:
        busy = self.scanning or self.task is not None
        paused = self.scanning and self.scan.status.paused
        self.options_box.setEnabled(not busy)
        self.start_button.setEnabled(not busy and self.hardware is not None)
        self.pause_button.setEnabled(self.scanning)
        self.pause_button.setText("Devam Et" if paused else "Duraklat")
        self.stop_button.setEnabled(self.scanning)
        for widget in (self.regroup_button, self.change_dir, self.clean):
            widget.setEnabled(not busy)
        self.export_button.setEnabled(self.task is None)
        if not busy:
            totals = self.db.totals()
            self.tiles["files"].set(number(totals["files"]))
            self._show_counts(totals)
            if totals["waiting"]:
                self.start_button.setText("Kaldığı Yerden Devam")
                self.message.set(f"Yarım kalan taramada {number(totals['waiting'])} dosya bekliyor.")
            else:
                self.start_button.setText("Başlat")

    def _show_counts(self, totals: dict) -> None:
        for key in ("faces", "groups", "unsure"):
            self.tiles[key].set(number(totals[key]))

    def options(self) -> Options:
        return Options(self.folder_paths(), self.photos.isChecked(), self.videos.isChecked(), self.interval.value(),
                       self.detail.isChecked(), self.threshold.value() / 100)

    def start(self) -> None:
        options = self.options()
        missing = [p for p in options.roots if not os.path.isdir(p)]
        if not options.roots or missing or not (options.photos or options.videos):
            text = (f"Klasör bulunamadı:\n{missing[0]}" if missing else "Taranacak klasör seçin."
                    if not options.roots else "Fotoğraf veya video taramasından en az birini seçin.")
            QMessageBox.information(self, APP_NAME, text)
            return
        self._save_settings()
        self.problems.clear()
        self.scan = Scan(self.db, options, self.hardware, self.work_dir)
        self._shown = (0, 0, 0)
        self.scan.start()
        self.timer.start()
        self._show_state()

    def toggle_pause(self) -> None:
        if self.scanning:
            self.scan.resume() if self.scan.status.paused else self.scan.pause()
            self._show_state()

    def stop(self) -> None:
        if self.scanning:
            self.stop_button.setEnabled(False)
            self.scan.stop()

    def _poll(self) -> None:
        s = self.scan.snapshot()
        for path, error in self.scan.problems[self._shown[0]:]:
            self.problems.appendPlainText(f"{path}: {error}")
        self.bar.setValue(int(s.percent * 10))
        self.tiles["percent"].set(f"%{s.percent:.0f}")
        self.tiles["files"].set(f"{number(s.done)} / {number(s.total)}")
        self.tiles["elapsed"].set(clock(s.elapsed))
        self.tiles["faces"].set(number(s.faces))
        self.tiles["groups"].set(number(s.groups))
        current = list(s.current.values())
        self.message.set("Duraklatıldı" if s.paused else current[0] if current else f"{s.phase}…")
        seen = (len(self.scan.problems), s.groups, s.faces)
        if seen[1] != self._shown[1]:
            self.refresh()
        self._shown = seen
        if s.finished:
            self.timer.stop()
            self._finish(s)

    def _finish(self, s) -> None:
        self._show_state()
        self.refresh()
        if s.failure:
            QMessageBox.critical(self, APP_NAME, f"Tarama yarıda kaldı:\n{s.failure}")
        elif s.stopped:
            self.message.set("Durduruldu. Tarama kaldığı yerden sürdürülebilir.")
        else:
            self.bar.setValue(1000)
            self.tiles["percent"].set("%100")
            parts = [f"{number(s.done)} dosya tarandı"]
            if s.skipped:
                parts.append(f"{number(s.skipped)} dosya önceden taranmıştı")
            if self.scan.problems:
                parts.append(f"{number(len(self.scan.problems))} dosya okunamadı")
            self.message.set("Tamamlandı: " + ", ".join(parts) + ".")

    # -- gruplama, rapor, kayıtlar --------------------------------------------
    def refresh(self) -> None:
        if self.tabs.currentWidget() is self.groups:
            self.groups.refresh()
        elif self.tabs.currentWidget() is self.unsure:
            self.unsure.refresh()

    def _edited(self) -> None:
        """Düzeltmeden sonra otomatik yüzler yeni bilgiye göre yeniden yerleştirilir."""
        self.refresh()
        if self.scanning:
            return  # taramanın kendi gruplaması düzeltmeyi zaten hesaba katar
        self._stale = True
        if self.task is None:
            self.regroup()

    def regroup(self) -> None:
        self._save_settings()
        self._stale = False
        threshold = self.threshold.value() / 100
        self._run(lambda: self.db.regroup(threshold), lambda _: self.refresh(), "Yüzler gruplanıyor…")

    def _run(self, work, done, message: str) -> None:
        self.task = Task(work, self)
        self.message.set(message)

        def finished(ok: bool, value) -> None:
            self.task.wait()
            self.task = None
            self.message.set("" if ok else f"İşlem tamamlanamadı: {value}")
            if ok:
                done(value)
            self._show_state()
            if self._stale and not self.scanning:
                self.regroup()

        self.task.succeeded.connect(lambda value: finished(True, value))
        self.task.failed.connect(lambda text: finished(False, text))
        self.task.start()
        self._show_state()

    def export(self, kind: str) -> None:
        folder = os.path.join(self.work_dir, "Raporlar")
        os.makedirs(folder, exist_ok=True)
        name = os.path.join(folder, f"yuz_raporu_{datetime.now():%Y-%m-%d_%H%M%S}.{kind}")
        path, _ = QFileDialog.getSaveFileName(self, "Raporu kaydet", name, f"{kind.upper()} (*.{kind})")
        if path:
            self._run(lambda: WRITERS[kind](self.db, path), lambda _: self._exported(path), "Rapor hazırlanıyor…")

    def _exported(self, path: str) -> None:
        box = QMessageBox(QMessageBox.Icon.Information, "Rapor kaydedildi", path, parent=self)
        show = box.addButton("Raporu Aç", QMessageBox.ButtonRole.AcceptRole)
        box.addButton("Tamam", QMessageBox.ButtonRole.RejectRole)
        box.exec()
        if box.clickedButton() is show:
            open_file(path)

    def _change_work_dir(self) -> None:
        path = QFileDialog.getExistingDirectory(self, "Sonuçların kaydedileceği klasörü seçin", self.work_dir)
        if not path or os.path.normpath(path) == os.path.normpath(self.work_dir):
            return
        self.settings.setValue("calisma_klasoru", os.path.normpath(path))
        self.settings.sync()
        QMessageBox.information(self, APP_NAME, "Yeni klasör, program yeniden açıldığında kullanılacak.\n"
                                "Eski kayıtları da taşımak için yuzler.db dosyasını program kapalıyken "
                                "yeni klasöre kopyalayın.")

    def _forget_missing(self) -> None:
        box = QMessageBox(QMessageBox.Icon.Question, APP_NAME,
                          "Diskte bulunmayan dosyaların yüz kayıtları ve düzeltmeleri silinecek.\n"
                          "Harici disk kullanıyorsanız önce takılı olduğundan emin olun.", parent=self)
        yes = box.addButton("Kayıtları Temizle", QMessageBox.ButtonRole.AcceptRole)
        box.addButton("Vazgeç", QMessageBox.ButtonRole.RejectRole)
        box.exec()
        if box.clickedButton() is yes:
            self._run(self.db.forget_missing, lambda n: self.message.set(f"{number(n)} dosyanın kaydı temizlendi."),
                      "Kayıtlar denetleniyor…")

    def closeEvent(self, event) -> None:
        self._save_settings()
        self.timer.stop()
        if self.scanning:
            self.scan.stop()
            self.scan.join(20)
        for task in (self.task, getattr(self, "probe", None)):
            if task is not None and task.isRunning():
                task.wait(20000)
        for page in (self.groups, self.unsure):
            page.source.loader.close()
        self.db.close()
        super().closeEvent(event)
