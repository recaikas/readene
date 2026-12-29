"""TXT ve CSV raporları."""
from __future__ import annotations

import csv
from datetime import datetime

from .formats import PHOTO, VIDEO
from .scanner import ScanResult
from .selection import Selection
from .util import human_count, human_duration, human_size

KIND_NAMES = {PHOTO: "Fotoğraf", VIDEO: "Video"}


def summary_rows(result: ScanResult, selection: Selection) -> list[tuple[str, str]]:
    photo_n, photo_b = selection.totals(PHOTO)
    video_n, video_b = selection.totals(VIDEO)
    groups = {k: sum(g.kind == k for g in result.groups) for k in (PHOTO, VIDEO)}
    return [
        ("Taranan fotoğraf", human_count(result.photos)),
        ("Taranan video", human_count(result.videos)),
        ("Fotoğraf kopya grubu", human_count(groups[PHOTO])),
        ("Video kopya grubu", human_count(groups[VIDEO])),
        ("Silinmek üzere seçilen fotoğraf", human_count(photo_n)),
        ("Silinmek üzere seçilen video", human_count(video_n)),
        ("Fotoğraflardan kazanılacak alan", human_size(photo_b)),
        ("Videolardan kazanılacak alan", human_size(video_b)),
        ("Toplam kazanılacak alan", human_size(photo_b + video_b)),
    ]


def _status(selection: Selection, group, file) -> str:
    return "Silinecek" if selection.is_marked(group, file) else "Korunacak"


def write_txt(path: str, result: ScanResult, selection: Selection) -> None:
    with open(path, "w", encoding="utf-8-sig", newline="\r\n", errors="replace") as out:
        out.write(f"KOPYA RAPORU - {datetime.now():%d.%m.%Y %H:%M}\n")
        if result.cancelled:
            out.write("Tarama yarıda durduruldu; sonuçlar eksik olabilir.\n")
        out.write("\n")
        for label, value in summary_rows(result, selection):
            out.write(f"{label:<34}: {value}\n")
        out.write(f"{'Tarama süresi':<34}: {human_duration(result.seconds)}\n")
        for kind in (PHOTO, VIDEO):
            groups = [g for g in result.groups if g.kind == kind]
            out.write(f"\n{'=' * 70}\n{KIND_NAMES[kind].upper()} KOPYALARI\n{'=' * 70}\n")
            for number, group in enumerate(groups, 1):
                out.write(f"\nGrup {number}: {len(group.files)} dosya, her biri {human_size(group.size)}\n")
                out.write(f"SHA-256: {group.sha256}\n")
                for f in group.files:
                    out.write(f"  [{_status(selection, group, f)}] {f.path}\n")
        out.write(f"\n{'=' * 70}\nHATA RAPORU ({len(result.problems)})\n{'=' * 70}\n")
        for p in result.problems:
            out.write(f"  {p.path}: {p.message}\n")


def write_csv(path: str, result: ScanResult, selection: Selection) -> None:
    """Türkçe Excel'de doğrudan açılması için noktalı virgül ve BOM kullanır."""
    with open(path, "w", encoding="utf-8-sig", newline="", errors="replace") as out:
        writer = csv.writer(out, delimiter=";")
        writer.writerow(["Tür", "Grup", "Durum", "Dosya yolu", "Boyut (bayt)", "Değişiklik tarihi", "SHA-256"])
        numbers = {PHOTO: 0, VIDEO: 0}
        for group in result.groups:
            numbers[group.kind] += 1
            for f in group.files:
                modified = datetime.fromtimestamp(f.mtime_ns / 1e9) if f.mtime_ns > 0 else None
                writer.writerow([
                    KIND_NAMES[group.kind], numbers[group.kind], _status(selection, group, f), f.path,
                    f.size, f"{modified:%d.%m.%Y %H:%M}" if modified else "", group.sha256,
                ])
        for p in result.problems:
            writer.writerow(["Hata", "", p.message, p.path, "", "", ""])
