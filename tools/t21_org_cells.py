"""RUN T21 Phase 2: the cells Organized hands to its column fold - page, row,
column, span, role, kind, region, text - and the keys a cell carries.

    backend\\.venv\\Scripts\\python.exe tools\\t21_org_cells.py --doc KEY-PREFIX [--rows 1-40]
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
ap = argparse.ArgumentParser()
ap.add_argument("--index-dir", default=str(ROOT / "docs/t21_check/dev0"))
ap.add_argument("--doc", required=True)
ap.add_argument("--rows", default="1-40")
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
lo, hi = (int(x) for x in a.rows.split("-"))
ix = json.loads((Path(a.index_dir) / "index.json").read_text(encoding="utf-8"))
rel = next(v for k, v in sorted(ix.items()) if k.startswith(a.doc))
src = Path(rel) if Path(rel).is_absolute() else ROOT / rel

from tests.harness import bootstrap as bs  # noqa: E402
with contextlib.redirect_stdout(io.StringIO()):
    bs.bootstrap()
import structure_engine as S  # noqa: E402
from app.services.excel_organized import structure_result  # noqa: E402

real = S._fold_columns


def show(out, perc=None):
    keys = set()
    for pi, page in enumerate(out["pages"]):
        for c in sorted(page, key=lambda c: (c["row"], c["col"])):
            keys |= set(c)
            if lo <= c["row"] + 1 <= hi:
                print(f"p{pi + 1} r{c['row'] + 1} c{c['col'] + 1}+{c.get('colspan', 1)} {c.get('role')}/{c.get('kind')}"
                      f" {c.get('region') or c.get('region_id')} {str(c.get('value'))[:40]!r}")
    print(sorted(keys))
    return real(out, perc)


S._fold_columns = show
structure_result([(src.name, None, str(src))], renderer="regular")
