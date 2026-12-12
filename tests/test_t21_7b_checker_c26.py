"""RUN T21 phase 7B run 95, gate honesty on the I5 tail: checker correction C26
(C19's "printed apart" excuse, three gaps), with the TRUE faults kept.

C19 excuses a cell tied to a line that already gave its text to another cell
when the cell's words stand together in ANOTHER place. It missed three such
places, each seen on a DEV document and confirmed on the page words:
  (a) the other place on ANOTHER page (a footnote each page repeats);
  (b) a text wrapped onto the next line, going on under its first word;
  (c) one word printed in two pieces (`Co` over `de`, a sideways caption);
and the line's own print may be a cell NEARER the line's home row (itself
still judged) rather than one on the home row."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tests.test_fidelity_invariants import _boot  # noqa: E402

_boot()
import openpyxl  # noqa: E402

import fidelity_invariants as FI  # noqa: E402


def _w(t, x, top, h=9.0, wd=None):
    return {"text": t, "x0": x, "x1": x + (wd if wd is not None else 6 * len(t)), "top": top, "bottom": top + h}


def _i5(pages_words, rows, kind):
    pages = [{"page": i, "words": ws, "width": 612, "height": 792} for i, ws in enumerate(pages_words, 1)]
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Doc"
    for r, vals in enumerate(rows, 1):
        for k, v in enumerate(vals, 1):
            if v is not None:
                ws.cell(r, k, v)
    return FI.measure(pages, wb, kind=kind)["I5"]["breaches"]


def _switch(name, value, fn):
    old = getattr(FI, name)
    setattr(FI, name, value)
    try:
        return fn()
    finally:
        setattr(FI, name, old)


# (a) + (b): a note printed whole on page 1's line, wrapped on page 2 --------

NOTE = ["Note", "about", "the", "price", "changes", "goes", "on"]


def _run(words, x, top):
    out = []
    for t in words:
        out.append(_w(t, x, top))
        x = out[-1]["x1"] + 4                                          # a word gap
    return out


def _note_pages(page2=True):
    p1 = _run(NOTE, 40, 100) + [_w("$10", 450, 100)]
    p1 += [_w("Other", 40, 140), _w("$20", 450, 140)]
    p2 = _run(NOTE[:5], 40, 100)                                       # 'changes' ends far right
    p2 += _run(NOTE[5:], 40, 110)                                      # wrapped under 'Note'
    p2 += [_w("Last", 40, 160), _w("$30", 450, 160)]
    if not page2:
        p2 = [_w("Last", 40, 160), _w("$30", 450, 160)]
    return [p1, p2]


TEXT = " ".join(NOTE)
NOTE_SHEET = [[TEXT, "$10"], ["Other", "$20"], [None, None], [None, None], ["Last", "$30"], [TEXT, None]]


def test_c26_a_note_another_page_prints_wrapped_is_no_breach():
    assert _i5(_note_pages(), NOTE_SHEET, "organized") == 0
    # each half of the correction is needed
    assert _switch("C26_ANY_PAGE", False, lambda: _i5(_note_pages(), NOTE_SHEET, "organized")) >= 1
    assert _switch("C26_WRAP", False, lambda: _i5(_note_pages(), NOTE_SHEET, "organized")) >= 1


def test_c26_true_fault_kept_when_no_other_page_prints_it():
    assert _i5(_note_pages(page2=False), NOTE_SHEET, "organized") >= 1


# (c) + nearer: a caption word printed whole on a line and in pieces below ---

def _caption_page(pieces=True):
    ws = [_w("Alpha", 40, 100), _w("Code", 200, 100), _w("Beta", 300, 100)]
    # two caption lines touching each other; a sideways `Co` over `de` stands
    # one piece on each
    ws += [_w("Gamma", 40, 140, h=6.0), _w("Delta", 40, 147)]
    if pieces:
        ws += [_w("Co", 200, 140, h=6.0, wd=2.5), _w("de", 200, 147, h=6.0, wd=2.5)]
    return [ws]


# the line's print one row above its home row (a small true fault, kept), the
# pieces' print further down
CAPTION_SHEET = [[None, "Code", None], ["Alpha", None, "Beta"], ["Gamma"], ["Delta", "Code"]]


def test_c26_a_word_printed_in_pieces_is_another_print():
    assert _i5(_caption_page(), CAPTION_SHEET, "as_printed") == 1          # row 1's, true
    assert _switch("C26_PIECES", False, lambda: _i5(_caption_page(), CAPTION_SHEET, "as_printed")) == 2
    assert _switch("C26_NEARER", False, lambda: _i5(_caption_page(), CAPTION_SHEET, "as_printed")) == 2


def test_c26_pieces_true_fault_kept_without_a_second_print():
    assert _i5(_caption_page(pieces=False), CAPTION_SHEET, "as_printed") == 2


def test_c26_one_letter_pieces_are_not_a_word():
    ws = _caption_page(pieces=False)[0] + [_w("C", 200, 140, h=6.0, wd=2.5), _w("ode", 200, 147, h=6.0, wd=2.5)]
    assert _i5([ws], CAPTION_SHEET, "as_printed") == 2
