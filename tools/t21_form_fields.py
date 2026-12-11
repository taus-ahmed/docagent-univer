r"""RUN T21 P2: the form fields Organized reads on a page whose label matches:
box, label words, value words, before the side-by-side labels are set apart.

    python tools\t21_form_fields.py --index-dir docs\t21_check\dev42 --doc irs_w2_2012 --page 1 --find Retirement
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
ap.add_argument("--doc", required=True)
ap.add_argument("--page", type=int, required=True)
ap.add_argument("--find", required=True)
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
ix = json.loads((Path(a.index_dir) / "index.json").read_text(encoding="utf-8"))
rel = next(v for k, v in sorted(ix.items()) if k.startswith(a.doc))
src = Path(rel) if Path(rel).is_absolute() else ROOT / rel
from tests.harness import bootstrap as bs  # noqa: E402
with contextlib.redirect_stdout(io.StringIO()):
    bs.bootstrap()
    import perception as P
    import structure_engine as S
    import structure_geometry as G
    perc = P.read_document(src)
page = next(p for p in perc["pages"] if p["page"] == a.page)
by = {w["id"]: w for w in page["words"]}
for r in G.fallback_plan(page)["regions"]:
    for f in r.get("fields") or []:
        labs = [by[i] for i in f.get("label_ids") or [] if i in by]
        if not re.search(a.find, " ".join(w["text"] for w in labs)):
            continue
        print(r["id"], "box", [round(x, 1) for x in f.get("box") or []], "values",
              [by[i]["text"] for i in f.get("value_ids") or [] if i in by])
        for w in labs:
            print(f"   {w['text']!r} x{w['x0']:.1f}-{w['x1']:.1f} base {w['baseline']:.1f} size {w.get('size')}")
        cols = S._label_columns(labs)
        print("   columns:", [[w["text"] for w in c] for c in cols] if cols else None)
