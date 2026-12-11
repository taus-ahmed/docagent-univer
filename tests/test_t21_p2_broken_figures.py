"""RUN T21 Phase 2 (run 25): an amount broken over two lines in its drawn box is
one figure in Organized too (engine/broken_figures.py). Invented words only."""
from __future__ import annotations

import pytest

from tests.harness import bootstrap as bs

bs.bootstrap()

import broken_figures as BR  # noqa: E402
import structure_engine as S  # noqa: E402

BOX = dict(x0=90, x1=140, top=88, bottom=120)


def _w(i, text, x0, x1, bottom):
    return dict(id=i, text=text, x0=x0, x1=x1, top=bottom - 10, bottom=bottom, baseline=bottom - 2, size=10)


def _page(up, low, boxes=(BOX,)):
    words = [_w("a", up, 100, 138, 101), _w("b", low, 130, 138, 114), _w("n", "Payout", 10, 40, 112),
             _w("z", "Thanks", 10, 40, 140)]
    by = dict((w["id"], w) for w in words)
    cells = [S._cell(r, c, [by[i]], 10.0, "mdy") for i, r, c in (("a", 4, 1), ("n", 5, 0), ("b", 5, 1), ("z", 7, 0))]
    return dict(page=1, words=words, boxes=list(boxes), lines=[]), cells


@pytest.mark.parametrize("up,low,want", [("$5,182.6", "5", 5182.65), ("$144,58", "3.00", 144583.0),
                                         ("1,200.", "00", 1200.0)])
def test_the_two_halves_are_one_amount_beside_its_label(up, low, want):
    page, cells = _page(up, low)
    assert BR.join(cells, page, 10.0, "mdy") == 1
    got = [c for c in cells if isinstance(c["value"], (int, float))]
    label = [c for c in cells if c["text"] == "Payout"][0]
    assert [c["value"] for c in got] == [want]
    assert got[0]["row"] == label["row"] and got[0]["word_ids"] == ["a", "b"]
    assert sorted({c["row"] for c in cells}) == [4, 6]        # the emptied row is gone


@pytest.mark.parametrize("up,low", [("5,182.60", "5"), ("12", "7"), ("12.50", "10.00")])
def test_two_amounts_of_one_box_stay_two(up, low):
    page, cells = _page(up, low)
    assert BR.join(cells, page, 10.0, "mdy") == 0 and len(cells) == 4


def test_nothing_is_joined_outside_a_box():
    page, cells = _page("12.5", "0", boxes=())
    assert BR.join(cells, page, 10.0, "mdy") == 0


def test_a_figure_in_parentheses_takes_no_second_sign():
    ws = [dict(text="-", x0=10, x1=13, size=10), dict(text="(18)", x0=16, x1=30, size=10)]
    assert len(S._operators_apart([(ws, "text")])) == 2
