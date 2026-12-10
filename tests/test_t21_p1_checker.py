"""RUN T21 phase 1, gate honesty: checker corrections, each by a stated
property, with the TRUE faults kept as tests so a corrected checker still
catches them.

C1: a cell's x on its printed line is the word where its text's one
occurrence begins - not the smallest x of any word contained in the text."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tests.test_fidelity_invariants import _boot  # noqa: E402

_boot()
import openpyxl  # noqa: E402

import fidelity_invariants as FI  # noqa: E402


def _line(*words):
    ws, x = [], 40.0
    for t in words:
        ws.append({"text": t, "x0": x, "x1": x + 6 * len(t), "top": 100.0, "bottom": 110.0})
        x += 6 * len(t) + 5
    return ws


def _ln(*words):
    return FI.page_lines(_line(*words))[0]


def test_text_x_is_where_the_text_begins_not_an_earlier_repeated_word():
    ln = _ln("Cash", "to", "Close", "$29,677.43", "See", "Calculating", "Cash", "to", "Close")
    see = next(w["x0"] for w in ln["words"] if w["text"] == "See")
    assert FI.text_x(ln, "See Calculating Cash t") == see
    assert FI.text_x(ln, "Cash to Close $29,677.43") == ln["words"][0]["x0"]


def test_text_x_a_short_word_inside_a_longer_figure_is_not_its_place():
    ln = _ln("Other", "$6", "10", "$60", "$480")
    x60 = next(w["x0"] for w in ln["words"] if w["text"] == "$60")
    assert FI.text_x(ln, "$60") == x60


def test_text_x_a_piece_of_a_word_starts_in_that_word():
    ln = _ln("Pay", "Begin", "Date:", "02/01/2024")
    assert FI.text_x(ln, "02/0") == ln["words"][3]["x0"]


def test_text_x_printed_twice_or_absent_has_no_place():
    ln = _ln("Total", "5", "Total", "5")
    assert FI.text_x(ln, "Total5") is None
    assert FI.text_x(ln, "missing") is None


def _i5(words, rows):
    pages = [{"page": 1, "words": words, "width": 612, "height": 792}]
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Doc"
    for r, vals in enumerate(rows, 1):
        for k, v in enumerate(vals, 1):
            if v is not None:
                ws.cell(r, k, v)
    return FI.measure(pages, wb, kind="as_printed")["I5"]["breaches"]


def test_order_breach_from_a_repeated_word_is_gone_and_a_true_one_stays():
    words = _line("Cash", "to", "Close", "Includes", "Closing", "Costs.", "See", "Calculating", "Cash", "to",
                  "Close")
    # printed order kept: no breach (C1 used to report one: `Cash` at x40)
    assert _i5(words, [["Cash to Close", "Includes Closing Costs.", "See Calculating Cash to Close"]]) == 0
    # TRUE fault (kept caught): the page's last piece written first
    assert _i5(words, [["See Calculating Cash to Close", "Cash to Close", "Includes Closing Costs."]]) >= 1
