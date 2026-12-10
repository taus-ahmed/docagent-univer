"""RUN T20 P4: I6 breakdown of a checker JSON.
python tools/t20_p4_i6.py CHECK.json [N]
Prints I6 totals per kind (as_printed / organized), the example classes
(bold on/off, size up/down) and the N worst files."""
import json
import re
import sys
from collections import Counter

j = json.load(open(sys.argv[1], encoding="utf-8"))["files"]
n = int(sys.argv[2]) if len(sys.argv) > 2 else 12
tot, cls, worst = Counter(), Counter(), []
for name, r in j.items():
    x = r.get("I6")
    if not isinstance(x, dict) or not x.get("breaches"):
        continue
    kind = name.rsplit(".", 1)[-1]
    tot[kind] += x["breaches"]
    worst.append((x["breaches"], name))
    for e in x.get("examples", []):
        m = re.search(r" bold (True|False) page (True|False)", e)
        if m:
            cls[(kind, f"bold cell={m.group(1)} page={m.group(2)}")] += 1
            continue
        m = re.search(r" size ([\d.]+) page ([\d.]+)", e)
        if m:
            a, b = float(m.group(1)), float(m.group(2))
            cls[(kind, "size cell>page" if a > b else "size cell<page")] += 1
print("totals", dict(tot))
for k, v in sorted(cls.items()):
    print("examples", k, v)
for b, name in sorted(worst, reverse=True)[:n]:
    print(b, name[:70], j[name]["I6"]["examples"][:2])
