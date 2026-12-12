"""RUN T21 P3 (I22): a table's last cell that holds an answer and, set apart by
a gap wider than the line's own word gap, a marked note (`YES • See ...`) is
two facts: the answer stays in the column, the note goes to the next column,
the mark counted with the note. Evenly spaced marks are one run (gap rule)."""
from __future__ import annotations

from tests.harness import bootstrap as bs

bs.bootstrap()

import structure_engine as E  # noqa: E402


def _words(pieces, line="l0"):
    """pieces: (text, x0, x1)."""
    ws = [dict(id="w%d" % k, text=t, x0=a, x1=b, size=8.0)
          for k, (t, a, b) in enumerate(pieces)]
    return ws, {w["id"]: line for w in ws}


def test_a_mark_set_apart_by_a_wide_gap_cuts_the_cell():
    ws, lo = _words([("YES", 400, 415), ("•", 425.3, 428), ("See", 429.5, 442),
                     ("Payoffs", 444, 470), ("and", 472, 484), ("Payments", 486, 520)])
    assert E._note_at_mark(ws, lo) == 1


def test_a_mark_in_evenly_spaced_words_is_one_run():
    ws, lo = _words([("North", 400, 420), ("•", 422, 425), ("South", 427, 450),
                     ("Road", 452, 470)])
    assert E._note_at_mark(ws, lo) is None


def test_words_on_two_lines_are_not_cut():
    ws, _ = _words([("YES", 400, 415), ("•", 425.3, 428), ("See", 429.5, 442)])
    lo = {"w0": "l0", "w1": "l0", "w2": "l1"}
    assert E._note_at_mark(ws, lo) is None


def test_a_first_or_last_mark_or_two_marks_do_not_cut():
    ws, lo = _words([("•", 400, 403), ("See", 412, 430), ("note", 432, 450)])
    assert E._note_at_mark(ws, lo) is None
    ws, lo = _words([("A", 400, 405), ("|", 415, 417), ("B", 427, 432), ("|", 442, 444),
                     ("C", 454, 460)])
    assert E._note_at_mark(ws, lo) is None
