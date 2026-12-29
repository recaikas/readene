"""Paketlenmiş EXE'nin kendini sınaması:  YuzGruplayici.exe --self-test <medya klasörü> <sonuç.json>

Medya klasörü tests/make_media.py ile hazırlanır; dosya adının ilk "_" öncesi kişinin adıdır.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import tempfile
import time
import traceback
from collections import Counter


def _digest(folder: str) -> dict:
    result = {}
    for base, _, names in os.walk(folder):
        for name in names:
            path = os.path.join(base, name)
            with open(path, "rb") as f:
                st = os.stat(path)
                result[path] = (hashlib.sha256(f.read()).hexdigest(), st.st_size, st.st_mtime_ns)
    return result


def person(path: str) -> str:
    return os.path.basename(path).split("_")[0]


def mixed_groups(db) -> list:
    """Tek kişilik dosyalarda farklı kişileri karıştıran gruplar."""
    wrong = []
    for g in db.groups():
        people = Counter(p for p in (person(f.path) for f in db.group_faces(g.id)) if p != "toplu")
        if len(people) > 1:
            wrong.append((g.id, dict(people)))
    return wrong


def _wait(app, condition, seconds: float) -> bool:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        app.processEvents()
        if condition():
            return True
        time.sleep(0.02)
    return False


def run(media: str, output: str) -> int:
    report: dict = {"adimlar": {}, "ekran": os.path.splitext(output)[0] + ".png"}
    steps = report["adimlar"]

    def check(name: str, ok: bool, detail="") -> None:
        steps[name] = {"sonuc": "gecti" if ok else "KALDI", "ayrinti": detail}

    work = tempfile.mkdtemp(prefix="yuz-sinama-")
    try:
        _steps(media, work, check, report)
    except Exception:
        check("beklenmeyen hata", False, traceback.format_exc())
    finally:
        shutil.rmtree(work, ignore_errors=True)
    report["basarili"] = bool(steps) and all(s["sonuc"] == "gecti" for s in steps.values())
    with open(output, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=1, default=str)
    return 0 if report["basarili"] else 1


def _steps(media: str, work: str, check, report: dict) -> None:
    from PySide6.QtMultimedia import QMediaPlayer
    from PySide6.QtWidgets import QApplication

    from .report import WRITERS
    from .ui import theme
    from .ui.main_window import MainWindow, probe
    from .ui.player import PlayerDialog

    app = QApplication.instance() or QApplication([])
    theme.apply(app)
    before = _digest(media)
    hardware = probe()
    report["donanim"] = vars(hardware)
    check("donanım denetimi", hardware.workers >= 1 and "denemesi tamamlanamadı" not in hardware.notes[0], hardware.device)

    window = MainWindow(os.path.join(work, "ayar"), os.path.join(work, "calisma"), hardware)
    window.show()
    window.add_folder(media)
    window.start()
    check("tarama başlıyor", _wait(app, lambda: window.scan.status.done >= 2 or window.scan.status.finished, 120))
    window.toggle_pause()
    _wait(app, lambda: False, 3)
    held = window.scan.snapshot().done
    clock_held = window.scan.snapshot().elapsed
    _wait(app, lambda: False, 2)
    status = window.scan.snapshot()
    check("duraklatma", status.paused and status.done == held and status.elapsed == clock_held and not status.finished,
          f"{status.done} / {status.total}")
    window.toggle_pause()
    check("devam etme", _wait(app, lambda: window.scan.status.done > held or window.scan.status.finished, 120))
    window.stop()
    check("durdurma", _wait(app, lambda: not window.timer.isActive(), 60))
    partial = window.db.totals()
    window.close()

    window = MainWindow(os.path.join(work, "ayar"), os.path.join(work, "calisma"), hardware)
    window.show()
    reopened = window.db.totals()
    check("kapatıp açınca kayıtlar korunuyor", partial["files"] > 0 and reopened == partial, reopened)
    window.start()
    finished = _wait(app, lambda: not window.timer.isActive(), 600)
    totals = window.db.totals()
    media_count = len([p for p in before if person(p) != "bozuk"])
    check("tarama tamamlanıyor", finished and totals["files"] == media_count and not totals["waiting"], totals)
    check("önceden taranan dosya yeniden taranmıyor", window.scan.status.skipped >= partial["files"],
          window.scan.status.skipped)
    check("bozuk dosyalar bildiriliyor", {person(p) for p, _ in window.db.errors()} == {"bozuk"}, window.db.errors())
    report["sure_sn"] = round(window.scan.status.elapsed, 1)

    db = window.db
    faces = db.all_faces()
    unseen = [p for p in before if person(p) != "bozuk" and p not in {f.path for f in faces}]
    check("her dosyada yüz bulunuyor", not unseen, unseen)
    crowd = [p for p in before if person(p) == "toplu"]
    per_file = Counter(f.path for f in faces)
    check("aynı fotoğraftaki bütün yüzler", all(per_file[p] >= 3 for p in crowd), {p: per_file[p] for p in crowd})
    check("farklı kişiler karışmıyor", not mixed_groups(db), mixed_groups(db))
    wanted = {person(p) for p in before} - {"toplu", "bozuk"}
    main = {}
    for g in db.groups():
        for name, n in Counter(person(f.path) for f in db.group_faces(g.id)).items():
            main[name] = max(main.get(name, 0), n)
    counts = Counter(person(f.path) for f in faces)
    check("aynı kişi tek grupta toplanıyor", all(main.get(p, 0) >= 0.7 * counts[p] for p in wanted),
          {p: f"{main.get(p, 0)}/{counts[p]}" for p in sorted(wanted)})
    clips = [f for f in faces if f.kind == "video"]
    check("video zaman damgaları", bool(clips) and all(f.time is not None and f.spans for f in clips),
          [(os.path.basename(f.path), f.time, f.spans) for f in clips][:4])
    ordered = Counter(f.path for f in clips)
    check("videoda aynı yüz bir kez kaydediliyor", max(ordered.values()) <= 2, max(ordered.values()))

    # Düzeltmeler: böl, taşı, birleştir, adlandır; yeniden gruplamadan ve açılıştan sonra korunmalı.
    groups = db.groups()
    first, second = groups[0], groups[1]
    lone = db.group_faces(first.id)[0]
    split = db.move([lone.id], None)
    db.regroup()
    check("grup bölme", [f.id for f in db.group_faces(split)][:1] == [lone.id] and
          lone.id not in {f.id for f in db.group_faces(first.id)})
    db.merge([first.id, split])
    db.rename(second.id, "Deneme Kişisi")
    outcast = db.group_faces(second.id)[-1]
    db.set_aside([outcast.id])
    db.regroup()
    window.tabs.setCurrentIndex(1)
    app.processEvents()
    check("grup ekranı", window.groups.list.source.rowCount() == len(db.groups()) > 1)
    view = window.groups.faces
    view.selectionModel().select(view.source.index(0), view.selectionModel().SelectionFlag.Select)
    shown = _wait(app, lambda: not window.groups.source.pixmap.isNull(), 40)
    check("özgün görüntü gösteriliyor", shown, window.groups.source.image.text())
    window.grab().save(report["ekran"])
    window.tabs.setCurrentIndex(2)
    app.processEvents()
    check("belirsiz yüzler ekranı", window.unsure.faces.source.rowCount() == db.totals()["unsure"] > 0)
    window.close()
    window = MainWindow(os.path.join(work, "ayar"), os.path.join(work, "calisma"), hardware)
    db = window.db
    names = {g.name: g.id for g in db.groups()}
    kept = "Deneme Kişisi" in names and lone.id in {f.id for f in db.group_faces(first.id)}
    check("düzeltmeler kalıcı", kept and outcast.id in {f.id for f in db.unsure_faces()}, names)

    for kind, write in WRITERS.items():
        path = os.path.join(work, f"rapor.{kind}")
        write(db, path)
        with open(path, "rb") as f:
            data = f.read()
        needle = os.path.basename(faces[0].path).encode()
        check(f"rapor: {kind}", data[:2] == b"PK" if kind == "xlsx" else needle in data, len(data))

    played = {}
    for path in sorted({f.path for f in clips}):
        dialog = PlayerDialog(path, 1.0)
        dialog.audio.setMuted(True)
        dialog.show()
        moved = _wait(app, lambda d=dialog: d.player.position() > 1050 or
                      d.player.error() != QMediaPlayer.Error.NoError, 30)
        played[os.path.basename(path)] = moved and dialog.player.error() == QMediaPlayer.Error.NoError
        dialog.close()
    check("video anı oynatılıyor", all(played.values()), played)
    window.close()
    check("özgün dosyalar değişmedi", _digest(media) == before)
