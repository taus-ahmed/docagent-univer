"""RUN T21 phase 1 - engine rules (unit tests on tiny dicts, no document).

E1 (open, run 9): on a real table (headings left-aligned, amounts right-
aligned under them) `column_fold.fold_columns` folded the line where one
heading's span ends and the next heading starts, so the figure under the
first heading ended under the second. A first fix (no fold across a line two
cells of one row meet on) broke the T20 jitter property on two documents and
was reverted. The guard below keeps the rule that must survive any fix: one
cell spanning two columns never by itself stops them folding."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend" / "engine"))
import column_fold as CF  # noqa: E402


def _cell(row, col, span, text, align="left"):
    return {"row": row, "col": col, "colspan": span, "text": text, "align": align}


def test_one_cell_spanning_both_columns_still_lets_them_fold():
    # a title over cols 0-1 and labels starting only in col 0: one printed column
    cells = [_cell(0, 0, 2, "Title"), _cell(1, 0, 1, "Name"), _cell(2, 0, 1, "Date"),
             _cell(3, 1, 1, "x"), _cell(4, 1, 1, "y")]
    n = [2]

    def merged(lo):
        n[0] -= 1
    assert CF.fold_columns(cells, lambda: n[0], merged) == 1
    assert n[0] == 1


@pytest.mark.xfail(strict=True, reason="E1 open: the guard (docs/t21_check/p1r10_e1_guard.md) "
                   "made 3 sample documents worse; not committed yet")
def test_e1_figures_left_of_the_next_heading_never_fold_under_it():
    """RUN T21 run 10 (E1, a TRUE fault kept as a test): a column of right-
    aligned figures that all end clearly left of where the next heading on
    its heading line starts must not fold into that heading's start column."""
    from tests.test_fidelity_invariants import _boot
    _boot()
    import as_printed as AP

    def c(row, col, x0, x1, text, al="left", span=1):
        return {"page": 1, "row": row, "col": col, "colspan": span, "x0": x0, "x1": x1,
                "text": text, "value": text, "align": al}
    cells = []
    for r in (0, 4):     # the table twice (a heading column with 2 rows of support)
        cells += [c(r, 0, 58, 125, "Date Submitted", span=2),
                  c(r, 1, 417, 437, "Fees", "center", 2),
                  c(r, 3, 471, 551, "Amount Processed", "right", 2),
                  c(r + 1, 0, 58, 94, "04/30/18"), c(r + 1, 1, 405, 415, "ACH"),
                  c(r + 1, 2, 440, 457, "0.00", "right"),
                  c(r + 1, 4, 523, 554, "$795.80", "right"),
                  c(r + 2, 0, 58, 93, "05/01/18"), c(r + 2, 2, 440, 457, "1.00", "right"),
                  c(r + 2, 4, 518, 554, "$1,486.02", "right")]
    grid = [50.0, 400.0, 438.0, 460.0, 500.0, 560.0]
    AP._fold_unsupported_columns(cells, [grid], [{1}])
    fees = {x["col"] for x in cells if x["text"] in ("0.00", "1.00")}
    amount = {x["col"] for x in cells if x["text"] == "Amount Processed"}
    assert not fees & amount
