r"""RUN T21 7B (run 82): print the cells of a workbook's first sheet whose
row holds a match, row by row (at most 40 lines).

    python tools\t21_cells_find.py WORKBOOK REGEX [ROWS_AROUND]
"""
import re
import sys

import openpyxl

sys.stdout.reconfigure(encoding="utf-8")
wb = openpyxl.load_workbook(sys.argv[1], read_only=True)
ws = wb.worksheets[0]
rx = re.compile(sys.argv[2])
around = int(sys.argv[3]) if len(sys.argv) > 3 else 0
rows = [[(c.coordinate, c.value) for c in r if c.value not in (None, "")]
        for r in ws.iter_rows()]
hit = {i for i, r in enumerate(rows) if any(rx.search(str(v)) for _c, v in r)}
show = sorted({j for i in hit for j in range(i - around, i + around + 1) if 0 <= j < len(rows)})
for n, j in enumerate(show):
    if n >= 40:
        break
    print(j + 1, " ; ".join(f"{c}={str(v)[:30]}" for c, v in rows[j]))
