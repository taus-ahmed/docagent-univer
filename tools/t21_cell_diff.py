r"""RUN T21 7B (run 82): the cells that differ between two workbooks' first
sheets (at most 40 lines).

    python tools\t21_cell_diff.py BEFORE.xlsx AFTER.xlsx
"""
import sys

import openpyxl

sys.stdout.reconfigure(encoding="utf-8")


def cells(p):
    ws = openpyxl.load_workbook(p, read_only=True).worksheets[0]
    return {c.coordinate: c.value for r in ws.iter_rows() for c in r if c.value not in (None, "")}


a, b = cells(sys.argv[1]), cells(sys.argv[2])
keys = sorted(set(a) | set(b), key=lambda k: (int("".join(ch for ch in k if ch.isdigit())), k))
n = 0
for k in keys:
    if a.get(k) != b.get(k):
        print(f"{k}: {str(a.get(k))[:45]!r} -> {str(b.get(k))[:45]!r}")
        n += 1
        if n >= 40:
            break
print("differing cells:", sum(1 for k in keys if a.get(k) != b.get(k)))
