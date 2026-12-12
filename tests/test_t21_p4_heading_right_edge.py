"""RUN T21 Phase 4 (run 47): a table heading and its body printed on ONE
RIGHT edge stand in one sheet column.

Fault seen on a scanned statement: a cheque table's `Date` heading and its
dates end on one right edge; another table's grid line cuts the span they
share, `_one_column_figures` narrows the dates to the column holding their
printed edge, and the heading stayed on the span's first column - an empty
column under the heading, the dates one column to its right. The left-edge
twin of this rule (run 12, E1) did not apply: heading and dates do not start
together. Properties only; no document is named."""
from __future__ import annotations


def _ap():
    from tests.test_fidelity_invariants import _boot
    _boot()
    import as_printed as AP
    return AP


def c(row, col, span, x0, x1, text, role="table", align="left", region="r1"):
    return {"page": 1, "region": region, "row": row, "col": col, "colspan": span,
            "x0": x0, "x1": x1, "text": text, "align": align, "role": role}


def test_heading_on_the_right_edge_of_its_dates_follows_them():
    AP = _ap()
    cells = [c(0, 7, 2, 475.0, 504.0, "Date", "table_header"),
             c(1, 8, 1, 455.0, 504.0, "07/19/19"),
             c(2, 8, 1, 455.0, 505.0, "07/16/19")]
    assert AP._headings_follow_figures(cells) == 1
    assert (cells[0]["col"], cells[0]["colspan"]) == (8, 1)


def test_right_aligned_heading_over_right_aligned_figures_ends_with_them():
    AP = _ap()
    cells = [c(0, 9, 3, 563.0, 610.0, "Amount", "table_header", "right"),
             c(1, 10, 1, 562.0, 609.0, "$114.00", align="right"),
             c(2, 10, 1, 552.0, 608.0, "$1,046.66", align="right")]
    AP._headings_follow_figures(cells)
    assert (cells[0]["col"], cells[0]["colspan"]) == (10, 1)


def test_heading_wider_to_the_left_than_its_body_stays():
    """A heading that starts well left of its figures has text over the
    columns before them: it keeps its span."""
    AP = _ap()
    cells = [c(0, 7, 2, 400.0, 504.0, "Transaction Date", "table_header"),
             c(1, 8, 1, 455.0, 504.0, "07/19/19"),
             c(2, 8, 1, 455.0, 504.0, "07/16/19")]
    assert AP._headings_follow_figures(cells) == 0
    assert (cells[0]["col"], cells[0]["colspan"]) == (7, 2)


def test_body_on_another_right_edge_keeps_the_heading():
    AP = _ap()
    cells = [c(0, 7, 2, 475.0, 504.0, "Date", "table_header"),
             c(1, 8, 1, 455.0, 530.0, "07/19/19"),
             c(2, 8, 1, 455.0, 530.0, "07/16/19")]
    assert AP._headings_follow_figures(cells) == 0


def test_a_second_table_below_in_the_same_region_is_not_its_body():
    """The body of a heading ends at the next heading row under its span: a
    second table of the region, set in other columns, does not hold it."""
    AP = _ap()
    cells = [c(0, 9, 2, 563.0, 610.0, "Amount", "table_header", "right"),
             c(1, 10, 1, 562.0, 609.0, "$114.00", align="right"),
             c(2, 10, 1, 552.0, 608.0, "$1,046.66", align="right"),
             c(4, 9, 1, 520.0, 560.0, "Amount", "table_header", "right"),
             c(5, 9, 1, 500.0, 560.0, "11,373.85", align="right"),
             c(6, 9, 1, 500.0, 560.0, "10,120.07", align="right")]
    AP._headings_follow_figures(cells)
    assert (cells[0]["col"], cells[0]["colspan"]) == (10, 1)


def test_rule_off_case_shows_the_fault():
    """Without the right-edge branch (body on the left edge test only), the
    heading of the first case stays on the empty column."""
    AP = _ap()
    cells = [c(0, 7, 2, 475.0, 504.0, "Date", "table_header"),
             c(1, 8, 1, 455.0, 504.0, "07/19/19"),
             c(2, 8, 1, 455.0, 505.0, "07/16/19")]
    char = (cells[0]["x1"] - cells[0]["x0"]) / 4
    assert any(abs(x["x0"] - cells[0]["x0"]) > char for x in cells[1:])
