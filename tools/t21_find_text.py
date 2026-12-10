"""RUN T21 P1: list the cells of a workbook whose text matches a pattern.
    python tools\t21_find_text.py <workbook> <regex>"""
import re
import sys
import openpyxl
sys.stdout.reconfigure(encoding="utf-8")
wb = openpyxl.load_workbook(sys.argv[1])
pat = re.compile(sys.argv[2])
for ws in wb.worksheets:
    for row in ws.iter_rows():
        for c in row:
            if isinstance(c.value, str) and pat.search(c.value):
                print(ws.title, c.coordinate, repr(c.value)[:40])
