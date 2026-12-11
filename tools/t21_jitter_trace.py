r"""RUN T21: the As Printed grid after each column pass, for a document as read and
with the jitter of tests/test_t20_p1_columns.py: the edges one has and the other
has not, and the cells starting at them.

    python tools\t21_jitter_trace.py SOURCE.pdf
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
import perception as P  # noqa: E402
from tests.test_t20_p1_columns import _jitter  # noqa: E402

PASSES = ("_unify_columns", "_headings_over_columns", "_one_column_figures", "_headings_follow_figures",
          "_drop_empty_columns", "_fold_unsupported_columns", "_indent_columns")


def trace(perc):
    log, seen = [], {}
    real = {n: getattr(AP, n) for n in PASSES}
    solve = AP._solve_document

    def solved(*a, **k):
        got = solve(*a, **k)
        log.append(("_solve_document", [round(x, 1) for x in got[0]], []))
        return got

    def wrap(name):
        def run(cells, *a, **k):
            out = real[name](cells, *a, **k)
            if a and isinstance(a[0], list) and a[0] and isinstance(a[0][0], list):
                seen["g"] = a[0]
            g = max(seen["g"], key=len) if "g" in seen else []
            log.append((name, [round(x, 1) for x in g],
                        [(c["page"], c["row"], c["col"], c["colspan"], c["x0"], c["x1"], c["text"][:28])
                         for c in cells]))
            return out
        return run
    AP._solve_document = solved
    for n in PASSES:
        setattr(AP, n, wrap(n))
    try:
        AP.build(perc, "x")
    finally:
        AP._solve_document = solve
        for n in PASSES:
            setattr(AP, n, real[n])
    return log


perc = P.read_document(sys.argv[1], ocr=False)
a, b = trace(copy.deepcopy(perc)), trace(_jitter(perc))
for (n, ga, ca), (_n, gb, cb) in zip(a, b):
    print(f"{n:28} {len(ga):3} / {len(gb):3}")
    if len(ga) != len(gb):
        print("   as read ", ga[:12], "\n   jittered", gb[:12])
        for c, d in zip(ca, cb):
            if (c[2], c[3]) != (d[2], d[3]) and len(ga) != len(gb):
                print("   ", c, "->", d[2:6])
                ca = None
                break
for said, log in (("as read", a), ("jittered", b)):
    cells = log[-1][2]
    rows = {}
    for c in cells:
        rows.setdefault(c[:2], {}).setdefault(c[2], []).append(c)
    both = [(k, v[0], v[1]) for k, v in rows.items() if 0 in v and 1 in v]
    print(said, "rows with a cell starting in the first AND the second column:", len(both), both[:3])
    print("   first column starts", sorted({c[4] for c in cells if c[2] == 0}))
    print("   marks:", [c for c in cells if c[6].startswith("*")][:6])
