from __future__ import annotations

import os

from PySide6.QtCore import Qt, QUrl
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtMultimediaWidgets import QVideoWidget
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QPushButton, QSlider, QVBoxLayout

from ..util import clock, open_file


class PlayerDialog(QDialog):
    def __init__(self, path: str, start: float = 0.0, parent=None):
        super().__init__(parent)
        self.setWindowTitle(os.path.basename(path))
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.resize(860, 560)
        self.player = QMediaPlayer(self)
        self.audio = QAudioOutput(self)
        self.audio.setVolume(0.6)
        self.player.setAudioOutput(self.audio)
        video = QVideoWidget()
        video.setMinimumHeight(200)
        self.player.setVideoOutput(video)

        self.toggle = QPushButton("Duraklat")
        self.toggle.clicked.connect(self._toggle)
        self.position = QSlider(Qt.Orientation.Horizontal)
        self.position.sliderMoved.connect(self.player.setPosition)
        self.time = QLabel("0:00")
        volume = QSlider(Qt.Orientation.Horizontal)
        volume.setRange(0, 100)
        volume.setValue(60)
        volume.setFixedWidth(100)
        volume.setAccessibleName("Ses düzeyi")
        volume.valueChanged.connect(lambda v: self.audio.setVolume(v / 100))
        external = QPushButton("Videoyu Aç")
        external.setToolTip("Windows'un varsayılan oynatıcısında açar")
        external.clicked.connect(lambda: (self.player.pause(), open_file(path)))
        self.message = QLabel(objectName="muted")
        self.message.setWordWrap(True)
        self.message.hide()

        controls = QHBoxLayout()
        for widget in (self.toggle, self.position, self.time, QLabel("Ses"), volume, external):
            controls.addWidget(widget, 1 if widget is self.position else 0)
        layout = QVBoxLayout(self)
        layout.addWidget(video, 1)
        layout.addWidget(self.message)
        layout.addLayout(controls)

        self.player.durationChanged.connect(lambda d: self.position.setRange(0, d))
        self.player.positionChanged.connect(self._moved)
        self.player.playbackStateChanged.connect(self._state)
        self.player.errorOccurred.connect(self._error)
        self._start = int(start * 1000)
        self.player.mediaStatusChanged.connect(self._seek_first)
        self.player.setSource(QUrl.fromLocalFile(path))
        self.player.play()

    def _seek_first(self, status) -> None:
        ready = (QMediaPlayer.MediaStatus.LoadedMedia, QMediaPlayer.MediaStatus.BufferedMedia)
        if self._start and status in ready:
            start, self._start = self._start, 0
            self.player.setPosition(start)

    def _toggle(self) -> None:
        playing = self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState
        self.player.pause() if playing else self.player.play()

    def _state(self, state) -> None:
        self.toggle.setText("Duraklat" if state == QMediaPlayer.PlaybackState.PlayingState else "Oynat")

    def _moved(self, ms: int) -> None:
        if not self.position.isSliderDown():
            self.position.setValue(ms)
        self.time.setText(f"{clock(ms / 1000)} / {clock(self.player.duration() / 1000)}")

    def _error(self, _code, text: str) -> None:
        self.message.setText(f"Video burada oynatılamadı ({text}). \"Videoyu Aç\" ile deneyebilirsiniz.")
        self.message.show()

    def done(self, code: int) -> None:
        # Dosya kilitli kalmasın: kapanınca kaynak bırakılır.
        self.player.stop()
        self.player.setSource(QUrl())
        super().done(code)
