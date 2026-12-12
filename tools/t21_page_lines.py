r"""RUN T21 P1: the PERCEPTION's lines (what the engine reads, not the checker's)
whose text matches, each with its words' top / bottom / baseline / size.

    python tools\t21_page_lines.py --index-dir docs\t21_check\dev6 --doc irs_w2_2012 --find "2,321"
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
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(ROOT))
ap = argparse.ArgumentParser()
ap.add_argument("--index-dir", required=True)
ap.add_argument("--doc", required=True)
ap.add_argument("--find", required=True)
ap.add_argument("--max", type=int, default=30)
ap.add_argument("--brief", action="store_true", help="one line per printed line")
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
ix = json.loads((Path(a.index_dir) / "index.json").read_text(encoding="utf-8"))
rel = next(v for k, v in sorted(ix.items()) if k.startswith(a.doc))
src = Path(rel) if Path(rel).is_absolute() else ROOT / rel
from tests.harness import bootstrap as bs  # noqa: E402
with contextlib.redirect_stdout(io.StringIO()):
    bs.bootstrap()
    import perception as P
    perc = P.read_document(src)
for p in perc["pages"]:
    by = {w["id"]: w for w in p["words"]}
    for i, ln in enumerate(p["lines"]):
        if re.search(a.find, ln.get("text") or ""):
            if a.brief:
                w0 = by[ln["word_ids"][0]]
                print(f"p{p['page']} l{i} {ln['id']} top {ln['top']:.1f} bot {ln['bottom']:.1f} "
                      f"x{w0['x0']:.1f} size {w0.get('size')} {(ln.get('text') or '')[:60]!r}")
                continue
            print(f"p{p['page']} line {i} top {ln['top']:.1f} bottom {ln['bottom']:.1f} base {ln['baseline']:.1f}")
            for k in ln["word_ids"][:a.max]:
                w = by[k]
                print(f"    x{w['x0']:.2f}-{w['x1']:.2f} {w['top']:.1f}-{w['bottom']:.1f} base {w['baseline']:.1f}"
                      f" size {w.get('size')} {w.get('source') or w.get('origin') or ''} {w['text'][:40]!r}")
