"""RUN T21: list the reports of one invariant in a checker result file
(tools/fidelity_check.py JSON), per document and download, for gate-honesty
sampling. `--match` keeps documents whose name holds one of the words given
(e.g. scan,photo).

    backend\\.venv\\Scripts\\python.exe tools\\t21_inv_sample.py RESULT.json INV [--match a,b] [--show 40]
"""
import argparse
import collections
import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ap = argparse.ArgumentParser()
ap.add_argument("result")
ap.add_argument("inv")
ap.add_argument("--match", default="")
ap.add_argument("--show", type=int, default=40)
a = ap.parse_args()
d = json.loads(Path(a.result).read_text(encoding="utf-8"))
words = [w for w in a.match.split(",") if w]
per, shown = collections.Counter(), 0
for name, invs in sorted(d["files"].items()):
    if words and not any(w in name for w in words):
        continue
    r = invs.get(a.inv) or {}
    if not r.get("breaches"):
        continue
    per[name] = r["breaches"]
    for e in r.get("examples") or []:
        if shown < a.show:
            print(f"{name[:48]:48} {e[-110:]}")
            shown += 1
print("---")
for name, k in per.most_common():
    print(f"{k:4} {name}")
print("total", sum(per.values()), "in", len(per), "workbooks")
