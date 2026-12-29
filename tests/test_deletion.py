import os
import shutil
import sys

import pytest
from make_media import make_photo

from kopya.deleter import TrashError, delete_files
from kopya.report import write_csv, write_txt
from kopya.selection import Selection


@pytest.fixture
def three(tmp_path, scan):
    a = make_photo(str(tmp_path / "m" / "a.jpg"))
    for n in "bc":
        shutil.copy(a, tmp_path / "m" / f"{n}.jpg")
    return scan(tmp_path / "m")


class Bin:
    def __init__(self):
        self.paths = []

    def __call__(self, path, size):
        self.paths.append(path)
        os.remove(path)


def test_nothing_is_selected_by_default(three):
    assert Selection().plan() == [] and Selection().totals("photo") == (0, 0)


def test_last_copy_can_never_be_marked(three):
    group, sel = three.groups[0], Selection()
    a, b, c = group.files
    assert sel.mark(group, a) and sel.mark(group, b)
    assert not sel.mark(group, c)
    assert sel.marked(group) == {a, b}
    assert sel.totals("photo") == (2, 2 * group.size)
    sel.mark(group, a, False)
    assert sel.mark(group, c)
    for rule in ("oldest", "newest", "shortest"):
        sel.apply_rule([group], rule)
        assert len(sel.marked(group)) == 2


def test_delete_sends_only_marked_files(three):
    group, trash = three.groups[0], Bin()
    result = delete_files([(group, group.files[1:])], trash)
    assert trash.paths == [f.path for f in group.files[1:]]
    assert result.freed == 2 * group.size and not result.problems
    assert os.path.exists(group.files[0].path)


def test_refuses_to_delete_whole_group(three):
    group, trash = three.groups[0], Bin()
    result = delete_files([(group, list(group.files))], trash)
    assert trash.paths == [] and len(result.problems) == 3


def tamper(path, keep_time):
    st = os.stat(path)
    data = bytearray(open(path, "rb").read())
    data[-5] ^= 1
    with open(path, "r+b") as f:
        f.write(data)
    if keep_time:
        os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns))


def test_changed_file_is_not_deleted(three):
    group, trash = three.groups[0], Bin()
    tamper(group.files[1].path, False)
    result = delete_files([(group, group.files[1:])], trash)
    assert trash.paths == [group.files[2].path] and len(result.problems) == 1


def test_changed_file_with_forged_time_is_caught_by_hash(three):
    group, trash = three.groups[0], Bin()
    victim = group.files[1]
    tamper(victim.path, True)
    from kopya.cache import stamp_of
    victim.stamp = stamp_of(os.stat(victim.path))  # damga aynı görünsün
    result = delete_files([(group, [victim])], trash)
    assert trash.paths == [] and "SHA-256" in result.problems[0].message


def test_missing_or_changed_keeper_blocks_deletion(three):
    group, trash = three.groups[0], Bin()
    os.remove(group.files[0].path)
    result = delete_files([(group, group.files[1:])], trash)
    assert trash.paths == [] and len(result.problems) == 2


def test_failed_file_does_not_stop_the_rest(three):
    group, trash = three.groups[0], Bin()

    def flaky(path, size):
        if path == group.files[1].path:
            raise TrashError("kullanımda")
        return trash(path, size)

    result = delete_files([(group, group.files[1:])], flaky)
    assert [f.path for f in result.deleted] == [group.files[2].path]
    assert result.freed == group.size and result.problems[0].message == "kullanımda"


def test_real_recycle_bin(three):
    """Windows'ta gerçek Geri Dönüşüm Kutusu, Linux'ta masaüstü çöp kutusu."""
    if os.environ.get("KOPYA_NO_TRASH"):
        pytest.skip("Bu ortamda çöp kutusu yok")
    from kopya.trash import Trash

    group = three.groups[0]
    content = open(group.files[1].path, "rb").read()
    result = delete_files([(group, group.files[1:2])], Trash())
    assert result.problems == [] and len(result.deleted) == 1
    assert not os.path.exists(group.files[1].path) and os.path.exists(group.files[0].path)
    if sys.platform == "win32":
        bin_root = os.path.join(os.path.splitdrive(group.files[1].path)[0] + "\\", "$Recycle.Bin")
        found = []
        for folder, _, files in os.walk(bin_root):
            found += [os.path.join(folder, n) for n in files if n.startswith("$R") and n.endswith(".jpg")]
        assert any(open(p, "rb").read() == content for p in found)


@pytest.mark.skipif(sys.platform != "win32", reason="Windows'a özgü")
def test_recycle_guard_on_windows(tmp_path, monkeypatch):
    from kopya.winapi import RecycleGuard, volume_root

    path = str(tmp_path / "x.jpg")
    guard = RecycleGuard()
    assert guard.reserve(path, 1000) is None
    volume = guard._volumes[volume_root(path)]
    assert volume["capacity"] > 0
    assert "büyük" in guard.reserve(path, volume["capacity"] + 1)
    assert "yer kalmadı" in guard.reserve(path, volume["capacity"] - volume["used"] + 1)
    assert "kutu" in RecycleGuard().reserve(r"\\localhost\yok\x.jpg", 1).lower()


def test_reports(three, tmp_path):
    sel = Selection()
    sel.mark(three.groups[0], three.groups[0].files[1])
    write_txt(tmp_path / "r.txt", three, sel)
    write_csv(tmp_path / "r.csv", three, sel)
    text = (tmp_path / "r.txt").read_text("utf-8-sig")
    assert "Silinmek üzere seçilen fotoğraf   : 1" in text and "[Silinecek]" in text
    rows = (tmp_path / "r.csv").read_text("utf-8-sig").splitlines()
    assert len(rows) == 4 and sum("Silinecek" in r for r in rows) == 1


def test_broken_dates_do_not_crash():
    from kopya.util import human_time

    assert human_time(9 * 10**20) == "bilinmiyor"
    assert "2024" in human_time(1_720_000_000 * 10**9)
