r"""RUN T21 7B (owner addition 2): how many sheet columns could STACKING one
printed line buy? For every row of an As Printed sheet: the columns that only
that row uses (no other row has a cell anchored there). Stacking that line's
facts in rows of their own (label / value, two columns) frees at most those
columns. A row whose own columns are all shared buys nothing.

    python tools\t21_stack_gain.py DIR [--match TEXT] [--top 4]
"""
import argparse
import sys
from collections import defaultdict
from pathlib import Path

import openpyxl

sys.stdout.reconfigure(encoding="utf-8")
ap = argparse.ArgumentParser()
ap.add_argument("dir")
ap.add_argument("--match", default="")
ap.add_argument("--top", type=int, default=4)
a = ap.parse_args()

tot_cols = tot_free = 0
for wb_path in sorted(Path(a.dir).glob("*.as_printed.xlsx")):
    if a.match and a.match not in wb_path.name:
        continue
    ws = openpyxl.load_workbook(wb_path).worksheets[0]
    rows_of = defaultdict(set)
    cols_of = defaultdict(set)
    for row in ws.iter_rows():
        for c in row:
            if c.value not in (None, ""):
                rows_of[c.column].add(c.row)
                cols_of[c.row].add(c.column)
    ncols = len(rows_of)
    gains = []
    for r, cols in cols_of.items():
        own = [c for c in cols if rows_of[c] == {r}]
        # stacking keeps two columns (label, value) for this line's facts
        free = max(0, len(own) - max(0, 2 - (len(cols) - len(own))))
        if free:
            first = next(str(ws.cell(r, c).value)[:24] for c in sorted(cols))
            gains.append((free, r, len(cols), first))
    best = sum(g[0] for g in gains)
    tot_cols += ncols
    tot_free += best
    gains.sort(reverse=True)
    show = "; ".join(f"r{r} ({n} cells, frees {f}) {t!r}" for f, r, n, t in gains[:a.top])
    print(f"{wb_path.name.split('.')[0][:40]:40s} cols {ncols:3d} stack-all-frees<= {best:2d}  {show}")
print("columns", tot_cols, "upper bound freed by stacking single-use lines", tot_free)
