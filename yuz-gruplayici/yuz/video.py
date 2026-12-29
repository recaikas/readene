"""Videodan kare örnekleme ve aynı kişinin art arda görünümlerini tek kayıtta toplama."""
from __future__ import annotations

import base64
from typing import Callable, Iterator

import numpy as np

from .analyze import Analyzer, Face
from .util import sys_path

MAX_SIDE = 2560
SAME = 0.50  # aynı videoda aynı kişi sayılma eşiği
SAME_NEARBY = 0.30  # hemen önceki karede aynı yerdeyse yeterli benzerlik


def open_video(path: str):
    from pathlib import Path

    import av

    # Yalnızca yerel dosya: içinde ağ adresi geçen listeler internete çıkamaz.
    try:
        return av.open(Path(sys_path(path)), options={"protocol_whitelist": "file"})
    except av.error.InvalidDataError:
        raise ValueError("Bozuk veya desteklenmeyen video") from None


def _duration(container, stream) -> float:
    import av

    if container.duration:
        return container.duration / av.time_base
    if stream.duration and stream.time_base:
        return float(stream.duration * stream.time_base)
    return 0.0


def _image(frame) -> np.ndarray:
    scale = min(1.0, MAX_SIDE / max(frame.width, frame.height))
    if scale < 1:
        frame = frame.reformat(int(frame.width * scale) // 2 * 2, int(frame.height * scale) // 2 * 2)
    image = frame.to_ndarray(format="bgr24")
    turns = round((getattr(frame, "rotation", 0) or 0) / 90) % 4
    return np.ascontiguousarray(np.rot90(image, turns)) if turns else image


def frames(path: str, interval: float, start: float = 0.0, exact: bool = False) -> Iterator[tuple[float, float, np.ndarray]]:
    """(saniye, toplam süre, görüntü) üretir.

    Önce yalnızca anahtar kareler çözülür; araları istenen süreden uzunsa bütün
    kareler çözülerek devam edilir. Böylece hiçbir aralık atlanmaz.
    """
    import av

    with open_video(path) as container:
        stream = next(iter(container.streams.video), None)
        if stream is None:
            raise ValueError("Dosyada görüntü akışı yok")
        stream.thread_type = "AUTO"
        total = _duration(container, stream)
        origin = float(stream.start_time * stream.time_base) if stream.start_time else 0.0
        keys_only = not exact and interval >= 1
        due = start
        while True:
            stream.codec_context.skip_frame = "NONKEY" if keys_only else "DEFAULT"
            if due > 0:
                container.seek(int(max(0.0, due + origin - (interval if keys_only else 0)) / stream.time_base), stream=stream)
            restart = False
            index, broken = 0, 0
            decoder = container.decode(stream)
            while True:
                try:
                    frame = next(decoder, None)
                except av.error.InvalidDataError:
                    broken += 1
                    if broken > 50:
                        raise ValueError("Video verisi bozuk") from None
                    decoder = container.decode(stream)
                    continue
                if frame is None:
                    break
                rate = float(stream.average_rate or 25)
                time = float(frame.pts * stream.time_base) - origin if frame.pts is not None else index / rate
                index += 1
                slack = 0.5 / rate
                if time + slack < due - (interval * 0.25 if keys_only else 0):
                    continue
                if keys_only and time > due + interval * 0.5 + slack:
                    restart = True  # anahtar kareler seyrek
                    break
                yield max(0.0, time), total, _image(frame)
                due = due + interval if keys_only else time + interval
            if not restart and keys_only and total and total - due > interval * 0.5:
                restart = True  # son anahtar kareden sonrası
            if not restart:
                return
            keys_only = False


class Track:
    """Bir videodaki tek kişi: en iyi kare, ağırlıklı özellik ortalaması, göründüğü aralıklar."""

    def __init__(self, face: Face, time: float):
        self.total = np.zeros(128, np.float64)
        self.best = face
        self.time = time
        self.spans = [[time, time]]
        self.box = face.box
        self.add(face, time, 0.0, first=True)

    @property
    def embedding(self) -> np.ndarray:
        return (self.total / max(1e-9, float(np.linalg.norm(self.total)))).astype(np.float32)

    def add(self, face: Face, time: float, gap: float, first: bool = False) -> None:
        self.total += face.embedding * max(face.quality, 0.02) ** 2
        self.box = face.box
        if first:
            return
        if time - self.spans[-1][1] <= gap:
            self.spans[-1][1] = time
        else:
            self.spans.append([time, time])
        if face.quality > self.best.quality:
            self.best, self.time = face, time

    def absorb(self, other: "Track") -> None:
        self.total += other.total
        if other.best.quality > self.best.quality:
            self.best, self.time = other.best, other.time
        self.spans = sorted(self.spans + other.spans)

    def overlaps(self, other: "Track") -> bool:
        return any(a[0] <= b[1] and b[0] <= a[1] for a in self.spans for b in other.spans)

    def dump(self) -> dict:
        f = self.best
        return {
            "total": base64.b64encode(self.total.tobytes()).decode(), "time": self.time, "spans": self.spans,
            "last": self.box, "box": f.box, "score": f.score, "quality": f.quality, "flags": f.flags,
            "embedding": base64.b64encode(f.embedding.tobytes()).decode(), "thumb": base64.b64encode(f.thumb).decode(),
        }

    @classmethod
    def load(cls, d: dict) -> "Track":
        face = Face(tuple(d["box"]), d["score"], np.frombuffer(base64.b64decode(d["embedding"]), np.float32),
                    d["quality"], d["flags"], base64.b64decode(d["thumb"]))
        track = cls(face, d["time"])
        track.total = np.frombuffer(base64.b64decode(d["total"]), np.float64).copy()
        track.spans, track.box = [list(s) for s in d["spans"]], tuple(d["last"])
        return track


def _iou(a, b) -> float:
    x = min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0])
    y = min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1])
    return x * y / (a[2] * a[3] + b[2] * b[3] - x * y) if x > 0 and y > 0 else 0.0


