"""Windows'a özgü yardımcılar. Diğer sistemlerde zararsız varsayılanlar döner."""
from __future__ import annotations

import ctypes
import os
import subprocess
from ctypes import wintypes

from .util import IS_WINDOWS, human_size

_CLOUD_ATTRIBUTES = 0x1000 | 0x40000 | 0x400000  # OFFLINE | RECALL_ON_OPEN | RECALL_ON_DATA_ACCESS

DRIVE_REMOVABLE, DRIVE_FIXED, DRIVE_REMOTE = 2, 3, 4


def is_cloud_only(st: os.stat_result) -> bool:
    """OneDrive vb. çevrimiçi-yalnız dosya: okumak internetten indirme başlatır."""
    return bool(getattr(st, "st_file_attributes", 0) & _CLOUD_ATTRIBUTES)


def volume_root(path: str) -> str:
    buffer = ctypes.create_unicode_buffer(1024)
    if not ctypes.windll.kernel32.GetVolumePathNameW(ctypes.c_wchar_p(path), buffer, 1024):
        raise ctypes.WinError()
    return buffer.value


def _has_seek_penalty(root: str) -> bool | None:
    """True: mekanik disk, False: SSD, None: bilinmiyor."""

    class Query(ctypes.Structure):
        _fields_ = [("PropertyId", wintypes.DWORD), ("QueryType", wintypes.DWORD), ("Extra", ctypes.c_byte * 4)]

    class Answer(ctypes.Structure):
        _fields_ = [("Version", wintypes.DWORD), ("Size", wintypes.DWORD), ("Penalty", ctypes.c_ubyte)]

    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateFileW.restype = wintypes.HANDLE
    k32.CreateFileW.argtypes = [
        wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
        wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE,
    ]
    k32.DeviceIoControl.argtypes = [
        wintypes.HANDLE, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD,
        ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p,
    ]
    k32.CloseHandle.argtypes = [wintypes.HANDLE]
    handle = k32.CreateFileW("\\\\.\\" + root.rstrip("\\"), 0, 3, None, 3, 0, None)
    if handle in (None, wintypes.HANDLE(-1).value):
        return None
    try:
        query, answer, size = Query(7, 0), Answer(), wintypes.DWORD()
        ok = k32.DeviceIoControl(
            handle, 0x2D1400, ctypes.byref(query), ctypes.sizeof(query),
            ctypes.byref(answer), ctypes.sizeof(answer), ctypes.byref(size), None,
        )
        return bool(answer.Penalty) if ok else None
    finally:
        k32.CloseHandle(handle)


def recommended_workers(roots: list[str]) -> int:
    """Mekanik diskte tek, SSD'de dört, bilinmeyende iki okuma aynı anda."""
    if not IS_WINDOWS:
        return 2
    best = 4
    for root in roots:
        try:
            penalty = _has_seek_penalty(volume_root(root))
        except OSError:
            penalty = None
        best = min(best, {True: 1, False: 4, None: 2}[penalty])
    return best


class RecycleGuard:
    """Windows'un bir dosyayı Geri Dönüşüm Kutusu yerine kalıcı silebileceği
    durumları önceden yakalar: kutusu olmayan sürücü, kapatılmış kutu, kotaya
    sığmayan dosya. reserve() None dönerse dosya güvenle gönderilebilir."""

    def __init__(self) -> None:
        self._volumes: dict[str, dict] = {}

    def reserve(self, path: str, size: int) -> str | None:
        if not IS_WINDOWS:
            return None
        try:
            root = volume_root(path)
            volume = self._volumes.get(root)
            if volume is None:
                volume = self._volumes[root] = self._inspect(root)
        except OSError as exc:
            return f"Geri Dönüşüm Kutusu denetlenemedi: {exc.strerror or exc}"
        if volume["reason"]:
            return volume["reason"]
        if size > volume["capacity"]:
            return (
                f"Dosya Geri Dönüşüm Kutusu sınırından ({human_size(volume['capacity'])}) büyük; "
                "kalıcı silinmemesi için dokunulmadı"
            )
        if volume["used"] + size > volume["capacity"]:
            return (
                "Geri Dönüşüm Kutusu'nda yer kalmadı; eski öğeler kalıcı silinmesin diye dokunulmadı "
                "(kutuyu boşaltın veya boyut sınırını artırın)"
            )
        volume["used"] += size
        return None

    @staticmethod
    def _inspect(root: str) -> dict:
        if ctypes.windll.kernel32.GetDriveTypeW(ctypes.c_wchar_p(root)) != DRIVE_FIXED:
            return {"reason": f"{root} sürücüsünde Geri Dönüşüm Kutusu yok (USB bellek / ağ sürücüsü); dokunulmadı"}

        import winreg

        base = r"Software\Microsoft\Windows\CurrentVersion"

        def value(hive, key: str, name: str):
            try:
                with winreg.OpenKey(hive, key) as handle:
                    return winreg.QueryValueEx(handle, name)[0]
            except OSError:
                return None

        for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
            if value(hive, base + r"\Policies\Explorer", "NoRecycleFiles") == 1:
                return {"reason": "Geri Dönüşüm Kutusu bu bilgisayarda kapatılmış; dokunulmadı"}

        name = ctypes.create_unicode_buffer(64)
        capacity = None
        if ctypes.windll.kernel32.GetVolumeNameForVolumeMountPointW(ctypes.c_wchar_p(root), name, 64):
            guid = name.value[name.value.find("{"): name.value.find("}") + 1]
            key = base + rf"\Explorer\BitBucket\Volume\{guid}"
            if value(winreg.HKEY_CURRENT_USER, key, "NukeOnDelete") == 1:
                return {"reason": f"{root} için Geri Dönüşüm Kutusu kapatılmış; dokunulmadı"}
            megabytes = value(winreg.HKEY_CURRENT_USER, key, "MaxCapacity")
            if megabytes:
                capacity = megabytes * 1024 * 1024
        if capacity is None:  # Windows varsayılanı: ilk 40 GB'ın %10'u + kalanın %5'i
            total = wintypes.ULARGE_INTEGER()
            if not ctypes.windll.kernel32.GetDiskFreeSpaceExW(ctypes.c_wchar_p(root), None, ctypes.byref(total), None):
                raise ctypes.WinError()
            first = min(total.value, 40 * 1024**3)
            capacity = first // 10 + (total.value - first) // 20

        class BinInfo(ctypes.Structure):
            _fields_ = [("cbSize", wintypes.DWORD), ("i64Size", ctypes.c_int64), ("i64NumItems", ctypes.c_int64)]

        info = BinInfo(ctypes.sizeof(BinInfo))
        failed = ctypes.windll.shell32.SHQueryRecycleBinW(ctypes.c_wchar_p(root), ctypes.byref(info))
        return {"reason": None, "capacity": capacity, "used": 0 if failed else info.i64Size}


def show_in_folder(path: str) -> None:
    """Dosyanın klasörünü açar ve Windows'ta dosyayı seçili gösterir."""
    if IS_WINDOWS:
        subprocess.Popen(f'explorer.exe /select,"{os.path.normpath(path)}"')
    else:
        subprocess.Popen(["xdg-open", os.path.dirname(path)])


def open_file(path: str) -> None:
    if IS_WINDOWS:
        os.startfile(path)  # noqa: S606
    else:
        subprocess.Popen(["xdg-open", path])
