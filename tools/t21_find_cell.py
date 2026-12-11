"""RUN T21: print the rows (values only) of a workbook's first sheet whose
cells match REGEX, with N rows of context above and below.

    backend\\.venv\\Scripts\\python.exe tools\\t21_find_cell.py BOOK.xlsx REGEX [N]"""
import re
import sys

import openpyxl

sys.stdout.reconfigure(encoding="utf-8")
ws = openpyxl.load_workbook(sys.argv[1]).worksheets[0]
pat, n = re.compile(sys.argv[2]), int(sys.argv[3]) if len(sys.argv) > 3 else 0
hits = [r for r in range(1, ws.max_row + 1) if any(pat.search(str(c.value)) for c in ws[r] if c.value is not None)]
show = sorted({x for r in hits for x in range(max(1, r - n), r + n + 1)})
for r in show[:40]:
    print(r, " | ".join(f"{c.column_letter}={str(c.value)!r}"[:36] for c in ws[r] if c.value is not None))
