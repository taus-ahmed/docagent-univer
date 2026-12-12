"""RUN T21 Phase 3: print the full value of the named cells of a workbook's
first sheet (or every cell of a sheet holding a separator with --joined).

    backend\.venv\Scripts\python.exe tools\t21_cell_full.py BOOK.xlsx A3 B5 ...
    backend\.venv\Scripts\python.exe tools\t21_cell_full.py BOOK.xlsx --joined"""
import re
import sys

import openpyxl

sys.stdout.reconfigure(encoding="utf-8")
wb = openpyxl.load_workbook(sys.argv[1])
if sys.argv[2] == "--joined":
    sep = re.compile(r"\s[|•·]\s")
    for ws in wb.worksheets:
        for row in ws.iter_rows():
            for c in row:
                if isinstance(c.value, str) and sep.search(c.value):
                    print(f"{ws.title}!{c.coordinate} {c.value!r}"[:200])
else:
    ws = wb.worksheets[0]
    for ref in sys.argv[2:]:
        print(ref, repr(ws[ref].value))
