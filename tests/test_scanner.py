import os
import shutil
import sys
import threading
import tracemalloc

import pytest
from make_media import make_photo, make_video

from kopya import scanner as scanner_module
from kopya.cache import HashCache
from kopya.formats import PHOTO, PHOTO_EXTS, VIDEO, VIDEO_EXTS
from kopya.scanner import CHUNK, Scanner, ScanOptions


def names(group):
    return sorted(os.path.basename(f.path) for f in group.files)


def test_same_photo_in_two_folders(tmp_path, scan):
    a = make_photo(str(tmp_path / "a" / "tatil.jpg"))
    (tmp_path / "b" / "c").mkdir(parents=True)
    shutil.copy(a, tmp_path / "b" / "c" / "tatil.jpg")
    result = scan(tmp_path)
    assert (result.photos, result.videos) == (2, 0)
    assert len(result.groups) == 1 and len(result.groups[0].files) == 2
    assert result.groups[0].wasted == os.path.getsize(a)


def test_same_photo_with_different_names(tmp_path, scan):
    a = make_photo(str(tmp_path / "IMG_1.jpg"))
    shutil.copy(a, tmp_path / "düğün fotoğrafı (2).JPEG")
    assert names(scan(tmp_path).groups[0]) == ["IMG_1.jpg", "düğün fotoğrafı (2).JPEG"]


@pytest.mark.parametrize("size", [5_000, 9 * 1024 * 1024])
@pytest.mark.parametrize("position", [0.0, 0.3, 0.999])
def test_same_name_and_size_but_different_content(tmp_path, scan, size, position):
    """Tek bayt farkı bile kopya sayılmaz; büyük dosyada örnekleme bölgesi dışında da."""
    data = bytearray(b"\xff\xd8\xff" + os.urandom(size))
    for folder in "ab":
        (tmp_path / folder).mkdir()
        (tmp_path / folder / "foto.jpg").write_bytes(data)
        data[int(len(data) * position)] ^= 1
        data[:2] = b"\xff\xd8" if position else data[:2]
    result = scan(tmp_path)
    assert result.photos == 2 and result.groups == []


def test_same_video_in_different_folders(tmp_path, scan):
    a = make_video(str(tmp_path / "1" / "film.mp4"))
    for i in "23":
        (tmp_path / i).mkdir()
        shutil.copy(a, tmp_path / i / "film.mp4")
    make_video(str(tmp_path / "1" / "baska.mp4"), seed=9)
    result = scan(tmp_path)
    assert result.videos == 4
    assert [(g.kind, len(g.files)) for g in result.groups] == [(VIDEO, 3)]


def test_large_videos_use_little_memory(tmp_path, scan):
    size = 300 * 1024 * 1024
    for name, tail in (("a.mp4", b"x"), ("b.mp4", b"x"), ("c.mp4", b"y")):
        with open(tmp_path / name, "wb") as f:
            f.write(b"\0\0\0\x18ftypmp42")
            f.seek(size)
            f.write(tail)
    tracemalloc.start()
    result = scan(tmp_path, workers=2)
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    assert [names(g) for g in result.groups] == [["a.mp4", "b.mp4"]]
    assert peak < 12 * CHUNK
    assert result.bytes_read < 2 * size + 100  # c.mp4 örneklemeyle elendi


def test_resized_and_recompressed_are_not_duplicates(tmp_path, scan):
    make_photo(str(tmp_path / "a.jpg"), size=(320, 240))
    make_photo(str(tmp_path / "b.jpg"), size=(640, 480))
    make_photo(str(tmp_path / "c.png"), size=(320, 240))
    assert scan(tmp_path).groups == []


def test_corrupt_empty_and_unreadable_files_are_reported(tmp_path, scan, monkeypatch):
    (tmp_path / "bozuk.jpg").write_bytes(b"bu bir resim degil" * 100)
    (tmp_path / "bos.mp4").write_bytes(b"")
    (tmp_path / "bos2.mp4").write_bytes(b"")
    good = make_photo(str(tmp_path / "iyi.jpg"))
    shutil.copy(good, tmp_path / "iyi2.jpg")
    locked = str(tmp_path / "kilitli.jpg")
    shutil.copy(good, locked)
    real_open = open

    def fake_open(path, *args, **kwargs):
        if str(path) == locked:
            raise PermissionError(13, "Permission denied")
        return real_open(path, *args, **kwargs)

    monkeypatch.setattr(scanner_module, "open", fake_open, raising=False)
    result = scan(tmp_path)
    problems = {os.path.basename(p.path): p.message for p in result.problems}
    assert set(problems) == {"bozuk.jpg", "bos.mp4", "bos2.mp4", "kilitli.jpg"}
    assert "Erişim engellendi" in problems["kilitli.jpg"]
    assert [names(g) for g in result.groups] == [["iyi.jpg", "iyi2.jpg"]]


def test_missing_root_is_reported(tmp_path, scan):
    result = scan(tmp_path / "yok")
    assert len(result.problems) == 1 and not result.groups


def test_typescript_files_are_not_videos(tmp_path, scan):
    for name in ("a.ts", "b.ts"):
        (tmp_path / name).write_text("export const x = 1;\n" * 50)
    video = make_video(str(tmp_path / "yayin.ts"))
    shutil.copy(video, tmp_path / "yayin2.ts")
    result = scan(tmp_path)
    assert result.videos == 2
    assert [names(g) for g in result.groups] == [["yayin.ts", "yayin2.ts"]]


