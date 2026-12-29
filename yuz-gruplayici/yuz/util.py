from __future__ import annotations

import os
import subprocess
import sys

IS_WINDOWS = sys.platform == "win32"

PHOTO, VIDEO = "photo", "video"
PHOTO_EXTS = frozenset(".jpg .jpeg .png .bmp .tiff .tif .webp".split())
VIDEO_EXTS = frozenset(".mp4 .mov .avi .mkv .m4v .wmv .mpeg .mpg".split())
SKIP_DIRS = {"$recycle.bin", "system volume information"}
_CLOUD_ATTRIBUTES = 0x1000 | 0x40000 | 0x400000


def kind_of(name: str) -> str | None:
    ext = os.path.splitext(name)[1].lower()
    return PHOTO if ext in PHOTO_EXTS else VIDEO if ext in VIDEO_EXTS else None


def sys_path(path: str) -> str:
    """Windows'ta 260 karakter sınırını aşan yolları açılabilir hale getirir."""
    if not IS_WINDOWS or len(path) < 240 or path.startswith("\\\\?\\"):
        return path
    path = os.path.abspath(path)
    return "\\\\?\\UNC\\" + path[2:] if path.startswith("\\\\") else "\\\\?\\" + path


def is_cloud_only(st: os.stat_result) -> bool:
    """OneDrive vb. çevrimiçi-yalnız dosya: okumak internetten indirme başlatırdı."""
    return bool(getattr(st, "st_file_attributes", 0) & _CLOUD_ATTRIBUTES)


def resource(*parts: str) -> str:
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    return os.path.join(base, *parts)


def default_work_dir() -> str:
    if IS_WINDOWS:
        import ctypes

        buffer = ctypes.create_unicode_buffer(1024)
        ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, buffer)  # Belgeler
        base = buffer.value or os.path.expanduser("~")
    else:
        base = os.path.expanduser("~")
    return os.path.join(base, "Yüz Gruplayıcı")


def clock(seconds: float | None) -> str:
    total = int(seconds or 0)
    h, rest = divmod(total, 3600)
    return f"{h}:{rest // 60:02}:{rest % 60:02}" if h else f"{rest // 60}:{rest % 60:02}"


def number(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def error_text(exc: BaseException) -> str:
    if isinstance(exc, FileNotFoundError):
        return "Dosya bulunamadı"
    if isinstance(exc, PermissionError):
        return "Erişim engellendi (izin yok veya dosya kullanımda)"
    if isinstance(exc, OSError):
        return f"Okunamadı: {exc.strerror or exc}"
    return str(exc) or type(exc).__name__


def show_in_folder(path: str) -> None:
    if IS_WINDOWS:
        subprocess.Popen(f'explorer.exe /select,"{os.path.normpath(path)}"')
    else:
        subprocess.Popen(["xdg-open", os.path.dirname(path)])


def open_file(path: str) -> None:
    if IS_WINDOWS:
        os.startfile(path)  # noqa: S606
    else:
        subprocess.Popen(["xdg-open", path])
