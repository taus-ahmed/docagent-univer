"""Break down the Phase 1 invariants (I4, I17 levels/columns, I18) of a
fidelity_check JSON result: counts per kind and the worst documents.

    python tools/t20_p1_breakdown.py docs/t20_check/p1_dev.json
"""
import json
import re
import sys
from collections import Counter

path = sys.argv[1]
data = json.load(open(path, encoding="utf-8"))
files = data["files"]

kinds = Counter()
levels, colsr = [], []
i4 = {"organized": [], "as_printed": []}
i18 = {"organized": [], "as_printed": []}
for name, res in files.items():
    if name.endswith(".I17"):
        ex = res["examples"]
        for e in ex:
            if e.startswith("amount levels"):
                levels.append((name, e))
            elif e.startswith("columns"):
                colsr.append((name, e))
        continue
    kind = "organized" if name.endswith(".organized") else "as_printed" if name.endswith(".as_printed") else None
    if not kind:
        continue
    if res.get("I4", {}).get("breaches"):
        i4[kind].append((res["I4"]["breaches"], name, res["I4"]["examples"][:2]))
    if res.get("I18", {}).get("breaches"):
        i18[kind].append((res["I18"]["breaches"], name, res["I18"]["examples"][:1]))

print(f"I17 amount-level mismatches: {len(levels)}; column-ratio breaches: {len(colsr)}")
for n, e in levels[:12]:
    print("  ", n[:60], "|", e)
for n, e in colsr[:5]:
    print("  ", n[:60], "|", e)
for k in ("organized", "as_printed"):
    budget = sum(1 for b in i4[k] for e in b[2] if "allow" in e)
    print(f"I4 {k}: {sum(b[0] for b in i4[k])} in {len(i4[k])} docs")
    for b in sorted(i4[k], reverse=True)[:6]:
        print("  ", b[0], b[1][:50], "|", "; ".join(b[2])[:150])
    print(f"I18 {k}: {sum(b[0] for b in i18[k])} in {len(i18[k])} docs")
    for b in sorted(i18[k], reverse=True)[:5]:
        print("  ", b[0], b[1][:50], "|", "; ".join(b[2])[:120])
