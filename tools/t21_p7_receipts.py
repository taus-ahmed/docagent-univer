"""RUN T21 P7 item 5: the checker's breaches by class for the files whose
name matches a pattern, read from a `fidelity_check.py --json` report.

    backend\\.venv\\Scripts\\python.exe tools\\t21_p7_receipts.py REPORT.json PATTERN

Prints one line per (file, download) with its non-zero invariants, then the
totals per invariant over the matched files."""
import json
import re
import sys
from collections import Counter

rep = json.loads(open(sys.argv[1], encoding="utf-8").read())
rx = re.compile(sys.argv[2], re.I)
tot = Counter()
n = 0
files = rep["files"]
items = files.items() if isinstance(files, dict) else enumerate(files)
for name, per in items:
    if not rx.search(json.dumps(name) + (json.dumps(per)[:300] if not isinstance(files, dict) else "")):
        continue
    # per = {invariant: {"breaches": n, ...}}
    hit = {k: v.get("breaches", 0) for k, v in per.items() if isinstance(v, dict) and v.get("breaches")}
    n += 1
    tot.update(hit)
    print(f"{name}: {hit or 'clean'}")
    if "--examples" in sys.argv:
        for k in hit:
            for ex in (per[k].get("examples") or [])[:6]:
                print(f"    {k}: {str(ex)[:160]}")
print(f"-- {n} workbooks; totals: {dict(sorted(tot.items()))}")
