r"""RUN T21 P1: the side-by-side bands Organized cuts on every DEV page: which
rule found them (drawn boxes, ruled grid, white gap), the x range and height of
each panel, the words printed level with the band but in NO panel (between the
panels, left or right of them), and the share of each panel's lines that are
level with a line of another panel.

    python tools\t21_panels.py --index-dir docs\t21_check\dev6 [--doc prefix] [--max 6]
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
ap.add_argument("--max", type=int, default=6)
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
F.boot()
import structure_engine as S  # noqa: E402


def lines(ws):
    out = []
    for y in sorted(w["bottom"] for w in ws):
        if not out or y - out[-1] > 3:
            out.append(y)
    return out


n = 0
for name, srcs, _wbs in F.dev_items(index_dir=a.index_dir):
    if not name.startswith(a.doc):
        continue
    for p in F.pages_of(Path(srcs[0])):
        for rule in ("_panel_bands", "_grid_bands", "_gap_bands"):
            bands = getattr(S, rule)(p)
            if not bands:
                continue
            by = {w["id"]: w for w in p.get("words") or []}
            for b in bands:
                n += 1
                ids = {i for q in b for i in q["word_ids"]}
                top, bot = min(q["top"] for q in b), max(q["bottom"] for q in b)
                x0, x1 = b[0]["x0"], b[-1]["x1"]
                out = [w for w in p["words"] if w["id"] not in ids and str(w["text"]).strip()
                       and top < (w["top"] + w["bottom"]) / 2 < bot]
                mid = [w for w in out if w["x0"] > x0 and w["x1"] < x1]
                print(f"{name[-12:]:12} {name[:18]} p{p['page']} {rule}: between {len(mid)} "
                      f"{' '.join(w['text'] for w in mid)[:50]!r} beside {len(out) - len(mid)}")
                for q in b:
                    own = lines([by[i] for i in q["word_ids"] if i in by])
                    oth = [y for r in b if r is not q for y in lines([by[i] for i in r["word_ids"] if i in by])]
                    lev = sum(1 for y in own if min(abs(y - z) for z in oth) <= 1.5)
                    txt = " ".join(by[i]["text"] for i in q["word_ids"] if i in by)
                    print(f"      x{q['x0']:.0f}-{q['x1']:.0f} y{q['top']:.0f}-{q['bottom']:.0f} level {lev}/{len(own)} {txt[:70]!r}")
            break
print(n, "bands")
