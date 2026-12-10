r"""RUN T21: cells whose text changed between two builds of one download.

    python tools\t21_text_delta.py BEFORE AFTER --kind regular [--show 15]

A change of white space only (a line break that became a space) is counted
apart; everything else - a cell gained, lost or reworded - is listed."""
from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

import openpyxl

ap = argparse.ArgumentParser()
ap.add_argument("before")
ap.add_argument("after")
ap.add_argument("--kind", default="regular")
ap.add_argument("--show", type=int, default=15)
ap.add_argument("--cut", type=int, default=110)
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")


def cells(p):
    out = Counter()
    for ws in openpyxl.load_workbook(p).worksheets:
        for row in ws.iter_rows():
            for c in row:
                if c.value is not None:
                    out[(ws.title, c.value if isinstance(c.value, str) else repr(c.value))] += 1
    return out


same = space = docs = shown = lost_n = new_n = 0
breaks = []
for q in sorted(Path(a.after).glob(f"*.{a.kind}.xlsx")):
    p = Path(a.before) / q.name
    if not p.exists():
        print("NOT IN BEFORE", p.name)
        continue
    x, y = cells(p), cells(q)
    if x == y:
        same += 1
        continue
    docs += 1
    lost, new = list((x - y).elements()), list((y - x).elements())
    flat = Counter((s, " ".join(t.split())) for s, t in new)
    for s, t in list(lost):
        k = (s, " ".join(t.split()))
        if flat[k]:
            flat[k] -= 1
            space += 1
            lost.remove((s, t))
            breaks.append((p.name[:30], t))
            new.remove(next(n for n in new if n[0] == s and " ".join(n[1].split()) == k[1]))
    lost_n += len(lost)
    new_n += len(new)
    for tag, items in (("-", lost), ("+", new)):
        for s, t in items:
            if shown < a.show:
                shown += 1
                print(f"{p.name[:30]} [{s[:14]}] {tag} {t[:a.cut]!r}")
print(f"{same} workbooks equal, {docs} changed: {space} cells differ in white space only, "
      f"{lost_n} lost, {new_n} new")
step = max(1, len(breaks) // a.show)
for n, t in breaks[::step][:a.show]:
    print("  ws", n, repr(t[:a.cut]))
