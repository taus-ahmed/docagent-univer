"""RUN T21 7B (run 104): a paragraph's first line leaves with its next line
even when a figure of ANOTHER label shares its sheet row.

`structure_engine._prose_out` never touched a row holding a figure (a
transaction's description is never prose). A two-line footnote whose first
line the sheet levelled onto a summary row (`* Appreciation ... and` |
`Withdrawals` | -1,082.86) kept that line on the sheet while its second line
was left out and listed: one paragraph cut in two.

Rule (`_prose_first_lines`, switch PROSE_FIRST_LINE): the line leaves when it
reads as prose, the page prints its NEXT line (geometry, `_next_line_of`)
and that line is already left out, and every figure of its row has another
text cell strictly between it and the line. Its list mark right before it
leaves too. Synthetic cells and words (not from the corpus).
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tests.harness import bootstrap as bs  # noqa: E402

bs.bootstrap()

import structure_engine as S  # noqa: E402

FIRST = "Changes in the market price of your holdings plus any payments and"
NEXT = "income earned during the whole reporting period."
LABEL = "Withdrawals"


def _w(wid, x0, top, size, text):
    return {"id": wid, "x0": x0, "x1": x0 + 4 * len(text), "top": top,
            "bottom": top + size, "size": size, "text": text}


def _perc(next_x=40.0, next_top=108.0):
    words = [_w("m", 30.0, 100.0, 7.0, "*"),
             _w("a0", 40.0, 100.0, 7.0, "Changes"), _w("a1", 260.0, 100.0, 7.0, "and"),
             _w("b0", next_x, next_top, 7.0, "income"), _w("b1", next_x + 150, next_top, 7.0, "period."),
             _w("l0", 330.0, 100.0, 9.0, LABEL), _w("f0", 420.0, 100.0, 9.0, "-1,082.86"),
             _w("f1", 480.0, 100.0, 9.0, "-1,401.11")]
    return {"pages": [{"page": 1, "words": words}]}


def _cells(label=True, figure_col=3):
    row = [{"row": 0, "col": 0, "text": "*", "value": "*", "word_ids": ["m"]},
           {"row": 0, "col": 1, "text": FIRST, "value": FIRST, "word_ids": ["a0", "a1"]},
           {"row": 0, "col": figure_col, "text": "-1,082.86", "value": -1082.86, "word_ids": ["f0"]},
           {"row": 0, "col": figure_col + 1, "text": "-1,401.11", "value": -1401.11, "word_ids": ["f1"]}]
    if label:
        row.append({"row": 0, "col": 2, "text": LABEL, "value": LABEL, "word_ids": ["l0"]})
    return row + [{"row": 2, "col": 1, "text": NEXT, "value": NEXT, "word_ids": ["b0", "b1"]}]


def _run(cells, perc, on=True, monkeypatch=None):
    if monkeypatch is not None:
        monkeypatch.setattr(S, "PROSE_FIRST_LINE", on)
    out = {"pages": [cells], "excluded": [], "plan_source": {}}
    S._prose_out(out, perc=perc)
    return [c["text"] for c in out["pages"][0]], out["excluded"]


def test_first_line_leaves_with_its_next_line(monkeypatch):
    left, excluded = _run(_cells(), _perc(), monkeypatch=monkeypatch)
    assert FIRST not in left and NEXT not in left and "*" not in left
    # the label and its figures stay
    assert LABEL in left and "-1,082.86" in left and "-1,401.11" in left
    # listed ONCE, whole: first line before its next line
    hits = [e["text"] for e in excluded if FIRST in e["text"]]
    assert len(hits) == 1 and NEXT in hits[0] and hits[0].index(FIRST) < hits[0].index(NEXT)


def test_switch_off_keeps_the_old_cut(monkeypatch):
    left, _ = _run(_cells(), _perc(), on=False, monkeypatch=monkeypatch)
    assert FIRST in left and NEXT not in left


def test_figure_right_beside_the_line_still_protects_it(monkeypatch):
    # no text between: the figure may be the line's own (a description and its amount)
    left, _ = _run(_cells(label=False, figure_col=2), _perc(), monkeypatch=monkeypatch)
    assert FIRST in left


def test_next_line_printed_elsewhere_is_no_next_line(monkeypatch):
    # the removed sentence starts far from the line's left edge: not its next line
    left, _ = _run(_cells(), _perc(next_x=200.0), monkeypatch=monkeypatch)
    assert FIRST in left


def test_without_page_geometry_nothing_changes(monkeypatch):
    left, _ = _run(_cells(), None, monkeypatch=monkeypatch)
    assert FIRST in left


@pytest.mark.parametrize("text", ["Withdrawals", "Total due 12 May"])
def test_not_prose_is_never_taken(monkeypatch, text):
    cells = _cells()
    cells[1] = dict(cells[1], text=text, value=text)
    left, _ = _run(cells, _perc(), monkeypatch=monkeypatch)
    assert text in left


def test_ships_on():
    assert S.PROSE_FIRST_LINE is True
