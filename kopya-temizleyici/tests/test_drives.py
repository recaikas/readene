"""Ayrı diskler. CI'da bağlanan sanal disklerin kökleri KOPYA_DRIVES ile verilir (örn. "V:\\;W:\\")."""
import os
import shutil

import pytest
from make_media import make_photo, make_video

from kopya.deleter import TrashError, delete_files
from kopya.scanner import hash_file
from kopya.trash import Trash
from kopya.winapi import RecycleGuard

pytestmark = pytest.mark.xdist_group("drives")  # aynı diski aynı anda kullanmasınlar
DRIVES = [d for d in os.environ.get("KOPYA_DRIVES", "").split(";") if d]


def in_bin(drive, sha256):
    for folder, _, names in os.walk(os.path.join(drive, "$Recycle.Bin")):
        for name in names:
            path = os.path.join(folder, name)
            if name.startswith("$R") and hash_file(path) == sha256:
                return True
    return False


@pytest.mark.skipif(not DRIVES, reason="Ek disk bağlı değil")
@pytest.mark.parametrize("drive", DRIVES or [""])
def test_external_drive(drive, tmp_path, scan):
    photo = make_photo(str(tmp_path / "foto.jpg"))
    video = make_video(str(tmp_path / "video.mp4"))
    folder = os.path.join(drive, "Yedek")
    os.makedirs(folder)
    for source in (photo, video):
        for copy in ("", " (2)"):
            stem, ext = os.path.splitext(os.path.basename(source))
            shutil.copy(source, os.path.join(folder, stem + copy + ext))
    result = scan(tmp_path, drive)  # sürücü kökü: $Recycle.Bin ve System Volume Information atlanmalı
    assert result.problems == []
    assert [len(g.files) for g in result.groups] == [3, 3]
    plan = [(g, [f for f in g.files if f.path.startswith(drive)]) for g in result.groups]
    outcome = delete_files(plan, Trash())
    assert outcome.problems == [] and len(outcome.deleted) == 4
    assert os.path.exists(photo) and os.path.exists(video) and os.listdir(folder) == []
    assert all(in_bin(drive, g.sha256) for g in result.groups)
    assert scan(tmp_path, drive).groups == []


@pytest.mark.skipif(not DRIVES, reason="Ek disk bağlı değil")
@pytest.mark.parametrize("drive", DRIVES or [""])
def test_recycle_bin_quota(drive, tmp_path):
    """Kotaya sığan dosya gerçekten kutuda bulunur, sığmayana dokunulmaz."""
    guard = RecycleGuard()
    assert guard.reserve(os.path.join(drive, "x"), 0) is None
    volume = next(iter(guard._volumes.values()))
    free = volume["capacity"] - volume["used"]
    fits, big = os.path.join(drive, "sigar.mp4"), os.path.join(drive, "sigmaz.mp4")
    for path, size in ((fits, int(free * 0.95)), (big, volume["capacity"] + 1)):
        with open(path, "wb") as out:
            out.write(os.urandom(1024))
            out.truncate(size)
    digest = hash_file(fits)
    assert Trash()(fits, os.path.getsize(fits)) is None
    assert not os.path.exists(fits) and in_bin(drive, digest)
    with pytest.raises(TrashError):
        Trash()(big, os.path.getsize(big))
    assert os.path.exists(big)


@pytest.mark.skipif(not os.environ.get("KOPYA_BIG"), reason="Yalnızca KOPYA_BIG ile")
def test_files_over_4_gb(tmp_path, scan):
    size = 4 * 1024**3 + 300 * 1024**2
    for name, last in (("a.mkv", b"1"), ("b.mkv", b"1")):
        with open(tmp_path / name, "wb") as out:
            out.write(b"\x1a\x45\xdf\xa3")
            out.seek(size - 1)
            out.write(last)
    result = scan(tmp_path)
    assert result.problems == [] and len(result.groups) == 1
    assert result.groups[0].size == size and result.bytes_read == 2 * size
