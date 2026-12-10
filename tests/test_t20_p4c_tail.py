"""RUN T20 Phase 4 (attempt 3): the last Organized I6 breach was a cell that
joined five printed lines from three places (a bold label, prose in the
margin, a heading further right) - `structure_engine._is_tail` glued any
line under a table row onto it by COLUMN INDEX. A tail must lie UNDER the
cell it continues (horizontal overlap with that cell's words); a line on
the row's own printed line is not judged by this (P2 rule 1)."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tests.harness import bootstrap as bs  # noqa: E402

bs.bootstrap()

import structure_engine as SE  # noqa: E402


def _w(text, x0, top, size=8.0):
    return {"text": text, "x0": x0, "x1": x0 + 4 * len(text), "top": top,
            "bottom": top + size, "size": size, "id": f"{text}{x0}{top}"}


def _ln(top, size=8.0):
    return {"top": top, "bottom": top + size, "baseline": top + size, "size": size}


ROW = [_w("Total", 170, 100), _w("Charges", 195, 100)]


def _rows():
    return [[{0: list(ROW)}]]


def test_a_wrapped_line_under_its_cell_is_a_tail():
    tail = [_w("and", 172, 109), _w("fees", 190, 109)]
    assert SE._is_tail(_ln(109), _ln(100), {0: tail}, 4, _rows(), None)


def test_a_line_beside_the_cell_is_no_tail_left_or_right():
    margin = [_w("in", 40, 109), _w("30", 50, 109), _w("days", 62, 109)]
    right = [_w("IMPORTANT", 320, 109)]
    assert not SE._is_tail(_ln(109), _ln(100), {0: margin}, 4, _rows(), None)
    assert not SE._is_tail(_ln(109), _ln(100), {0: right}, 4, _rows(), None)


def test_jitter_under_a_third_of_the_size_still_a_tail():
    # starts 2 pt right of the cell's right edge (cell x1 = 223): slack 0.33 x 8
    tail = [_w("x", 225, 109)]
    assert SE._is_tail(_ln(109), _ln(100), {0: tail}, 4, _rows(), None)


def test_a_line_on_the_rows_own_printed_line_is_not_judged_by_position():
    # overlaps the row's line vertically (same printed line): unchanged rule
    same = [_w("15", 40, 101)]
    assert SE._is_tail(_ln(101), _ln(100), {0: same}, 4, _rows(), None)
