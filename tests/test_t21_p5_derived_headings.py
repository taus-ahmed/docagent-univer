"""RUN T21 P5: derived headings, by the owner's rule.

A heading is derived only for a table of >= 2 rows and >= 2 columns that
prints no header at all and whose columns the page labels nowhere else (the
records fold). Never a completion of a printed header row, never for a single
value. The checker (I3) allows the first and counts every other made-up
heading, also one whose word the page prints elsewhere.
"""
from __future__ import annotations

import datetime
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tests.test_fidelity_invariants import _boot  # noqa: E402

_boot()
import openpyxl  # noqa: E402

import fidelity_invariants as FI  # noqa: E402
import structure_engine as S  # noqa: E402


def _w(t, x, top):
    return {"text": t, "x0": x, "x1": x + 6 * len(t), "top": top, "bottom": top + 9.0}


def _wb(rows, check=()):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Doc"
    for r, vals in enumerate(rows, 1):
        for k, v in enumerate(vals, 1):
            if v is not None:
                ws.cell(r, k, v)
    lc = wb.create_sheet("Layout check")
    for i, s in enumerate(check, 1):
        lc.cell(i, 1, s)
    return wb


WORDS = [_w("Card", 40, 100), _w("payment", 70, 100), _w("4.60", 300, 100),
         _w("Rent", 40, 120), _w("900.00", 300, 120)]
ROWS = [["Description", "Amount"], ["Card payment", 4.6], ["Rent", 900.0]]
PAGES = [{"page": 1, "words": WORDS, "width": 612, "height": 792}]


def _i3(rows, check, words=WORDS):
    pages = [{"page": 1, "words": words, "width": 612, "height": 792}]
    return FI.measure(pages, _wb(rows, check), kind="organized")["I3"]


def test_the_allowed_heading_row_of_an_unheaded_table_is_not_counted():
    r = _i3(ROWS, ["page 1: 2 records printed over 2 lines each joined, one row per record; "
                   "header row added, not printed: Description, Amount"])
    assert r["breaches"] == 0, r


def test_without_the_listing_the_made_up_words_are_counted():
    assert _i3(ROWS, [])["breaches"] == 2


def test_a_single_derived_name_is_never_allowed():
    r = _i3([["Description"], ["Card payment"]],
            ["page 1: header row added, not printed: Description"])
    assert r["breaches"] >= 1


def test_names_off_their_heading_row_stay_counted():
    rows = [["Description", None], ["Card payment", 4.6], ["Rent", "Amount"]]
    r = _i3(rows, ["page 1: header row added, not printed: Description, Amount"])
    assert r["breaches"] == 2, r


def test_a_completed_printed_header_counts_even_when_the_word_is_printed():
    words = WORDS + [_w("Description", 40, 80)]
    rows = [["Description", "Amount 2"], ["Card payment", 4.6], ["Rent", 900.0]]
    r = _i3(rows, ["page 1: header added, not printed (derived from the column's values): "
                   "A1 Description, B1 Amount 2"], words)
    assert r["breaches"] >= 2
    assert any("made up" in e for e in r["examples"]), r


def test_self_check_counts_completions_too():
    wb = _wb(ROWS, ["page 1: header added, not printed (derived from the column's values): "
                    "A1 Description"])
    assert FI.self_check(PAGES, wb, only=("I3",))["I3"]["breaches"] >= 1


def _cell(row, col, value, role="value", rid="r3"):
    return dict(row=row, col=col, value=value, text=str(value), role=role,
                kind="header" if role == "header" else role, _rid=rid, _rk="table", size=7)


def test_engine_never_completes_a_printed_header_row():
    cells = [_cell(0, 1, "DATE", "header")]
    for r in (1, 2, 3):
        cells += [_cell(r, 0, "Item %d" % r), _cell(r, 1, datetime.datetime(2026, 1, r)),
                  _cell(r, 2, 10.5 * r)]
    n = len(cells)
    assert S._derive_headers(cells) == [] and len(cells) == n
    assert not any(c.get("_derived_header") for c in cells)
