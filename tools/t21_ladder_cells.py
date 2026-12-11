"""RUN T21 P2: the cells Organized or As Printed hands to the column ladder, with
their printed edges - row, column, span, role, region kind, x0-x1, text.

    backend\\.venv\\Scripts\\python.exe tools\\t21_ladder_cells.py --doc NAME [--kind regular] [--rows 10-30]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT))
ap = argparse.ArgumentParser()
ap.add_argument("--index-dir", default=str(ROOT / "docs/t21_check/dev31"))
ap.add_argument("--doc", required=True)
ap.add_argument("--kind", default="regular")
ap.add_argument("--rows", default="1-60")
ap.add_argument("--no-phrases", action="store_true", help="heading phrase rule off (A/B)")
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
lo, hi = (int(x) for x in a.rows.split("-"))
ix = json.loads((Path(a.index_dir) / "index.json").read_text(encoding="utf-8"))
rel = next(v for k, v in sorted(ix.items()) if k.startswith(a.doc))
src = Path(rel) if Path(rel).is_absolute() else ROOT / rel
import fidelity_check as FC  # noqa: E402
FC.boot()
import column_ladder as CL  # noqa: E402
if a.no_phrases:
    import structure_geometry as SG  # noqa: E402
    SG._keep_phrases = lambda ws, hits, gut: hits

name = "one_edge_one_column" if a.kind == "regular" else "stand_with_caption"
real = getattr(CL, name)


def shown(cells, *args):
    for c in sorted((c for c in cells if "x1" in c), key=lambda c: (c["page"], c["row"], c["col"])):
        if lo <= c["row"] + 1 <= hi:
            print(f"p{c['page']} r{c['row'] + 1} c{c['col']}+{c.get('colspan', 1)} {c.get('role')!s:14} "
                  f"{c.get('_rk')!s:6} {c.get('align')!s:6} {c['x0']:.1f}-{c['x1']:.1f} {str(c.get('value'))[:30]!r}")
    return real(cells, *args)


setattr(CL, name, shown)
from app.services.excel_organized import structure_result  # noqa: E402
structure_result([(src.name, None, str(src))], renderer=a.kind)
