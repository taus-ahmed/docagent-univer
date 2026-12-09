"""Compare two fidelity_check JSON results over the documents present in
BOTH: per invariant and download, before -> after, plus the documents whose
count changed most for the named invariants.

    backend\\.venv\\Scripts\\python.exe tools\\t20_subset_compare.py BEFORE.json AFTER.json [--show I4,I18,I17]
"""
import argparse
import json
import sys
from collections import Counter

ap = argparse.ArgumentParser()
ap.add_argument("before")
ap.add_argument("after")
ap.add_argument("--show", default="I4,I17,I18")
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
B = json.load(open(a.before, encoding="utf-8"))["files"]
A = json.load(open(a.after, encoding="utf-8"))["files"]
keys = sorted(set(A) & set(B))
tot = {"before": Counter(), "after": Counter()}
moves = []
for k in keys:
    kind = k.rsplit(".", 1)[1]
    for side, src in (("before", B), ("after", A)):
        v = src[k]
        if kind == "I17":
            tot[side][("I17", "pair")] += v["breaches"]
        else:
            for inv, r in v.items():
                tot[side][(inv, kind)] += r["breaches"]
    for inv in a.show.split(","):
        b = B[k]["breaches"] if kind == "I17" else B[k].get(inv, {}).get("breaches", 0)
        n = A[k]["breaches"] if kind == "I17" else A[k].get(inv, {}).get("breaches", 0)
        if kind == "I17" and inv != "I17" or kind != "I17" and inv == "I17":
            continue
        if b != n:
            moves.append((n - b, inv, k, b, n))
print(f"documents x downloads in both: {len(keys)}")
for key in sorted(set(tot["before"]) | set(tot["after"]), key=lambda t: (int(t[0][1:]), t[1])):
    b, n = tot["before"][key], tot["after"][key]
    print(f"{key[0]:>4} {key[1]:<11} {b:>6} -> {n:<6}{'' if b == n else (' +' if n > b else ' ') + str(n - b)}")
moves.sort()
print("biggest drops:", [(m[1], m[2][:40], m[3], m[4]) for m in moves[:6]])
print("rises:", [(m[1], m[2][:40], m[3], m[4]) for m in moves if m[0] > 0][:10])
