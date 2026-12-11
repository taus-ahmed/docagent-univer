"""RUN T21: the rows round every cell matching a pattern, of a built workbook.

    backend\\.venv\\Scripts\\python.exe tools\\t21_find_cells.py WORKBOOK PATTERN [ROUND]"""
import re
import sys

import openpyxl

sys.stdout.reconfigure(encoding="utf-8")
pat, near = re.compile(sys.argv[2], re.I), int(sys.argv[3]) if len(sys.argv) > 3 else 1
for ws in openpyxl.load_workbook(sys.argv[1]).worksheets:
    rows = sorted({r + d for r in range(1, ws.max_row + 1) if any(pat.search(str(c.value or "")) for c in ws[r])
                   for d in range(-near, near + 1)})
    for r in rows[:30]:
        if 0 < r <= ws.max_row:
            print(ws.title[:14], r, " ¦ ".join(f"{c.column_letter}:{str(c.value)[:70]}" for c in ws[r] if c.value is not None))
