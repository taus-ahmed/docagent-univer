r"""RUN T21 7B (run 85): print whole rows of one sheet of a workbook
(sheet name or index, row numbers).

    python tools\t21_sheet_cell.py WORKBOOK SHEET ROW [ROW ...]
"""
import sys

import openpyxl

sys.stdout.reconfigure(encoding="utf-8")
wb = openpyxl.load_workbook(sys.argv[1], read_only=True)
s = sys.argv[2]
ws = wb.worksheets[int(s)] if s.isdigit() else wb[s]
want = {int(x) for x in sys.argv[3:]}
for r in ws.iter_rows():
    if r and r[0].row in want:
        print(r[0].row, [(c.coordinate, str(c.value)[:300]) for c in r if c.value is not None])
