import csv
import json
import os
import shutil

import pytest
from openpyxl import load_workbook
from PySide6.QtWidgets import QApplication, QDialog, QMessageBox

from test_groups import add
from yuz.report import WRITERS
from yuz.selftest import _wait
from yuz.ui import groups as groups_module
from yuz.ui.main_window import MainWindow

FOTO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "foto")


@pytest.fixture(scope="session")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def window(app, tmp_path, hardware):
    w = MainWindow(str(tmp_path / "ayar"), str(tmp_path / "iş"), hardware)
    w.show()
    yield w
    w.close()


def pick(view, *rows):
    model = view.selectionModel()
    model.clearSelection()
    for row in rows:
        model.select(view.source.index(row), model.SelectionFlag.Select)


@pytest.fixture
def filled(window, people):
    for i in range(6):
        add(window.db, f"/yok/{i}.jpg", [people.face(p) for p in range(3)])
    add(window.db, "/yok/tek.jpg", [people.face(9)])
    window.db.regroup()
    window.tabs.setCurrentIndex(1)
    return window


def settle(app, window):
    assert _wait(app, lambda: window.task is None, 20)


def test_rename_split_move_and_set_aside(app, filled, monkeypatch):
    page = filled.groups
    assert page.list.source.rowCount() == 3 and page.faces.source.rowCount() == 6
    page.name.setText("Ayşe")
    page.save.click()
    settle(app, filled)
    first = page.group_id
    assert filled.db.groups()[0].name == "Ayşe"
    pick(page.faces, 0, 1)
    page.new_button.click()
    settle(app, filled)
    assert page.group_id == first and page.faces.source.rowCount() == 4 and len(filled.db.groups()) == 4
    pick(page.faces, 0)
    page.aside.click()
    settle(app, filled)
    assert page.faces.source.rowCount() == 3 and filled.db.totals()["unsure"] == 2
    target = next(g.id for g in filled.db.groups() if g.id != first)
    monkeypatch.setattr(groups_module.GroupPicker, "exec", lambda self: QDialog.DialogCode.Accepted)
    monkeypatch.setattr(groups_module.GroupPicker, "chosen", lambda self: target)
    pick(page.faces, 0)
    moved = page.faces.selected()[0].id
    page.move_button.click()
    settle(app, filled)
    assert moved in {f.id for f in filled.db.group_faces(target)}


def test_merge_asks_first(app, filled, monkeypatch):
    page = filled.groups
    pick(page.list, 0, 1)
    assert page.merge_button.isEnabled() and not page.save.isEnabled()
    monkeypatch.setattr(QMessageBox, "exec", lambda self: 0)
    monkeypatch.setattr(QMessageBox, "clickedButton", lambda self: self.buttons()[1])
    page.merge_button.click()
    assert len(filled.db.groups()) == 3
    monkeypatch.setattr(QMessageBox, "clickedButton", lambda self: next(b for b in self.buttons() if b.text() == "Birleştir"))
    page.merge_button.click()
    settle(app, filled)
    assert [g.faces for g in filled.db.groups()] == [12, 6] and page.faces.source.rowCount() == 12


def test_unsure_page_filter_and_accept(app, window, people):
    for i in range(5):
        add(window.db, f"/yok/{i}.jpg", [people.face(0)])
    add(window.db, "/yok/zayif.jpg", [people.face(0, 0.17)], quality=0.1)
    add(window.db, "/yok/yabanci.jpg", [people.face(4)])
    window.db.regroup()
    window.tabs.setCurrentIndex(2)
    page = window.unsure
    assert page.faces.source.rowCount() == 2
    page.filter.setCurrentText("Düşük kalite")
    assert page.faces.source.rowCount() == 1
    pick(page.faces, 0)
    assert page.accept_button.isEnabled() and "Grup" in page.source.info.text()
    page.accept_button.click()
    settle(app, window)
    assert window.db.groups()[0].faces == 6


