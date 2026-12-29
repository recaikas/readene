"""Desteklenen dosya türleri ve dosya başlığı (imza) denetimi."""
from __future__ import annotations

import os

PHOTO = "photo"
VIDEO = "video"

PHOTO_EXTS = frozenset(
    ".jpg .jpeg .png .gif .bmp .tiff .tif .webp .heic .heif".split()
)
VIDEO_EXTS = frozenset(
    ".mp4 .mov .avi .mkv .wmv .flv .mpeg .mpg .m4v .3gp .ts .webm .vob".split()
)

HEADER_BYTES = 1024

_ISO_BOXES = {b"ftyp", b"moov", b"mdat", b"free", b"skip", b"wide", b"pnot", b"uuid"}


def kind_of(name: str) -> str | None:
    ext = os.path.splitext(name)[1].lower()
    if ext in PHOTO_EXTS:
        return PHOTO
    if ext in VIDEO_EXTS:
        return VIDEO
    return None


def is_ts(name: str) -> bool:
    return name.lower().endswith(".ts")


def _is_mpeg_ts(head: bytes) -> bool:
    """188 (TS) veya 192/204 baytlık paketlerin eşzaman baytını arar."""
    for packet in (188, 192, 204):
        for offset in range(packet):
            marks = range(offset, len(head), packet)
            if len(marks) >= 3 and all(head[i] == 0x47 for i in marks):
                return True
    return False


def has_media_signature(head: bytes) -> bool:
    """Başlık bilinen bir fotoğraf/video biçimine benziyorsa True."""
    if head.startswith(
        (
            b"\xff\xd8\xff",  # JPEG
            b"\x89PNG\r\n\x1a\n",
            b"GIF8",
            b"BM",
            b"II*\0", b"MM\0*", b"II+\0", b"MM\0+",  # TIFF / BigTIFF
            b"\x1a\x45\xdf\xa3",  # MKV / WEBM
            b"\x30\x26\xb2\x75",  # WMV
            b"FLV",
        )
    ):
        return True
    if head[:4] == b"RIFF" and head[8:12] in (b"WEBP", b"AVI ", b"AVIX"):
        return True
    if head[4:8] in _ISO_BOXES:
        return True
    # MPEG program akışı; bazı dosyalar sıfır dolgusuyla başlar.
    stripped = head.lstrip(b"\0")
    if stripped[:1] == b"\x01" and stripped[1:2] in (b"\xba", b"\xb3") and len(head) - len(stripped) >= 2:
        return True
    return _is_mpeg_ts(head)
