r"""RUN T21 7B (run 102): one-off - the Layout check rows of a workbook whose
text holds any of the given pieces.

    backend\.venv\Scripts\python.exe tools\t21_r102_layout_check.py BOOK.xlsx TEXT [TEXT ...]
"""
import sys

import openpyxl

sys.stdout.reconfigure(encoding="utf-8")
wb = openpyxl.load_workbook(sys.argv[1])
for ws in wb.worksheets:
    if "layout" not in ws.title.lower():
        continue
    for row in ws.iter_rows(values_only=True):
        t = " | ".join(str(v) for v in row if v is not None)
        if any(p in t for p in sys.argv[2:]):
            print(ws.title, ":", t[:220])
