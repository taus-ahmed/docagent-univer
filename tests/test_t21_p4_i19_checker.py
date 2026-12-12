"""RUN T21 Phase 4 - I19 checker corrections (gate honesty, run 48).

I19 says "a table written with headings and no rows". Two reports on the DEV
scans were checker errors, stated as properties:
  - a row of tick boxes or lone signs under headings is a row of records, not
    more headings (a heading cell holds a letter);
  - a lone text row under the headings directly followed by a row with a
    figure is a group label / a record's first line, the rows are there.
The true faults stay caught (kept as tests)."""
from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "backend", ROOT / "backend" / "engine"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import fidelity_invariants as FI  # noqa: E402


def _i19(rows):
    import openpyxl
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Doc"
    for r, vals in rows.items():
        for c, v in enumerate(vals, 1):
            if v is not None:
                ws.cell(row=r, column=c, value=v)
    return FI.measure([], wb, kind="results")["I19"]["examples"]


def test_tick_boxes_under_headings_are_records():
    assert _i19({1: ["Travel"], 3: [None, "Card", "Personal", "Card", "Personal"],
                 4: ["Flight", "□", "□", "Baggage", "□", "□"]}) == []


def test_group_label_then_figures_is_not_an_empty_table():
    assert _i19({1: ["Stub"], 3: ["Description", "Current", "YTD"],
                 4: ["Pre-Tax Deductions"], 5: ["Health plan", 187.6, 187.6]}) == []


def test_description_line_over_a_dated_record():
    assert _i19({1: ["Loan"], 3: ["Tran Date", "Amount", "Principal"],
                 4: ["LOAN PAYMENT"], 5: [dt.datetime(2019, 7, 22), -26.08, -13.17]}) == []


def test_heading_word_one_row_low_is_still_caught():
    """A true fault seen on a DEV scan: the last heading word fell one row
    below its line, right of the first column. Not a group label."""
    assert _i19({1: ["Stub"], 3: ["Description", "Amount", "Current"],
                 4: [None, None, None, "YTD"], 5: ["Health", 131, 134, 368.72]}) == [
        "Doc row 3: headings with no rows under them"]


def test_heading_with_nothing_under_it_is_still_caught():
    assert _i19({1: ["Stub"], 3: ["Description", "Current", "YTD"]}) == [
        "Doc row 3: headings with no rows under them"]


def test_heading_then_lone_title_then_nothing_is_still_caught():
    assert _i19({1: ["Stub"], 3: ["Description", "Current", "YTD"], 4: ["Other Section"],
                 6: ["Next", "block", 4]}) == ["Doc row 3: headings with no rows under them"]


def test_heading_then_lone_title_then_more_headings_is_still_caught():
    assert _i19({1: ["Stub"], 3: ["Description", "Current", "YTD"], 4: ["Taxes"],
                 5: ["Name", "Rate", "Amount"], 6: ["Fed", 1, 2]}) == [
        "Doc row 3: headings with no rows under them"]


# RUN T21 P4 run 49 (checker correction): the PAGE prints no rows under the
# headings - a blank form, an empty table. Needs the page's words.

def _w(text, x0, top, w=40.0, h=8.0):
    return {"text": text, "x0": x0, "x1": x0 + w, "top": top, "bottom": top + h}


def _i19_page(rows, words):
    import openpyxl
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Doc"
    for r, vals in rows.items():
        for c, v in enumerate(vals, 1):
            if v is not None:
                ws.cell(row=r, column=c, value=v)
    # only the "headings with no rows" reports (a printed amount absent from the
    # sheet is reported by I19's completeness half as well)
    return [e for e in FI.measure([{"page": 1, "words": words}], wb, kind="results")["I19"]["examples"]
            if "headings" in e]


_HEAD = [_w("Type", 50, 100), _w("Hours", 150, 100), _w("Rate", 250, 100)]


def test_empty_table_the_page_prints_is_not_reported():
    """Headings, then on the page the next block's headings straight away:
    the sheet holds what the page holds."""
    words = [_w("Stub", 50, 40)] + _HEAD + [_w("Name", 50, 130), _w("Code", 150, 130),
                                             _w("Total", 250, 130), _w("Fed", 50, 150), _w("4", 150, 150, 8)]
    assert _i19_page({1: ["Stub"], 3: ["Type", "Hours", "Rate"], 4: ["Name", "Code", "Total"],
                      5: ["Fed", 4]}, words) == []


def test_empty_table_beside_a_panel_whose_heading_comes_next():
    """A blank table on the left; the sheet's next row is a heading of the panel
    on its right, printed lower and outside the table's span, with nothing
    printed under the table in between."""
    words = [_w("Stub", 50, 40)] + _HEAD + [_w("Federal", 400, 120), _w("Deductions", 450, 120),
                                             _w("TOTAL:", 50, 200)]
    assert _i19_page({1: ["Stub"], 3: ["Type", "Hours", "Rate"], 4: [None, None, None, "Federal Deductions"],
                      6: ["TOTAL:"]}, words) == []


def test_rows_printed_before_the_next_sheet_row_are_still_caught():
    words = [_w("Stub", 50, 40)] + _HEAD + [_w("Regular", 50, 112), _w("Federal", 400, 120),
                                             _w("Deductions", 450, 120)]
    assert _i19_page({1: ["Stub"], 3: ["Type", "Hours", "Rate"],
                      4: [None, None, None, "Federal Deductions"]}, words) == [
        "Doc row 3: headings with no rows under them"]


def test_headings_last_on_the_page_with_nothing_under_them():
    words = [_w("Stub", 50, 40)] + _HEAD
    assert _i19_page({1: ["Stub"], 3: ["Type", "Hours", "Rate"]}, words) == []


def test_printed_rows_missing_from_the_sheet_are_still_caught():
    words = [_w("Stub", 50, 40)] + _HEAD + [_w("Regular", 50, 115), _w("40", 150, 115, 10),
                                             _w("12.50", 250, 115, 20)]
    assert _i19_page({1: ["Stub"], 3: ["Type", "Hours", "Rate"]}, words) == [
        "Doc row 3: headings with no rows under them"]


def test_heading_word_one_row_low_is_caught_with_page_words():
    words = [_w("Stub", 50, 40)] + _HEAD + [_w("YTD", 350, 100)] + [
        _w("Health", 50, 115), _w("131", 150, 115, 15), _w("134", 250, 115, 15), _w("368.72", 350, 115, 25)]
    assert _i19_page({1: ["Stub"], 3: ["Type", "Hours", "Rate"], 4: [None, None, None, "YTD"],
                      5: ["Health", 131, 134, 368.72]}, words) == ["Doc row 3: headings with no rows under them"]


def test_blank_sheet_row_over_printed_values_is_still_caught():
    words = [_w("Stub", 50, 40)] + _HEAD + [_w("Location:", 50, 115), _w("0", 150, 115, 6)]
    assert _i19_page({1: ["Stub"], 3: ["Type", "Hours", "Rate"], 5: ["Location:", 0]}, words) == [
        "Doc row 3: headings with no rows under them"]
