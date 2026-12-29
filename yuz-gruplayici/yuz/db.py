"""SQLite kayıtları: dosyalar, yüzler, gruplar ve kullanıcı düzeltmeleri."""
from __future__ import annotations

import json
import os
import sqlite3
import threading
import time
from dataclasses import dataclass

import numpy as np

from .cluster import DEFAULT_THRESHOLD, cluster
from .util import VIDEO

AUTO, PINNED, SET_ASIDE = 0, 1, 2

_SCHEMA = """
CREATE TABLE IF NOT EXISTS files(
    id INTEGER PRIMARY KEY, path TEXT UNIQUE NOT NULL, kind TEXT NOT NULL, size INTEGER, mtime INTEGER,
    status TEXT NOT NULL DEFAULT 'wait', interval REAL, detail INTEGER, duration REAL, error TEXT, state TEXT,
    scanned REAL);
CREATE TABLE IF NOT EXISTS groups(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS faces(
    id INTEGER PRIMARY KEY AUTOINCREMENT, file_id INTEGER NOT NULL REFERENCES files(id) ON DELETE CASCADE,
    x INTEGER, y INTEGER, w INTEGER, h INTEGER, score REAL, quality REAL, flags TEXT, embedding BLOB, thumb BLOB,
    time REAL, spans TEXT, group_id INTEGER REFERENCES groups(id) ON DELETE SET NULL, similarity REAL DEFAULT 0,
    pinned INTEGER NOT NULL DEFAULT 0, suggestion INTEGER, reason TEXT DEFAULT '');
CREATE INDEX IF NOT EXISTS faces_file ON faces(file_id);
CREATE INDEX IF NOT EXISTS faces_group ON faces(group_id);
CREATE TABLE IF NOT EXISTS rejected(
    face_id INTEGER REFERENCES faces(id) ON DELETE CASCADE, group_id INTEGER REFERENCES groups(id) ON DELETE CASCADE,
    PRIMARY KEY(face_id, group_id)) WITHOUT ROWID;
PRAGMA user_version = 1;
"""


@dataclass
class GroupRow:
    id: int
    name: str
    faces: int
    photos: int
    videos: int
    cover: int

    @property
    def title(self) -> str:
        return self.name or f"Grup {self.id}"


@dataclass
class FaceRow:
    id: int
    path: str
    kind: str
    box: tuple[int, int, int, int]
    quality: float
    flags: list[str]
    time: float | None
    spans: list
    group_id: int | None
    similarity: float
    pinned: int
    suggestion: int | None
    reason: str


_FACE = """SELECT a.id, f.path, f.kind, a.x, a.y, a.w, a.h, a.quality, a.flags, a.time, a.spans, a.group_id,
    a.similarity, a.pinned, a.suggestion, a.reason FROM faces a JOIN files f ON f.id = a.file_id """


def _face(r) -> FaceRow:
    return FaceRow(r[0], r[1], r[2], r[3:7], r[7], json.loads(r[8]), r[9], json.loads(r[10]), *r[11:])


