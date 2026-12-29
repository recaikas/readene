"""Gerçek modeller ve gerçek dosyalarla tarama."""
import json
import os
import shutil
import time

import cv2
import numpy as np
import pytest

from yuz import video
from yuz.analyze import Analyzer, read_image
from yuz.scan import Options, Scan
from yuz.selftest import _digest, mixed_groups, person

FOTO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "foto")


@pytest.fixture(scope="module")
def analyzer():
    return Analyzer()


def photo(name):
    return read_image(os.path.join(FOTO, name))


def finish(scan, seconds=150):
    if not scan.is_alive():
        scan.start()
    scan.join(seconds)
    assert scan.status.finished and not scan.status.failure, scan.status
    return scan.status


def run(db, hardware, folder, work="yok", **kw):
    scan = Scan(db, Options([str(folder)], **kw), hardware, str(work))
    finish(scan)
    return scan


def until(condition, seconds=60):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if condition():
            return True
        time.sleep(0.02)
    return False


def test_same_person_scores_higher_than_others(analyzer):
    def vector(name):
        return analyzer.analyze(photo(name))[0].embedding

    a, b, c = vector("bluford_2.jpg"), vector("bluford_3.jpg"), vector("ochoa_2.jpg")
    assert a @ b > 0.5 > 0.35 > a @ c


def test_small_and_close_up_faces_are_found(analyzer):
    image = photo("ochoa_2.jpg")
    canvas = np.full((3000, 4000, 3), 120, np.uint8)
    face = cv2.resize(image, None, fx=0.12, fy=0.12, interpolation=cv2.INTER_AREA)
    canvas[1500:1500 + face.shape[0], 2000:2000 + face.shape[1]] = face
    small = analyzer.analyze(canvas, detail=True)
    assert len(small) == 1 and small[0].box[2] < 45
    x, y, w, h = analyzer.analyze(image)[0].box
    close = cv2.resize(image[y:y + h, x:x + w], (3000, int(3000 * h / w)))
    assert len(analyzer.analyze(cv2.copyMakeBorder(close, 300, 300, 300, 300, cv2.BORDER_REPLICATE))) == 1


def test_quality_problems_are_flagged(analyzer):
    image = photo("ochoa_2.jpg")

    def flags(changed):
        face = analyzer.analyze(changed)[0]
        return face.flags, face.quality

    good = flags(image)
    assert good[0] == [] and good[1] > 0.7
    assert "Bulanık" in flags(cv2.GaussianBlur(image, (0, 0), 9))[0]
    assert "Karanlık" in flags((image * 0.12).astype(np.uint8))[0]
    tiny = cv2.resize(image, None, fx=0.12, fy=0.12, interpolation=cv2.INTER_AREA)
    assert "Küçük / düşük çözünürlük" in flags(tiny)[0]
    assert all(flags(x)[1] < good[1] for x in (cv2.GaussianBlur(image, (0, 0), 9), (image * 0.12).astype(np.uint8), tiny))


def test_exif_rotation_and_transparency(analyzer, tmp_path):
    from PIL import Image

    with Image.open(os.path.join(FOTO, "ochoa_2.jpg")) as im:
        exif = Image.Exif()
        exif[0x112] = 6
        im.rotate(90, expand=True).save(tmp_path / "döndürülmüş.jpg", exif=exif)
        im.convert("RGBA").save(tmp_path / "saydam.png")
        im.convert("P").save(tmp_path / "paletli.png")
    for name in os.listdir(tmp_path):
        assert len(analyzer.analyze(read_image(str(tmp_path / name)))) == 1, name


def make_clip(path, scenes, **kw):
    import make_media

    make_media.video(str(path), [(os.path.join(FOTO, p) if p else None, s) for p, s in scenes], **kw)
    return str(path)


