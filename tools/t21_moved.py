"""RUN T21: the rows of one workbook whose cells stand in other columns in a
second build, side by side (heading relations, not absolute columns).

    backend\\.venv\\Scripts\\python.exe tools\\t21_moved.py BEFORE.xlsx AFTER.xlsx [--rows 30-40] [--max 14]

Without --rows: the rows where two cells that shared a column with the row
above no longer do, or the reverse (the column a fold kept apart)."""
from __future__ import annotations

import argparse
import sys

import openpyxl
from openpyxl.utils import get_column_letter as L

ap = argparse.ArgumentParser()
ap.add_argument("before")
ap.add_argument("after")
ap.add_argument("--rows", default="")
ap.add_argument("--max", type=int, default=14)
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")


def load(p):
    ws = openpyxl.load_workbook(p).worksheets[0]
    merged = {(m.min_row, m.min_col): m.max_col for m in ws.merged_cells.ranges}
    return {r[0].row: [(c.column, merged.get((c.row, c.column), c.column), c.value) for c in r
                       if c.value is not None] for r in ws.iter_rows()}


def line(cs):
    return " ; ".join(f"{L(a_)}{'' if a_ == b else ':' + L(b)}={str(v)[:16]}" for a_, b, v in cs)


A, B = load(a.before), load(a.after)
if a.rows:
    lo, hi = (int(x) for x in a.rows.split("-"))
    rows = range(lo, hi + 1)
else:
    # pairs of rows (r above, q below) within 12 rows whose column sharing changed
    def share(S, r, q):
        return [(i, j) for i, (c, e, _v) in enumerate(S.get(r, [])) for j, (d, _f, _w) in enumerate(S.get(q, []))
                if c <= d <= e]
    rows = [q for q in sorted(A) if any(
        len(A.get(r, [])) == len(B.get(r, [])) and share(A, r, q) != share(B, r, q)
        for r in range(max(1, q - 12), q))][: a.max]
for r in rows:
    if A.get(r) or B.get(r):
        print(f"{r} - {line(A.get(r, []))[:230]}\n{' ' * len(str(r))} + {line(B.get(r, []))[:230]}")
