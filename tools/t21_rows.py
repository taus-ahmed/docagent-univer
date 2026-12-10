r"""RUN T21 P1: print some rows of a workbook's document sheet, at most 40 lines:
column letter, merged span, text.

    python tools\t21_rows.py WORKBOOK 160-170 [--sheet 0] [--find regex]

With --find, the rows whose text matches are printed instead of the range.
"""
from __future__ import annotations

import argparse
import re
import sys

import openpyxl

ap = argparse.ArgumentParser()
ap.add_argument("workbook")
ap.add_argument("rows", nargs="?", default="1-40")
ap.add_argument("--sheet", type=int, default=0)
ap.add_argument("--find", default="")
ap.add_argument("--cut", type=int, default=26)
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
ws = openpyxl.load_workbook(a.workbook).worksheets[a.sheet]
r0, r1 = (int(x) for x in a.rows.split("-"))
span = {(m.min_row, m.min_col): m for m in ws.merged_cells.ranges}
print(f"{ws.title}: {ws.max_row} rows, {ws.max_column} columns")
n = 0
for row in ws.iter_rows():
    cells = [c for c in row if c.value is not None]
    if not cells or n >= 40:
        continue
    if a.find:
        if not any(re.search(a.find, str(c.value)) for c in cells):
            continue
    elif not r0 <= cells[0].row <= r1:
        continue
    out = []
    for c in cells:
        m = span.get((c.row, c.column))
        out.append(f"{c.column_letter}{'-' + openpyxl.utils.get_column_letter(m.max_col) if m and m.max_col > m.min_col else ''}"
                   f"{'v' if m and m.max_row > m.min_row else ''}={str(c.value)[:a.cut]!r}")
    print(cells[0].row, " ".join(out))
    n += 1
