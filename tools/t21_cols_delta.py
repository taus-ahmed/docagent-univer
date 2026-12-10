"""RUN T21: per workbook present in both folders, the number of used columns
of each document sheet before and after (the ladder: no document wider
without a recorded reason). Prints only the changed ones, then totals.

    backend\\.venv\\Scripts\\python.exe tools\\t21_cols_delta.py BEFORE_DIR AFTER_DIR
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import openpyxl

SKIP = {"Legend", "Layout check", "Provenance"}

ap = argparse.ArgumentParser()
ap.add_argument("before")
ap.add_argument("after")
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")


def widths(p):
    wb = openpyxl.load_workbook(p, read_only=True)
    out = {}
    for ws in wb.worksheets:
        if ws.title in SKIP:
            continue
        m = 0
        for row in ws.iter_rows():
            for c in row:
                if c.value not in (None, ""):
                    m = max(m, c.column)
        out[ws.title] = m
    wb.close()
    return out


wider = narrower = same = 0
for p in sorted(Path(a.after).glob("*.xlsx")):
    q = Path(a.before) / p.name
    if not q.exists():
        continue
    wa, wb_ = widths(q), widths(p)
    for s in sorted(set(wa) | set(wb_)):
        x, y = wa.get(s, 0), wb_.get(s, 0)
        if x == y:
            same += 1
            continue
        if y > x:
            wider += 1
        else:
            narrower += 1
        print(f"{p.name[:60]:60} {s[:25]:25} {x:3} -> {y:3}")
print(f"sheets: wider {wider}, narrower {narrower}, same {same}")
