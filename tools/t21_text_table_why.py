r"""RUN T21 P1: what `drawn_table.text_tables` sees at one line of a page: the
drawn cells, the words with their ink, and the ruled rows below.

    python tools\t21_text_table_why.py --index-dir docs\t21_check\dev14 --doc NAME --page 2 --y 108
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fidelity_check as F  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--index-dir", required=True)
ap.add_argument("--doc", required=True)
ap.add_argument("--page", type=int, required=True)
ap.add_argument("--y", type=float, required=True)
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
F.boot()
import drawn_table as DT  # noqa: E402
import letter_spacing as LS  # noqa: E402
import structure_geometry as G  # noqa: E402

src = next(s for n, s, _w in F.dev_items(index_dir=a.index_dir) if n.startswith(a.doc))[0]
p = LS.join_page(next(q for q in F.pages_of(Path(src)) if q["page"] == a.page))


def cells(ln):
    return [(round(b["x0"]), round(b["x1"]), round(b["top"]), round(b["bottom"])) for b in DT.drawn_row(p, ln)]


lines = sorted(p["lines"], key=lambda ln: ln["top"])
for ln in lines:
    if a.y - 12 <= ln["top"] <= a.y + 110:
        print(round(ln["top"]), round(ln.get("size") or 0), ln["text"][:50], "cells", cells(ln))
        print("     ", [(w["text"][:9], DT._ink(w), round(w["x0"]), round(w["x1"])) for w in G._words_of(p, ln)][:5])
