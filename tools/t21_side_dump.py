"""RUN T21 Phase 3: the first sheet of two workbooks side by side, rows that
differ only (row: A=.. B=..), at most --max rows.

    backend\\.venv\\Scripts\\python.exe tools\\t21_side_dump.py BEFORE.xlsx AFTER.xlsx [--max 40] [--all]"""
import sys

import openpyxl

sys.stdout.reconfigure(encoding="utf-8")
args = [a for a in sys.argv[1:] if not a.startswith("--")]
mx = int(sys.argv[sys.argv.index("--max") + 1]) if "--max" in sys.argv else 40
show_all = "--all" in sys.argv


def rows(p):
    ws = openpyxl.load_workbook(p).worksheets[0]
    out = {}
    for row in ws.iter_rows():
        cells = [f"{c.column_letter}={str(c.value)[:40]}" for c in row if c.value not in (None, "")]
        if cells:
            out[row[0].row] = " ".join(cells)
    return out


a, b = rows(args[0]), rows(args[1])
n = 0
for r in sorted(set(a) | set(b)):
    if show_all or a.get(r) != b.get(r):
        print(f"{r:>3} - {a.get(r, '')}")
        if a.get(r) != b.get(r):
            print(f"{r:>3} + {b.get(r, '')}")
        n += 1
        if n >= mx:
            break
