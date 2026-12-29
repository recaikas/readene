from __future__ import annotations

import os
import sys
from datetime import datetime

IS_WINDOWS = sys.platform == "win32"


def sys_path(path: str) -> str:
    """Windows'ta 260 karakter sınırını aşan yolları açılabilir hale getirir."""
    if not IS_WINDOWS or len(path) < 240 or path.startswith("\\\\?\\"):
        return path
    path = os.path.abspath(path)
    if path.startswith("\\\\"):
        return "\\\\?\\UNC\\" + path[2:]
    return "\\\\?\\" + path


def norm(path: str) -> str:
    return os.path.normcase(os.path.abspath(path))


def is_inside(path: str, folder: str) -> bool:
    """path, folder'ın kendisi veya altı mı? İkisi de norm() çıktısı olmalı."""
    return path == folder or path.startswith(folder.rstrip(os.sep) + os.sep)


def human_size(n: int) -> str:
    value = float(n)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < 1024 or unit == "TB":
            break
        value /= 1024
    if unit == "B":
        return f"{int(value)} B"
    return f"{value:.2f}".rstrip("0").rstrip(".").replace(".", ",") + f" {unit}"


def human_count(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def human_duration(seconds: float | None) -> str:
    if not seconds or seconds < 0:
        return "bilinmiyor"
    total = max(1, round(seconds))
    h, rest = divmod(total, 3600)
    m, s = divmod(rest, 60)
    return f"{h}:{m:02}:{s:02}" if h else f"{m}:{s:02}"


def human_time(ns: int) -> str:
    try:
        return f"{datetime.fromtimestamp(ns / 1e9):%d.%m.%Y %H:%M}"
    except (OverflowError, OSError, ValueError):  # bozuk tarihli dosyalar
        return "bilinmiyor"


def error_text(exc: BaseException) -> str:
    if isinstance(exc, FileNotFoundError):
        return "Dosya bulunamadı"
    if isinstance(exc, PermissionError):
        return "Erişim engellendi (izin yok veya dosya kullanımda)"
    if isinstance(exc, OSError):
        return f"Okunamadı: {exc.strerror or exc}"
    return str(exc) or type(exc).__name__


def data_dir() -> str:
    base = os.environ.get("LOCALAPPDATA") if IS_WINDOWS else os.environ.get("XDG_CACHE_HOME")
    folder = os.path.join(base or os.path.expanduser("~/.cache"), "KopyaTemizleyici")
    os.makedirs(folder, exist_ok=True)
    return folder
