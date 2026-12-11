r"""RUN T21 P1: the drawn frames of a page (`structure_engine._frames`), what
stands in each, and the bands made from them.

    python tools\t21_frames.py --index-dir docs\t21_check\dev20 --doc KEY --page 3 [--min-rows 6]
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fidelity_check as F  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--index-dir", required=True)
ap.add_argument("--doc", required=True)
ap.add_argument("--page", type=int, default=0)
ap.add_argument("--min-rows", type=int, default=6)
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
F.boot()
import structure_engine as S  # noqa: E402

ix = json.loads((Path(a.index_dir) / "index.json").read_text(encoding="utf-8"))
for key, rel in sorted(ix.items()):
    if not key.startswith(a.doc):
        continue
    src = Path(rel) if Path(rel).is_absolute() else F.ROOT / rel
    for p in F.pages_of(src):
        if a.page and p["page"] != a.page:
            continue
        print(key, "page", p["page"], "size", p["width"], p["height"])
        for x0, x1, top, bot in S._frames(p):
            inside = [w for w in p["words"] if w["x0"] >= x0 - 3 and w["x1"] <= x1 + 3
                      and w["top"] >= top - 2 and w["bottom"] <= bot + 2]
            ids = [w["id"] for w in inside]
            cross = [w["text"] for w in p["words"] if w["id"] not in ids and w["x1"] > x0 + 2
                     and w["x0"] < x1 - 2 and w["bottom"] > top + 2 and w["top"] < bot - 2]
            rows = len(set(round(w["bottom"] / 3) for w in inside))
            if rows >= a.min_rows:
                print(f"  frame x{x0:.0f}-{x1:.0f} y{top:.0f}-{bot:.0f} words {len(inside)} rows {rows} "
                      f"crossing {cross[:6]}")
        print("  bands", [[(round(q["x0"]), round(q["x1"]), round(q["top"]), round(q["bottom"])) for q in b]
                          for b in S._panel_bands(p)])
