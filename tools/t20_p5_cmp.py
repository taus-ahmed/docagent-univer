"""RUN T20 P5: per-file breach changes between two checker JSONs for some invariants.

usage: python tools/t20_p5_cmp.py OLD.json NEW.json I18 [I4 ...]
"""
import json
import sys

old = json.load(open(sys.argv[1], encoding="utf-8"))["files"]
new = json.load(open(sys.argv[2], encoding="utf-8"))["files"]
for inv in sys.argv[3:]:
    rows = []
    for f in sorted(set(old) | set(new)):
        a = (old.get(f, {}).get(inv) or {}).get("breaches", 0)
        b = (new.get(f, {}).get(inv) or {}).get("breaches", 0)
        if a != b:
            rows.append((b - a, f, a, b, ((new.get(f, {}).get(inv) or {}).get("examples") or [""])[0]))
    rows.sort(reverse=True)
    print(f"== {inv}: {len(rows)} files changed, net {sum(r[0] for r in rows):+d}")
    for d, f, a, b, ex in rows[:8]:
        print(f"  {a:4d} -> {b:4d}  {f[:55]}  {ex[-70:]}")
