"""Cells of the given columns of a workbook's first sheet (row, col, value),
at most --max lines.

    backend\\.venv\\Scripts\\python.exe tools\\t20_cols.py WORKBOOK 9 10 [--max 30]
"""
import argparse

import openpyxl

ap = argparse.ArgumentParser()
ap.add_argument("wb")
ap.add_argument("cols", nargs="+", type=int)
ap.add_argument("--max", type=int, default=30)
a = ap.parse_args()
ws = openpyxl.load_workbook(a.wb).worksheets[0]
n = 0
for row in ws.iter_rows():
    for c in row:
        if c.column in a.cols and c.value not in (None, ""):
            print(c.row, c.column, repr(c.value)[:50], "indent", c.alignment.indent, "wrap", c.alignment.wrap_text)
            n += 1
            if n >= a.max:
                raise SystemExit
