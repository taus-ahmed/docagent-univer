"""RUN T21 Phase 4: As Printed cells of sheet rows R1-R2 of ONE document as
the grid solver sees them: text, x0-x1, align, table columns it covers, the
grid x its table edges map to, and the solved span (grid lines).

    backend\.venv\Scripts\python.exe tools\t21_table_cells.py --doc NAME --rows R1 R2 [--index-dir DIR]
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
ap.add_argument("--index-dir", default=str(ROOT / "docs/t21_check/dev77"))
ap.add_argument("--doc", required=True)
ap.add_argument("--rows", nargs=2, type=int, required=True)
a = ap.parse_args()
out = sys.stdout
out.reconfigure(encoding="utf-8")
ix = json.loads((Path(a.index_dir) / "index.json").read_text(encoding="utf-8"))
rel = next(v for k, v in sorted(ix.items()) if k.startswith(a.doc))
src = Path(rel) if Path(rel).is_absolute() else ROOT / rel
import fidelity_check as FC  # noqa: E402
FC.boot()
import as_printed as AP  # noqa: E402

real_tl = AP._table_lines
seen = {}


def tl(cells, snap, tol=None):
    r = real_tl(cells, snap, tol)
    seen["mapped"] = r[1]
    return r


AP._table_lines = tl
real_solve = AP._solve_document


def solved(cells, *args):
    lines_x, spans = real_solve(cells, *args)
    mapped = seen.get("mapped", {})
    out.write(f"GRID {[round(x) for x in lines_x]}\n")
    for c, sp in zip(cells, spans):
        if not (a.rows[0] - 1 <= c["row"] <= a.rows[1] - 1):
            continue
        tc = c.get("tcols")
        ts = AP._table_span(c, tc) if tc else None
        m = mapped.get(id(tc)) if tc else None
        mx = [round(m[ts[0]]), round(m[ts[1] + 1])] if (m and ts) else None
        out.write(f"r{c['row'] + 1} {str(c.get('text'))[:16]!r:18} x {c['x0']:.0f}-{c['x1']:.0f} {c['align']:6} "
                  f"tspan {ts} map {mx} span {sp} role {c.get('role')}\n")
    return lines_x, spans


AP._solve_document = solved
from app.services.excel_organized import structure_result  # noqa: E402
structure_result([(src.name, None, str(src))], renderer="as_printed")
