"""RUN T21 phase 1 (run 22): As Printed. Invented values.

  - a paragraph is left out whole or not at all: a line of other text printed
    level with it does not leave half a sentence on the sheet;
  - one value printed right behind its label in a block of plain lines costs
    the document no column of its own; an amount, a value set apart, or a
    value whose column other cells use keeps its cell."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tests.test_t21_p1_forms import _page, _w  # noqa: E402

import as_printed as AP  # noqa: E402


# -- paragraphs ---------------------------------------------------------------

def _line(n, text, x, y, size=10.0):
    ws = []
    for k, t in enumerate(text.split()):
        ws.append(_w(f"{n}_{k}", t, x, y, size))
        x = ws[-1]["x1"] + 3
    return ws


NOTE = ["This side note has more", "words about the bill and", "how it is made up, what",
        "each part of it means, and", "whom to ask about it."]


def _cells(extra=(), note=NOTE, at=lambda i: 100 + 12 * i):
    groups = [_line(f"n{i}", t, 400, at(i)) for i, t in enumerate(note)] + list(extra)
    groups.sort(key=lambda g: g[0]["top"])
    page = _page([w for g in groups for w in g], groups)
    cells, out = AP.page_cells(page, {}, {}, paragraphs=False)
    return " ".join(c["text"] for c in cells), " ".join(w["text"] for w in out)


def test_a_title_level_with_a_side_note_does_not_cut_it():
    title = _line("t", "LARGE TITLE", 40, 113, 30.0)
    kept, left = _cells([title])
    assert kept == "LARGE TITLE"
    assert left.split() == " ".join(NOTE).split()


def test_the_text_over_a_paragraph_stays_when_it_is_not_part_of_it():
    for first in ("Notes on the bill:", "PAID IN FULL"):
        kept, _left = _cells([_line("h", first, 400, 88)])
        assert kept == first


def test_a_line_with_a_figure_stays_and_no_sentence_is_cut_elsewhere():
    title = _line("t", "LARGE TITLE", 40, 113, 30.0)
    kept, _left = _cells([title], note=["You used 640 units of", *NOTE[1:]])
    assert all(t in kept for t in ["You used 640 units of", *NOTE[1:]])       # kept together
    # the line the sentence begins on stands elsewhere: nothing more is taken
    kept, _left = _cells([title, _line("h", "The note", 430, 88)], note=["of the bill and some more", *NOTE[1:]])
    assert "of the bill and some more" in kept and "words about the bill and" in kept


# -- one value behind its label -----------------------------------------------

def _pair_case(value="40-XYZ", gap=3.0, figure=False, mates=2, second=False):
    """Three columns: a block of lines in the second, one value in the third."""
    out, src = [], []

    def put(row, col, text, x0, val=None):
        w = _w(len(src), text, x0, 100 + 12 * row)
        x1 = x0 + 5.0 * len(text)
        c = dict(text=text, x0=float(x0), x1=float(x1), page=1, top=w["top"], bottom=w["bottom"])
        src.append(dict(c, size=10.0, words=[w]))
        out.append(dict(c, row=row, col=col, value=text if val is None else val, word_ids=[w["id"]]))
        return x1
    for r in range(mates):
        put(r, 1, f"Line of text {'ab'[r]}", 300)
    end = put(mates, 1, "Office No:", 300)
    put(mates, 2, value, end + gap, 40.0 if figure else None)
    put(9, 0, "left", 40)
    if second:
        put(11, 2, "other", end + gap)
    grid = [40.0, 300.0, 353.0, 420.0]
    AP._lone_pair_is_one_text(out, src, [grid], [{1}])
    assert len(out) == len(src)
    return [c["text"] for c in out], grid


def test_a_lone_value_behind_its_label_makes_no_column():
    texts, grid = _pair_case()
    assert "Office No: 40-XYZ" in texts and len(grid) == 3


@pytest.mark.parametrize("kw", [dict(figure=True), dict(gap=30.0), dict(mates=1), dict(second=True)])
def test_other_values_keep_their_own_cell(kw):
    texts, grid = _pair_case(**kw)
    assert "Office No:" in texts and "40-XYZ" in texts and len(grid) == 4
