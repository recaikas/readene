"""CSV, XLSX, JSON ve HTML raporları."""
from __future__ import annotations

import csv
import html
import json
import os
from datetime import datetime

from . import APP_NAME
from .db import Database
from .util import VIDEO, clock

HEADERS = ["Grup No", "Grup Adı", "Durum", "Dosya Yolu", "Tür", "Video Zamanı", "Göründüğü Aralıklar",
           "Benzerlik", "Kalite", "Kalite Notu", "Önerilen Grup", "Yüz No"]


def rows(db: Database) -> list[list]:
    names = {g.id: g.name for g in db.groups()}
    result = []
    for f in db.all_faces():
        state = ("Onaylı" if f.pinned else "Otomatik") if f.group_id else f"Belirsiz: {f.reason}"
        result.append([
            f.group_id or "", names.get(f.group_id, ""), state, f.path, "Video" if f.kind == VIDEO else "Fotoğraf",
            clock(f.time) if f.kind == VIDEO else "", spans_text(f.spans), round(f.similarity, 3),
            round(f.quality, 2), ", ".join(f.flags), f.suggestion or "", f.id])
    return result


def spans_text(spans: list) -> str:
    return ", ".join(clock(a) if clock(a) == clock(b) else f"{clock(a)}–{clock(b)}" for a, b in spans)


def write_csv(db: Database, path: str) -> None:
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f, delimiter=";")
        writer.writerow(HEADERS)
        for row in rows(db):
            writer.writerow([str(v).replace(".", ",") if isinstance(v, float) else v for v in row])


def write_xlsx(db: Database, path: str) -> None:
    from openpyxl import Workbook
    from openpyxl.cell import WriteOnlyCell
    from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
    from openpyxl.styles import Font

    book = Workbook(write_only=True)

    def sheet(title, headers, widths, data):
        page = book.create_sheet(title)
        page.freeze_panes = "A2"
        for i, width in enumerate(widths):
            page.column_dimensions[chr(65 + i)].width = width
        cells = [WriteOnlyCell(page, h) for h in headers]
        for cell in cells:
            cell.font = Font(bold=True)
        page.append(cells)
        for row in data:
            line = []
            for value in row:
                cell = WriteOnlyCell(page, ILLEGAL_CHARACTERS_RE.sub("", value) if isinstance(value, str) else value)
                if isinstance(value, str):
                    cell.data_type = "s"  # "=" ile başlayan ad formül sayılmasın
                line.append(cell)
            page.append(line)

    sheet("Yüzler", HEADERS, [9, 22, 24, 70, 10, 13, 26, 11, 9, 30, 14, 9], rows(db))
    sheet("Gruplar", ["Grup No", "Grup Adı", "Yüz", "Fotoğraf", "Video"], [9, 28, 8, 10, 8],
          [[g.id, g.name, g.faces, g.photos, g.videos] for g in db.groups()])
    book.save(path)


def write_json(db: Database, path: str) -> None:
    groups = {g.id: {"grup": g.id, "ad": g.name, "fotograf": g.photos, "video": g.videos, "yuzler": []}
              for g in db.groups()}
    unsure = []
    for f in db.all_faces():
        item = {"yuz": f.id, "dosya": f.path, "tur": "video" if f.kind == VIDEO else "fotograf",
                "konum": list(f.box), "zaman_sn": f.time, "araliklar_sn": f.spans,
                "benzerlik": round(f.similarity, 4), "kalite": f.quality, "kalite_notu": f.flags}
        if f.group_id:
            groups[f.group_id]["yuzler"].append({**item, "onayli": bool(f.pinned)})
        else:
            unsure.append({**item, "neden": f.reason, "onerilen_grup": f.suggestion})
    with open(path, "w", encoding="utf-8") as out:
        json.dump({"tarih": datetime.now().isoformat(timespec="seconds"), "gruplar": list(groups.values()),
                   "belirsiz": unsure}, out, ensure_ascii=False, indent=1)


_CSS = """body{font:15px "Segoe UI",sans-serif;margin:32px;background:#f7f5f8;color:#2b2430}
h2{margin:32px 0 8px}small{color:#6c6273}table{border-collapse:collapse;width:100%;background:#fff}
td,th{border-bottom:1px solid #e4dee7;padding:6px 10px;text-align:left;vertical-align:middle}
td.p{word-break:break-all}img{width:64px;height:64px;object-fit:cover;border-radius:6px;display:block}"""


def write_html(db: Database, path: str) -> None:
    folder = os.path.splitext(path)[0] + "_yüzler"
    os.makedirs(folder, exist_ok=True)
    base = html.escape(os.path.basename(folder))
    faces = db.all_faces()
    by_group: dict = {}
    for f in faces:
        by_group.setdefault(f.group_id, []).append(f)
    with open(path, "w", encoding="utf-8") as out:
        out.write(f"<!doctype html><html lang=tr><meta charset=utf-8><title>{APP_NAME} raporu</title>"
                  f"<style>{_CSS}</style><h1>{APP_NAME} raporu</h1>"
                  f"<small>{datetime.now():%d.%m.%Y %H:%M}, {len(faces)} yüz, {len(by_group) - (None in by_group)} grup</small>")
        sections = [(f"{g.title}", f"No {g.id}, {g.photos} fotoğraf, {g.videos} video", by_group.get(g.id, []))
                    for g in db.groups()]
        sections.append(("Belirsiz yüzler", "", by_group.get(None, [])))
        for title, note, members in sections:
            if not members:
                continue
            out.write(f"<h2>{html.escape(title)}</h2><small>{note}</small><table><tr><th>Yüz<th>Dosya"
                      "<th>Video zamanı<th>Benzerlik<th>Not</tr>")
            for f in members:
                with open(os.path.join(folder, f"{f.id}.jpg"), "wb") as image:
                    image.write(db.thumb(f.id))
                note = ", ".join(filter(None, [f.reason, *f.flags]))
                out.write(f"<tr><td><img loading=lazy src=\"{base}/{f.id}.jpg\"><td class=p>{html.escape(f.path)}"
                          f"<td>{spans_text(f.spans)}<td>%{f.similarity * 100:.0f}<td>{html.escape(note)}</tr>")
            out.write("</table>")


WRITERS = {"csv": write_csv, "xlsx": write_xlsx, "json": write_json, "html": write_html}