class Database:
    def __init__(self, path: str):
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        self.path = path
        self.lock = threading.RLock()
        self._means: tuple[int, dict] = (-1, {})
        self.edits = 0  # hesap sürerken gelen kullanıcı düzeltmelerini fark etmek için
        self.db = sqlite3.connect(path, check_same_thread=False, timeout=30)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=NORMAL")
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.executescript(_SCHEMA)

    def close(self) -> None:
        with self.lock:
            self.db.close()

    def _all(self, sql: str, *args) -> list[tuple]:
        with self.lock:
            return self.db.execute(sql, args).fetchall()

    # -- dosyalar -----------------------------------------------------------
    def files(self) -> dict[str, tuple]:
        rows = self._all("SELECT path, id, size, mtime, status, interval, detail FROM files")
        return {r[0]: r[1:] for r in rows}

    def queue(self, items: list[tuple], interval: float, detail: bool) -> None:
        """items: (yol, tür, boyut, değişme zamanı, yarım kalan taramayı sürdür)"""
        with self.lock, self.db:
            self.db.executemany(
                """INSERT INTO files(path, kind, size, mtime, status, interval, detail)
                   VALUES(?1, ?2, ?3, ?4, 'wait', ?6, ?7)
                   ON CONFLICT(path) DO UPDATE SET size=?3, mtime=?4, status='wait', error=NULL, interval=?6, detail=?7,
                   state=CASE WHEN ?5 THEN state END""",
                [(*item, interval, int(detail)) for item in items])

    def relocate(self, file_id: int, path: str) -> None:
        with self.lock, self.db:
            self.db.execute("UPDATE files SET path=? WHERE id=?", (path, file_id))

    def forget_missing(self) -> int:
        """Diskte artık bulunmayan dosyaların kayıtlarını siler (dosyalara dokunmaz)."""
        gone = [(i,) for i, p in self._all("SELECT id, path FROM files") if not os.path.exists(p)]
        with self.lock, self.db:
            self.db.executemany("DELETE FROM files WHERE id=?", gone)
            self.edits += 1
        self._drop_empty()
        return len(gone)

    def state(self, path: str) -> dict | None:
        rows = self._all("SELECT state FROM files WHERE path=?", path)
        return json.loads(rows[0][0]) if rows and rows[0][0] else None

    def save_state(self, path: str, state: dict) -> None:
        with self.lock, self.db:
            self.db.execute("UPDATE files SET state=? WHERE path=?", (json.dumps(state), path))

    def fail(self, path: str, message: str) -> None:
        with self.lock, self.db:
            self.db.execute("UPDATE files SET status='error', error=?, state=NULL, scanned=? WHERE path=?",
                            (message, time.time(), path))

    def errors(self) -> list[tuple[str, str]]:
        return self._all("SELECT path, error FROM files WHERE status='error' ORDER BY path")

    def totals(self) -> dict[str, int]:
        with self.lock:
            one = lambda sql: self.db.execute(sql).fetchone()[0]  # noqa: E731
            return {
                "files": one("SELECT count(*) FROM files WHERE status='done'"),
                "waiting": one("SELECT count(*) FROM files WHERE status='wait'"),
                "errors": one("SELECT count(*) FROM files WHERE status='error'"),
                "faces": one("SELECT count(*) FROM faces"),
                "groups": one("SELECT count(DISTINCT group_id) FROM faces"),
                "unsure": one("SELECT count(*) FROM faces WHERE group_id IS NULL"),
            }

    # -- yüzler -------------------------------------------------------------
    def save_faces(self, path: str, duration: float, found: list) -> None:
        """Dosyanın yüzlerini yazar. Yeniden taramada kullanıcı düzeltmeleri yeni yüzlere aktarılır."""
        with self.lock, self.db:
            row = self.db.execute("SELECT id FROM files WHERE path=?", (path,)).fetchone()
            if row is None:
                return
            file_id = row[0]
            old = self.db.execute(
                "SELECT id, embedding, group_id, pinned FROM faces WHERE file_id=?", (file_id,)).fetchall()
            for f in found:
                vector, carry = np.frombuffer(f.embedding, np.float32), (None, None, AUTO)
                if old:
                    sims = [float(vector @ np.frombuffer(o[1], np.float32)) for o in old]
                    best = int(np.argmax(sims))
                    if sims[best] >= 0.7:
                        carry = (old[best][0], old[best][2], old[best][3])
                        old.pop(best)
                new_id = self.db.execute(
                    """INSERT INTO faces(file_id, x, y, w, h, score, quality, flags, embedding, thumb, time, spans,
                       group_id, pinned, reason) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,'Gruplanmadı')""",
                    (file_id, *f.box, f.score, f.quality, json.dumps(f.flags, ensure_ascii=False), f.embedding,
                     f.thumb, f.time, json.dumps(f.spans), carry[1], carry[2])).lastrowid
                if carry[0]:
                    self.db.execute("INSERT INTO rejected SELECT ?, group_id FROM rejected WHERE face_id=?",
                                    (new_id, carry[0]))
                    self.db.execute("DELETE FROM faces WHERE id=?", (carry[0],))
            self.db.executemany("DELETE FROM faces WHERE id=?", [(o[0],) for o in old])
            self.db.execute("UPDATE files SET status='done', state=NULL, error=NULL, duration=?, scanned=? WHERE id=?",
                            (duration, time.time(), file_id))

    def groups(self) -> list[GroupRow]:
        rows = self._all(
            """SELECT g.id, g.name, count(*), count(DISTINCT CASE WHEN f.kind='photo' THEN f.id END),
               count(DISTINCT CASE WHEN f.kind='video' THEN f.id END), max(printf('%010.3f|%d', a.quality, a.id))
               FROM groups g JOIN faces a ON a.group_id=g.id JOIN files f ON f.id=a.file_id
               GROUP BY g.id ORDER BY count(*) DESC, g.id""")
        return [GroupRow(*r[:5], int(r[5].split("|")[1])) for r in rows]

    def group_faces(self, group_id: int) -> list[FaceRow]:
        rows = self._all(_FACE + "WHERE a.group_id=? ORDER BY a.similarity DESC, a.id", group_id)
        return [_face(r) for r in rows]

    def unsure_faces(self) -> list[FaceRow]:
        rows = self._all(_FACE + "WHERE a.group_id IS NULL ORDER BY a.suggestion IS NULL, a.similarity DESC, a.id")
        return [_face(r) for r in rows]

    def all_faces(self) -> list[FaceRow]:
        return [_face(r) for r in self._all(_FACE + "ORDER BY a.group_id IS NULL, a.group_id, f.path, a.time")]

    def similar_groups(self, group_id: int, floor: float, limit: int = 4) -> list[tuple[int, float]]:
        """Kendiliğinden birleştirilmeyecek kadar farklı ama aynı kişi olabilecek gruplar (yaş farkı, gözlük...)."""
        with self.lock:
            stamp = self.db.total_changes
            if self._means[0] != stamp:
                rows = self._all("SELECT group_id, embedding FROM faces WHERE group_id NOTNULL")
                numbers = np.array([r[0] for r in rows])
                vectors = np.frombuffer(b"".join(r[1] for r in rows), np.float32).reshape(len(rows), -1)
                self._means = stamp, {int(g): vectors[numbers == g].mean(0) for g in np.unique(numbers)}
            means = self._means[1]
        if group_id not in means:
            return []
        ranked = sorted(((float(v @ means[group_id]), g) for g, v in means.items() if g != group_id), reverse=True)
        return [(g, s) for s, g in ranked[:limit] if s >= floor]

    def thumb(self, face_id: int) -> bytes:
        rows = self._all("SELECT thumb FROM faces WHERE id=?", face_id)
        return rows[0][0] if rows else b""

    # -- kullanıcı düzeltmeleri ---------------------------------------------
    def _drop_empty(self) -> None:
        with self.lock, self.db:
            self.db.execute("DELETE FROM groups WHERE id NOT IN (SELECT group_id FROM faces WHERE group_id NOTNULL)")

    def _edit(self, action) -> int | None:
        with self.lock:
            with self.db:
                result = action(self.db)
                self.edits += 1
            self._drop_empty()
            return result

    def rename(self, group_id: int, name: str) -> None:
        """İsim verilen grup onaylanmış sayılır: üyeleri sabitlenir."""
        def action(db):
            db.execute("UPDATE groups SET name=? WHERE id=?", (name.strip(), group_id))
            if name.strip():
                db.execute("UPDATE faces SET pinned=1 WHERE group_id=?", (group_id,))
        self._edit(action)

    def merge(self, group_ids: list[int]) -> int:
        """Grupları ilkinde toplar; ilki isimsizse isimli olanın adını alır."""
        def action(db):
            target, others = group_ids[0], group_ids[1:]
            names = dict(db.execute("SELECT id, name FROM groups").fetchall())
            name = next((names[g] for g in group_ids if names.get(g)), "")
            db.execute("UPDATE groups SET name=? WHERE id=?", (name, target))
            for other in others:
                db.execute("UPDATE faces SET group_id=? WHERE group_id=?", (target, other))
            db.execute("DELETE FROM rejected WHERE group_id=? AND face_id IN (SELECT id FROM faces WHERE group_id=?)",
                       (target, target))
            db.execute("UPDATE faces SET pinned=1, suggestion=NULL, reason='' WHERE group_id=?", (target,))
            return target
        return self._edit(action)

    def move(self, face_ids: list[int], target: int | None, name: str = "") -> int:
        """Yüzleri gruba taşır; target None ise yeni grup açar (grubu bölme)."""
        def action(db):
            group = target or db.execute("INSERT INTO groups(name) VALUES(?)", (name.strip(),)).lastrowid
            self._anchor(db, group)
            for face in face_ids:
                self._reject_current(db, face, group)
                db.execute("DELETE FROM rejected WHERE face_id=? AND group_id=?", (face, group))
                db.execute("UPDATE faces SET group_id=?, pinned=1, similarity=1, suggestion=NULL, reason='' WHERE id=?",
                           (group, face))
            return group
        return self._edit(action)

    def set_aside(self, face_ids: list[int]) -> None:
        """Yüzleri gruptan çıkarıp belirsizlere alır; o gruba bir daha kendiliğinden eklenmezler."""
        def action(db):
            for face in face_ids:
                self._reject_current(db, face, None)
                db.execute("UPDATE faces SET group_id=NULL, pinned=2, suggestion=NULL, reason='Siz ayırdınız' WHERE id=?",
                           (face,))
        self._edit(action)

    @staticmethod
    def _anchor(db, group: int, except_face: int = 0) -> None:
        """Kullanıcının dokunduğu grubun üyelerini sabitler ki yeniden gruplama onu dağıtmasın."""
        if not db.execute("SELECT 1 FROM faces WHERE group_id=? AND id<>? AND pinned=1", (group, except_face)).fetchone():
            db.execute("UPDATE faces SET pinned=1 WHERE group_id=? AND id<>?", (group, except_face))

    @classmethod
    def _reject_current(cls, db, face: int, new_group: int | None) -> None:
        row = db.execute("SELECT group_id FROM faces WHERE id=?", (face,)).fetchone()
        if row and row[0] and row[0] != new_group:
            db.execute("INSERT OR IGNORE INTO rejected VALUES(?, ?)", (face, row[0]))
            cls._anchor(db, row[0], face)

    def confirm(self, group_id: int) -> None:
        self._edit(lambda db: db.execute("UPDATE faces SET pinned=1 WHERE group_id=?", (group_id,)) and None)

    # -- gruplama -----------------------------------------------------------
    def regroup(self, threshold: float = DEFAULT_THRESHOLD) -> None:
        for _ in range(5):
            with self.lock:
                stamp = self.edits
                rows = self.db.execute(
                    """SELECT a.id, a.embedding, a.quality, a.group_id, a.pinned, a.file_id, a.spans, f.kind
                       FROM faces a JOIN files f ON f.id=a.file_id ORDER BY a.id""").fetchall()
                rejected_rows = self.db.execute("SELECT face_id, group_id FROM rejected").fetchall()
            if not rows:
                return
            plan = _plan(rows, rejected_rows, threshold)
            with self.lock:
                if stamp == self.edits:
                    self._store(rows, *plan)
                    return
        raise RuntimeError("Gruplar sürekli değiştiği için hesap tamamlanamadı")

    def _store(self, rows, result, group_of: dict[int, int]) -> None:
        with self.db:
            for label in {int(v) for v in result.label if v >= 0}:
                if label not in group_of:
                    group_of[label] = self.db.execute("INSERT INTO groups DEFAULT VALUES").lastrowid
            updates = []
            for i, row in enumerate(rows):
                label, suggestion = int(result.label[i]), int(result.suggestion[i])
                updates.append((
                    group_of[label] if label >= 0 else None, float(result.similarity[i]),
                    group_of.get(suggestion) if suggestion >= 0 else None, result.reason[i], row[0]))
            self.db.executemany(
                "UPDATE faces SET group_id=?, similarity=?, suggestion=?, reason=? WHERE id=?", updates)
        self._drop_empty()


