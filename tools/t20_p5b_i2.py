"""RUN T20 Phase 5 attempt 2: every I2 example per file (shown vs printed).

usage: python tools/t20_p5b_i2.py docs/t20_check/p4b_dev.json [max_per_file]
"""
import json
import sys

d = json.load(open(sys.argv[1], encoding="utf-8"))
cap = int(sys.argv[2]) if len(sys.argv) > 2 else 4
for f, v in sorted(d["files"].items()):
    i2 = v.get("I2") or {}
    if not i2.get("breaches"):
        continue
    print(f"{i2['breaches']:3d} {f[:55]}")
    for e in i2.get("examples", [])[:cap]:
        print("      ", e[:150])
