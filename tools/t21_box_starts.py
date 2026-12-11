r"""RUN T21 P2: every place where the text of one drawn box runs up to the text of
the next (`engine/box_starts.py`), over the DEV documents: the two words, the gap
between them in type sizes. Only gaps the segmenter would not cut are listed.

    python tools\t21_box_starts.py --index-dir docs\t21_check\dev42 [--match fiserv] [--show 6]
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
ap = argparse.ArgumentParser()
ap.add_argument("--index-dir", required=True)
ap.add_argument("--match", default="")
ap.add_argument("--show", type=int, default=4)
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
ix = json.loads((Path(a.index_dir) / "index.json").read_text(encoding="utf-8"))
from tests.harness import bootstrap as bs  # noqa: E402
with contextlib.redirect_stdout(io.StringIO()):
    bs.bootstrap()
    import box_starts as B
    import perception as P
    import structure_geometry as G
docs = total = 0
for key, rel in sorted(ix.items()):
    if not re.search(a.match, key) or not str(rel).lower().endswith(".pdf") or "scan" in key:
        continue
    src = Path(rel) if Path(rel).is_absolute() else ROOT / rel
    with contextlib.redirect_stdout(io.StringIO()):
        perc = P.read_document(src)
    got = []
    for p in (perc or {}).get("pages") or []:
        if not p.get("lines") or p.get("needs_ocr"):
            continue
        ids, gut = B.starts(p), G.gutter(p)
        by = {w["id"]: w for w in p["words"]}
        for ln in p["lines"]:
            ws = [by[i] for i in ln["word_ids"] if i in by]
            for q, w in zip(ws, ws[1:]):
                if w["id"] in ids and w["x0"] - q["x1"] <= gut:
                    got.append(f"p{p['page']} {q['text']} | {w['text']} gap {w['x0'] - q['x1']:.1f}")
    if got:
        docs, total = docs + 1, total + len(got)
        print(f"{key[:44]} {len(got)}: " + "; ".join(got[:a.show]))
print("documents", docs, "places", total)
