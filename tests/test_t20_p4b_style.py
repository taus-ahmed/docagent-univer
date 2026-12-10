"""RUN T20 Phase 4 (attempt 2, finding G2). Two things, both properties:

1. The checker's I6 compares a cell with the words it was read from: the
   shortest run of consecutive line words that spells it (a box number "1"
   printed small on the same line is not part of "$14,210."), with the same
   letter case, and only when the page does not print the same text in
   several places in different styles (then which printing it is cannot be
   told; unknown, as I5 treats a repeated text).
2. A heading cell written from a label TEXT (no words in its column) takes
   its font from the words that print that text, and a derived heading the
   printed size of what it heads - never the old fixed 11 pt."""
from __future__ import annotations

import sys
from pathlib import Path

import openpyxl
from openpyxl.styles import Font

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tests.harness import bootstrap as bs  # noqa: E402

bs.bootstrap()

import fidelity_invariants as FI  # noqa: E402
import structure_engine as SE  # noqa: E402


def _w(text, x0, top, size, bold=False, wid=None):
    return {"text": text, "x0": x0, "x1": x0 + 5 * len(text), "top": top,
            "bottom": top + size, "size": size, "bold": bold, "origin": "text",
            "id": wid if wid is not None else f"{text}{x0}"}


def test_spelling_run_is_the_words_of_the_text_not_every_word_inside_it():
    words = [_w("1", 10, 100, 4), _w("Wages", 20, 100, 4), _w("$14,210.00", 200, 100, 10, True),
             _w("4", 400, 100, 4)]
    run = FI._spelling_run(words, FI.norm("$14,210.00"))
    assert [w["text"] for w in run] == ["$14,210.00"]
    two = FI._spelling_run(words, FI.norm("1 Wages"))
    assert [w["text"] for w in two] == ["1", "Wages"]
    assert FI._spelling_run(words, "nothere") == []


def _measure_one(words, value, size, bold):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "p"
    ws["A1"] = value
    ws["A1"].font = Font(size=size, bold=bold)
    return FI.measure([{"page": 1, "words": words}], wb, kind="organized")["I6"]["breaches"]


def test_i6_judges_the_cell_by_its_own_words():
    words = [_w("1", 10, 100, 4), _w("$14,210.00", 200, 100, 10, True), _w("4", 400, 100, 4)]
    assert _measure_one(words, "$14,210.00", 10, True) == 0
    assert _measure_one(words, "$14,210.00", 4, False) >= 1        # still caught


def test_i6_text_printed_twice_in_two_styles_is_unknown():
    words = [_w("Fees", 10, 100, 10, True), _w("Paid", 40, 100, 10, True),
             _w("Fees", 10, 300, 5), _w("Paid", 40, 300, 5)]
    assert FI._styles_differ(FI._printed_styles([{"page": 1, "words": words}], "Fees Paid", {}))
    assert _measure_one(words, "Fees Paid", 5, False) == 0
    assert _measure_one(words, "Fees Paid", 20, False) == 0        # unknown either way


def test_i6_letter_case_must_match():
    words = [_w("Payment", 10, 100, 12), _w("Card", 60, 100, 12)]
    assert _measure_one(words, "Payment card", 7, False) == 0      # another printing
    assert _measure_one(words, "Payment Card", 7, False) >= 1


def test_heading_from_label_text_takes_the_printed_font():
    pool = [_w("Usage", 10, 100, 7.4), _w("Estimated", 60, 100, 7.4), _w("kWh", 120, 100, 7.4)]
    c = {"value": "Estimated", "pt": None, "bold": True}
    SE._style_from_print(c, pool, 10)
    assert c["pt"] == 7.5 and c["page_bold"] is False
    keep = {"value": "Not printed", "pt": None}
    SE._style_from_print(keep, pool, 10)
    assert keep["pt"] is None and "page_bold" not in keep             # old rule stays
    part = {"value": "Estim", "pt": None}                               # only part of a word
    SE._style_from_print(part, pool, 10)
    assert part["pt"] is None
