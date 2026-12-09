"""RUN T20: per-document invariant changes between two checker --json runs.

    backend\\.venv\\Scripts\\python.exe tools\\t20_jsondiff.py OLD.json NEW.json [--kind as_printed] [--inv I12,I16]"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def per_doc(d, kind):
    out = {}
    for name, r in (d.get("files") or {}).items():
        if name.endswith("." + kind) and isinstance(r, dict):
            out[name] = {k: (v["breaches"] if isinstance(v, dict) else v) for k, v in r.items()}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("old")
    ap.add_argument("new")
    ap.add_argument("--kind", default="as_printed")
    ap.add_argument("--inv", default="")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    o = json.loads(Path(a.old).read_text(encoding="utf-8"))
    n = json.loads(Path(a.new).read_text(encoding="utf-8"))
    po, pn = per_doc(o, a.kind), per_doc(n, a.kind)
    if not po:
        print("keys:", list(o.keys())[:10])
        return
    invs = a.inv.split(",") if a.inv else sorted({k for r in pn.values() for k in r})
    for k in invs:
        worse = [(d, po.get(d, {}).get(k, 0), r.get(k, 0)) for d, r in pn.items()
                 if r.get(k, 0) > po.get(d, {}).get(k, 0)]
        better = sum(1 for d, r in pn.items() if r.get(k, 0) < po.get(d, {}).get(k, 0))
        print(f"{k}: worse in {len(worse)} docs, better in {better}")
        for d, x, y in sorted(worse, key=lambda t: t[1] - t[2])[:8]:
            print(f"   {d}: {x} -> {y}")


if __name__ == "__main__":
    main()
