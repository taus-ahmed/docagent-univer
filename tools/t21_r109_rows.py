r"""RUN T21 7B (run 109): print the non-empty cells of some rows of a workbook's
first sheet (or --sheet), one line per row.

    python tools\t21_r109_rows.py WORKBOOK --rows 5-10 [--sheet NAME]
"""
import argparse
import sys

import openpyxl

sys.stdout.reconfigure(encoding="utf-8")
ap = argparse.ArgumentParser()
ap.add_argument("workbook")
ap.add_argument("--rows", required=True)
ap.add_argument("--sheet", default="")
a = ap.parse_args()
r0, r1 = (int(x) for x in a.rows.split("-"))
wb = openpyxl.load_workbook(a.workbook)
ws = wb[a.sheet] if a.sheet else wb.worksheets[0]
for r in range(r0, r1 + 1):
    cells = [f"{c.coordinate}={str(c.value)[:40]!r}" for c in ws[r] if c.value not in (None, "")]
    print(r, " ".join(cells))
