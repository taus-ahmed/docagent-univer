"""RUN T21 Phase 4: As Printed's fixed column lines of ONE document, table by
table - page, columns, rows, cells, whether it is big (sets columns), and the
lines it made (or none) - with the heading phrase rule on or off (A/B).

    backend\\.venv\\Scripts\\python.exe tools\\t21_table_lines.py --doc NAME [--index-dir DIR] [--no-phrases]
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
ap.add_argument("--index-dir", default=str(ROOT / "docs/t21_check/dev71"))
ap.add_argument("--doc", required=True)
ap.add_argument("--no-phrases", action="store_true")
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
ix = json.loads((Path(a.index_dir) / "index.json").read_text(encoding="utf-8"))
rel = next(v for k, v in sorted(ix.items()) if k.startswith(a.doc))
src = Path(rel) if Path(rel).is_absolute() else ROOT / rel
import fidelity_check as FC  # noqa: E402
FC.boot()
import as_printed as AP  # noqa: E402
if a.no_phrases:
    import structure_geometry as SG  # noqa: E402
    SG._keep_phrases = lambda ws, hits, gut: hits

real = AP._table_lines


def shown(cells, snap, tol=None):
    fixed, mapped, mains = real(cells, snap, tol)
    tables = {}
    for c in cells:
        tc = c.get("tcols")
        if tc:
            t = tables.setdefault(id(tc), (tc, []))
            t[1].append(c)
    print(f"snap {snap:.1f} tol {tol} mains {sorted(mains)}")
    for k, (tc, cs) in sorted(tables.items(), key=lambda kv: (-len(kv[1][0]), -len({c['row'] for c in kv[1][1]}))):
        rows = sorted({c["row"] for c in cs})
        heads = [str(c.get("value"))[:14] for c in cs if c.get("role") == "table_header"][:6]
        lines = mapped.get(k)
        print(f"  p{cs[0]['page']} cols {len(tc)} rows {len(rows)} ({rows[0] + 1}-{rows[-1] + 1}) cells {len(cs)}"
              f" min_fill {AP.MIN_TABLE_FILL * len(tc)} lines {None if lines is None else [round(x) for x in lines]} {heads}")
    print("  FIXED", [round(x) for x in fixed])
    return fixed, mapped, mains


AP._table_lines = shown
real_solve = AP._solve_document


def solved(cells, *args):
    lines_x, spans = real_solve(cells, *args)
    print("  GRID", [round(x) for x in lines_x])
    return lines_x, spans


AP._solve_document = solved
from app.services.excel_organized import structure_result  # noqa: E402
structure_result([(src.name, None, str(src))], renderer="as_printed")
