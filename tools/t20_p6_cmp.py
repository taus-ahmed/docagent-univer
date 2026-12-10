"""RUN T20 P6: compare per-file invariant counts of two checker json files
(on the files both hold). Prints differing files and totals."""
import json
import sys
from collections import Counter

a = json.load(open(sys.argv[1], encoding="utf-8"))["files"]
b = json.load(open(sys.argv[2], encoding="utf-8"))["files"]
common = sorted(set(a) & set(b))
ta, tb, diff = Counter(), Counter(), 0
for k in common:
    for i, r in b[k].items():
        if not isinstance(r, dict) or "breaches" not in r:
            continue
        x = (a[k].get(i) or {}).get("breaches", 0)
        ta[i] += x
        tb[i] += r["breaches"]
        if x != r["breaches"]:
            diff += 1
            if diff <= 15:
                print(f"{k} {i}: {x} -> {r['breaches']}")
print(f"files {len(common)}, differing (file, invariant) {diff}")
for i in sorted(set(ta) | set(tb), key=lambda s: int(s[1:])):
    if ta[i] != tb[i]:
        print(f"  {i}: {ta[i]} -> {tb[i]}")
