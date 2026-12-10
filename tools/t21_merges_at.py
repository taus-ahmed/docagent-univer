"""RUN T21 P1: print the merged ranges and values of some sheet rows of a workbook.
    python tools\t21_merges_at.py <workbook> <sheet index> <row0-row1>"""
import sys
import openpyxl
sys.stdout.reconfigure(encoding="utf-8")
wb = openpyxl.load_workbook(sys.argv[1])
ws = wb.worksheets[int(sys.argv[2])]
r0, r1 = (int(x) for x in sys.argv[3].split("-"))
for m in ws.merged_cells.ranges:
    if m.min_row <= r1 and m.max_row >= r0:
        print("merge", m.coord, repr(ws.cell(m.min_row, m.min_col).value)[:30])
for row in ws.iter_rows(min_row=r0, max_row=r1):
    for c in row:
        if c.value is not None:
            print(c.coordinate, repr(c.value)[:30])