@pytest.mark.parametrize("gop", [12, 600])
def test_frames_follow_interval(tmp_path, gop):
    """Anahtar kareler seyrek de olsa sık da olsa istenen aralık atlanmaz."""
    path = make_clip(tmp_path / "v.mp4", [(None, 20)], gop=gop)
    for interval in (0.5, 2, 5):
        times = [t for t, *_ in video.frames(path, interval)]
        gaps = np.diff([0, *times, 20])
        assert max(gaps) <= interval * 1.6 and min(gaps[1:-1]) >= interval * 0.4, (interval, times)


def test_video_person_is_recorded_once_with_times(analyzer, tmp_path):
    path = make_clip(tmp_path / "v.mp4", [("ochoa_2.jpg", 5), (None, 4), ("bluford_2.jpg", 5), ("ochoa_3.jpg", 5)])
    done, _, total, tracks = video.scan_video(analyzer, path, 1.0, False, None, lambda *_: True)
    assert done and 18 < total < 20 and len(tracks) == 2
    ochoa = next(t for t in tracks if len(t.spans) == 2)
    assert ochoa.spans[0][0] <= 1 and 3 <= ochoa.spans[0][1] <= 5.5 and 13 <= ochoa.spans[1][0] <= 15.5
    assert any(a - 0.1 <= ochoa.time <= b + 0.1 for a, b in ochoa.spans)


def test_video_resume_gives_same_result(analyzer, tmp_path):
    path = make_clip(tmp_path / "v.mkv", [("ochoa_2.jpg", 6), ("bluford_2.jpg", 6)])
    whole = video.scan_video(analyzer, path, 1.0, False, None, lambda *_: True)[3]
    calls = []
    _, position, _, tracks = video.scan_video(
        analyzer, path, 1.0, False, None, lambda *_: calls.append(1) or len(calls) < 5)
    state = json.loads(json.dumps({"position": position, "tracks": [t.dump() for t in tracks]}))
    seen = []
    resumed = video.scan_video(analyzer, path, 1.0, False, state, lambda p, *_: seen.append(p) or True)[3]
    assert min(seen) > position
    assert sorted(t.spans for t in resumed) == sorted(t.spans for t in whole)


def test_full_scan(db, hardware, media, tmp_path):
    before = _digest(media)
    scan = run(db, hardware, media)
    assert {person(p) for p, _ in db.errors()} == {"bozuk"} and scan.status.errors == 2
    assert db.totals()["files"] == len(before) - 2 and scan.status.percent == 100
    assert not mixed_groups(db)
    assert len({f.path for f in db.all_faces()}) == len(before) - 2
    # ikinci tarama hiçbir şeyi yeniden çözmez, yeni dosyayı alır
    copy = tmp_path / "arşiv"
    shutil.copytree(media, copy, ignore=shutil.ignore_patterns("*video*", "bozuk*", "alt*"))
    first = run(db, hardware, copy).status
    assert first.done == len(os.listdir(copy))
    shutil.copy2(os.path.join(FOTO, "chawla_1.jpg"), copy / "yeni.jpg")
    second = run(db, hardware, copy).status
    assert (second.done, second.skipped) == (1, first.done)
    # klasörü taşınan dosya yeniden analiz edilmez, yüz numarası değişmez
    face = next(f for f in db.all_faces() if f.path == str(copy / "ochoa_2.jpg"))
    os.makedirs(copy / "taşındı")
    os.replace(copy / "ochoa_2.jpg", copy / "taşındı" / "ochoa_2.jpg")
    assert run(db, hardware, copy).status.done == 0
    assert next(f for f in db.all_faces() if f.id == face.id).path == str(copy / "taşındı" / "ochoa_2.jpg")
    assert _digest(media) == before


