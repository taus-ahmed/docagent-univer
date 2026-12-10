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


# C2: a printed line no longer grows without bound (bounded grouping, I5 only)

def _w(t, x, top, h=9.0):
    return {"text": t, "x0": x, "x1": x + 6 * len(t), "top": top, "bottom": top + h}


def _rows3():
    """Three printed rows 11.5 pt apart and one drawn `[ ]` box 28 pt tall
    beside them (it overlaps all three)."""
    return [_w("TOTAL", 60, 437.5), _w("52,000.00", 250, 437.5),
            _w("F&A", 60, 449.1), _w("18,200.00", 250, 449.1),
            _w("Total", 60, 460.5), _w("70,200.00", 250, 460.5),
            _w("[ ]", 166, 440.7, h=27.9)]


def test_c2_a_tall_box_does_not_bridge_printed_rows():
    assert len(FI.page_lines(_rows3())) == 1                 # the job's grouping: unchanged
    lines = FI.page_lines(_rows3(), bounded=True)
    # the box joins the row holding its centre, without widening it
    assert [ln["compact"] for ln in lines] == [FI.norm("TOTAL52,000.00"), FI.norm("F&A[ ]18,200.00"),
                                               FI.norm("Total70,200.00")]
    assert lines[1]["bottom"] - lines[1]["top"] == 9.0


def test_c2_a_chain_of_overlapping_words_stops_at_twice_the_line_height():
    words = [_w(f"w{i}", 40 + 30 * i, 100 + 3 * i) for i in range(10)]    # a staircase, 3 pt per word
    assert len(FI.page_lines(words)) == 1
    assert all(ln["bottom"] - ln["top"] <= 18.0 for ln in FI.page_lines(words, bounded=True))


def test_c2_three_rows_written_as_three_rows_no_breach_and_true_fault_still_caught():
    words = _rows3()
    assert _i5(words, [["TOTAL", "52,000.00"], ["F&A", "18,200.00"], ["Total", "70,200.00"]]) == 0
    # TRUE fault (kept caught): two figures swapped between printed rows
    assert _i5(words, [["TOTAL", "52,000.00"], ["F&A", "70,200.00"], ["Total", "18,200.00"]]) >= 1


# C4: a value printed on several lines goes to the line printing most of its
# own row's other values (As Printed only)

def test_c4_shared_value_follows_its_own_row_and_a_true_fault_stays():
    words = [_w("2937", 36, 192), _w("06/16/2026", 100, 192), _w("917846", 300, 192), _w("2,480.00", 370, 192),
             _w("2938", 36, 213), _w("06/17/2026", 100, 213), _w("917846", 300, 213), _w("2,400.00", 370, 213)]
    good = [["2937", "06/16/2026", "917846", "2,480.00"], ["2938", "06/17/2026", "917846", "2,400.00"]]
    assert _i5(words, good) == 0
    # TRUE fault (kept caught): a record's own figure written on the other record's row
    bad = [["2937", "06/16/2026", "917846", "2,400.00"], ["2938", "06/17/2026", "917846", "2,480.00"]]
    assert _i5(words, bad) >= 1


# C3: one printed line holding several records side by side (Organized writes
# one record per row) is not a row fault; a record split over rows still is

def _i5_org(words, rows):
    pages = [{"page": 1, "words": words, "width": 612, "height": 792}]
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Doc"
    for r, vals in enumerate(rows, 1):
        for k, v in enumerate(vals, 1):
            if v is not None:
                ws.cell(r, k, v)
    return FI.measure(pages, wb, kind="organized")["I5"]["breaches"]


def _snake():
    return [_w("4416", 44, 771), _w("07/08/19", 100, 771), _w("$100.00", 170, 771),
            _w("4419", 226, 771), _w("07/09/19", 280, 771), _w("$266.00", 350, 771),
            _w("4420", 407, 771), _w("07/10/19", 460, 771), _w("$69.13", 540, 771)]


_SNAKE_ROWS = [["4416", "07/08/19", "$100.00"], ["4419", "07/09/19", "$266.00"],
               ["4420", "07/10/19", "$69.13"]]


def test_c3_side_by_side_records_one_per_row_is_no_breach():
    assert _i5_org(_snake(), _SNAKE_ROWS) == 0


def test_c3_true_faults_still_caught():
    # a record's figure on another record's row: spans overlap
    bad = [["4416", "07/08/19", "$266.00"], ["4419", "07/09/19", "$100.00"], ["4420", "07/10/19", "$69.13"]]
    assert _i5_org(_snake(), bad) >= 1
    # one record split over two rows: the pieces share no columns
    # (two rows apart: Organized tolerates one row of offset, T20 definition)
    split = [["4416", "07/08/19", None], [None, None, None], [None, None, "$100.00"]]
    assert _i5_org(_snake()[:3], split) >= 1
    # the side-by-side rule is Organized only: As Printed keeps one line one row
    wb_rows = _SNAKE_ROWS
    pages = [{"page": 1, "words": _snake(), "width": 612, "height": 792}]
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Doc"
    for r, vals in enumerate(wb_rows, 1):
        for k, v in enumerate(vals, 1):
            ws.cell(r, k, v)
    wb._t20_as_printed = True
    assert FI.measure(pages, wb, kind="as_printed")["I5"]["breaches"] >= 1


def test_c3_helper_properties():
    S = FI._side_by_side_records
    assert S([(1, 1, 10), (1, 2, 50), (2, 1, 100), (2, 2, 150)])
    assert not S([(1, 1, 10), (1, 2, 120), (2, 1, 100), (2, 2, 150)])      # spans overlap
    assert not S([(1, 1, 10), (1, 2, 50), (2, 3, 100), (2, 4, 150)])       # different columns
    assert not S([(1, 2, 10), (1, 1, 50), (2, 1, 100), (2, 2, 150)])       # order reversed in a row
    assert not S([(1, 1, 10), (1, 2, 50), (2, 1, 100)])                    # a stray single value
