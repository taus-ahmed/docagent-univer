"""RUN T21 7B (run 85): a paragraph's next printed line leaves with it.

`structure_engine._prose_out` removes paragraph text from Organized and
lists it on Layout check. A sentence's continuation line was taken along only
when the SHEET put it right under the first line, in the same column. A
large-type sentence printed beside a small-type picture is cut by the
picture's own lines: the sheet puts them between the two halves, the first
line left and the rest stayed alone on a row (half a sentence, the owner's
"a heading and its body are kept together or both listed").

Rule (`_next_line_of`, geometry only): a cell starting in lower case whose
first word sits at the left edge of a removed cell's first word, in the same
type size, at most 0.6 of that size under its last word, is the next line
of that text and leaves with it - wherever the sheet put the two cells.

Synthetic cells and words (not from the corpus).
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tests.harness import bootstrap as bs  # noqa: E402

bs.bootstrap()

import structure_engine as S  # noqa: E402

FIRST = "The information you need is printed here in a clear,"
REST = "organized and simple format."
SEED = "See the sample statement below. Names may vary on your copy."


def _w(wid, x0, top, size, text):
    return {"id": wid, "x0": x0, "x1": x0 + 6 * len(text), "top": top,
            "bottom": top + size, "size": size, "text": text}


def _perc(rest_x=490.0, rest_size=18.0, rest_top=61.7, page=1):
    words = [_w("w0", 490.0, 40.7, 18.0, "The"), _w("w1", 720.0, 40.7, 18.0, "clear,"),
             _w("w2", 119.0, 64.0, 6.0, "JOHN"), _w("w3", 119.0, 72.0, 6.0, "May"),
             _w("w4", rest_x, rest_top, rest_size, "organized"),
             _w("w5", rest_x + 80, rest_top, rest_size, "format.")]
    pages = [{"page": 1, "words": words[:4] + ([] if page != 1 else words[4:])}]
    if page != 1:
        pages.append({"page": 2, "words": words[4:]})
    return {"pages": pages}


def _cells():
    return [
        {"row": 0, "col": 0, "text": SEED, "value": SEED, "size": 21, "word_ids": []},
        {"row": 2, "col": 0, "text": FIRST, "value": FIRST, "size": 28, "word_ids": ["w0", "w1"]},
        {"row": 4, "col": 0, "text": "JOHN B. CLIENT", "value": "JOHN B. CLIENT", "size": 11,
         "word_ids": ["w2"]},
        {"row": 5, "col": 0, "text": "Account 0000 999", "value": "Account 0000 999", "size": 11,
         "word_ids": ["w3"]},
        {"row": 6, "col": 2, "text": REST, "value": REST, "size": 28, "word_ids": ["w4", "w5"]},
    ]


def _run(perc):
    out = {"pages": [_cells()], "excluded": [], "plan_source": {}}
    S._prose_out(out, perc=perc)
    return [c["text"] for c in out["pages"][0]], out["excluded"]


def test_next_printed_line_leaves_with_its_sentence():
    left, excluded = _run(_perc())
    assert REST not in left and FIRST not in left
    assert "JOHN B. CLIENT" in left and "Account 0000 999" in left
    assert any(FIRST in e["text"] and REST in e["text"] for e in excluded)


def test_without_page_geometry_the_old_rule_holds():
    left, _ex = _run(None)
    assert FIRST not in left and REST in left


def test_another_left_edge_is_not_the_next_line():
    left, _ex = _run(_perc(rest_x=300.0))
    assert REST in left


def test_another_type_size_is_not_the_next_line():
    left, _ex = _run(_perc(rest_size=11.0))
    assert REST in left


def test_a_line_after_a_gap_is_not_the_next_line():
    left, _ex = _run(_perc(rest_top=120.0))
    assert REST in left


def test_a_line_on_another_page_is_not_the_next_line():
    left, _ex = _run(_perc(page=2))
    assert REST in left


def test_switch_off_keeps_the_old_rule(monkeypatch):
    monkeypatch.setattr(S, "PROSE_NEXT_LINE", False)
    left, _ex = _run(_perc())
    assert REST in left


def test_a_row_with_a_figure_is_never_touched():
    cells = _cells()
    cells.append({"row": 6, "col": 4, "text": "35.00", "value": 35.0, "size": 11, "word_ids": []})
    out = {"pages": [cells], "excluded": [], "plan_source": {}}
    S._prose_out(out, perc=_perc())
    assert REST in [c["text"] for c in out["pages"][0]]
