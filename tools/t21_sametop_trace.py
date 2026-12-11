"""RUN T21 Phase 4: build ONE document (in this process) and print every
stacked heading (`structure_geometry.stacked_heads`) whose stacked lines
start within TOL pt of the line above (one printed line read as two):
each line's top / bottom and its segments with x0-x1.

    backend\\.venv\\Scripts\\python.exe tools\\t21_sametop_trace.py DOC_REL OUT_DIR [regular|as_printed] [TOL]
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
import t20_dev_build as B  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
rel, out = sys.argv[1], Path(sys.argv[2])
rend = sys.argv[3] if len(sys.argv) > 3 else "regular"
tol = float(sys.argv[4]) if len(sys.argv) > 4 else 2.0
out.mkdir(parents=True, exist_ok=True)
B._boot()
import structure_geometry as G  # noqa: E402

real = G.stacked_heads
LOG: list = []
SEEN: set = set()


def segs_txt(f):
    return " | ".join(
        f'{" ".join(w["text"] for w in sg)} {min(w["x0"] for w in sg):.0f}-{max(w["x1"] for w in sg):.0f}'
        f' y{min(w["top"] for w in sg):.1f}-{max(w["bottom"] for w in sg):.1f}'
        for sg in f.get("segs") or [])


def traced(blk, fs, i):
    got = real(blk, fs, i)
    idx = [i] + list(got)
    if any(abs(blk[b]["top"] - blk[a]["top"]) <= tol for a, b in zip(idx, idx[1:])):
        key = tuple(round(blk[k]["top"], 1) for k in idx)
        if key not in SEEN:
            SEEN.add(key)
            LOG.append(f"--- stacked heading, {len(idx)} lines")
            for k in idx:
                LOG.append(f"  top {blk[k]['top']:.1f} bottom {blk[k]['bottom']:.1f}: {segs_txt(fs[k])}")
    return got


G.stacked_heads = traced
p = B.resolve(rel)
k = B.key_of(p)
r = B.build_one({"rel": rel, "rend": rend, "xlsx": str(out / f"{k}.{rend}.xlsx"),
                 "key": k, "size": p.stat().st_size})
print("\n".join(LOG) or "no same-top stacked heading")
print("ok" if r.get("ok") else f"FAILED {r.get('error')}")
