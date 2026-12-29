"""Sınama medyasını üretir:  python tests/make_media.py <klasör>

tests/foto içindeki kamu malı fotoğraflardan her biçimde fotoğraf ve video hazırlar.
Dosya adının ilk "_" öncesi kişinin adıdır; "toplu" birden çok kişi, "bozuk" okunamayan dosya.
"""
import os
import shutil
import sys

import av
import numpy as np
from PIL import Image

PHOTOS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "foto")
CODECS = {"mp4": "libx264", "mov": "libx264", "m4v": "libx264", "mkv": "libx264", "avi": "mpeg4", "wmv": "wmv2",
          "mpeg": "mpeg2video"}
SIZE = (640, 480)


def frame(photo: str | None, step: float) -> np.ndarray:
    """Fotoğrafı yavaşça kaydırıp yaklaştırarak hareketli çekim izlenimi verir."""
    canvas = Image.new("RGB", SIZE, (70, 80, 95))
    if photo:
        with Image.open(photo) as im:
            im = im.convert("RGB")
            scale = SIZE[1] / im.height * (0.9 + 0.2 * step)
            im = im.resize((int(im.width * scale), int(im.height * scale)))
        canvas.paste(im, (int((SIZE[0] - im.width) / 2 + 30 * (step - 0.5)), int((SIZE[1] - im.height) * 0.3)))
    return np.asarray(canvas)


def video(path: str, scenes: list[tuple[str | None, float]], rate: int = 12, gop: int = 12) -> None:
    ext = path.rsplit(".", 1)[1]
    rate = 25 if ext == "mpeg" else rate
    options = {"m4v": {"format": "mp4"}, "wmv": {"format": "asf"}}.get(ext, {})
    with av.open(path, "w", **options) as out:
        stream = out.add_stream(CODECS[ext], rate=rate)
        codec = stream.codec_context
        codec.width, codec.height, codec.pix_fmt = *SIZE, "yuv420p"
        codec.bit_rate, codec.gop_size = 3_000_000, gop
        for photo, seconds in scenes:
            count = int(seconds * rate)
            for i in range(count):
                if i % max(1, rate // 6) == 0:
                    image = av.VideoFrame.from_ndarray(frame(photo, i / count), format="rgb24")
                image.pts = None
                out.mux(stream.encode(image))
        out.mux(stream.encode(None))


def make(folder: str) -> None:
    os.makedirs(os.path.join(folder, "alt klasör ğüşıöç"), exist_ok=True)
    photos: dict[str, list[str]] = {}
    for name in sorted(os.listdir(PHOTOS)):
        if name.endswith(".jpg"):
            photos.setdefault(name.split("_")[0], []).append(os.path.join(PHOTOS, name))
            shutil.copyfile(os.path.join(PHOTOS, name), os.path.join(folder, name))
    people = [p for p in photos if p != "toplu"]
    for i, ext in enumerate(("jpeg", "png", "bmp", "tiff", "webp")):
        source = photos[people[i % len(people)]][0]
        with Image.open(source) as im:
            im.resize((im.width * 9 // 10, im.height * 9 // 10)).save(
                os.path.join(folder, "alt klasör ğüşıöç", f"{people[i % len(people)]}_biçim.{ext}"))
    for i, ext in enumerate(CODECS):
        name = people[i % len(people)]
        shots = photos[name]
        video(os.path.join(folder, f"{name}_video.{ext}"), [(shots[0], 3), (None, 2), (shots[1 % len(shots)], 3)])
    with open(os.path.join(folder, "bozuk_foto.jpg"), "wb") as f:
        f.write(b"\xff\xd8\xff\xe0bozuk" * 40)
    with open(os.path.join(folder, "bozuk_video.mp4"), "wb") as f:
        f.write(b"\x00\x00\x00\x18ftypmp42" + os.urandom(5000))


if __name__ == "__main__":
    make(sys.argv[1])
