r"""RUN T21 P1: each "its line is on row N" breach of a --dump-all JSON in two
lines: the cell with every printed place of its text (page, x, centre y), and
the home row's cells printed within a line height of one of those places.

    python tools\t21_i5_why.py DUMP.json --kind as_printed [--skip boa] [--doc prefix] [--per-doc 3]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fidelity_check as F  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("dump")
ap.add_argument("--kind", default="as_printed")
ap.add_argument("--skip", default="")
ap.add_argument("--doc", default="")
ap.add_argument("--per-doc", type=int, default=3)
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
F.boot()
import fidelity_invariants as FI  # noqa: E402
import openpyxl  # noqa: E402

with open(a.dump, encoding="utf-8") as f:
    d = json.load(f)
seen, cache = Counter(), {}


def txt(c):
    return c.value if isinstance(c.value, str) else FI.display(c.value, c.number_format)


def places(lines, t):
    out = []
    for pg, ln in lines:
        if FI.norm(t) and FI.norm(t) in ln["compact"]:
            b = FI.text_box(ln, t)
            out.append((pg, round(b[0]), round(b[1], 1)) if b else (pg, "twice", round(ln["top"], 1)))
    return out


for name, src, wbp, e in d[a.kind]:
    if not name.startswith(a.doc) or (a.skip and name.startswith(tuple(a.skip.split(",")))):
        continue
    if "its line is on" not in e:
        if seen[name] < a.per_doc:
            seen[name] += 1
            print(f"{name[:30]} {e[e.find(' row '):]}")
        continue
    if seen[name] >= a.per_doc:
        continue
    seen[name] += 1
    if wbp not in cache:
        cache.clear()
        lines = [(p["page"], ln) for p in F.pages_of(Path(src)) for ln in FI.page_lines(
            [w for w in p.get("words") or [] if str(w.get("text") or "").strip()], bounded=True)]
        cache[wbp] = (lines, FI.doc_sheets(openpyxl.load_workbook(wbp))[0])
    lines, ws = cache[wbp]
    m = re.search(r"!([A-Z]+\d+) row \d+, its line is on row (\d+)", e)
    c, home = ws[m.group(1)], int(m.group(2))
    ps = places(lines, txt(c))
    print(f"{name[:30]} {m.group(1)} {txt(c)[:30]!r} at {ps[:3]}{'...' if len(ps) > 3 else ''}")
    mates = []
    for o in ws[home]:
        if o.value in (None, ""):
            continue
        q = [x for x in places(lines, txt(o)) if any(x[0] == y[0] and abs(x[2] - y[2]) < 12 for y in ps)]
        if q:
            mates.append(f"{o.coordinate} {txt(o)[:18]!r}@{q[0]}")
    print("      home: " + "; ".join(mates[:4]))
