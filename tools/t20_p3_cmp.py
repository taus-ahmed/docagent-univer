"""RUN T20 P3: per-invariant totals of a checker JSON against a baseline
JSON over the files both hold.  python tools/t20_p3_cmp.py BASE.json NEW.json [INV]"""
import json
import sys

a = json.load(open(sys.argv[1], encoding="utf-8"))["files"]
b = json.load(open(sys.argv[2], encoding="utf-8"))["files"]
show = sys.argv[3] if len(sys.argv) > 3 else ""
tot = {}
for n, r in b.items():
    if n not in a:
        continue
    for inv, x in r.items():
        if not isinstance(x, dict):
            continue
        o = a[n].get(inv, {})
        o = o.get("breaches", 0) if isinstance(o, dict) else 0
        m = x.get("breaches", 0)
        t = tot.setdefault((inv, n.rsplit(".", 1)[-1]), [0, 0])
        t[0] += o
        t[1] += m
        if show == inv and m:
            print(n[:40], m, x.get("examples", [])[:4])
for k in sorted(tot):
    if tot[k][0] != tot[k][1]:
        print(k, tot[k][0], "->", tot[k][1])
