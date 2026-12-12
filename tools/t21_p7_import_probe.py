r"""RUN T21 phase 7 item 1: for one workbook, print what the import check calls
heading rows (sheet, row, texts, why a near-miss row failed) next to the tables
the template import declares (sheet, rows, heads). Counts and short lines only.

    backend\.venv\Scripts\python.exe tools\t21_p7_import_probe.py <file.xlsx> [--misses]
"""
from __future__ import annotations

import argparse
import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "backend" / "engine", ROOT / "backend", ROOT, ROOT / "tools"):
    sys.path.insert(0, str(p))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+")
    ap.add_argument("--misses", action="store_true", help="also rows of >= 2 word cells that fail a condition")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    import app.services.paths  # noqa: F401
    import openpyxl
    from app.services.template_import import import_file
    from app.services.template_structure import _PERIOD, kind
    from template_sheets import sheets_of
    from t19_import_check import OURS, _text

    for f in a.files:
        print(f"### {f}")
        probe(Path(f), a.misses, openpyxl, import_file, _PERIOD, kind, sheets_of, OURS, _text)


def probe(path, misses, openpyxl, import_file, _PERIOD, kind, sheets_of, OURS, _text):
    a = argparse.Namespace(misses=misses)
    data = path.read_bytes()
    wb = openpyxl.load_workbook(io.BytesIO(data))
    print("== heading rows (checker)")
    for ws in wb.worksheets:
        if ws.title.lower() in OURS:
            continue
        rows = {}
        for row in ws.iter_rows():
            cells = [c for c in row if c.value is not None and str(c.value).strip()]
            if cells:
                rows[row[0].row] = cells
        for r, cells in rows.items():
            if len(cells) < 2:
                continue
            words = all(isinstance(c.value, str) and (kind(c.value) == "word" or _PERIOD.match(c.value.strip())) for c in cells)
            styled = all(c.font.b or (c.fill is not None and c.fill.fill_type == "solid") for c in cells)
            below = [rows[x] for x in (r + 1, r + 2, r + 3) if x in rows]
            recs = sum(1 for b in below if len(b) >= 2 and any(kind(c.value) in ("num", "date", "id") for c in b))
            ok = words and styled and recs >= 2
            if ok or (a.misses and words):
                why = "" if ok else f" MISS words={words} styled={styled} records={recs}"
                txt = " | ".join(_text(c.value)[:18] for c in cells[:7])
                print(f"  {ws.title[:20]} r{r} [{len(cells)}] {txt}{why}")
    got = import_file(path.name, data)
    print("== tables (import)")
    for name, g in sheets_of(got["grid"]):
        for x in g.get("regions") or []:
            heads = " | ".join(str(h)[:18] for h in list((x.get("heads") or {}).values())[:7])
            print(f"  {name[:20]} rows {x['r1'] + 1}-{x['r2'] + 1} {x.get('orientation')} {heads}")


if __name__ == "__main__":
    main()
