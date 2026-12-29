"""Hash önbelleği.

Kayıt ancak dosyanın boyutu, değişiklik ve oluşturulma zamanı ile disk
üzerindeki kimliği birebir aynıysa kullanılır. Önbellek hatası taramayı asla
durdurmaz; yalnızca önbellek devre dışı kalır.
"""
from __future__ import annotations

import os
import sqlite3
import threading
from typing import NamedTuple

_SCHEMA = """
CREATE TABLE IF NOT EXISTS headers(
  path TEXT PRIMARY KEY, size INTEGER, mtime INTEGER, ok INTEGER) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS hashes(
  path TEXT PRIMARY KEY, stamp TEXT, partial TEXT, sha256 TEXT) WITHOUT ROWID;
"""


class Hashes(NamedTuple):
    partial: str | None = None
    sha256: str | None = None


def stamp_of(st: os.stat_result) -> str:
    born = getattr(st, "st_birthtime_ns", None) or st.st_ctime_ns
    return f"{st.st_size}:{st.st_mtime_ns}:{born}:{st.st_dev}:{st.st_ino}"


class HashCache:
    def __init__(self, path: str):
        self._path = path
        self._lock = threading.Lock()
        self._pending = 0
        self._db: sqlite3.Connection | None = None
        try:
            self._open()
        except sqlite3.OperationalError:
            self._db = None  # kilitli / yazılamıyor: önbelleksiz devam
        except sqlite3.DatabaseError:
            try:  # bozuk önbellek dosyası: yeniden oluştur
                self.close()
                os.remove(path)
                self._open()
            except (OSError, sqlite3.Error):
                self._db = None

    def _open(self) -> None:
        self._db = sqlite3.connect(self._path, check_same_thread=False, timeout=5)
        self._db.execute("PRAGMA journal_mode=WAL")
        self._db.execute("PRAGMA synchronous=NORMAL")
        self._db.executescript(_SCHEMA)

    def _run(self, sql: str, args: tuple, write: bool = False):
        with self._lock:
            if self._db is None:
                return None
            try:
                row = self._db.execute(sql, args).fetchone()
                if write:
                    self._pending += 1
                    if self._pending >= 500:
                        self._db.commit()
                        self._pending = 0
                return row
            except (sqlite3.Error, UnicodeEncodeError):
                return None

    def get_header(self, path: str, size: int, mtime_ns: int) -> bool | None:
        row = self._run("SELECT size, mtime, ok FROM headers WHERE path=?", (path,))
        if row and row[0] == size and row[1] == mtime_ns:
            return bool(row[2])
        return None

    def put_header(self, path: str, size: int, mtime_ns: int, ok: bool) -> None:
        self._run("REPLACE INTO headers VALUES(?,?,?,?)", (path, size, mtime_ns, int(ok)), True)

    def get_hashes(self, path: str, stamp: str) -> Hashes:
        row = self._run("SELECT stamp, partial, sha256 FROM hashes WHERE path=?", (path,))
        return Hashes(row[1], row[2]) if row and row[0] == stamp else Hashes()

    def put_hashes(self, path: str, stamp: str, hashes: Hashes) -> None:
        self._run("REPLACE INTO hashes VALUES(?,?,?,?)", (path, stamp, *hashes), True)

    def clear(self) -> None:
        self._run("DELETE FROM headers", (), True)
        self._run("DELETE FROM hashes", (), True)
        self.flush()

    def flush(self) -> None:
        with self._lock:
            if self._db is not None:
                try:
                    self._db.commit()
                except sqlite3.Error:
                    pass
                self._pending = 0

    def close(self) -> None:
        self.flush()
        with self._lock:
            if self._db is not None:
                self._db.close()
                self._db = None
