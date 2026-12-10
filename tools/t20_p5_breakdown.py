"""RUN T20 Phase 5: breaches of I2/I3/I15 per kind, top files and example classes.

usage: python tools/t20_p5_breakdown.py docs/t20_check/p4_dev.json [I2 I3 I15]
"""
import json
import re
import sys
from collections import Counter

path = sys.argv[1]
invs = sys.argv[2:] or ["I2", "I3", "I15"]
d = json.load(open(path, encoding="utf-8"))
for inv in invs:
    for kind in ("as_printed", "organized"):
        rows = [(f, v[inv]["breaches"], v[inv]["examples"]) for f, v in d["files"].items()
                if f.endswith("." + kind) and inv in v and v[inv]["breaches"]]
        rows.sort(key=lambda r: -r[1])
        print(f"== {inv} {kind}: {sum(r[1] for r in rows)} in {len(rows)} files")
        cls = Counter()
        for f, n, ex in rows:
            for e in ex:
                m = re.search(r"(text|identifier|shows) (.*)$", e) or re.search(r"(\[.*\])", e)
                s = m.group(0) if m else e
                s = re.sub(r"\d", "9", s)
                cls[s[:40]] += 1
        for f, n, ex in rows[:6]:
            print(f"  {n:4d} {f[:60]}  {ex[0][-50:] if ex else ''}")
        print("  classes:", "; ".join(f"{k} x{v}" for k, v in cls.most_common(12)))
