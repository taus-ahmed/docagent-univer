"""RUN T20 P2: I5 breaches of a checker JSON by kind and document (counts only).

    backend\\.venv\\Scripts\\python.exe tools\\t20_i5_breakdown.py docs\\t20_check\\p1c_dev.json [--top 15]
"""
import argparse
import json
import re
from collections import Counter
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("json")
ap.add_argument("--top", type=int, default=15)
ap.add_argument("--inv", default="I5")
a = ap.parse_args()
d = json.loads(Path(a.json).read_text(encoding="utf-8"))
for kind in ("as_printed", "organized"):
    per_doc, kinds, offs = Counter(), Counter(), Counter()
    ex = {}
    for key, inv in d["files"].items():
        if not key.endswith("." + kind):
            continue
        b = inv.get(a.inv, {})
        n = b.get("breaches", 0)
        if not n:
            continue
        per_doc[key[: -len(kind) - 1]] += n
        ex[key] = b.get("examples", [])[:3]
        for e in b.get("examples", []):
            if "printed left of column" in e:
                kinds["order"] += 1
            else:
                m = re.search(r"row (\d+), its line is on row (\d+)", e)
                if m:
                    offs[int(m[1]) - int(m[2])] += 1
                    kinds["row"] += 1
    print(f"== {kind}: total {sum(per_doc.values())} in {len(per_doc)} docs; examples by kind {dict(kinds)}")
    print("   row offset (cell row - line row) in examples:", dict(sorted(offs.items())))
    for k, n in per_doc.most_common(a.top):
        print(f"  {n:4d}  {k[:60]}  | {'; '.join(x[-60:] for x in ex.get(k + '.' + kind, [])[:2])}")
