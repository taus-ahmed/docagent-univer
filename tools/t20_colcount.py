"""RUN T20: used columns and merged-figure ranges per sheet, two folders of
the same workbooks (before / after). Prints the counts and every document
whose column count changed.

    backend\\.venv\\Scripts\\python.exe tools\\t20_colcount.py BEFORE_DIR AFTER_DIR [--glob *.as_printed.xlsx]"""
from __future__ import annotations

import argparse
import datetime as dt
import sys
from pathlib import Path


def stats(p: Path):
    import openpyxl
    wb = openpyxl.load_workbook(p)
    cols, mfig = 0, 0
    for ws in wb.worksheets:
        if ws.title in ("Legend", "Layout check"):
            continue
        cols += ws.max_column if ws.max_row > 1 or ws.max_column > 1 else 0
        for m in ws.merged_cells.ranges:
            v = ws.cell(m.min_row, m.min_col).value
            if isinstance(v, (int, float, dt.date)) and not isinstance(v, bool):
                mfig += 1
    return cols, mfig


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("before")
    ap.add_argument("after")
    ap.add_argument("--glob", default="*.as_printed.xlsx")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    more, fewer, same = [], [], 0
    tb = ta = mb = ma = 0
    for pa in sorted(Path(a.after).glob(a.glob)):
        pb = Path(a.before) / pa.name
        if not pb.exists():
            continue
        (cb, fb), (ca, fa) = stats(pb), stats(pa)
        tb, ta, mb, ma = tb + cb, ta + ca, mb + fb, ma + fa
        if ca > cb:
            more.append((pa.name, cb, ca))
        elif ca < cb:
            fewer.append((pa.name, cb, ca))
        else:
            same += 1
    print(f"documents {len(more) + len(fewer) + same}: fewer cols {len(fewer)}, same {same}, MORE {len(more)}")
    print(f"total columns {tb} -> {ta}; merged figures {mb} -> {ma}")
    for n, b, c in more:
        print(f"  MORE  {n}: {b} -> {c}")
    for n, b, c in fewer:
        print(f"  fewer {n}: {b} -> {c}")


if __name__ == "__main__":
    main()
