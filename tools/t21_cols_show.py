"""RUN T21 P1: print the non-empty cells of some sheet columns (1-based).
    python tools\t21_cols_show.py <workbook> <sheet index> <col0-col1>"""
import sys
import openpyxl
sys.stdout.reconfigure(encoding="utf-8")
wb = openpyxl.load_workbook(sys.argv[1])
ws = wb.worksheets[int(sys.argv[2])]
c0, c1 = (int(x) for x in sys.argv[3].split("-"))
for row in ws.iter_rows(min_col=c0, max_col=c1):
    for c in row:
        if c.value is not None:
            print(c.coordinate, repr(c.value)[:40])
