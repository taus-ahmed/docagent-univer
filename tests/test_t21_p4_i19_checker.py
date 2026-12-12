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
