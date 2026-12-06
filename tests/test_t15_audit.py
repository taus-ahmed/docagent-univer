"""RUN T15 (A1): tools/t15_audit.py on small invented workbooks - one that
triggers each check once, and one clean workbook that triggers none.
No PDF: the conservation check takes the page lines as text."""
from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path

import openpyxl
from openpyxl.styles import Alignment

from tests.harness import bootstrap as bs

bs.bootstrap()
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import t15_audit as A  # noqa: E402


def book():
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "doc"
    return wb, ws


def widths(ws, *ws_):
    from openpyxl.utils import get_column_letter
    for i, w in enumerate(ws_, 1):
        ws.column_dimensions[get_column_letter(i)].width = w


def table(ws, top=1, rows=6, header=("Date", "Description", "Amount", "Balance")):
    for k, h in enumerate(header, 1):
        ws.cell(row=top, column=k, value=h)
    for i in range(rows):
        r = top + 1 + i
        ws.cell(row=r, column=1, value=dt.datetime(2026, 8, 1 + i))
        ws.cell(row=r, column=2, value="Card purchase %d" % i)
        ws.cell(row=r, column=3, value=10.5 + i)
        ws.cell(row=r, column=4, value=1000.0 - i)
    return top + rows


def counts(ws, layout="organized"):
    return A.audit_sheet(ws, layout)["counts"]


def cells(ws, check, layout="organized"):
    return [d["cell"] for d in A.audit_sheet(ws, layout)["defects"] if d["check"] == check]


# -- a ------------------------------------------------------------------------

def test_spacer_and_sparse_columns():
    wb, ws = book()
    widths(ws, 12, 12, 12, 3, 12)
    for r in range(1, 7):
        ws.cell(row=r, column=1, value="Label %d" % r)
        ws.cell(row=r, column=3, value=r * 1.5)        # B stays empty: a spacer
        ws.cell(row=r, column=4, value=r)              # D is 3 wide: a spacer
    ws.cell(row=2, column=5, value="once")             # E holds one value: sparse
    c = counts(ws)
    assert c["a_spacer"] == 2 and c["a_sparse"] == 1
    assert cells(ws, "a_spacer") == ["B1", "D1"] and cells(ws, "a_sparse") == ["E2"]


def test_merge_only_column_is_a_spacer():
    wb, ws = book()
    for r in range(1, 6):
        ws.cell(row=r, column=1, value="Item %d" % r)
        ws.cell(row=r, column=3, value=r)
    ws.cell(row=1, column=1, value="A heading")
    ws.merge_cells("A1:B1")
    assert cells(ws, "a_spacer") == ["B1"]
    assert "only covered by merges" in A.audit_sheet(ws, "organized")["defects"][0]["detail"]


# -- b, f ---------------------------------------------------------------------

def test_dot_leaders_and_fused_cells():
    wb, ws = book()
    ws["A1"] = "1a Total Ordinary Dividends ........"            # leader, nothing after
    ws["A2"] = "4 Federal Income Tax Withheld . . . . 120.00"    # leader with its value
    ws["A3"] = "1aTotal Ordinary Dividends"                     # digits glued to a word
    ws["A4"] = "26003220 05/21/2026"                            # two figures in one cell
    ws["A5"] = "08/01/2026 - 08/31/2026"                        # one range: not fused
    ws["A6"] = "Qualified Dividends"
    ws["B1"] = 1.0
    c = counts(ws)
    assert c["b_leaders"] == 2
    assert cells(ws, "f_fused") == ["A2", "A3", "A4"]


# -- c ------------------------------------------------------------------------

def test_page_number_and_footer_rule():
    wb, ws = book()
    end = table(ws, top=1, rows=6)
    ws.cell(row=end + 2, column=1, value="----------")
    ws.cell(row=end + 3, column=1, value="Page 1 of 2")
    ws.cell(row=end + 4, column=2, value=2)
    c = counts(ws)
    assert c["c_page_numbers"] == 2 and c["c_footer_rules"] == 1
    assert cells(ws, "c_footer_rules") == ["A%d" % (end + 2)]


def test_lone_integer_inside_a_block_is_not_a_page_number():
    wb, ws = book()
    for r in range(1, 12):
        ws.cell(row=r, column=1, value="Row %d" % r)
        ws.cell(row=r, column=2, value=r * 2.0)
    ws.cell(row=6, column=1, value=100)                 # a value row in the middle
    ws.cell(row=6, column=2).value = None
    assert counts(ws)["c_page_numbers"] == 0


# -- d ------------------------------------------------------------------------

