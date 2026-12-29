"""Derlenmiş EXE'nin kendi içindeki bileşenleri sınar:

    KopyaTemizleyici.exe --self-test <örnek medya klasörü> <sonuç.json>
"""
from __future__ import annotations

import json
import os
import queue
import shutil
import sys
import tempfile
import time


def run(media: str, output: str) -> int:
    report: dict = {"platform": sys.platform, "frozen": bool(getattr(sys, "frozen", False)),
                    "screenshot": os.path.splitext(output)[0] + ".png"}
    try:
        _run(media, report)
    except BaseException as exc:
        report["crash"] = f"{type(exc).__name__}: {exc}"
    checks = report.get("checks", {})
    report["ok"] = "crash" not in report and bool(checks) and all(checks.values())
    with open(output, "w", encoding="utf-8") as out:
        json.dump(report, out, ensure_ascii=False, indent=1)
    return 0 if report["ok"] else 1


def _run(media: str, report: dict) -> None:
    from PySide6.QtCore import QCoreApplication, QUrl
    from PySide6.QtMultimedia import QMediaPlayer, QVideoSink
    from PySide6.QtWidgets import QApplication

    from .deleter import delete_files
    from .formats import VIDEO
    from .preview import PreviewService
    from .scanner import Scanner, ScanOptions
    from .trash import Trash
    from .ui import theme
    from .ui.main_window import MainWindow

    checks = report["checks"] = {}
    details = report["details"] = {}
    app = QApplication(sys.argv[:1])
    theme.apply(app)

    with tempfile.TemporaryDirectory(prefix="kopya-test-", ignore_cleanup_errors=True) as work:
        for copy in ("bir", "iki"):
            shutil.copytree(media, os.path.join(work, copy), copy_function=shutil.copyfile)
        result = Scanner(ScanOptions([work])).run()
        contents = set()  # .jpg ile .jpeg gibi örnekler bayt bayt aynı olabilir
        for folder, _, names in os.walk(media):
            for name in names:
                with open(os.path.join(folder, name), "rb") as sample:
                    contents.add(sample.read())
        expected = len(contents)
        details["gruplar"] = len(result.groups)
        details["sorunlar"] = [f"{p.path}: {p.message}" for p in result.problems]
        checks["tarama"] = len(result.groups) == expected and not result.problems

        ready: queue.Queue = queue.Queue()
        service = PreviewService(lambda key, preview: ready.put((key, preview)))
        errors = {}
        for group in result.groups:
            service.request(group.files[0].path, group.files[0].path, group.kind)
        for _ in result.groups:
            path, preview = ready.get(timeout=60)
            if not preview.image or (f"{os.sep}video{os.sep}" in path and not preview.duration):
                errors[os.path.basename(path)] = preview.error
        service.stop()
        details["onizleme_hatalari"] = errors
        checks["onizleme"] = not errors

        silent = []
        for group in (g for g in result.groups if g.kind == VIDEO):
            player, sink, frames = QMediaPlayer(), QVideoSink(), []
            player.setVideoSink(sink)
            sink.videoFrameChanged.connect(lambda frame, frames=frames: frames.append(frame.isValid()))
            player.setSource(QUrl.fromLocalFile(group.files[0].path))
            player.play()
            deadline = time.monotonic() + 15
            while sum(frames) < 3 and time.monotonic() < deadline:
                QCoreApplication.processEvents()
                time.sleep(0.01)
            if sum(frames) < 3:
                silent.append(f"{group.files[0].name}: {player.errorString()}")
            player.stop()
            player.setSource(QUrl())
        details["oynatilamayan"] = silent
        checks["video_oynatma"] = not silent

        window = MainWindow(os.path.join(work, "veri"))
        window.show()
        window.roots.add_path(os.path.join(work, "bir"))
        window.roots.add_path(os.path.join(work, "iki"))
        window.start_scan()
        deadline = time.monotonic() + 60
        while window.task and time.monotonic() < deadline:
            QCoreApplication.processEvents()
            time.sleep(0.005)
        checks["arayuz"] = len(window.result.groups) == expected
        window.bulk_mark("oldest")
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            QCoreApplication.processEvents()
            time.sleep(0.005)
        window.grab().save(report["screenshot"])
        window.close()

        if os.environ.get("KOPYA_NO_TRASH"):
            details["geri_donusum"] = "bu ortamda atlandı"
        else:
            group = result.groups[0]
            outcome = delete_files([(group, group.files[1:])], Trash())
            details["geri_donusum"] = [p.message for p in outcome.problems]
            checks["geri_donusum"] = outcome.deleted == group.files[1:] and not outcome.problems
