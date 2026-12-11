r"""RUN T21: the column folds of As Printed, step by step, for a document as read
and with the jitter of tests/test_t20_p1_columns.py: which grid line each fold
drops, and every pair `apart` keeps open at the end and why (which rule).

    python tools\t21_fold_trace.py SOURCE.pdf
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
import column_fold as CF  # noqa: E402
import perception as P  # noqa: E402
from tests.test_t20_p1_columns import _jitter  # noqa: E402

real = CF.fold_columns


def run(perc, said):
    print("=====", said)

    def fold(cells, ncols, on_merge=None, **k):
        def merged(lo):
            g = on_merge.__defaults__[0]
            print(f"  fold {lo:2}+{lo + 1:<2} drops line {g[lo + 1]:.1f} of {len(g)}")
            on_merge(lo)
        n = real(cells, ncols, merged, **k)
        at = {}
        for c in cells:
            at.setdefault(c["col"], []).append(c)
        g = on_merge.__defaults__[0]
        print("  left:", [round(x, 1) for x in g])
        for a in range(ncols() - 1):
            ca, cb = at.get(a, []), at.get(a + 1, [])
            ra = {(c["page"], c["row"]): c for c in ca}
            both = [(ra[(c["page"], c["row"])]["text"][:18], c["text"][:18], c["page"], c["row"])
                    for c in cb if (c["page"], c["row"]) in ra]
            if len(both) <= 2:
                print(f"  pair {a}|{a + 1}: {len(ca)}/{len(cb)} cells, shared rows {both},"
                      f" apart={k['apart'](ca, cb)}")
        for a in range(ncols()):
            if len(at.get(a, [])) <= 14:
                print(f"  col {a}:", [(c["page"], c["row"], round(c["x0"], 1), round(c["x1"], 1),
                                       c["text"][:22]) for c in at.get(a, [])])
        return n
    CF.fold_columns = fold
    try:
        AP.build(perc, "x")
    finally:
        CF.fold_columns = real


p = P.read_document(sys.argv[1], ocr=False)
run(copy.deepcopy(p), "as read")
run(_jitter(p), "jittered")
