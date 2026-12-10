r"""RUN T21: every (document, download, invariant) whose count ROSE between two
checker JSONs, and the totals per invariant that moved.

    python tools\t21_worse.py BEFORE.json AFTER.json
"""
import json
import sys
from collections import Counter
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
a, b = (json.loads(Path(p).read_text(encoding="utf-8"))["files"] for p in sys.argv[1:3])


def count(v):
    if isinstance(v, dict):
        v = v.get("breaches")
    return v if isinstance(v, (int, float)) else 0


net, worse, better = Counter(), [], Counter()
for key, res in b.items():
    if not isinstance(res, dict) or key not in a:
        continue
    for inv, v in res.items():
        d = count(v) - count((a[key] or {}).get(inv))
        kind = key.rpartition(".")[2]
        net[inv, kind] += d
        if d > 0:
            worse.append((inv, key, count(v) - d, count(v)))
        elif d < 0:
            better[inv, kind] += 1
for inv, key, x, y in sorted(worse):
    print(f"WORSE {inv} {key}: {x} -> {y}")
print("net:", {f"{i} {k}": d for (i, k), d in sorted(net.items()) if d})
print("doc/downloads better:", {f"{i} {k}": d for (i, k), d in sorted(better.items())})