def test_header_block_wider_than_table():
    wb, ws = book()
    ws["A1"] = "EXAMPLE BANK"
    ws["A3"] = "Account:"
    ws["B3"] = "XXXX-0000"
    ws["A4"] = "Opening balance:"
    ws["B4"] = 4210.55
    ws["F4"] = "Closing balance:"
    ws["G4"] = 14269.35
    table(ws, top=6, rows=8, header=("Date", "Description", "Debit", "Credit", "Balance"))
    assert cells(ws, "d_header_wider") == ["F4", "G4"]


def test_another_pages_records_above_the_table_are_not_its_header_block():
    """G1: one sheet, many pages - records of an earlier page drawn wider
    (row 2) are that page's table, not the header block of the table below."""
    wb, ws = book()
    ws["A1"] = "INVOICE"
    ws["H1"] = "CHECK #"
    for k, v in enumerate(("0025", "2026-06-22", 75.0, 75.0), start=1):
        ws.cell(row=2, column=2 * k, value=v)
    ws["A4"] = "Account:"
    ws["B4"] = "XXXX-0000"
    table(ws, top=6, rows=8, header=("Date", "Description", "Debit", "Credit", "Balance"))
    assert cells(ws, "d_header_wider") == []
    ws["F4"] = "Closing balance:"
    assert cells(ws, "d_header_wider") == ["F4"]


# -- e ------------------------------------------------------------------------

def test_data_column_without_header_and_table_without_header_row():
    wb, ws = book()
    table(ws, top=1, rows=5, header=("Date", "Description", "Amount"))   # D has values, no header
    for r in range(10, 15):                                               # 3 columns, no header row
        ws.cell(row=r, column=1, value="Vendor %d" % r)
        ws.cell(row=r, column=2, value=100.0 + r)
        ws.cell(row=r, column=3, value=200.0 + r)
    got = cells(ws, "e_no_header")
    assert got == ["D2", "A10"]
    assert counts(ws, "as_printed")["e_no_header"] == 0        # Organized only


def test_key_value_list_needs_no_header():
    wb, ws = book()
    for r in range(1, 6):
        ws.cell(row=r, column=1, value="Label %d" % r)
        ws.cell(row=r, column=2, value=r * 1.0)
    assert counts(ws)["e_no_header"] == 0


# -- g ------------------------------------------------------------------------

def test_field_drift():
    wb, ws = book()
    table(ws, top=1, rows=8)
    ws.cell(row=5, column=5, value=ws.cell(row=5, column=4).value)   # the balance one column right
    ws.cell(row=5, column=4).value = None
    assert cells(ws, "g_drift") == ["E5"]


def test_headed_debit_credit_columns_are_not_drift():
    wb, ws = book()
    for k, h in enumerate(("Date", "Description", "Debit", "Credit", "Balance"), 1):
        ws.cell(row=1, column=k, value=h)
    for i in range(8):
        r = 2 + i
        ws.cell(row=r, column=1, value=dt.datetime(2026, 8, 1 + i))
        ws.cell(row=r, column=2, value="Item %d" % i)
        ws.cell(row=r, column=4 if i % 4 == 0 else 3, value=10.0 + i)
        ws.cell(row=r, column=5, value=500.0 - i)
    assert counts(ws)["g_drift"] == 0


# -- h ------------------------------------------------------------------------

def test_two_row_records():
    wb, ws = book()
    for i in range(5):
        r = 1 + 2 * i
        ws.cell(row=r, column=2, value="Card payment - Coffee %d" % i)
        ws.cell(row=r, column=4, value=-4.6 - i)
        ws.cell(row=r + 1, column=1, value=dt.datetime(2026, 10, 2 + i))
        ws.cell(row=r + 1, column=5, value=8469.03 - i)
    assert counts(ws)["h_two_row"] == 1
    assert cells(ws, "h_two_row") == ["B1"]


def test_debit_credit_alternation_is_not_two_row_records():
    wb, ws = book()
    for i in range(8):
        r = 1 + i
        ws.cell(row=r, column=1, value=dt.datetime(2026, 8, 1 + i))
        ws.cell(row=r, column=2, value="Item %d" % i)
        ws.cell(row=r, column=3 if i % 2 else 4, value=10.0 + i)
        ws.cell(row=r, column=5, value=500.0 - i)
    assert counts(ws)["h_two_row"] == 0


# -- i, j ---------------------------------------------------------------------

