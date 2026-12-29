"""Güvenli silme: her dosya silinmeden hemen önce yeniden doğrulanır."""
from __future__ import annotations

import os
import threading
from dataclasses import dataclass, field
from typing import Callable

from .cache import stamp_of
from .scanner import Cancelled, FileEntry, Group, Problem, hash_file
from .util import error_text, sys_path

Plan = list[tuple[Group, list[FileEntry]]]


class TrashError(Exception):
    """Dosya silinmedi; yerinde duruyor."""


@dataclass
class DeleteResult:
    deleted: list[FileEntry] = field(default_factory=list)
    problems: list[Problem] = field(default_factory=list)
    freed: int = 0
    cancelled: bool = False


def _intact(f: FileEntry, sha256: str, verify: bool, cancel: threading.Event) -> str | None:
    """Dosya taramadaki dosyayla aynıysa None, değilse nedeni."""
    try:
        if stamp_of(os.stat(sys_path(f.path))) != f.stamp:
            return "Dosya taramadan sonra değişmiş; dokunulmadı"
        if verify and hash_file(f.path, cancel) != sha256:
            return "SHA-256 yeniden doğrulaması tutmadı; dokunulmadı"
    except OSError as exc:
        return error_text(exc)
    return None


def delete_files(
    plan: Plan,
    trash: Callable[[str, int], str | None],
    verify: bool = True,
    cancel: threading.Event | None = None,
    on_progress: Callable[[int, int, str], None] | None = None,
) -> DeleteResult:
    """trash(yol, boyut): dosyayı kutuya taşır; uyarı metni veya None döner,
    taşıyamazsa TrashError fırlatır."""
    cancel = cancel or threading.Event()
    result = DeleteResult()
    total = sum(len(doomed) for _, doomed in plan)
    done = 0

    def fail(f: FileEntry, message: str) -> None:
        result.problems.append(Problem(f.path, message))

    try:
        for group, doomed in plan:
            keepers = [f for f in group.files if f not in doomed]
            keeper = None
            for candidate in keepers:
                if on_progress:
                    on_progress(done, total, candidate.path)
                if cancel.is_set():
                    raise Cancelled
                if _intact(candidate, group.sha256, verify, cancel) is None:
                    keeper = candidate
                    break
            for f in doomed:
                if cancel.is_set():
                    raise Cancelled
                if on_progress:
                    on_progress(done, total, f.path)
                done += 1
                if keeper is None:
                    fail(f, "Bu grupta korunacak sağlam bir kopya doğrulanamadı; dokunulmadı")
                    continue
                reason = _intact(f, group.sha256, verify, cancel)
                if reason is None:
                    # Korunan kopya hâlâ yerinde mi ve gerçekten ayrı bir dosya mı?
                    try:
                        kept = os.stat(sys_path(keeper.path))
                        if stamp_of(kept) != keeper.stamp:
                            reason = "Korunan kopya değişmiş; dokunulmadı"
                        elif os.path.samestat(kept, os.stat(sys_path(f.path))):
                            reason = "Korunan kopyayla aynı fiziksel dosya; dokunulmadı"
                    except OSError:
                        reason = "Korunan kopyaya ulaşılamıyor; dokunulmadı"
                if reason is not None:
                    fail(f, reason)
                    continue
                try:
                    warning = trash(f.path, f.size)
                except TrashError as exc:
                    fail(f, str(exc))
                    continue
                result.deleted.append(f)
                result.freed += f.size
                if warning:
                    fail(f, warning)
    except Cancelled:
        result.cancelled = True
    if on_progress:
        on_progress(done, total, "")
    return result
