"""Silinecek dosya seçimi. Her grupta en az bir dosyanın korunması burada garanti edilir."""
from __future__ import annotations

from typing import Callable, Iterable

from .scanner import FileEntry, Group

KEEP_RULES: dict[str, Callable[[FileEntry], tuple]] = {
    "oldest": lambda f: (f.mtime_ns, len(f.path), f.path),
    "newest": lambda f: (-f.mtime_ns, len(f.path), f.path),
    "shortest": lambda f: (len(f.path), f.path),
}


class Selection:
    def __init__(self) -> None:
        self._marked: dict[Group, set[FileEntry]] = {}

    def marked(self, group: Group) -> set[FileEntry]:
        return set(self._marked.get(group, ()))

    def is_marked(self, group: Group, file: FileEntry) -> bool:
        return file in self._marked.get(group, ())

    def mark(self, group: Group, file: FileEntry, on: bool = True) -> bool:
        """Son korunan dosya işaretlenmek istenirse reddeder ve False döner."""
        if file not in group.files:
            raise ValueError("Dosya bu gruba ait değil")
        current = self._marked.setdefault(group, set())
        if not on:
            current.discard(file)
        elif file not in current:
            if len(current) + 1 >= len(group.files):
                return False
            current.add(file)
        if not current:
            del self._marked[group]
        return True

    def keep_only(self, group: Group, file: FileEntry) -> None:
        if file not in group.files:
            raise ValueError("Dosya bu gruba ait değil")
        others = {f for f in group.files if f is not file}
        if others:
            self._marked[group] = others

    def apply_rule(self, groups: Iterable[Group], rule: str) -> None:
        for group in groups:
            self.keep_only(group, min(group.files, key=KEEP_RULES[rule]))

    def clear(self, groups: Iterable[Group] | None = None) -> None:
        if groups is None:
            self._marked.clear()
        else:
            for group in groups:
                self._marked.pop(group, None)

    def plan(self) -> list[tuple[Group, list[FileEntry]]]:
        return [(g, [f for f in g.files if f in marked]) for g, marked in self._marked.items()]

    def totals(self, kind: str) -> tuple[int, int]:
        """(dosya sayısı, bayt)"""
        count = size = 0
        for group, marked in self._marked.items():
            if group.kind == kind:
                count += len(marked)
                size += len(marked) * group.size
        return count, size
