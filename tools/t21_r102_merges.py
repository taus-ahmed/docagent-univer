r"""RUN T21 7B (run 102): one-off - the merged ranges of a workbook's first sheet
that touch rows R0..R1.

    backend\.venv\Scripts\python.exe tools\t21_r102_merges.py BOOK.xlsx R0 R1
"""
import sys

import openpyxl

sys.stdout.reconfigure(encoding="utf-8")
ws = openpyxl.load_workbook(sys.argv[1]).worksheets[0]
r0, r1 = int(sys.argv[2]), int(sys.argv[3])
for m in ws.merged_cells.ranges:
    if m.min_row <= r1 and m.max_row >= r0:
        print(m.coord, repr(ws.cell(m.min_row, m.min_col).value)[:60])
