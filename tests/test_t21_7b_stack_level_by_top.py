"""RUN T21 7B (run 106): a stacked form-box text (`Form <id>`) printed level with
the NEXT row of boxes, beside a tall neighbouring box (a name over three lines)
whose whole span covers it, goes to the row it is printed in when a word of
that row stands level with it and its middle is below that row's box top
(`structure_engine.STACK_LEVEL_BY_TOP`, `_row_word_level`).

Synthetic boxes and words (not from the corpus)."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tests.harness import bootstrap as bs  # noqa: E402

bs.bootstrap()

import structure_engine as SE  # noqa: E402


def _w(text, x0, top, bottom, size=7.0):
    return {"text": text, "x0": x0, "x1": x0 + 6 * len(text), "top": top,
            "bottom": bottom, "baseline": bottom, "size": size}


def _plan(f, labs=(), vals=(), parts=None):
    parts = parts if parts is not None else ([list(labs)] if labs else [])
    width = max(1, len(parts)) + 1
    return (f, list(labs), list(vals), parts, None, width, float(f["box"][0]))


def _form(part_top=70.0, row1_top=73.0, row1_word=(74.0, 81.0)):
    """Row 0: a tall name box (label at 38, a value line at 74-81) and the
    stack at x 400; row 1: a box at x 300 whose top is row1_top."""
    name = {"box": [50, 35, 290, 100]}
    stack = {"box": [398, 35, 470, 120]}
    b1 = {"box": [300, row1_top, 395, 110]}
    b2 = {"box": [300, 110, 395, 140]}
    parts = [[_w("OMB", 400, 38, 45)], [_w("Form", 400, part_top, part_top + 12, 10.0)]]
    rows = [[name, stack], [b1], [b2]]
    plans = [[_plan(name, [_w("NAME", 54, 38, 45)], [_w("STREET", 54, 74, 81)]),
              _plan(stack, parts=parts)],
             [_plan(b1, [_w("TIN", 301, *row1_word)])],
             [_plan(b2, [_w("2 Penalty", 301, 112, 119)])]]
    return rows, plans


PAGE = {"words": [{"size": 7.0}]}


def _moves(monkeypatch, on, **kw):
    monkeypatch.setattr(SE, "STACK_LEVEL_BY_TOP", on)
    rows, plans = _form(**kw)
    starts = SE._form_field_columns(plans)
    return SE._stack_part_rows(PAGE, rows, plans, starts)[2]


def test_switch_off_keeps_the_tall_neighbours_row(monkeypatch):
    assert _moves(monkeypatch, False) == {}


def test_part_goes_to_the_row_it_is_printed_in(monkeypatch):
    assert _moves(monkeypatch, True) == {(0, 1): [(0, 0), (1, 0)]}


def test_a_large_glyph_rising_above_the_box_top_still_counts(monkeypatch):
    # part 70-82, row 1's box top 74: the top is above it, the middle below
    assert _moves(monkeypatch, True, row1_top=74.0) == {(0, 1): [(0, 0), (1, 0)]}


def test_part_above_the_next_rows_band_stays(monkeypatch):
    # middle 76 above row 1's box top 78
    assert _moves(monkeypatch, True, row1_top=78.0, row1_word=(78.5, 81.0)) == {}


def test_no_word_of_the_later_row_level_stays(monkeypatch):
    # row 1's only word sits below the part: no level word
    assert _moves(monkeypatch, True, row1_word=(84.0, 91.0)) == {}


@pytest.mark.parametrize("band,hit", [((70, 82), True), ((79, 90), False)])
def test_row_word_level(band, hit):
    prow = [_plan({"box": [0, 0, 1, 1]}, [_w("A", 0, 74, 81)])]
    assert SE._row_word_level(prow, 0, (9, 9), *band) is hit


def test_ships_on_after_the_full_dev_build():
    assert SE.STACK_LEVEL_BY_TOP is True
