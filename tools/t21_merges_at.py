"""RUN T21: print the merged ranges of a workbook's first sheet that touch rows R1-R2.

    backend\.venv\Scripts\python.exe tools\t21_merges_at.py BOOK.xlsx R1 R2"""
import sys

import openpyxl

sys.stdout.reconfigure(encoding="utf-8")
wb = openpyxl.load_workbook(sys.argv[1])
ws = wb.worksheets[0]
a, b = int(sys.argv[2]), int(sys.argv[3])
for m in sorted(ws.merged_cells.ranges, key=lambda m: (m.min_row, m.min_col)):
    if m.max_row >= a and m.min_row <= b:
        print(m.coord)
