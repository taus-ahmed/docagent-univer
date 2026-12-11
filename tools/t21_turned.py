r"""RUN T21 P1: text printed a quarter turn on every DEV document: the words, and
the runs `letter_spacing.turned_runs` makes of them once that exists.

    python tools\t21_turned.py --index-dir docs\t21_check\dev14
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fidelity_check as F  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--index-dir", required=True)
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
F.boot()
import letter_spacing as LS  # noqa: E402

for name, srcs, _wbs in F.dev_items(index_dir=a.index_dir):
    for p in F.pages_of(Path(srcs[0])):
        ws = [w for w in p.get("words") or [] if 3 < float(w.get("rotation") or 0) % 360 < 357]
        if not ws:
            continue
        print(f"{name[:40]:40} p{p['page']} {len(ws)} words",
              [(w["text"], round(float(w["rotation"])), round(w["x0"]), round(w["top"]), round(w["bottom"]),
                round(float(w.get("size") or 0))) for w in ws][:6])
        if hasattr(LS, "turned_runs"):
            for r in LS.turned_runs(p["words"]):
                print("      ->", " ".join(w["text"] for w in r))
