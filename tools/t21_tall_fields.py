r"""RUN T21 P1: fillable fields higher than their text (a multi-line field) on
every DEV document: height / text size, and the words of the line the reading
put them on.

    python tools\t21_tall_fields.py --index-dir docs\t21_check\dev6 [--ratio 2]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fidelity_check as F  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--index-dir", required=True)
ap.add_argument("--ratio", type=float, default=2.0)
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
F.boot()
docs = 0
for name, srcs, _wbs in F.dev_items(index_dir=a.index_dir):
    got = []
    for p in F.pages_of(Path(srcs[0])):
        for w in p.get("words") or []:
            h = float(w["bottom"]) - float(w["top"])
            if w.get("origin") == "widget" and not w.get("checkbox") and h >= a.ratio * float(w["size"]):
                got.append(f"{h / float(w['size']):.1f}x {round(w['top'])}-{round(w['bottom'])} "
                           f"w{round(w['x1'] - w['x0'])} {w['text'][:26]!r}")
    if got:
        docs += 1
        print(f"{name[:34]:34} {len(got):3} " + " | ".join(got[:4]))
print(docs, "documents")
