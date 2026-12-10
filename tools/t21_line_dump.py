"""RUN T21 P1: dump the checker's printed line holding a given text, word by
word (x0, top, bottom, height), to see why page_lines grouped them.

    backend\\.venv\\Scripts\\python.exe tools\\t21_line_dump.py --index-dir docs\\t21_check\\dev0
        --doc <name prefix> --text "<text in the line>" [--max 40]
"""
from __future__ import annotations

import argparse
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fidelity_check as F  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--index-dir", required=True)
ap.add_argument("--doc", required=True)
ap.add_argument("--text", required=True)
ap.add_argument("--max", type=int, default=40)
a = ap.parse_args()
F.boot()
import fidelity_invariants as FI  # noqa: E402

for name, srcs, _wbs in F.dev_items(index_dir=a.index_dir):
    if not name.startswith(a.doc):
        continue
    for p in F.pages_of(Path(srcs[0])):
        words = [w for w in p.get("words") or [] if str(w.get("text") or "").strip()]
        hs = [w["bottom"] - w["top"] for w in words]
        med = statistics.median(hs) if hs else 0
        for ln in FI.page_lines(words):
            if FI.norm(a.text) in ln["compact"]:
                print(f"{name} p{p['page']} line top {ln['top']:.1f} bottom {ln['bottom']:.1f} "
                      f"words {len(ln['words'])} page median h {med:.1f}")
                for w in sorted(ln["words"], key=lambda w: w["top"])[: a.max]:
                    print(f"   x{w['x0']:7.1f} top {w['top']:7.1f} bot {w['bottom']:7.1f} "
                          f"h {w['bottom'] - w['top']:5.1f} {str(w['text'])[:30]!r}")
    break
