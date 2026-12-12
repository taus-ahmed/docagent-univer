r"""RUN T21 7B (run 104): one-off - every cell (any sheet) whose text matches REGEX.
    backend\.venv\Scripts\python.exe tools\t21_r104_find.py BOOK.xlsx REGEX
"""
import re
import sys

import openpyxl

sys.stdout.reconfigure(encoding="utf-8")
wb = openpyxl.load_workbook(sys.argv[1])
for ws in wb.worksheets:
    for r in ws.iter_rows():
        for c in r:
            if c.value is not None and re.search(sys.argv[2], str(c.value)):
                print(f"{ws.title[:20]} {c.coordinate} {str(c.value)[:110]!r}")