def _moments(rows) -> list[frozenset]:
    """Aynı fotoğrafta veya videonun aynı anında görünen yüzlere ortak anahtar verir."""
    keys: list[set] = [set() for _ in rows]
    by_file: dict[int, list[int]] = {}
    for i, row in enumerate(rows):
        by_file.setdefault(row[5], []).append(i)
    for file_id, members in by_file.items():
        if len(members) < 2:
            continue
        if rows[members[0]][7] != VIDEO:
            for i in members:
                keys[i].add(file_id)
            continue
        spans = {i: json.loads(rows[i][6]) for i in members}
        for n, i in enumerate(members):
            for j in members[n + 1:]:
                if any(a[0] <= b[1] and b[0] <= a[1] for a in spans[i] for b in spans[j]):
                    keys[i].add((file_id, i, j))
                    keys[j].add((file_id, i, j))
    return [frozenset(k) for k in keys]


def _plan(rows, rejected_rows, threshold: float):
    vectors = np.frombuffer(b"".join(r[1] for r in rows), np.float32).reshape(len(rows), -1)
    quality = np.array([r[2] for r in rows], np.float32)
    seeds = np.array([r[3] if r[4] == PINNED and r[3] else -2 if r[4] == SET_ASIDE else -1 for r in rows])
    index = {r[0]: i for i, r in enumerate(rows)}
    rejected: dict[int, set[int]] = {}
    for face, group in rejected_rows:
        if face in index:
            rejected.setdefault(index[face], set()).add(group)
    result = cluster(vectors, quality, _moments(rows), seeds, rejected, threshold)

    # Küme -> kalıcı grup numarası: önce kullanıcının grupları, sonra en çok ortak üye.
    group_of = {int(result.label[i]): int(seeds[i]) for i in np.flatnonzero(seeds >= 0)}
    taken = set(group_of.values())
    overlap: dict[tuple[int, int], int] = {}
    for i, row in enumerate(rows):
        label = int(result.label[i])
        if label >= 0 and row[3] and label not in group_of:
            overlap[label, row[3]] = overlap.get((label, row[3]), 0) + 1
    for (label, group), _ in sorted(overlap.items(), key=lambda kv: (-kv[1], kv[0][1])):
        if label not in group_of and group not in taken:
            group_of[label] = group
            taken.add(group)
    return result, group_of
