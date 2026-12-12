r"""RUN T21 7B (run 85): print every cell, in every sheet of a workbook,
whose text matches a regex (sheet, coordinate, first 90 characters).

    python tools\t21_sheet_grep.py WORKBOOK REGEX
"""
import re
import sys

import openpyxl

sys.stdout.reconfigure(encoding="utf-8")
wb = openpyxl.load_workbook(sys.argv[1], read_only=True)
rx = re.compile(sys.argv[2])
n = 0
for ws in wb.worksheets:
    for r in ws.iter_rows():
        for c in r:
            if c.value is not None and rx.search(str(c.value)):
                n += 1
                if n <= 40:
                    print(ws.title, c.coordinate, repr(str(c.value)[:90]))
print("matches", n)