def test_similar_group_link_selects_both(app, window, people):
    import numpy as np

    young = [people.face(0, 0.8) for _ in range(4)]
    old = [(0.42 * people.centers[0] + 0.9075 * people.face(7, 0.8)).astype(np.float32) for _ in range(4)]
    for i, v in enumerate([*young, *(v / np.linalg.norm(v) for v in old)]):
        add(window.db, f"/yok/{i}.jpg", [v])
    window.db.regroup()
    window.tabs.setCurrentIndex(1)
    a, b = window.db.groups()
    assert f'href="{b.id}"' in window.groups.similar.text()
    window.groups._select_with(str(b.id))
    assert {g.id for g in window.groups.list.selected()} == {a.id, b.id} and window.groups.merge_button.isEnabled()


def test_scan_from_window_and_reopen(app, window, tmp_path, hardware):
    folder = tmp_path / "Fotoğraflar"
    folder.mkdir()
    for name in ("ochoa_1.jpg", "ochoa_2.jpg", "ochoa_3.jpg", "bluford_2.jpg", "bluford_3.jpg"):
        shutil.copyfile(os.path.join(FOTO, name), folder / name)
    window.add_folder(str(folder))
    window.interval.setValue(3.5)
    window.start_button.click()
    assert not window.start_button.isEnabled() and window.pause_button.isEnabled()
    assert _wait(app, lambda: not window.timer.isActive(), 60)
    assert "Tamamlandı" in window.message._full and window.tiles["groups"].value.text() == "2"
    window.tabs.setCurrentIndex(1)
    pick(window.groups.faces, 0)
    assert _wait(app, lambda: not window.groups.source.pixmap.isNull(), 30)
    window.close()
    again = MainWindow(str(tmp_path / "ayar"), str(tmp_path / "iş"), hardware)
    assert again.folder_paths() == [str(folder)] and again.interval.value() == 3.5
    assert again.db.totals()["groups"] == 2
    again.close()


def test_reports(filled, tmp_path):
    db = filled.db
    group = db.groups()[0]
    db.rename(group.id, "=1+1 <b>Ali</b>")
    add(db, "/yok/klip; ş.mp4", [db_vector(db)], spans=[[[62, 64], [70, 70]]], kind="video")
    db.regroup()
    paths = {k: str(tmp_path / f"rapor.{k}") for k in WRITERS}
    for kind, write in WRITERS.items():
        write(db, paths[kind])
    with open(paths["csv"], encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f, delimiter=";"))
    clip = next(r for r in rows if r["Tür"] == "Video")
    assert len(rows) == 20 and clip["Dosya Yolu"] == "/yok/klip; ş.mp4"
    assert clip["Video Zamanı"] == "1:02" and clip["Göründüğü Aralıklar"] == "1:02–1:04, 1:10"
    assert clip["Benzerlik"].startswith("0,") and clip["Grup Adı"] == "=1+1 <b>Ali</b>"
    sheet = load_workbook(paths["xlsx"])["Yüzler"]
    assert sheet.max_row == 21
    assert {c.data_type for c in sheet["B"][1:] if c.value} == {"s"}
    with open(paths["json"], encoding="utf-8") as f:
        data = json.load(f)
    assert sum(len(g["yuzler"]) for g in data["gruplar"]) + len(data["belirsiz"]) == 20
    with open(paths["html"], encoding="utf-8") as f:
        text = f.read()
    assert "<b>Ali</b>" not in text and "&lt;b&gt;Ali" in text and "http" not in text


def db_vector(db):
    import numpy as np

    group = db.groups()[0].id
    return np.frombuffer(db._all("SELECT embedding FROM faces WHERE group_id=? LIMIT 1", group)[0][0], np.float32)


def test_missing_source_file_is_explained(app, filled):
    pick(filled.groups.faces, 0)
    assert _wait(app, lambda: "bulunamadı" in filled.groups.source.image.text(), 30)
