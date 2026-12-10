"""RUN T21: print the checker's examples of one invariant for documents whose
key starts with a prefix.

    python tools\\t21_inv_examples.py REPORT.json I21 fiserv_merchant_5pg_9 [--kind as_printed] [--n 30]
"""
from __future__ import annotations

import argparse
import json
import sys

ap = argparse.ArgumentParser()
ap.add_argument("report")
ap.add_argument("inv")
ap.add_argument("prefix")
ap.add_argument("--kind", default="")
ap.add_argument("--n", type=int, default=30)
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
with open(a.report, encoding="utf-8") as f:
    d = json.load(f)
for key, invs in d["files"].items():
    if not key.startswith(a.prefix) or (a.kind and not key.endswith("." + a.kind)):
        continue
    r = invs.get(a.inv) or {}
    print(f"{key} {a.inv} breaches={r.get('breaches')}")
    for e in (r.get("examples") or [])[: a.n]:
        print("  ", e)
