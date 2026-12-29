from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox, QDialog, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QVBoxLayout,
)

from ..deleter import DeleteResult, Plan
from ..formats import PHOTO
from ..util import human_count, human_size
from ..winapi import RecycleGuard


def _text_box(lines: list[str]) -> QPlainTextEdit:
    box = QPlainTextEdit("\n".join(lines))
    box.setReadOnly(True)
    box.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
    return box


class ConfirmDialog(QDialog):
    def __init__(self, plan: Plan, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Silme onayı")
        self.resize(760, 520)
        files = [f for _, doomed in plan for f in doomed]
        photos = sum(f.kind == PHOTO for f in files)
        size = sum(f.size for f in files)

        head = QLabel(f"{human_count(len(files))} dosya Geri Dönüşüm Kutusu'na gönderilecek", objectName="title")
        info = QLabel(
            f"{human_count(photos)} fotoğraf, {human_count(len(files) - photos)} video · "
            f"Açılacak alan: {human_size(size)} · Her gruptan en az bir kopya korunur."
        )
        info.setWordWrap(True)
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.addWidget(head)
        layout.addWidget(info)

        guard = RecycleGuard()
        blocked = [(f, reason) for f in files if (reason := guard.reserve(f.path, f.size))]
        if blocked:
            reasons = "\n".join(f"• {r}" for r in dict.fromkeys(r for _, r in blocked))
            warning = QLabel(f"{human_count(len(blocked))} dosya silinmeyecek:\n{reasons}")
            warning.setStyleSheet("color: #A23822;")
            warning.setWordWrap(True)
            layout.addWidget(warning)

        layout.addWidget(QLabel("Silinecek dosyalar", objectName="section"))
        self.paths = _text_box([f.path for f in files])
        layout.addWidget(self.paths, 1)
        self.verify = QCheckBox("Silmeden hemen önce SHA-256'yı yeniden doğrula (önerilir, büyük videolarda uzun sürer)")
        self.verify.setChecked(True)
        layout.addWidget(self.verify)
        self.understood = QCheckBox("Listeyi kontrol ettim, bu dosyalar silinsin")
        layout.addWidget(self.understood)

        cancel = QPushButton("Vazgeç")
        cancel.setDefault(True)
        cancel.clicked.connect(self.reject)
        self.ok = QPushButton("Geri Dönüşüm Kutusu'na gönder", objectName="danger")
        self.ok.setAutoDefault(False)
        self.ok.setEnabled(False)
        self.ok.clicked.connect(self.accept)
        self.understood.toggled.connect(self.ok.setEnabled)
        row = QHBoxLayout()
        row.addStretch()
        row.addWidget(cancel)
        row.addWidget(self.ok)
        layout.addLayout(row)


class DeleteResultDialog(QDialog):
    def __init__(self, result: DeleteResult, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Silme sonucu")
        self.setMinimumWidth(520)
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.addWidget(QLabel(f"{human_count(len(result.deleted))} dosya silindi", objectName="title"))
        text = (
            f"Kazanılan alan: {human_size(result.freed)}\n"
            "Dosyalar Geri Dönüşüm Kutusu'nda; alan, kutuyu boşalttığınızda açılır."
        )
        if result.cancelled:
            text = "İşlem yarıda durduruldu.\n" + text
        self.summary = QLabel(text)
        self.summary.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(self.summary)
        if result.problems:
            self.resize(760, 420)
            layout.addWidget(QLabel(f"Sorun çıkan dosyalar ({len(result.problems)})", objectName="section"))
            layout.addWidget(_text_box([f"{p.path}: {p.message}" for p in result.problems]), 1)
        close = QPushButton("Tamam", objectName="primary")
        close.clicked.connect(self.accept)
        layout.addWidget(close, alignment=Qt.AlignmentFlag.AlignRight)
