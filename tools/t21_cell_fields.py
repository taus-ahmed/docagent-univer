"""RUN T21 Phase 4: print the fields (align, role, region, x0, x1, col,
colspan) of the As Printed cells matching REGEX on sheet rows R1-R2, as they
are when `_headings_follow_figures` is called.

    backend\.venv\Scripts\python.exe tools\t21_cell_fields.py --doc NAME --rows R1 R2 --re REGEX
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
real = AP._headings_follow_figures


def w(cells):
    for c in cells:
        if a.rows[0] - 1 <= c.get("row", -1) <= a.rows[1] - 1 and pat.search(str(c.get("text"))):
            out.write(f"r{c['row'] + 1} {str(c.get('text'))[:14]!r} al {c.get('align')} role {c.get('role')} "
                      f"reg {c.get('region')} x {c['x0']:.1f}-{c['x1']:.1f} c{c['col']}+{c.get('colspan', 1)}\n")
    return real(cells)


AP._headings_follow_figures = w
from app.services.excel_organized import structure_result  # noqa: E402
structure_result([(src.name, None, str(src))], renderer="as_printed")
