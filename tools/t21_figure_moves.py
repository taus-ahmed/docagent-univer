"""RUN T21 P2: the figures that stand in another sheet column than before, to be
read by eye: per workbook the label on the figure's row, the figure, the old and
the new column, and the nearest texts over it in each.

    backend\\.venv\\Scripts\\python.exe tools\\t21_figure_moves.py BEFORE_DIR AFTER_DIR [--match REGEX] [--per 4]

Rows are matched by their own texts in order, so a row that moved up or down is
still compared with itself. Columns are compared by their rank among the used
columns of the sheet: a dropped empty column is not a move."""
from __future__ import annotations

import argparse
import re
import sys
from collections import defaultdict
from pathlib import Path

import openpyxl

ap = argparse.ArgumentParser()
ap.add_argument("before")
ap.add_argument("after")
ap.add_argument("--match", default="")
ap.add_argument("--per", type=int, default=4)
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
NOT_DOCS = ("Layout check", "Legend", "All documents")


def rows_of(path):
    ws = next(w for w in openpyxl.load_workbook(path).worksheets if w.title not in NOT_DOCS)
    rows = [[c for c in r if c.value is not None] for r in ws.iter_rows()]
    return ws, [r for r in rows if r]


def over(ws, cell):
    for r in range(cell.row - 1, max(0, cell.row - 25), -1):
        v = ws.cell(r, cell.column).value
        if isinstance(v, str):
            return v[:14].replace("\n", "/")
    return "-"


docs = 0
for p in sorted(Path(a.after).glob("*.xlsx")):
    q = Path(a.before) / p.name
    if not q.exists() or not re.search(a.match, p.name):
        continue
    (w1, before), (w2, after) = rows_of(q), rows_of(p)
    at = defaultdict(list)
    for r in before:
        at[tuple(str(c.value) for c in r)].append(r)
    out = []
    for r in after:
        old = at.get(tuple(str(c.value) for c in r))
        if not old:
            continue
        for c1, c2 in zip(old.pop(0), r):
            if isinstance(c2.value, (int, float)) and c1.column != c2.column:
                out.append(f"    {str(r[0].value)[:24]!r} {c2.value}: {c1.coordinate} under {over(w1, c1)!r}"
                           f" -> {c2.coordinate} under {over(w2, c2)!r}")
    if out:
        docs += 1
        print(p.name[:70], len(out))
        print("\n".join(out[:a.per]))
print("workbooks with a moved figure:", docs)
