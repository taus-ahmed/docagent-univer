r"""RUN T21 7B (run 107): per document and download, the I5 count of two full
DEV checker reports (--json of fidelity_check --set dev), only where it
differs, with the after report's examples.

    python tools\t21_r107_i5_cmp.py BEFORE.json AFTER.json [--inv I5]
"""
import argparse
import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ap = argparse.ArgumentParser()
ap.add_argument("before")
ap.add_argument("after")
ap.add_argument("--inv", default="I5")
ap.add_argument("--peek", action="store_true")
a = ap.parse_args()


def per_doc(path):
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    out = {}
    files = d["files"]
    if isinstance(files, dict):
        if "--peek" in sys.argv:
            k0 = next(iter(files))
            print(k0, json.dumps(files[k0])[:600])
            sys.exit(0)
        for k, v in files.items():
            name, _dot, kind = k.rpartition(".")
            inv = v.get(a.inv) or {}
            out[(kind, name)] = (inv.get("breaches", 0), inv.get("examples", []))
        return out
    for f in files:
        kind = f.get("kind") or f.get("download") or "?"
        name = f.get("name") or f.get("workbook") or f.get("doc") or "?"
        inv = (f.get("invariants") or f.get("results") or {}).get(a.inv) or {}
        n = inv.get("breaches", 0) if isinstance(inv, dict) else inv
        ex = inv.get("examples", []) if isinstance(inv, dict) else []
        out[(kind, Path(str(name)).name)] = (n, ex)
    return out


b, c = per_doc(a.before), per_doc(a.after)
for key in sorted(set(b) | set(c)):
    nb, _e = b.get(key, (0, []))
    na, ex = c.get(key, (0, []))
    if nb != na:
        print(f"{key[0]:11s} {nb} -> {na}  {key[1]}")
        for e in ex[:4]:
            print("     ", str(e)[:200])
