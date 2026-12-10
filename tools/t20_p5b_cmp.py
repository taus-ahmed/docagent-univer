"""RUN T20 P5 attempt 2: invariants of the files in NEW.json against the same
files in OLD.json (totals over the shared files; files where any got worse).

usage: python tools/t20_p5b_cmp.py OLD.json NEW.json
"""
import json
import sys
from collections import Counter

old = json.load(open(sys.argv[1], encoding="utf-8"))["files"]
new = json.load(open(sys.argv[2], encoding="utf-8"))["files"]
shared = [f for f in new if f in old]
to, tn = Counter(), Counter()
worse = []
for f in shared:
    for inv, v in new[f].items():
        if not isinstance(v, dict) or "breaches" not in v:
            continue
        a = (old[f].get(inv) or {}).get("breaches", 0)
        b = v["breaches"]
        kind = f.rsplit(".", 1)[-1]
        to[(kind, inv)] += a
        tn[(kind, inv)] += b
        if b > a:
            worse.append(f"{f} {inv} {a}->{b}")
print("shared files:", len(shared))
for k in sorted(set(to) | set(tn), key=lambda k: (k[0], int(k[1][1:]))):
    if to[k] or tn[k]:
        print(f"  {k[0]:10s} {k[1]:4s} {to[k]:5d} -> {tn[k]:5d}")
print("worse:", len(worse))
for w in worse[:20]:
    print("  ", w)