def update_tracks(tracks: list[Track], faces: list[Face], time: float, gap: float) -> None:
    pairs = []
    for i, face in enumerate(faces):
        for j, track in enumerate(tracks):
            similarity = float(face.embedding @ track.embedding)
            nearby = time - track.spans[-1][1] <= gap and _iou(face.box, track.box) >= 0.3
            if similarity >= SAME or (nearby and (similarity >= SAME_NEARBY or face.quality < 0.25)):
                pairs.append((similarity + (0.2 if nearby else 0), i, j))
    used_faces, used_tracks = set(), set()
    for _, i, j in sorted(pairs, reverse=True):
        if i not in used_faces and j not in used_tracks:
            tracks[j].add(faces[i], time, gap)
            used_faces.add(i)
            used_tracks.add(j)
    tracks += [Track(f, time) for i, f in enumerate(faces) if i not in used_faces]


def merge_tracks(tracks: list[Track]) -> list[Track]:
    merged: list[Track] = []
    for track in sorted(tracks, key=lambda t: -t.best.quality):
        best = max(
            (m for m in merged if not m.overlaps(track)),
            key=lambda m: float(m.embedding @ track.embedding), default=None)
        if best is not None and float(best.embedding @ track.embedding) >= SAME + 0.05:
            best.absorb(track)
        else:
            merged.append(track)
    return merged


def scan_video(
    analyzer: Analyzer, path: str, interval: float, detail: bool, state: dict | None,
    on_step: Callable[[float, float, list[Track]], bool],
) -> tuple[bool, float, float, list[Track]]:
    """on_step(konum, süre, izler) False dönerse durur. (bitti mi, konum, süre, izler) döner."""
    tracks = [Track.load(d) for d in state["tracks"]] if state else []
    position = float(state["position"]) if state else 0.0
    total = 0.0
    gap = interval * 1.6 + 0.05
    for time, total, image in frames(path, interval, position, exact=detail):
        update_tracks(tracks, analyzer.analyze(image, detail, mirror=False), time, gap)
        position = time + interval
        if not on_step(position, total, tracks):
            return False, position, total, tracks
    return True, position, total, merge_tracks(tracks)
