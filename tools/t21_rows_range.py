r"""RUN T21 (7B): print the non-empty cells of some sheet rows of a workbook.

    python tools\t21_rows_range.py WORKBOOK.xlsx 70-90 [--sheet N]
(no 40-row cap, sheet by index; t21_rows.py is the older capped one)
"""
import argparse
import sys

import openpyxl

sys.stdout.reconfigure(encoding="utf-8")
ap = argparse.ArgumentParser()
ap.add_argument("wb")
ap.add_argument("rows")
ap.add_argument("--sheet", type=int, default=0)
a = ap.parse_args()
lo, hi = (int(x) for x in a.rows.split("-"))
ws = openpyxl.load_workbook(a.wb).worksheets[a.sheet]
for r in range(lo, min(hi, ws.max_row) + 1):
    cells = [f"{c.coordinate}={str(c.value)[:28]!r}" for c in ws[r] if c.value not in (None, "")]
    if cells:
        print(r, " ".join(cells))
