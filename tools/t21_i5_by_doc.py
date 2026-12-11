r"""RUN T21 P1: breaches of a --dump-all JSON (t21_i5_sample.py) counted per
document and by form (moved = a cell off its line's row; order = a column
printed left of the one before it, on the same line / on the next line).

    python tools\t21_i5_by_doc.py DUMP.json [--top 14] [--doc prefix --kind as_printed]
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict

ap = argparse.ArgumentParser()
ap.add_argument("dump")
ap.add_argument("--top", type=int, default=14)
ap.add_argument("--doc", default="")
ap.add_argument("--kind", default="as_printed")
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
with open(a.dump, encoding="utf-8") as f:
    d = json.load(f)


def form(e: str) -> str:
    return "moved" if "its line is on" in e else "next" if "on the next line" in e else "order"


if a.doc:
    for name, _src, _wb, e in d[a.kind]:
        if name.startswith(a.doc):
            print(e.split("!")[-1] if "!" in e else e[e.find(" row "):])
else:
    for kind, rows in d.items():
        per = defaultdict(Counter)
        for name, _src, _wb, e in rows:
            per[name][form(e)] += 1
        tot = Counter(form(r[3]) for r in rows)
        print(f"{kind}: {len(rows)} in {len(per)} documents, {dict(tot)}")
        for name, c in sorted(per.items(), key=lambda q: -sum(q[1].values()))[:a.top]:
            print(f"  {sum(c.values()):4} {name[:52]:52} {dict(c)}")
