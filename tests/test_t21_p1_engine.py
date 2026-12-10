"""RUN T21 phase 1 - engine rules (unit tests on tiny dicts, no document).

E1 (found run 9): on a real table (headings left-aligned, amounts right-
aligned under them) `column_fold.fold_columns` folded the line where one
heading's span ends and the next heading starts, so the figure under the
first heading ended under the second. A first fix (no fold across a line two
cells of one row meet on) broke the T20 jitter property on two documents and
was reverted. The guard below keeps the rule that must survive any fix: one
cell spanning two columns never by itself stops them folding."""
from __future__ import annotations

import sys
from pathlib import Path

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


def _heading_table(date_x0):
    from tests.test_fidelity_invariants import _boot
    _boot()

    def c(row, col, span, x0, x1, text, role="table"):
        return {"page": 1, "region": "r1", "row": row, "col": col, "colspan": span,
                "x0": x0, "x1": x1, "text": text, "align": "left", "role": role}
    return [c(0, 4, 3, 672.6, 699.3, "Date", "table_header"),
            c(1, 5, 1, date_x0, 732.9, "07/24/2019"),
            c(2, 5, 1, date_x0, 732.2, "07/25/2019")]


def test_e1_a_heading_starts_in_the_column_its_figures_start_in():
    """RUN T21 run 12: figures narrowed to a later column of the span they
    share with their left-aligned heading take the heading's start along."""
    cells = _heading_table(671.2)
    import as_printed as AP
    AP._headings_follow_figures(cells)
    assert (cells[0]["col"], cells[0]["colspan"]) == (5, 2)


def test_e1_a_heading_stays_when_the_figures_are_printed_elsewhere():
    cells = _heading_table(690.0)       # not at the heading's left edge
    import as_printed as AP
    AP._headings_follow_figures(cells)
    assert (cells[0]["col"], cells[0]["colspan"]) == (4, 3)
    cells = _heading_table(671.2)
    cells[1]["col"] = 4                 # its first column is in use below it
    AP._headings_follow_figures(cells)
    assert (cells[0]["col"], cells[0]["colspan"]) == (4, 3)


def _fees_table(region, role):
    from tests.test_fidelity_invariants import _boot
    _boot()

    def c(row, col, x0, x1, text, al="left", span=1):
        return {"page": 1, "row": row, "col": col, "colspan": span, "x0": x0, "x1": x1,
                "text": text, "value": text, "align": al, "region": region, "role": role}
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
    return cells


def _fees_under_amount(cells):
    import as_printed as AP
    AP._fold_unsupported_columns(cells, [[50.0, 400.0, 438.0, 460.0, 500.0, 560.0]], [{1}])
    fees = {x["col"] for x in cells if x["text"] in ("0.00", "1.00")}
    return bool(fees & {x["col"] for x in cells if x["text"] == "Amount Processed"})


def test_e1_the_guard_is_for_tables_only():
    """RUN T21 run 12: box labels and loose text of a form (no table region)
    head no column; keeping their columns apart only widened two forms."""
    assert _fees_under_amount(_fees_table(None, "text"))


def test_e1_figures_left_of_the_next_heading_never_fold_under_it():
    """RUN T21 run 10 (E1, a TRUE fault kept as a test): a column of right-
    aligned figures that all end clearly left of where the next heading on
    its heading line starts must not fold into that heading's start column."""
    assert not _fees_under_amount(_fees_table("r1", "table"))
