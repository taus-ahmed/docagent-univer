r"""RUN T21: the cells whose sheet column differs between a document as read and
the same document with the jitter of tests/test_t20_p1_columns.py, right after
the grid is solved (before any column pass): both grids, then one line a cell.

    python tools\t21_jitter_rows.py SOURCE.pdf [--max 40]
"""
from __future__ import annotations

import argparse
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

ap = argparse.ArgumentParser()
ap.add_argument("source")
ap.add_argument("--max", type=int, default=40)
a = ap.parse_args()
real = AP._solve_document


def run(perc):
    got = []

    def solve(cells, *r, **k):
        lines, spans = real(cells, *r, **k)
        got.append((list(lines), [(c["page"], c["row"], round(c["x0"], 1), round(c["x1"], 1), c["align"],
                             bool(c.get("tcols")), str(c["text"])[:24], s)
                            for c, s in zip(cells, spans)]))
        return lines, spans
    AP._solve_document = solve
    try:
        AP.build(perc, "x")
    finally:
        AP._solve_document = real
    return got


p = P.read_document(a.source, ocr=False)
n = 0
for (la, ca), (lb, cb) in zip(run(copy.deepcopy(p)), run(_jitter(p))):
    print("as read ", [round(x, 1) for x in la])
    print("jittered", [round(x, 1) for x in lb])

    def span(lines, s):
        return None if s is None else (round(lines[s[0]]), round(lines[min(s[0] + s[1], len(lines) - 1)]))
    if len(ca) != len(cb):
        print("different cell counts", len(ca), len(cb))
    for c, d in zip(ca, cb):
        sa, sb = span(la, c[7]), span(lb, d[7])
        if sa and sb and max(abs(sa[0] - sb[0]), abs(sa[1] - sb[1])) > 6 and n < a.max:
            n += 1
            print(c[:7], sa, "->", d[2:4], sb)
