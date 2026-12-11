"""RUN T21 P2: why a document's As Printed sheet keeps its columns - builds it and
prints, for `column_squeeze`, the columns it has, the columns it may have, and
for every column the first cell that finds no place.

    backend\\.venv\\Scripts\\python.exe tools\\t21_squeeze_trace.py --doc <key prefix>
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
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
ix = json.loads((Path(a.index_dir) / "index.json").read_text(encoding="utf-8"))
rel = next(v for k, v in sorted(ix.items()) if k.startswith(a.doc))
src = Path(rel) if Path(rel).is_absolute() else ROOT / rel

import fidelity_check as FC  # noqa: E402
FC.boot()
import column_ladder as CL  # noqa: E402
import column_squeeze as CS  # noqa: E402

real = CS.squeeze


def brief(c):
    return f"p{c['page']} r{c['row']} c{c['col']}+{c.get('colspan', 1)} {str(c['text'])[:22]!r}"


def traced(out_cells, grids, doc_pages):
    for g, pages in zip(grids, doc_pages):
        print("before: pages", pages, "columns", sorted({c["col"] for c in out_cells if c["page"] in pages}),
              "lines", len(g) - 1)
    gone = real(out_cells, grids, doc_pages)
    for g, pages in zip(grids, doc_pages):
        cells = [c for c in out_cells if c["page"] in pages]
        tol = CL._char(cells)
        print(f"gone {gone}; columns {sorted({c['col'] for c in cells})}, lines {len(g) - 1}, "
              f"allowed {CS.allowed(cells, tol)}, tol {tol:.1f}")
        for k in range(1, len(g) - 1):
            here = [c for c in cells if c["col"] == k]
            if any(CL._table(c) for c in here):
                print(k, "TABLE", brief(next(c for c in here if CL._table(c))))
                continue
            cols = {}
            for c in cells:
                cols.setdefault(c["col"], []).append(c)
            groups = {id(c): gr for cs in cols.values() for gr in CS._groups(cs, tol) for c in gr}
            why = []
            for group in CS._groups(here, tol):
                tries = []
                for step in (-1, 1):
                    m = {}
                    if not CS._push(group, step, m, cells, groups, g, tol):
                        stop = [c for c in cells if id(c) in m][-1:]
                        tries.append("stuck after " + (brief(stop[0]) if stop else "nothing"))
                    elif not CS._free(m, cells, g, tol):
                        still = [o for o in cells if id(o) not in m]
                        bad = next(c for c in cells if id(c) in m and not CL._place(
                            c, c["col"] + m[id(c)], still, g, tol, text_head=CL.NEAR_ROWS))
                        tries.append("no room for " + brief(bad))
                    else:
                        tries.append("ok")
                if "ok" not in tries:
                    why.append(" / ".join(tries))
            print(k, "held" if CL.printed_column(here, 0.6 * tol) else "loose", len(here),
                  "| " + " ;; ".join(why[:3]) if why else "each group has a place; refused as a whole")
    return gone


CS.squeeze = traced
from app.services.excel_organized import structure_result  # noqa: E402
structure_result([(src.name, None, str(src))], renderer="as_printed")
