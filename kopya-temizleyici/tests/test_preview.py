import os
import queue
import shutil

import pytest
from make_media import PHOTOS, VIDEOS

from kopya.formats import PHOTO, VIDEO
from kopya.preview import PreviewService


@pytest.fixture(scope="module")
def previews():
    ready = queue.Queue()
    service = PreviewService(lambda key, p: ready.put((key, p)))

    def get(path, kind):
        service.request(str(path), str(path), kind)
        key, preview = ready.get(timeout=60)
        assert key == str(path)
        return preview

    get.service = service
    yield get
    service.stop()


@pytest.mark.parametrize("ext", PHOTOS)
def test_photo_formats(previews, media, ext):
    p = previews(media / "foto" / f"ornek_{ext}.{ext}", PHOTO)
    assert p.error is None and p.image and (p.width, p.height) == (320, 240)


@pytest.mark.parametrize("ext", VIDEOS)
def test_video_formats(previews, media, ext):
    p = previews(media / "video" / f"ornek_{ext}.{ext}", VIDEO)
    assert p.error is None and p.image and (p.width, p.height) == (320, 240)
    assert 2.5 < p.duration < 3.6


def test_broken_files_give_error_not_crash(previews, media, tmp_path):
    bad = tmp_path / "bozuk.mp4"
    bad.write_bytes(os.urandom(50_000))
    assert previews(bad, VIDEO).error
    cut = tmp_path / "yarim.jpg"
    whole = (media / "foto" / "ornek_jpg.jpg").read_bytes()
    cut.write_bytes(whole[: len(whole) // 3])
    assert previews(cut, PHOTO).error
    assert previews(tmp_path / "yok.png", PHOTO).error


def test_worker_crash_is_survived(previews, media):
    good = media / "foto" / "ornek_png.png"
    assert previews(good, PHOTO).image
    previews.service._process.kill()
    previews.service._process.join()
    assert previews(good, PHOTO).image


def test_special_images(previews, tmp_path):
    from PIL import Image

    Image.new("I;16", (80, 50), 30000).save(tmp_path / "16bit.png")
    Image.new("CMYK", (80, 50)).save(tmp_path / "cmyk.jpg")
    Image.new("RGBA", (80, 50), (1, 2, 3, 9)).save(tmp_path / "alfa.png")
    exif = Image.Exif()
    exif[0x0112] = 6
    Image.new("RGB", (80, 50)).save(tmp_path / "donuk.jpg", exif=exif)
    for name in ("16bit.png", "cmyk.jpg", "alfa.png"):
        p = previews(tmp_path / name, PHOTO)
        assert p.error is None and (p.width, p.height) == (80, 50), name
    p = previews(tmp_path / "donuk.jpg", PHOTO)
    assert (p.width, p.height) == (50, 80)


def test_video_cannot_reach_network(previews, tmp_path):
    playlist = tmp_path / "liste.ts"
    playlist.write_text("#EXTM3U\n#EXT-X-TARGETDURATION:5\n#EXTINF:5,\nhttp://127.0.0.1:9/a.ts\n")
    assert previews(playlist, VIDEO).error


def test_long_unicode_path(previews, media, tmp_path):
    target = tmp_path / "Doğum günü ğüşıöç 日本" / "vidéo %d ş.mp4"
    target.parent.mkdir()
    shutil.copy(media / "video" / "ornek_mp4.mp4", target)
    assert previews(target, VIDEO).image


def test_no_file_is_open_while_paused(previews, media):
    done = []
    service = PreviewService(lambda key, p: done.append(key))
    path = str(media / "video" / "ornek_mkv.mkv")
    for i in range(20):
        service.request(str(i), path, VIDEO)
    service.pause()
    count = len(done)
    assert not service._busy and count < 20
    import time
    time.sleep(0.5)
    assert len(done) == count
    service.resume()
    deadline = time.monotonic() + 30
    while len(done) < 20 and time.monotonic() < deadline:
        time.sleep(0.02)
    assert len(done) == 20
    service.stop()
