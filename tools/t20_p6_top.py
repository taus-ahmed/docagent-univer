"""RUN T20 P6: totals of chosen invariants and the files with the most
breaches of one, from a checker json.

    python tools/t20_p6_top.py docs/t20_check/p6_dev.json I7 [n]
"""
import json
import sys
from collections import Counter

d = json.load(open(sys.argv[1], encoding="utf-8"))
inv = sys.argv[2]
n = int(sys.argv[3]) if len(sys.argv) > 3 else 8
for kind, t in d["totals"].items():
    print(kind, " ".join(f"{i}={t.get(i, 0)}" for i in ("I1", "I3", "I7", "I9", "I10", "I19")))
c = Counter()
for k, v in d["files"].items():
    if isinstance(v, dict) and isinstance(v.get(inv), dict) and v[inv].get("breaches"):
        c[k] = v[inv]["breaches"]
for k, m in c.most_common(n):
    print(m, k, "|", "; ".join(d["files"][k][inv]["examples"][:3])[:200])
