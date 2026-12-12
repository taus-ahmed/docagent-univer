"""RUN T21 Phase 4: trace where As Printed post-solve steps move the cells
whose text matches REGEX on sheet rows R1-R2 of ONE document: prints
(row, col, colspan) of each after every listed step.

    backend\.venv\Scripts\python.exe tools\t21_step_trace.py --doc NAME --rows R1 R2 --re REGEX
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT))
ap = argparse.ArgumentParser()
ap.add_argument("--index-dir", default=str(ROOT / "docs/t21_check/dev77"))
ap.add_argument("--doc", required=True)
ap.add_argument("--rows", nargs=2, type=int, required=True)
ap.add_argument("--re", required=True)
a = ap.parse_args()
out = sys.stdout
out.reconfigure(encoding="utf-8")
pat = re.compile(a.re)
ix = json.loads((Path(a.index_dir) / "index.json").read_text(encoding="utf-8"))
rel = next(v for k, v in sorted(ix.items()) if k.startswith(a.doc))
src = Path(rel) if Path(rel).is_absolute() else ROOT / rel
import fidelity_check as FC  # noqa: E402
FC.boot()
import as_printed as AP  # noqa: E402

STEPS = ["_indent_columns", "_drop_empty_columns", "_lone_pair_is_one_text", "_one_column_figures",
         "_headings_follow_figures", "_fold_unsupported_columns", "_settle", "_headings_over_columns",
         "_unify_columns"]


def show(name, cells):
    got = []
    for c in cells if isinstance(cells, list) else []:
        if not isinstance(c, dict) or "col" not in c:
            continue
        r = c.get("row", -1)
        txt = str(c.get("value", c.get("text")))
        if a.rows[0] - 1 <= r <= a.rows[1] - 1 and pat.search(txt):
            got.append(f"{txt[:10]}@r{r + 1}c{c['col']}+{c.get('colspan', 1)}")
    if got:
        out.write(f"{name:26} {' '.join(got)}\n")


def wrap(name):
    real = getattr(AP, name)

    def w(cells, *args, **kw):
        r = real(cells, *args, **kw)
        show(name, cells)
        return r
    setattr(AP, name, w)


for s in STEPS:
    if hasattr(AP, s):
        wrap(s)
from app.services.excel_organized import structure_result  # noqa: E402
structure_result([(src.name, None, str(src))], renderer="as_printed")
