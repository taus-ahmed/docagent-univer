r"""RUN T21 P2: pages whose drawn boxes make a band, and what the white-gap rule
says of the same page (the band it finds, or the test that refuses it at its best
left edge).

    backend\.venv\Scripts\python.exe tools\t21_gap_why.py --index-dir docs\t21_check\dev37 [--doc prefix] [--all]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fidelity_check as F  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--index-dir", required=True)
ap.add_argument("--doc", default="")
ap.add_argument("--cache-dir", default=str(F.CACHE))
ap.add_argument("--all", action="store_true", help="every page, not only those with a box band")
a = ap.parse_args()
F.CACHE = Path(a.cache_dir)
sys.stdout.reconfigure(encoding="utf-8")
F.boot()
import structure_engine as S  # noqa: E402

for name, srcs, _w in F.dev_items(index_dir=a.index_dir):
    if not name.startswith(a.doc):
        continue
    for p in F.pages_of(Path(srcs[0])):
        boxed = S._panel_bands(p) or S._grid_bands(p)
        if not boxed and not a.all:
            continue
        refused = []
        real = S._gap_refused if hasattr(S, "_gap_refused") else None
        if real:
            S._gap_refused = lambda why, refused=refused: refused.append(why)
        gap = S._gap_bands(p)
        if real:
            S._gap_refused = real
        show = lambda b: " | ".join(f"x{q['x0']:.0f}-{q['x1']:.0f} y{q['top']:.0f}-{q['bottom']:.0f} "
                                    f"({len(q['word_ids'])}w)" for q in b)
        print(name[:40], "p", p["page"], "box:", "; ".join(show(b) for b in boxed) or "-")
        print("      gap:", "; ".join(show(b) for b in gap) or "none", refused[:3])
