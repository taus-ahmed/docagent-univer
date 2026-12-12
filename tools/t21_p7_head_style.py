r"""RUN T21 phase 7 item 1: print the style of the rows of words with records
under them (the import checker's heading-row candidates) of a workbook: font
bold / colour / size, fill, border, for the row and the first record beneath.

    backend\.venv\Scripts\python.exe tools\t21_p7_head_style.py <file.xlsx> [--max 6]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "backend" / "engine", ROOT / "backend", ROOT):
    sys.path.insert(0, str(p))


def style(c):
    f = c.font
    fill = c.fill.fill_type if c.fill is not None else None
    col = getattr(f.color, "rgb", None) if f is not None and f.color is not None else None
    bd = c.border
    sides = "".join(s[0] for s in ("left", "right", "top", "bottom") if getattr(getattr(bd, s), "style", None))
    return f"b={int(bool(f.b))} sz={f.sz} col={col} fill={fill} bd={sides or '-'}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--max", type=int, default=6)
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    import openpyxl
    import app.services.paths  # noqa: F401
    from app.services.template_structure import _PERIOD, kind
    wb = openpyxl.load_workbook(a.file)
    n = 0
    for ws in wb.worksheets:
        rows = {}
        for row in ws.iter_rows():
            cells = [c for c in row if c.value is not None and str(c.value).strip()]
            if cells:
                rows[row[0].row] = cells
        for r, cells in rows.items():
            if len(cells) < 2 or not all(isinstance(c.value, str) and (kind(c.value) == "word" or _PERIOD.match(c.value.strip()))
                                         for c in cells):
                continue
            below = [rows[x] for x in (r + 1, r + 2, r + 3) if x in rows]
            recs = [b for b in below if len(b) >= 2 and any(kind(c.value) in ("num", "date", "id") for c in b)]
            if len(recs) < 2:
                continue
            print(f"[{ws.title}] r{r}: " + " | ".join(str(c.value)[:14] for c in cells[:6]))
            print("   head:", style(cells[0]), "   rec:", style(recs[0][0]))
            n += 1
            if n >= a.max:
                return


if __name__ == "__main__":
    main()
