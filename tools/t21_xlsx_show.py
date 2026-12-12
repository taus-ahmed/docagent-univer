r"""RUN T21 P3: print the first sheet's non-empty cells of one or more workbooks
(row: A=.. | B=..), at most --max=N rows.

    backend\.venv\Scripts\python.exe tools\t21_xlsx_show.py a.xlsx b.xlsx"""
from __future__ import annotations

import sys

import openpyxl

sys.stdout.reconfigure(encoding="utf-8")
args = [a for a in sys.argv[1:] if not a.startswith("--max=")]
mx = next((int(a[6:]) for a in sys.argv[1:] if a.startswith("--max=")), 40)
for p in args:
    ws = openpyxl.load_workbook(p).worksheets[0]
    print("==", p, ws.max_column, "cols")
    n = 0
    for row in ws.iter_rows():
        vals = ["%s=%s" % (c.column_letter, str(c.value)[:32]) for c in row if c.value not in (None, "")]
        if vals:
            print("  %d: %s" % (row[0].row, " | ".join(vals)))
            n += 1
            if n >= mx:
                break
