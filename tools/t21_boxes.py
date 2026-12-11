r"""RUN T21: the drawn boxes and vertical rules the engine sees at one height of a page.

    python tools\t21_boxes.py --index-dir docs\t21_check\dev11 --doc NAME --page 3 --y 60 [--y 100]
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(ROOT))
ap = argparse.ArgumentParser()
ap.add_argument("--index-dir", required=True)
ap.add_argument("--doc", required=True)
ap.add_argument("--page", type=int, required=True)
ap.add_argument("--y", type=float, action="append", default=[])
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
ix = json.loads((Path(a.index_dir) / "index.json").read_text(encoding="utf-8"))
rel = next(v for k, v in sorted(ix.items()) if k.startswith(a.doc))
src = Path(rel) if Path(rel).is_absolute() else ROOT / rel
from tests.harness import bootstrap as bs  # noqa: E402
with contextlib.redirect_stdout(io.StringIO()):
    bs.bootstrap()
    import perception as P
    pages = P.read_document(src)["pages"]
import structure_geometry as G  # noqa: E402
p = next(q for q in pages if q["page"] == a.page)
print("keys", sorted(p), "gutter", round(G.gutter(p), 1), "word gap", round(G.word_gap(p), 1))
for y in a.y:
    bs_ = sorted((round(b["x0"]), round(b["x1"]), round(b["top"]), round(b["bottom"]))
                 for b in p.get("boxes") or [] if b["top"] <= y <= b["bottom"])
    print("y", y, "boxes", bs_[:24])
    for k in ("vlines", "v_rules"):
        if p.get(k):
            print("   ", k, sorted({round(float(v[2])) for v in p[k] if v[0] <= y <= v[1]})[:30])
