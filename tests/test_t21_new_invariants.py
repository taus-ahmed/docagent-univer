"""RUN T21: the new checker invariants, as properties.

I20 NO-LOSS   two builds of one document show the same multiset of values.
I21 ORPHAN    a figure nothing names; a heading with no values under it.
I22 JOINED    a pair mark (printed or not) joins two facts in one cell.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tests.test_fidelity_invariants import _boot  # noqa: E402

_boot()
import openpyxl  # noqa: E402

import fidelity_invariants as FI  # noqa: E402


def _w(t, x, top):
    return {"text": t, "x0": x, "x1": x + 6 * len(t), "top": top, "bottom": top + 9.0}


def _wb(rows, title="Doc"):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = title
    for r, vals in enumerate(rows, 1):
        for k, v in enumerate(vals, 1):
            if v is not None:
                ws.cell(r, k, v)
    return wb


def _m(words, rows, inv):
    pages = [{"page": 1, "words": words, "width": 612, "height": 792}]
    return FI.measure(pages, _wb(rows), kind="organized")[inv]["breaches"]


def test_i20_moved_value_is_no_loss_split_or_dropped_is():
    a = _wb([["Total", 12.5], ["Name", "Ann Lee"]])
    assert FI.no_loss(a, _wb([["Name", "Ann Lee"], [None, None], ["Total", 12.5]]))["breaches"] == 0
    r = FI.no_loss(a, _wb([["Total", 12.5], ["Name", None]]))
    assert r["lost"] == 1 and r["added"] == 0
    r = FI.no_loss(a, _wb([["Total", 12.5], ["Name", "Ann", "Lee"]]))
    assert r["lost"] == 1 and r["added"] == 2


def test_i22_join_of_two_printed_pieces_and_printed_bar_is_fine():
    words = [_w("Main", 40, 100), _w("St", 80, 100), _w("Member", 300, 100), _w("FDIC", 350, 100)]
    assert _m(words, [["Address", "Main St | Member FDIC"]], "I22") == 1
    printed = [_w("A", 40, 100), _w("|", 50, 100), _w("B", 60, 100)]
    assert _m(printed, [["A | B"]], "I22") == 0
    assert _m(words, [["Address", "Main St"], ["Bank", "Member FDIC"]], "I22") == 0


def test_i22_printed_bar_before_a_label_is_still_a_joined_fact():
    # RUN T21 P3 (stricter): `<date> | Ref:` with the value in the next cell
    printed = [_w("May", 40, 100), _w("2031", 70, 100), _w("|", 100, 100),
               _w("Ref:", 110, 100), _w("QX-9", 150, 100)]
    assert _m(printed, [["May 2031 | Ref:", "QX-9"]], "I22") == 1
    assert _m(printed, [["May 2031", "Ref:", "QX-9"]], "I22") == 0


def test_i22_printed_mark_between_two_texts_is_a_joined_fact():
    # RUN T21 P3 run 55: the page prints `<phone> | <mail>`; one cell holding
    # both is two facts in one cell (gate honesty of run 54, 56 of 57 true)
    printed = [_w("555-0100", 40, 100), _w("|", 100, 100), _w("ap@x.org", 110, 100)]
    assert _m(printed, [["555-0100 | ap@x.org"]], "I22") == 1
    assert _m(printed, [["555-0100", "ap@x.org"]], "I22") == 0
    words = [_w("PAGE", 40, 100), _w("1", 70, 100), _w("OF", 80, 100), _w("3", 95, 100),
             _w("•", 105, 100), _w("LOAN", 115, 100), _w("ID", 145, 100)]
    assert _m(words, [["PAGE 1 OF 3 • LOAN ID"]], "I22") == 1


def test_i21_figure_named_by_nothing_and_heading_without_values():
    words = [_w("Total", 40, 100), _w("12.50", 200, 100)]
    assert _m(words, [["Total", 12.5]], "I21") == 0
    assert _m(words, [[None, 12.5]], "I21") == 1
    # a table: headings over figures name them; a heading with nothing under it is an orphan
    table = [["Item", "Qty", "Note"], ["Pens", 2, None], ["Ink", 3, None]]
    assert _m(words, table, "I21") == 1
    full = [["Item", "Qty"], ["Pens", 2], ["Ink", 3]]
    assert _m(words, full, "I21") == 0
    # figures under a heading with no row label are named by the heading
    assert _m(words, [["Qty", "Price"], [2, 5], [3, 6]], "I21") == 0


def test_i21_page_prints_no_label_either_is_fine_true_faults_still_caught():
    # a row of years printed alone on its line: the page names them no more than the sheet
    years = [_w("2024", 200, 100), _w("2023", 260, 100), _w("Sales", 40, 112), _w("5", 200, 112), _w("6", 260, 112)]
    assert _m(years, [[None, 2024, 2023], ["Sales", 5, 6]], "I21") == 0
    # a figure printed alone under its box label (several copies of the form)
    box = [_w("Benefits", 40, 100), _w("1000.00", 120, 110), _w("1000.00", 400, 110)]
    assert _m(box, [["Benefits"], [None, None, "1000.00", None, "1000.00"]], "I21") == 0
    # TRUE: a value split over two rows - the line prints more than the row holds
    split = [_w("Gross", 40, 100), _w("$7,513.03", 200, 100)]
    assert _m(split, [["Gross"], [None, 7513.0], [None, 3]], "I21") >= 1
    # TRUE: an area code written on its own row, its line also prints the number
    phone = [_w("(301)", 40, 100), _w("937-8193", 90, 100)]
    assert _m(phone, [["Call", "937-8193"], [None, None], [-301]], "I21") == 1


def test_i21_name_beside_title_is_not_a_heading_row():
    words = [_w("x", 10, 10)]
    rows = [["ACME TRADING", None, "PURCHASE ORDER"], ["1 Main Street"], ["Springfield"]]
    assert _m(words, rows, "I21") == 0


def test_i21_key_value_line_prose_and_box_labels_are_not_orphans():
    w = [_w("x", 10, 10)]
    kv = [["Employee:", "Ann Lee", "Report No:", "APPROVED"], [None, "EXP-1"], [None, "Sales"]]
    assert _m(w, kv, "I21") == 0
    prose = [["Please write to us at the address shown on your statement", None, "To work out the daily balance add each day"],
             ["more words here"], ["and more"]]
    assert _m(w, prose, "I21") == 0
    box = [["3 Wages", None, "4 Tax withheld"], [10535, None, None, 653.17]]
    assert _m(w, box, "I21") == 0
    # TRUE kept: a heading one column off its values, a word-per-cell title
    assert _m(w, [["Item", "Qty", "Unit"], ["Wire", None, 50, "pcs"], ["Rod", None, 9, "pcs"]], "I21") >= 1
    assert _m(w, [["This", "section reflects", "the"], ["a cardholder", "or", None], ["bank", "and", None]], "I21") >= 1


def test_i21_table_rows_whose_printed_headings_the_sheet_lost_are_caught():
    # the page prints column headings over the figures; the sheet wrote the rows without them
    words = [_w("Qty", 40, 100), _w("Amount", 200, 100),
             _w("12", 40, 115), _w("1764", 200, 115), _w("14", 40, 130), _w("1171", 200, 130)]
    assert _m(words, [["SUMMARY"], [None], [12, 1764], [14, 1171]], "I21") == 4
    assert _m(words, [["Qty", "Amount"], [12, 1764], [14, 1171]], "I21") == 0
    # the same figures with nothing printed above them: the page names them no more than the sheet
    bare = [w for w in words if w["top"] > 100]
    assert _m(bare, [["SUMMARY"], [None], [12, 1764], [14, 1171]], "I21") == 0


def test_i21_far_heading_over_a_long_column_still_names_it():
    words = [_w("Amount", 200, 100)] + [_w(str(100 + i), 200, 112 + 12 * i) for i in range(10)]
    rows = [["SUMMARY"], [None]] + [[None, 100 + i] for i in range(10)]
    assert _m(words, rows, "I21") == 10


def _mwb(wb, words, inv="I21"):
    pages = [{"page": 1, "words": words, "width": 612, "height": 792}]
    return FI.measure(pages, wb, kind="as_printed")[inv]["breaches"]


def test_i21_c9_c10_merged_and_centred_headings_name_every_column_they_cover():
    """RUN T21 run 10 (checker corrections C9/C10): a heading printed over two
    lines and merged down over a third row, or merged / centred across the
    columns its figures sit in, names those figures on screen."""
    from openpyxl.styles import Alignment
    words = [_w("x", 10, 10)]
    # heading merged B1:C2 (two tiers), figures alone on their rows under C
    wb = _wb([["Date", "Submitted\nAmount", None], [None, None, None],
              [None, None, 795.8], [None, None, 1486.02]])
    wb.active.merge_cells("B1:C2")
    assert _mwb(wb, words) == 0
    # the same sheet WITHOUT the merge: the figures stand under nothing
    wb2 = _wb([["Date", "Submitted", None], [None, None, None],
               [None, None, 795.8], [None, None, 1486.02]])
    assert _mwb(wb2, words) >= 2
    # centre-across-selection B1:C1 names column C
    wb3 = _wb([["Date", "Fees", None], [None, None, 0], [None, None, 1]])
    for k in ("B1", "C1"):
        wb3.active[k].alignment = Alignment(horizontal="centerContinuous")
    assert _mwb(wb3, words) == 0
    # TRUE fault kept: a heading row cut off by a really EMPTY row (no merge)
    wb4 = _wb([["Date", "Fees"], [None, None], [None, 3], [None, 4]])
    assert _mwb(wb4, words) >= 2


def test_i23_figure_under_another_printed_heading():
    words = [_w("Item", 40, 100), _w("Fees", 200, 100), _w("Amount", 300, 100),
             _w("Pens", 40, 115), _w("1.00", 200, 115), _w("9.50", 306, 115),
             _w("Ink", 40, 130), _w("2.00", 200, 130), _w("8.25", 306, 130)]
    right = [["Item", "Fees", "Amount"], ["Pens", 1, 9.5], ["Ink", 2, 8.25]]

    def count(rows):
        wb = _wb(rows)
        for row in wb.active.iter_rows():
            for c in row:
                if isinstance(c.value, (int, float)):
                    c.number_format = "0.00"
        pages = [{"page": 1, "words": words, "width": 612, "height": 792}]
        return FI.measure(pages, wb, kind="as_printed")["I23"]["breaches"]
    assert count(right) == 0
    # the second row's fee written under Amount
    assert count([["Item", "Fees", "Amount"], ["Pens", 1, 9.5], ["Ink", None, 2]]) == 1
    # a column with no heading over it is not judged here
    assert count([["Item", "Fees", "Amount"], ["Pens", 1, 9.5], ["Ink", None, None, 2]]) == 0


def test_i23_heading_printed_twice_and_a_title_row():
    # two pairs side by side: the heading `Hours` stands twice on its line
    words = [_w("Hours", 100, 100), _w("Pay", 200, 100), _w("Hours", 300, 100), _w("Pay", 400, 100),
             _w("86.00", 100, 115), _w("20.50", 200, 115), _w("91.00", 300, 115), _w("33.25", 400, 115)]

    def count(rows, ws_=words):
        wb = _wb(rows)
        for row in wb.active.iter_rows():
            for c in row:
                if isinstance(c.value, (int, float)):
                    c.number_format = "0.00"
        return FI.measure([{"page": 1, "words": ws_, "width": 612, "height": 792}], wb,
                          kind="as_printed")["I23"]["breaches"]
    heads = ["Hours", "Pay", "Hours", "Pay"]
    assert count([heads, [86, 20.5, 91, 33.25]]) == 0
    assert count([heads, [86, None, 20.5, 33.25]]) == 1       # pay under the second Hours
    # a company name beside a document title heads no figures
    title = [_w("ACME", 40, 100), _w("STUB", 300, 100), _w("90.00", 40, 130)]
    assert count([["ACME", "STUB"], [None, 90]], title) == 0
