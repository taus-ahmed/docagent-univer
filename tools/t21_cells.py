"""RUN T21: print the cell values of rows R1-R2 of a workbook's first sheet.

    backend\\.venv\\Scripts\\python.exe tools\\t21_cells.py BOOK.xlsx R1 R2 [SHEET]"""
import sys

import openpyxl

sys.stdout.reconfigure(encoding="utf-8")
wb = openpyxl.load_workbook(sys.argv[1])
ws = wb[sys.argv[4]] if len(sys.argv) > 4 else wb.worksheets[0]
for r in range(int(sys.argv[2]), int(sys.argv[3]) + 1):
    vals = [f"{c.column_letter}={str(c.value)!r}"[:40] for c in ws[r] if c.value is not None]
    print(r, " | ".join(vals))
