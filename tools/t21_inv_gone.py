"""RUN T21: the examples of one invariant that a checker run BEFORE reports
and AFTER does not (a checker correction's removed reports, for sampling).

    backend\\.venv\\Scripts\\python.exe tools\\t21_inv_gone.py BEFORE.json AFTER.json INV
"""
import json
import sys

sys.stdout.reconfigure(encoding="utf-8")
b = json.load(open(sys.argv[1], encoding="utf-8"))["files"]
a = json.load(open(sys.argv[2], encoding="utf-8"))["files"]
inv = sys.argv[3]
n = 0
for k, res in sorted(b.items()):
    before = set((res or {}).get(inv, {}).get("examples") or []) if isinstance(res, dict) else set()
    after = set(((a.get(k) or {}).get(inv) or {}).get("examples") or [])
    for ex in sorted(before - after):
        n += 1
        print(f"{k[:50]:50} {ex}")
print("gone:", n)