def test_every_format_is_found_and_recognised(media, tmp_path, scan):
    shutil.copytree(media, tmp_path / "1", copy_function=shutil.copyfile)
    shutil.copytree(media, tmp_path / "2", copy_function=shutil.copyfile)
    result = scan(tmp_path)
    assert result.problems == []
    assert result.photos == 2 * len(PHOTO_EXTS) and result.videos == 2 * len(VIDEO_EXTS)
    for kind, exts in ((PHOTO, PHOTO_EXTS), (VIDEO, VIDEO_EXTS)):
        found = {os.path.splitext(f.path)[1] for g in result.groups if g.kind == kind for f in g.files}
        assert found == exts


def test_excluded_system_and_overlapping_folders(tmp_path, scan):
    a = make_photo(str(tmp_path / "a.jpg"))
    for folder in ("hariç", "hariç2", "$RECYCLE.BIN"):
        (tmp_path / folder).mkdir()
        shutil.copy(a, tmp_path / folder / "a.jpg")
    result = scan(tmp_path, tmp_path / "hariç2", tmp_path, excludes=[tmp_path / "hariç"])
    assert result.photos == 2
    assert len(result.groups[0].files) == 2


def test_links_never_look_like_copies(tmp_path, scan):
    a = make_photo(str(tmp_path / "a.jpg"))
    os.link(a, tmp_path / "sabit.jpg")
    if sys.platform != "win32":
        os.symlink(a, tmp_path / "sembolik.jpg")
        os.symlink(tmp_path, tmp_path / "dongu")
    result = scan(tmp_path)
    assert result.groups == []
    assert any("aynı fiziksel dosya" in p.message for p in result.problems)


@pytest.mark.skipif(sys.platform != "win32", reason="Windows'a özgü")
def test_junctions_and_long_paths(tmp_path, scan):
    import _winapi

    deep = str(tmp_path)
    while len(deep) < 300:
        deep = os.path.join(deep, "uzun_klasor_adi_" + "x" * 20)
    os.makedirs("\\\\?\\" + deep)
    a = make_photo(str(tmp_path / "gercek" / "a.jpg"))
    shutil.copy(a, "\\\\?\\" + os.path.join(deep, "b.jpg"))
    _winapi.CreateJunction(str(tmp_path / "gercek"), str(tmp_path / "baglanti"))
    result = scan(tmp_path)
    assert result.problems == []
    assert [names(g) for g in result.groups] == [["a.jpg", "b.jpg"]]


def test_cancel_stops_quickly_and_keeps_verified_groups(tmp_path):
    for i in range(6):
        for copy in "ab":
            (tmp_path / f"{i}{copy}.mp4").write_bytes(b"\0\0\0\x18ftypmp42" + bytes([i]) * (3 * CHUNK + i))
    cancel = threading.Event()
    seen = []

    def on_progress(p):
        seen.append(p)

    real = scanner_module.hash_file
    calls = []

    def counting(path, *args):
        calls.append(path)
        if len(calls) == 5:
            cancel.set()
        return real(path, *args)

    scanner_module.hash_file = counting
    try:
        result = Scanner(ScanOptions([str(tmp_path)]), None, cancel, on_progress, workers=1).run()
    finally:
        scanner_module.hash_file = real
    assert result.cancelled and len(calls) == 5
    assert len(result.groups) == 2 and seen[-1].percent < 100


def test_progress_reaches_100_and_never_goes_back(tmp_path, monkeypatch):
    for i in range(20):
        (tmp_path / f"{i}.mp4").write_bytes(b"\0\0\0\x18ftypmp42" + bytes([i % 4]) * (5 * CHUNK))
    seen = []
    monkeypatch.setattr(scanner_module.time, "monotonic", iter(range(10**9)).__next__)
    Scanner(ScanOptions([str(tmp_path)]), None, None, seen.append).run()
    percents = [p.percent for p in seen if p.stage == "comparing"]
    assert percents[-1] == 100 and percents == sorted(percents)
    assert seen[-1].done == seen[-1].total


def test_cache_is_reused_but_never_trusted_blindly(tmp_path, scan):
    root = tmp_path / "m"
    a = make_photo(str(root / "a.jpg"))
    shutil.copy(a, root / "b.jpg")
    cache = HashCache(str(tmp_path / "cache.db"))
    assert scan(root, cache=cache).bytes_read > 0
    again = scan(root, cache=cache)
    assert again.bytes_read == 0 and len(again.groups) == 1
    # Aynı boyutta farklı içerik: önbellek geçersiz sayılmalı.
    data = bytearray((root / "b.jpg").read_bytes())
    data[-10] ^= 1
    st = os.stat(root / "b.jpg")
    (root / "b.jpg").write_bytes(data)
    os.utime(root / "b.jpg", ns=(st.st_atime_ns, st.st_mtime_ns + 1000))
    assert scan(root, cache=cache).groups == []
    cache.close()


def test_corrupt_cache_file_is_replaced(tmp_path, scan):
    path = tmp_path / "cache.db"
    path.write_bytes(b"cop" * 5000)
    cache = HashCache(str(path))
    cache.put_header("x", 1, 2, True)
    assert cache.get_header("x", 1, 2) is True and cache.get_header("x", 1, 3) is None
    cache.close()


def test_many_files(tmp_path, scan):
    for i in range(3000):
        folder = tmp_path / str(i % 50)
        folder.mkdir(exist_ok=True)
        (folder / f"{i}.jpg").write_bytes(b"\xff\xd8\xff" + (b"%06d" % (i // 2)) * 50)
    result = scan(tmp_path)
    assert result.photos == 3000 and len(result.groups) == 1500
