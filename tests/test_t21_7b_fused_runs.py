"""RUN T21 7B (run 86): the next line of a sentence whose first line was
FUSED with a line of another type size.

A large-type callout sentence printed beside a small-type picture of a
statement: the callout's first line stands at the same baseline as a line of
the picture's note text, so the line builder makes them ONE line. An earlier
stage leaves that line out with the note (listed on Layout check); the
callout's second line, a cell of its own, stayed alone on a row - half a
sentence. Run 85's rule (`_next_line_of`) compared the next line with the
removed cell's FIRST word only, which is the picture's word, far to the left.

Rule: the next line may continue any RUN of words inside the removed text (a
run breaks at a new line, a gap wider than one type size, or a type size
more than 10% apart), and lines an earlier stage left out as note or
paragraph text count as removed. Geometry only.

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

REST = "easy way to read every charge that may be"
KEPT = "Opening balance"


def _w(wid, x0, top, size, text):
    return {"id": wid, "x0": x0, "x1": x0 + 0.5 * size * len(text), "top": top,
            "bottom": top + size, "size": size, "text": text}


def _perc(rest_x=525.0, rest_size=13.0, rest_top=218.4, big_size=12.0):
    fused = [_w("s0", 119.0, 207.5, 5.85, "terms"), _w("s1", 140.0, 207.5, 5.85, "of"),
             _w("b0", 525.0, 202.5, big_size, "Service"), _w("b1", 570.0, 202.5, big_size, "fees.")]
    words = fused + [_w("r0", rest_x, rest_top, rest_size, "easy"),
                     _w("r1", rest_x + 40, rest_top, rest_size, "way"),
                     _w("k0", 119.0, 300.0, 6.0, "Opening")]
    lines = [{"id": "p1l19", "word_ids": [w["id"] for w in fused]}]
    return {"pages": [{"page": 1, "words": words, "lines": lines}]}


def _run(perc, reason="note text (not copied)", cells_extra=()):
    cells = [{"row": 16, "col": 0, "text": REST, "value": REST, "size": 13, "word_ids": ["r0", "r1"]},
             {"row": 20, "col": 0, "text": KEPT, "value": KEPT, "size": 11, "word_ids": ["k0"]},
             *cells_extra]
    out = {"pages": [cells], "plan_source": {},
           "excluded": [{"line_id": "p1l19", "text": "terms of Service fees.", "reason": reason,
                         "page": 1}]}
    S._prose_out(out, perc=perc)
    return [c["text"] for c in out["pages"][0]], out["excluded"]


def test_next_line_of_a_run_inside_a_left_out_line_leaves():
    left, excluded = _run(_perc())
    assert REST not in left and KEPT in left
    assert any(REST in str(e.get("text")) for e in excluded)      # listed, never lost


def test_next_line_of_a_whole_left_out_line_is_not_taken():
    # the next line of the note's OWN first run (same edge and size as the
    # small-type words) is that stage's business: a figure in it is data (T15)
    left, _ex = _run(_perc(rest_x=119.0, rest_size=5.85, rest_top=214.0))
    assert REST in left


def test_a_line_left_out_for_another_reason_does_not_count():
    left, _ex = _run(_perc(), reason="page header/footer (not copied)")
    assert REST in left


def test_another_left_edge_is_not_the_next_line():
    left, _ex = _run(_perc(rest_x=400.0))
    assert REST in left


def test_another_type_size_is_not_the_next_line():
    left, _ex = _run(_perc(rest_size=6.0))
    assert REST in left


def test_a_line_after_a_gap_is_not_the_next_line():
    left, _ex = _run(_perc(rest_top=260.0))
    assert REST in left


def test_switch_off_keeps_the_run_85_rule(monkeypatch):
    monkeypatch.setattr(S, "FUSED_RUNS", False)
    left, _ex = _run(_perc())
    assert REST in left


def _in_cell(perc):
    # the fused line is a CELL removed by `_prose_out` itself (a sentence)
    fused = "terms and conditions of your account may be obtained. Service fees."
    out = {"pages": [[{"row": 16, "col": 2, "text": REST, "value": REST, "size": 13,
                       "word_ids": ["r0", "r1"]},
                      {"row": 14, "col": 0, "text": fused, "value": fused, "size": 11,
                       "word_ids": ["s0", "s1", "b0", "b1"]}]], "plan_source": {}, "excluded": []}
    S._prose_out(out, perc=perc)
    return [c["text"] for c in out["pages"][0]]


def test_a_run_inside_a_removed_cell_is_a_first_line():
    assert _in_cell(_perc()) == []


def test_a_run_inside_a_removed_cell_switch_off(monkeypatch):
    monkeypatch.setattr(S, "FUSED_RUNS", False)
    assert _in_cell(_perc()) == [REST]


def test_a_row_with_a_figure_is_never_touched():
    fig = ({"row": 16, "col": 3, "text": "35.00", "value": 35.0, "size": 11, "word_ids": []},)
    left, _ex = _run(_perc(), cells_extra=fig)
    assert REST in left
