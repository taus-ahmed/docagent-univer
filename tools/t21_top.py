r"""RUN T21: the documents holding one invariant's breaches, largest first, with
their first examples (a checker --json report).

    python tools\t21_top.py REPORT.json I5 [--kind organized] [--top 12] [--n 3]
"""
import argparse
import json
import sys
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("report")
ap.add_argument("inv")
ap.add_argument("--kind", default="")
ap.add_argument("--top", type=int, default=12)
ap.add_argument("--n", type=int, default=3)
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
files = json.loads(Path(a.report).read_text(encoding="utf-8"))["files"]
rows = []
for name, res in files.items():
    r = res.get(a.inv) or {}
    if r.get("breaches") and (not a.kind or name.endswith(a.kind)):
        rows.append((r["breaches"], name, r.get("examples") or []))
rows.sort(key=lambda r: (-r[0], r[1]))
print(sum(r[0] for r in rows), "breaches in", len(rows), "workbooks")
for n, name, ex in rows[:a.top]:
    print(n, name[:50], "|", "; ".join(str(e)[-60:] for e in ex[:a.n]))
