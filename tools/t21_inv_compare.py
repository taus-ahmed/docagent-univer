"""RUN T21: invariant totals of a partial check against earlier checks of the
same documents - per file key of AFTER, the first BEFORE json holding it.

    backend\\.venv\\Scripts\\python.exe tools\\t21_inv_compare.py AFTER.json BEFORE.json [BEFORE.json ...] [--show I2,I19]"""
import json
import sys
from collections import Counter

args = [a for a in sys.argv[1:] if not a.startswith("--show")]
show = next((a.split("=", 1)[1].split(",") for a in sys.argv[1:] if a.startswith("--show=")), [])
after = json.load(open(args[0], encoding="utf-8"))["files"]
befores = [json.load(open(b, encoding="utf-8"))["files"] for b in args[1:]]
tot = {k: (Counter(), Counter()) for k in ("as_printed", "organized")}
missing = 0
for key, res in after.items():
    kind = key.rsplit(".", 1)[1]
    if kind not in tot:
        continue
    old = next((b[key] for b in befores if key in b), None)
    if old is None:
        missing += 1
        continue
    for inv, r in res.items():
        a, b = r["breaches"], old.get(inv, {}).get("breaches", 0)
        tot[kind][0][inv] += b
        tot[kind][1][inv] += a
        if inv in show and a != b:
            print(f"  {key[:60]:60} {inv} {b} -> {a}  {'; '.join(r['examples'][:2])[:150]}")
print("invariant | AP before -> after | Org before -> after")
for inv in sorted(set(tot["as_printed"][0]) | set(tot["as_printed"][1]) | set(tot["organized"][1]),
                  key=lambda s: int(s[1:]) if s[1:].isdigit() else 99):
    ap, org = tot["as_printed"], tot["organized"]
    if ap[0][inv] or ap[1][inv] or org[0][inv] or org[1][inv]:
        print(f"{inv} | {ap[0][inv]} -> {ap[1][inv]} | {org[0][inv]} -> {org[1][inv]}")
print(missing, "file keys with no earlier check")
