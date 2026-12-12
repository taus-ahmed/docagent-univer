"""RUN T21 7B (run 105), checker correction C28, a refinement of C24/C27.

C24 splits ONE printed line crossing side-by-side panels into one line per
panel, but refused the whole split when any part was a lone figure (a legend
entry `9%Short-Term` of a third panel at the line's right end): the left
panel's heading was then measured against the right panel's row. C28: a lone
figure joins the NEAREST part beside it on the line; the other panels still
split at their gutters. A line of two parts, one a lone figure, is never split
(as before). True faults stay caught (tests below)."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from test_t21_7b_checker import _i5, _switch, _w  # noqa: E402
from test_t21_7b_checker_c27 import _page, _sheet  # noqa: E402


def _page28():
    """C27's page plus a legend of lone figures at x500 right of the right
    panel, `9%Leg` on the headings' printed line (top 88)."""
    return _page() + [_w("9%Leg", 500, 88), _w("2%Aa", 500, 100), _w("6%Bb", 500, 112)]


def _sheet28(row=0):
    """C27's sheet widened to J; the legend figure in J on the right panel's
    first row (I empty: a sheet gutter between them)."""
    rows = [r + [None, None] for r in _sheet()]
    rows[row][9] = "9%Leg"
    return rows


def test_c28_a_lone_figure_does_not_tie_the_panels_together():
    assert _i5(_page28(), _sheet28(), "organized") == 0
    assert _switch("C28_LONE_NEIGHBOUR", False,
                   lambda: _i5(_page28(), _sheet28(), "organized")) >= 1


def test_c28_the_lone_figure_off_its_neighbours_row_stays_caught():
    assert _i5(_page28(), _sheet28(row=4), "organized") >= 1


def test_c28_true_fault_inside_the_left_panel_stays_caught():
    rows = _sheet28()
    rows[3][3], rows[6][3] = rows[6][3], rows[3][3]     # two figures three rows off their labels
    assert _i5(_page28(), rows, "organized") >= 1


def test_c28_switch_ships_on():
    import fidelity_invariants as FI
    assert FI.C28_LONE_NEIGHBOUR is True
