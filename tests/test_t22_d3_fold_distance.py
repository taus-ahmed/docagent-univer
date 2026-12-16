"""RUN T22 D3 rule 1 (columns by position): when several neighbouring
column pairs may fold (they share no row), the pair whose printed edges are
CLOSEST folds first. The old order (fewest rows first) let a column absorb a
far neighbour, after which it shared a row with its true printed neighbour
and never reached it. Synthetic geometry, neutral text."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "backend", ROOT / "backend" / "engine"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import column_fold as CF  # noqa: E402


def cell(col, row, x0, text="word", align="left", colspan=1):
    return {"col": col, "row": row, "colspan": colspan, "x0": x0,
            "x1": x0 + 6 * len(text), "align": align, "text": text}


def three_columns():
    """A at x=10 (rows 0-2 and 20), B at x=12 (rows 10-12: the same printed
    edge as A, never on A's rows), C at x=80 (rows 20-21: far away, never
    on B's rows, but on A's row 20)."""
    a = [cell(0, r, 10, "alpha") for r in (0, 1, 2, 20)]
    b = [cell(1, r, 12, "beta") for r in (10, 11, 12)]
    c = [cell(2, r, 80, "gamma") for r in (20, 21)]
    return a + b + c


def fold(cells):
    return CF.fold_columns(cells, lambda: max(c["col"] + c["colspan"] for c in cells),
                           align=lambda c: c.get("align"),
                           edges=lambda c: (c["x0"], c["x1"]))


@pytest.fixture
def switch(monkeypatch):
    def set_(v):
        monkeypatch.setattr(CF, "FOLD_BY_DISTANCE", v)
    return set_


def test_the_closest_pair_folds_first(switch):
    switch(True)
    cells = three_columns()
    assert fold(cells) == 1
    assert {c["col"] for c in cells if c["text"] == "beta"} == {0}   # with A, its printed edge
    assert {c["col"] for c in cells if c["text"] == "gamma"} == {1}


def test_the_old_order_followed_row_counts(switch):
    """The old code folds B into C (fewer rows) and B never reaches A."""
    switch(False)
    cells = three_columns()
    assert fold(cells) == 1
    assert {c["col"] for c in cells if c["text"] == "beta"} == {1}


def test_a_centred_or_spanning_cell_is_no_column_position():
    cells = [cell(0, 0, 10, "alpha"), cell(0, 1, 300, "title", align="center"),
             cell(0, 2, 20, "wide", colspan=2), cell(1, 3, 40, "beta")]
    pe = CF._printed_edges(cells, lambda c: c.get("align"),
                           lambda c: (c["x0"], c["x1"]), lambda c: False)
    assert pe[0] == (False, 10, 40)
    assert CF._edge_distance(pe, 0) == 30


def test_right_edges_for_figures_and_unmeasured_pairs_last():
    cells = [cell(0, 0, 10, "100", align="right"), cell(1, 1, 30, "2000", align="right")]
    pe = CF._printed_edges(cells, lambda c: c.get("align"),
                           lambda c: (c["x0"], c["x1"]), CF.figure_text)
    assert CF._edge_distance(pe, 0) == abs((10 + 18) - (30 + 24))
    assert CF._edge_distance(pe, 1) == float("inf")


def four_columns():
    """RUN T23 R3: B (x=50) and C (x=52) share a printed edge, but folding
    them first makes BC share a row with A (row 4) and with D (rows 2-3):
    3 columns. The row-count order folds A-B and then C-D: 2 columns."""
    a = [cell(0, r, 10, "alpha") for r in (0, 1, 4)]
    b = [cell(1, r, 50, "beta") for r in (2, 3)]
    c = [cell(2, r, 52, "gamma") for r in (4, 5, 6, 7)]
    d = [cell(3, r, 100, "delta") for r in (2, 3)]
    return a + b + c + d


def test_position_never_strands_a_column(switch):
    switch(True)
    cells = four_columns()
    assert fold(cells) == 2                       # as many folds as the row order
    assert max(c["col"] for c in cells) == 1
    switch(False)
    again = four_columns()
    assert fold(again) == 2
    assert [c["col"] for c in cells] == [c["col"] for c in again]


def test_trial_folds_leave_no_trace_and_tell_on_merge_once(switch):
    switch(True)
    cells = three_columns()
    told = []
    n = [3]

    def merged(lo):
        told.append(lo)
        n[0] -= 1
    assert CF.fold_columns(cells, lambda: n[0], merged, align=lambda c: c.get("align"),
                           edges=lambda c: (c["x0"], c["x1"])) == 1
    assert told == [0] and n[0] == 2
    assert {c["col"] for c in cells if c["text"] == "beta"} == {0}


def mixed_columns():
    """RUN T23 R3: A holds right-aligned figures at x 207-249, B left-aligned
    text at x 236-284 (printed UNDER A: the boxes share 13 pt), C right-aligned
    figures at x 276-294 (B only ends beside it: 8 pt shared). A and C share
    row 20, so one fold only."""
    a = [cell(0, r, 207, "1000000", align="right") for r in (0, 1, 2, 20)]
    b = [cell(1, r, 236, "textword") for r in (10, 11, 12)]
    c = [cell(2, r, 276, "100", align="right") for r in (20, 21)]
    return a + b + c


def test_a_mixed_pair_is_judged_by_its_shared_extent(switch):
    """The old distance took the nearer of the two RAGGED edges (B's right
    edge 10 pt from C's) and folded B into C; B is printed under A."""
    switch(True)
    cells = mixed_columns()
    assert fold(cells) == 1
    assert {c["col"] for c in cells if c["text"] == "textword"} == {0}
    pe = CF._printed_edges(mixed_columns(), lambda c: c.get("align"),
                           lambda c: (c["x0"], c["x1"]), lambda c: False)
    assert CF._edge_distance(pe, 0) == 236 - 249
    assert CF._edge_distance(pe, 1) == 276 - 284