def test_organized_width_and_wrapped_long_text():
    wb, ws = book()
    widths(ws, 50, 10, 12, 12)
    end = table(ws, top=1, rows=4)
    ws.cell(row=end + 2, column=2, value="a " * 40).alignment = Alignment(wrap_text=True)   # wraps at spaces: fine
    ws.cell(row=end + 3, column=2, value="Unbreakable" * 4).alignment = Alignment(wrap_text=True)  # cut mid-word
    c = counts(ws)
    assert c["i_over_40"] == 1 and c["i_widest"] == 50.0 and c["i_width_total"] == 84.0
    assert c["i_wrapped_long"] == 1 and cells(ws, "i_wrapped_long") == ["B%d" % (end + 3)]
    assert counts(ws, "as_printed")["i_over_40"] == 0


def test_long_text_spilling_past_the_last_column():
    wb, ws = book()
    widths(ws, 10, 10, 10)
    table(ws, top=1, rows=4, header=("Date", "Description", "Amount"))
    ws.cell(row=8, column=1, value="This interview note is far too long for the sheet and runs on and on")
    assert cells(ws, "j_overflow") == ["A8"]
    ws.cell(row=8, column=1).alignment = Alignment(wrap_text=True)
    assert counts(ws)["j_overflow"] == 0


# -- k ------------------------------------------------------------------------

def test_number_conservation():
    wb, ws = book()
    ws["A1"] = "Account No. 111-222"
    ws["A2"] = dt.datetime(2026, 8, 1)
    ws["B2"] = 1234.5
    ws["B3"] = -26.08
    ws["A4"] = "4419 *"
    check = wb.create_sheet("Layout check")
    check["A2"] = "doc.pdf"
    check["B2"] = "left out (page 1)"
    check["C2"] = "Page 1 of 2 - a page number"
    lines = [(1, "Statement Account No. 111-222 for 08/01/2026"),
             (1, "Opening $1,234.50 check 4419 * amount 26.08 -"),
             (1, "Interest 999.99 Page 1 of 2"),
             (1, "Due 1 Aug 2026")]
    res = A.conservation([ws], check, lines)
    assert res["k_missing"] == 1 and res["missing"][0]["detail"].startswith("999.99")
    assert res["k_listed"] == 2                 # the page counter: 1, 2
    assert res["tokens"] == 9


def test_token_keys_normalise_notation():
    assert A.token_keys("$1,234.50") & A.token_keys("1234.5")
    assert A.token_keys("(26.08)") & A.value_keys(-26.08)
    assert A.token_keys("−£4.60") & A.value_keys(-4.6)
    assert A.token_keys("08/01/2026") & A.value_keys(dt.datetime(2026, 8, 1))
    assert A.token_keys("01/08/2026") & A.value_keys(dt.datetime(2026, 8, 1))   # day-month reading
    assert "1a" in A.token_keys("1aTotal")
    assert A.text_tokens("Paid 02 Oct 2026 by card 12") == ["02 Oct 2026", "12"]
    # a dot leader separates, it is never part of the figure it leads to
    assert A.text_tokens("2b Gain..............0.00") == ["2b", "0.00"]
    assert A.token_keys("0.00") & A.value_keys(0)


# -- the clean workbook ---------------------------------------------------------

def test_clean_workbook_triggers_nothing():
    wb, ws = book()
    widths(ws, 14, 30, 12, 12)
    ws["A1"] = "EXAMPLE COMMUNITY BANK"
    ws["A2"] = "Account:"
    ws["B2"] = "XXXX-0000"
    ws["A3"] = "Opening balance:"
    ws["B3"] = 4210.55
    ws["C3"] = "Closing balance:"
    ws["D3"] = 14269.35
    end = table(ws, top=5, rows=8)
    ws.cell(row=end + 2, column=1, value="A balance followed by - is overdrawn. " * 3).alignment = Alignment(wrap_text=True)
    ws.merge_cells(start_row=end + 2, start_column=1, end_row=end + 2, end_column=4)
    check = wb.create_sheet("Layout check")
    check["C2"] = "Page 9 of 9 - page number"
    rep = A.audit_sheet(ws, "organized")
    bad = {k: v for k, v in rep["counts"].items() if k in A.CHECKS and v}
    assert bad == {}, rep["defects"]
    assert A.audit_sheet(ws, "as_printed")["defects"] == []
    lines = [(1, "EXAMPLE COMMUNITY BANK Account: XXXX-0000"),
             (1, "Opening balance: 4,210.55 Closing balance: 14,269.35"),
             (1, "08/01/2026 Card purchase 0 10.50 1,000.00 Page 9 of 9")]
    res = A.conservation([ws], check, lines)
    assert res["k_missing"] == 0 and res["k_listed"] == 1
