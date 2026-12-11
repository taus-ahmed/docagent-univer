"""RUN T21: print a few rows of a workbook's first sheet, cell by cell
(short, for gate-honesty sampling).

    backend\\.venv\\Scripts\\python.exe tools\\t21_rows.py BOOK.xlsx FIRST LAST [--sheet NAME]
"""
import sys

from openpyxl import load_workbook

sys.stdout.reconfigure(encoding="utf-8")
path, a, b = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
wb = load_workbook(path, read_only=True)
ws = wb[sys.argv[sys.argv.index("--sheet") + 1]] if "--sheet" in sys.argv else wb.worksheets[0]
for r, row in enumerate(ws.iter_rows(min_row=a, max_row=min(b, a + 39), values_only=True), start=a):
    cells = [f"{chr(65 + i) if i < 26 else i}={str(v)[:28]!r}" for i, v in enumerate(row) if v not in (None, "")]
    print(r, " ".join(cells))
