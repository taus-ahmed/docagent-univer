r"""RUN T21: where each grid line of the As Printed solve comes from, for a
document as read and with the jitter of tests/test_t20_p1_columns.py: a table's
own column (fixed), a shared free edge, or a row that had no room left (extra).

    python tools\t21_jitter_lines.py SOURCE.pdf
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(ROOT))
import fidelity_check as F  # noqa: E402

F.boot()
sys.stdout.reconfigure(encoding="utf-8")
import as_printed as AP  # noqa: E402
import grid_solver as GS  # noqa: E402
import perception as P  # noqa: E402
from tests.test_t20_p1_columns import _jitter  # noqa: E402

real, tables = GS._compact_lines, AP._table_lines


def run(perc, said):
    print("=====", said)

    def lines(edges, extra, fixed, tol, snap, min_support, micro):
        out = real(edges, extra, fixed, tol, snap, min_support, micro)
        print(f"  tol {tol:.2f} snap {snap:.2f} micro {micro:.2f} fixed", [round(x, 1) for x in fixed])
        loose = [(x, w) for x, w in edges if all(abs(x - f) > snap for f in fixed)]
        print("   free clusters", [(round(x, 1), n, b) for x, n, b in GS.cluster_counted(loose, tol)
                                   if n >= min_support - 1 or b >= 2], "need", min_support)
        for g in GS._groups(edges, tol):
            near = [x for x, _w in g if any(abs(x - f) <= snap for f in fixed)]
            if near and len(near) < len(g) and len(g) > 2:
                print("   group across the snap distance:", [round(x, 1) for x, _w in g])
        print("   extra", [round(x, 1) for x, _w in extra])
        print("   lines", [round(x, 1) for x in out])
        return out

    def tlines(cells, snap, tol=None):
        got = tables(cells, snap, tol)
        seen = {}
        for c in cells:
            if c.get("tcols"):
                seen.setdefault(id(c["tcols"]), (c["page"], c["tcols"]))
        for p, t in seen.values():
            print("   table p", p, [tuple(round(v, 1) for v in x) if isinstance(x, (tuple, list))
                                    else x for x in t][:20])
        return got
    GS._compact_lines, AP._table_lines = lines, tlines
    try:
        AP.build(perc, "x")
    finally:
        GS._compact_lines, AP._table_lines = real, tables


p = P.read_document(sys.argv[1], ocr=False)
run(copy.deepcopy(p), "as read")
run(_jitter(p), "jittered")
