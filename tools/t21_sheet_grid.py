r"""RUN T21 7B: print the first rows of a workbook's first sheet, one line per
row: `r<row> A:text | C:text ...`, plus merges and horizontal alignment of
centred cells (`^` = centre, `~` = centre across selection).

    python tools\t21_sheet_grid.py WORKBOOK [--rows 1-20] [--width 28]
"""
import argparse
import sys

import openpyxl
from openpyxl.utils import get_column_letter

sys.stdout.reconfigure(encoding="utf-8")
ap = argparse.ArgumentParser()
ap.add_argument("wb")
ap.add_argument("--rows", default="1-25")
ap.add_argument("--width", type=int, default=28)
a = ap.parse_args()
lo, hi = (int(x) for x in a.rows.split("-"))
ws = openpyxl.load_workbook(a.wb).worksheets[0]
print("sheet", ws.title, "max_col", ws.max_column, "max_row", ws.max_row)
merges = [str(m) for m in ws.merged_cells.ranges if m.min_row <= hi and m.max_row >= lo]
print("merges:", ", ".join(merges[:20]))
for r in range(lo, min(hi, ws.max_row) + 1):
    parts = []
    for c in range(1, ws.max_column + 1):
        cell = ws.cell(r, c)
        if cell.value in (None, ""):
            continue
        h = cell.alignment.horizontal if cell.alignment else None
        mark = "~" if h == "centerContinuous" else "^" if h == "center" else ""
        parts.append(f"{get_column_letter(c)}{mark}:{str(cell.value)[:a.width]}")
    if parts:
        print(f"r{r} " + " | ".join(parts))
