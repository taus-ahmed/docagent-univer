r"""RUN T21: every cell of one sheet row as the workbook holds it (blank strings too).

    python tools\t21_row_raw.py WORKBOOK ROW"""
import sys

import openpyxl

sys.stdout.reconfigure(encoding="utf-8")
ws = openpyxl.load_workbook(sys.argv[1]).worksheets[0]
for c in ws[int(sys.argv[2])]:
    print(c.coordinate, repr(c.value), ws.column_dimensions[c.column_letter].width)
print("merged:", [str(m) for m in ws.merged_cells.ranges])
