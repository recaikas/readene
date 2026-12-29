"""Desteklenen her türden gerçek örnek dosya üretir."""
from __future__ import annotations

import os
import sys

import av
import pillow_heif
from PIL import Image, ImageChops

pillow_heif.register_heif_opener()

PHOTOS = {
    "jpg": "JPEG", "jpeg": "JPEG", "png": "PNG", "gif": "GIF", "bmp": "BMP",
    "tiff": "TIFF", "tif": "TIFF", "webp": "WEBP", "heic": "HEIF", "heif": "HEIF",
}
VIDEOS = {  # uzantı: (kapsayıcı, kod çözücü)
    "mp4": ("mp4", "libx264"), "mov": ("mov", "libx264"), "avi": ("avi", "mpeg4"),
    "mkv": ("matroska", "libx264"), "wmv": ("asf", "wmv2"), "flv": ("flv", "flv"),
    "mpeg": ("mpeg", "mpeg2video"), "mpg": ("mpeg", "mpeg2video"), "m4v": ("mp4", "libx264"),
    "3gp": ("3gp", "libx264"), "ts": ("mpegts", "libx264"), "webm": ("webm", "libvpx"),
    "vob": ("vob", "mpeg2video"),
}


def picture(seed: int, size=(320, 240)) -> Image.Image:
    ramp = Image.linear_gradient("L")
    bands = [
        ImageChops.offset(ramp.rotate(90), seed * 40, 0),
        ImageChops.offset(ramp, 0, seed * 13),
        ImageChops.offset(Image.radial_gradient("L"), seed * 71, seed * 5),
    ]
    return Image.merge("RGB", bands).resize(size)


def make_photo(path: str, seed: int = 1, size=(320, 240)) -> str:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    picture(seed, size).save(path, PHOTOS[path.rsplit(".", 1)[1].lower()])
    return path


def make_video(path: str, seed: int = 1, seconds: int = 3, size=(320, 240)) -> str:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    container, codec = VIDEOS[path.rsplit(".", 1)[1].lower()]
    with av.open(path, "w", format=container) as out:
        stream = out.add_stream(codec, rate=25)
        codec_context = stream.codec_context
        codec_context.width, codec_context.height = size
        codec_context.pix_fmt = "yuv420p"
        codec_context.bit_rate = 600_000
        for i in range(seconds * 25):
            for packet in stream.encode(av.VideoFrame.from_image(picture(seed + i // 5, size))):
                out.mux(packet)
        for packet in stream.encode(None):
            out.mux(packet)
    return path


def make_all(folder: str) -> None:
    for ext in PHOTOS:
        make_photo(os.path.join(folder, "foto", f"ornek_{ext}.{ext}"))
    for ext in VIDEOS:
        make_video(os.path.join(folder, "video", f"ornek_{ext}.{ext}"))


if __name__ == "__main__":
    make_all(sys.argv[1])
