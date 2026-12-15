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
