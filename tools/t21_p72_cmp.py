r"""RUN T21 run 72: invariant totals of two fidelity_check JSON reports, per download.

    backend\.venv\Scripts\python.exe tools\t21_p72_cmp.py <before.json> <after.json>
"""
from __future__ import annotations

import json
import sys
from collections import Counter


def totals(path):
    data = json.loads(open(path, encoding="utf-8").read())
    docs = data.get("documents") if isinstance(data, dict) else data
    t = Counter()
    per = {}
    for d in docs or []:
        name = d.get("name") or d.get("source") or "?"
        for kind, inv in (d.get("counts") or {}).items():
            for k, n in (inv or {}).items():
                t[(kind, k)] += n
                per[(name, kind, k)] = n
    return t, per


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    a, pa = totals(sys.argv[1])
    b, pb = totals(sys.argv[2])
    for key in sorted(set(a) | set(b)):
        if a[key] != b[key]:
            print(f"{key[0]:>12} {key[1]:>5}: {a[key]} -> {b[key]}")
    worse = [(k, pa.get(k, 0), n) for k, n in pb.items() if n > pa.get(k, 0)]
    print(f"documents worse on some invariant: {len(worse)}")
    for k, x, y in worse[:15]:
        print("  ", k, x, "->", y)


main()