def test_pause_stop_resume_inside_video(db, hardware, tmp_path):
    folder = tmp_path / "v"
    folder.mkdir()
    make_clip(folder / "uzun.mp4", [("toplu_1.jpg", 8)] * 3, gop=6)
    scan = Scan(db, Options([str(folder)], interval=0.2), hardware, "yok")
    scan.start()
    assert until(lambda: 0 < scan.status.percent < 60)
    scan.pause()
    time.sleep(0.8)
    held = scan.snapshot().percent
    time.sleep(1)
    assert scan.snapshot().percent == held < 100 and scan.is_alive()
    scan.resume()
    assert until(lambda: scan.status.percent > held)
    scan.stop()
    assert finish(scan).stopped
    state = db.state(str(folder / "uzun.mp4"))
    assert state["position"] > 0 and len(state["tracks"]) == 3 and db.totals()["waiting"] == 1
    again = run(db, hardware, folder, interval=0.2)
    assert again.status.done == 1 and db.totals()["faces"] == 3 and not db.totals()["waiting"]
    assert all(f.spans[0][0] <= 0.3 and f.spans[-1][1] > 23 for f in db.all_faces())


def test_finer_settings_rescan_but_coarser_do_not(db, hardware, tmp_path):
    make_clip(tmp_path / "a.mp4", [("ochoa_2.jpg", 4)])
    assert run(db, hardware, tmp_path, interval=2).status.done == 1
    assert run(db, hardware, tmp_path, interval=5).status.done == 0
    assert run(db, hardware, tmp_path, interval=1).status.done == 1
    assert run(db, hardware, tmp_path, interval=1, detail=True).status.done == 1
    assert run(db, hardware, tmp_path, interval=1).status.done == 0
    assert db.totals()["faces"] == 1


def test_crashing_decoder_does_not_stop_the_scan(db, hardware, tmp_path, monkeypatch):
    for name in ("chawla_1.jpg", "ochoa_2.jpg", "ochoa_3.jpg"):
        shutil.copyfile(os.path.join(FOTO, name), tmp_path / name)
    scan = Scan(db, Options([str(tmp_path)]), hardware, "yok")
    worker, original = scan._workers[0], scan._workers[0].run

    def run_once(job, on_step):
        if job.path.endswith("ochoa_2.jpg"):
            worker._ensure()
            worker.process.kill()
            worker.process.join()
            monkeypatch.setattr(worker, "_ensure", lambda: None)
            try:
                return original(job, on_step)
            finally:
                monkeypatch.undo()
                scan._workers[0].run = original
        return original(job, on_step)

    worker.run = run_once
    finish(scan)
    assert [os.path.basename(p) for p, _ in db.errors()] == ["ochoa_2.jpg"]
    assert db.totals()["files"] == 2


@pytest.mark.parametrize("cpu_answer, target_after", [(("done", 0, []), 0), (("error", "bozuk"), 1)])
def test_failing_gpu_falls_back_to_cpu(monkeypatch, cpu_answer, target_after):
    from yuz.worker import Job, Worker

    worker = Worker(target=1)
    monkeypatch.setattr(worker, "call", lambda *_: ("error", "sürücü") if worker.args[0] else cpu_answer)
    assert worker.run(Job("a.jpg", "photo")) == cpu_answer and worker.args[0] == target_after


def test_work_folder_is_not_scanned(db, hardware, tmp_path):
    inner = tmp_path / "çalışma"
    inner.mkdir()
    shutil.copyfile(os.path.join(FOTO, "ochoa_2.jpg"), inner / "kırpım.jpg")
    assert run(db, hardware, tmp_path, inner).status.total == 0


def test_network_playlist_disguised_as_video_is_not_opened(tmp_path):
    import http.server
    import threading

    hits = []

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            hits.append(self.path)
            self.send_error(404)

        def log_message(self, *_):
            pass

    server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    path = tmp_path / "liste.mp4"
    path.write_text(f"#EXTM3U\n#EXTINF:5,\nhttp://127.0.0.1:{server.server_port}/a.ts\n#EXT-X-ENDLIST\n")
    with pytest.raises(Exception):
        list(video.frames(str(path), 1))
    server.shutdown()
    assert not hits
