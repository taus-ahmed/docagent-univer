"""RUN T21: per-document change of one invariant between two checker JSONs.

    backend\\.venv\\Scripts\\python.exe tools\\t21_inv_delta.py A.json B.json [--inv I5] [--top 12]
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("a")
ap.add_argument("b")
ap.add_argument("--inv", default="I5")
ap.add_argument("--top", type=int, default=12)
x = ap.parse_args()


def per_doc(p):
    d = json.loads(Path(p).read_text(encoding="utf-8"))["files"]   # "doc.kind" -> {inv: {breaches}}
    out = {}
    for key, res in d.items():
        doc, _, kind = key.rpartition(".")
        if isinstance(res, dict) and x.inv in res:
            v = res[x.inv]
            out[(doc, kind)] = v["breaches"] if isinstance(v, dict) else v
    return out


A, B = per_doc(x.a), per_doc(x.b)
worse = sorted(((B.get(k, 0) - A.get(k, 0), k) for k in set(A) | set(B) if B.get(k, 0) > A.get(k, 0)), reverse=True)
better = sorted(((A.get(k, 0) - B.get(k, 0), k) for k in set(A) | set(B) if B.get(k, 0) < A.get(k, 0)), reverse=True)
print(f"{x.inv}: {len(worse)} doc/download worse, {len(better)} better")
for d, k in worse[: x.top]:
    print(f"  WORSE +{d} {k[0]} {k[1]} ({A.get(k, 0)} -> {B.get(k, 0)})")
for d, k in better[: x.top]:
    print(f"  better -{d} {k[0]} {k[1]} ({A.get(k, 0)} -> {B.get(k, 0)})")
top = sorted(((v, k) for k, v in B.items() if v), reverse=True)[: x.top]
print("largest now: " + "; ".join(f"{k[0][:28]} {k[1][:3]} {v}" for v, k in top))
