import os
import shutil
import threading

import pytest
from make_media import make_photo, make_video
from PySide6.QtCore import QCoreApplication, QElapsedTimer
from PySide6.QtWidgets import QApplication, QDialog

from kopya.formats import PHOTO, VIDEO
from kopya.ui import dialogs, main_window, theme


@pytest.fixture(scope="session")
def app():
    app = QApplication.instance() or QApplication([])
    theme.apply(app)
    return app


def wait(condition, ms=30000):
    timer = QElapsedTimer()
    timer.start()
    while not condition():
        assert timer.elapsed() < ms, "zaman aşımı"
        QCoreApplication.processEvents()


class Bin:
    def __init__(self):
        self.paths = []

    def __call__(self, path, size):
        self.paths.append(path)
        os.remove(path)


@pytest.fixture
def window(app, tmp_path):
    trash = Bin()
    w = main_window.MainWindow(str(tmp_path), trash_factory=lambda: trash)
    w.trash = trash
    w.show()
    yield w
    w.close()


@pytest.fixture
def library(tmp_path):
    root = tmp_path / "medya"
    photo = make_photo(str(root / "a" / "deniz.jpg"))
    video = make_video(str(root / "a" / "film.mp4"))
    for folder in "bc":
        (root / folder).mkdir()
        shutil.copy(photo, root / folder / "deniz.jpg")
    shutil.copy(video, root / "b" / "film kopya.mp4")
    (root / "bozuk.png").write_bytes(b"xx" * 50)
    return root


def scan(window, root):
    window.roots.add_path(str(root))
    window.start_scan()
    assert window.stop_button.isEnabled() and not window.start_button.isEnabled()
    wait(lambda: window.task is None)


def tiles(window):
    return [t.value.text() for t in window.tiles]


def test_scan_select_and_delete(window, library, monkeypatch):
    main_thread = threading.current_thread()
    handler = window._scan_done
    seen = []
    window._scan_done = lambda r: (seen.append(threading.current_thread()), handler(r))
    scan(window, library)
    assert seen == [main_thread]
    assert tiles(window)[:4] == ["4", "2", "1", "1"]
    assert window.tabs.tabText(2) == "Hata Raporu (1)"
    photos, videos = window.group_tabs[PHOTO], window.group_tabs[VIDEO]
    assert len(photos.cards) == 3 and len(videos.cards) == 2
    assert not window.delete_button.isEnabled()  # hiçbir şey kendiliğinden seçilmez

    photos.cards[0].check.click()
    photos.cards[1].check.click()
    photos.cards[2].check.click()  # son kopya reddedilir
    assert [c.check.isChecked() for c in photos.cards] == [True, True, False]
    videos.cards[1].check.click()
    assert tiles(window)[4:6] == ["2", "1"]
    keeper = photos.cards[2].file.path

    wait(lambda: videos.previews.image(videos.group) is not None)
    assert "Çözünürlük: 320 × 240" in videos.cards[0].facts.text()
    assert "Süre: 0:03" in videos.cards[0].facts.text() and videos.cards[0].play.isEnabled()

    shown = []

    def accept(dialog):
        if isinstance(dialog, dialogs.ConfirmDialog):
            assert not dialog.ok.isEnabled()
            shown.extend(dialog.paths.toPlainText().splitlines())
            dialog.understood.click()
            assert dialog.ok.isEnabled()
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(QDialog, "exec", accept)
    window.confirm_delete()
    wait(lambda: window.task is None)
    assert sorted(shown) == sorted(window.trash.paths) and len(shown) == 3
    assert os.path.exists(keeper)
    assert window.result.groups == [] and tiles(window)[4] == "0"


def test_rejecting_confirmation_deletes_nothing(window, library, monkeypatch):
    scan(window, library)
    window.bulk_mark("oldest")
    assert window.selection.totals(PHOTO)[0] == 2
    monkeypatch.setattr(QDialog, "exec", lambda d: QDialog.DialogCode.Rejected)
    window.confirm_delete()
    assert window.trash.paths == [] and window.task is None
    window.bulk_mark(None)
    assert window.selection.plan() == []


def test_stop_button(window, tmp_path):
    root = tmp_path / "cok"
    root.mkdir()
    for i in range(400):
        (root / f"{i}.mp4").write_bytes(b"\0\0\0\x18ftypmp42" + bytes([i % 200]) * 1_000_000)
    window.roots.add_path(str(root))
    window.start_scan()
    window.stop_scan()
    wait(lambda: window.task is None, 5000)
    assert window.result.cancelled and "durduruldu" in window.status.text()
    assert window.start_button.isEnabled()


@pytest.mark.parametrize("attempt", range(3))
def test_ui_stays_responsive_during_scan(window, tmp_path, attempt):
    root = tmp_path / "cok"
    root.mkdir()
    for i in range(4000):
        (root / f"{i}.jpg").write_bytes(b"\xff\xd8\xff" + bytes([i % 100]) * 20_000)
    window.roots.add_path(str(root))
    worst, timer = 0, QElapsedTimer()
    timer.start()
    while timer.elapsed() < 1000:  # pencerenin ilk açılışı taramanın süresi değildir
        QCoreApplication.processEvents()
    window.start_scan()
    while window.task and not window.result.groups:
        timer.restart()
        QCoreApplication.processEvents()
        if window.task:
            worst = max(worst, timer.elapsed())
    assert len(window.result.groups) == 100
    assert worst < 400


def test_corrupt_duplicates_show_placeholder(window, tmp_path):
    root = tmp_path / "bozuk"
    root.mkdir()
    for name in "ab":
        (root / f"{name}.jpg").write_bytes(b"\xff\xd8\xff" + b"cop" * 500)
        (root / f"{name}.mp4").write_bytes(b"\0\0\0\x18ftypmp42" + b"cop" * 500)
    scan(window, root)
    tab = window.group_tabs[VIDEO]
    wait(lambda: len(window.result.problems) == 2)
    assert "Önizleme oluşturulamadı" in tab.cards[0].facts.text()
    assert not tab.cards[0].play.isEnabled() and not tab.cards[0].thumb.pixmap().isNull()


@pytest.mark.parametrize("count", [0, 1, 2])
def test_folder_lists_survive_restart(app, tmp_path, count):
    folders = [str(tmp_path / f"Klasör, {i}") for i in range(count)]
    first = main_window.MainWindow(str(tmp_path))
    first.roots.add_path(str(tmp_path / "medya"))
    for f in folders:
        first.excludes.add_path(f)
    first.start_scan()
    wait(lambda: first.task is None)
    first.close()
    second = main_window.MainWindow(str(tmp_path))
    assert second.roots.paths() == [str(tmp_path / "medya")]
    assert second.excludes.paths() == folders
    second.close()
