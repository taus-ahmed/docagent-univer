r"""RUN T21 7B (run 99): print the non-empty cells of rows R0..R1 of a workbook's
first sheet (or of the rows around the first cell matching TEXT).

    backend\.venv\Scripts\python.exe tools\t21_r99_rows.py BOOK.xlsx R0 R1
    backend\.venv\Scripts\python.exe tools\t21_r99_rows.py BOOK.xlsx --find TEXT [SPAN]
"""
import sys

import openpyxl

sys.stdout.reconfigure(encoding="utf-8")
ws = openpyxl.load_workbook(sys.argv[1]).worksheets[0]
if sys.argv[2] == "--find":
    span = int(sys.argv[4]) if len(sys.argv) > 4 else 4
    hit = next(c.row for r in ws.iter_rows() for c in r
               if c.value is not None and sys.argv[3] in str(c.value))
    r0, r1 = hit - span, hit + span
else:
    r0, r1 = int(sys.argv[2]), int(sys.argv[3])
for r in range(max(1, r0), r1 + 1):
    cells = [f"{c.coordinate}={c.value!r}" for c in ws[r] if c.value not in (None, "")]
    print(r, " | ".join(cells)[:300])
