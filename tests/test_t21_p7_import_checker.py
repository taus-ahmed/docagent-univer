"""RUN T21 Phase 7 item 1, checker error (a): the import check's heading rows
on a PLAIN export (no candidate heading row styled; bold only on the
document's header strip, fills only review marks). A checker correction,
not engine progress: the geometry of a table stands in for the style there,
and a styled sheet keeps the style test."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "backend" / "engine", ROOT / "backend", ROOT / "tools"):
    sys.path.insert(0, str(p))

import openpyxl  # noqa: E402
from openpyxl.styles import Font, PatternFill  # noqa: E402

import t19_import_check as chk  # noqa: E402

AMBER = PatternFill("solid", fgColor="FFEB9C")


def _wb(rows, bold_rows=(), fill_cells=()):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Statement"
    for r, vals in enumerate(rows, start=1):
        for c, v in enumerate(vals, start=1):
            if v is None:
                continue
            cell = ws.cell(row=r, column=c, value=v)
            if r in bold_rows:
                cell.font = Font(bold=True)
            if (r, c) in fill_cells:
                cell.fill = AMBER
    return wb


STRIP = ["Bank Name", "Lakeshore Bank", None, None, "file.pdf"]
TABLE = [
    STRIP,
    ["Account", "12345678"],
    [],
    ["Date", "Description", "Withdrawals", "Deposits", "Balance"],
    ["2024-01-02", "Opening deposit", None, "1,000.00", "1,000.00"],
    ["2024-01-05", "Card purchase", "25.10", None, "974.90"],
    ["2024-01-09", "Transfer", "100.00", None, "874.90"],
]


def test_plain_export_heading_found_by_geometry():
    found = []
    at, seen = chk.heading_rows(_wb([r or [] for r in TABLE], bold_rows=(1,), fill_cells={(5, 4)}), found=found)
    assert at == 1
    assert found[0][1] == 4
    assert ("date", "description", "withdrawals", "deposits", "balance") in seen


def test_plain_export_pair_lines_are_no_heading():
    rows = [STRIP, ["Statement Note", "Sample"], ["Period Start", "2024-01-01"], ["Period End", "2024-01-31"],
            ["Opening Balance", "1,000.00"]]
    assert chk.heading_rows(_wb(rows, bold_rows=(1,)))[0] == 0


def test_plain_export_words_over_other_columns_are_no_heading():
    # three words whose columns the records beneath do not fill: not a table head
    rows = [STRIP, [None, None, "Prepared", "For", "Review"], ["2024-01-02", "1.00"], ["2024-01-03", "2.00"]]
    assert chk.heading_rows(_wb(rows, bold_rows=(1,)))[0] == 0


def test_styled_sheet_keeps_the_style_test():
    rows = [r or [] for r in TABLE] + [[], ["Ref", "Item", "Qty", "Price"], ["A1", "Pens", "3", "1.50"],
                                       ["A2", "Paper", "1", "4.00"]]
    # the first table's heading is bold: the sheet shows headings by style, so the
    # unstyled second heading row is not counted (the T19 rule, unchanged)
    at, _seen = chk.heading_rows(_wb(rows, bold_rows=(1, 4)))
    assert at == 1


# --- checker error (b): panel titles side by side, title lines, two-line headings

def test_panel_titles_side_by_side_are_no_heading():
    rows = [["Account Summary", None, "Payment Information"],
            ["Previous Balance", "482.42", "New Balance", "1392.71"],
            ["Purchases", "1258.56", "Minimum Payment Due", "25"],
            ["Fees Charged", "0"]]
    found = []
    assert chk.heading_rows(_wb(rows, bold_rows=(1,)), found=found)[0] == 0
    assert found and found[0][2][0].startswith("(panel titles")


def test_title_line_continued_is_no_heading():
    rows = [["CHECKS", None, "(continued)"],
            [],
            ["4421", None, "2024-07-12", "12.53", "4423", None, "2024-07-19", "114"],
            ["4422", None, "2024-07-12", "25", "4424", None, "2024-07-16", "1046.66"]]
    assert chk.heading_rows(_wb(rows, bold_rows=(1,)))[0] == 0


def test_heading_over_two_lines_counts_once():
    rows = [[None, None, None, "Annual", None, "# of", "Balance Subject", "Interest"],
            ["Date", None, None, "Percentage Rate", None, "Days", "to Interest", "Charge"],
            ["2024-07-01", None, None, "0.18", None, "21", "926.18", "9.59"],
            ["2024-07-22", None, None, "0.18", None, "10", "913.01", "4.5"]]
    assert chk.heading_rows(_wb(rows, bold_rows=(1, 2)))[0] == 1


def test_second_heading_line_below_keeps_side_by_side_tables():
    # three tables side by side, their last column's heading on the line below
    # (columns A C D E H I L N; without the YTD line the records stand as much
    # beside the headings as under them, and the row would read as panel titles)
    def at(cols):
        out = [None] * 14
        for col, v in cols.items():
            out[ord(col) - 65] = v
        return out
    rows = [at({"A": "Description", "E": "Description", "H": "Current", "J": "Description", "L": "Current"}),
            at({"N": "YTD"}),
            at({"A": "Health", "C": "134", "D": "134", "E": "Dental", "H": "98", "I": "98", "L": "368.72", "N": "368.72"}),
            at({"A": "Life", "C": "8.5", "D": "8.5", "E": "Other", "H": "3", "I": "3", "L": "10.75", "N": "10.75"})]
    assert chk.heading_rows(_wb(rows, bold_rows=(1, 2)))[0] == 1


# --- run 65: checker errors e, f -------------------------------------------

def test_titles_over_label_value_panels_are_no_heading():
    # e: two panel titles; under each title only LABELS stand, the values
    # stand in columns beside them (no figure under any title)
    rows = [["Summary Of Account", None, None, "Payment Information"],
            ["Previous Balance", "926.18", None, "Current Payment Due Date", "2019-08-26"],
            ["Payments & Credits", "13.17", None, "Amount Past Due", "0"],
            ["New Balance", "913.01"]]
    found = []
    assert chk.heading_rows(_wb(rows, bold_rows=(1,)), found=found)[0] == 0
    assert found[0][2][0].startswith("(panel titles")


def test_one_word_group_line_under_heading_does_not_use_up_the_look():
    # f: a group's head line (one cell of words) between a heading and its records
    rows = [["Tran Date", "Amount", "Principal", "Fees"],
            [],
            ["LOAN PAYMENT"],
            ["2019-07-22", "-26.08", "-13.17", "0"],
            ["2019-07-23", "-12.91", "-12.91", "0"]]
    assert chk.heading_rows(_wb(rows, bold_rows=(1, 3)))[0] == 1


def test_next_heading_ends_the_look():
    # f: a lone word line then ANOTHER heading row - the records beneath are
    # the second heading's, not the first's
    rows = [["Description", "Count", "Amount", "Total"],
            ["TRANSACTIONS"],
            ["Date", "Description", "Debits", "Balance"],
            ["2019-06-28", "Previous Balance", None, "445.28"],
            ["2019-07-01", "Deposit", "209.54", "654.82"]]
    found = []
    assert chk.heading_rows(_wb(rows, bold_rows=(1, 3)), found=found)[0] == 1
    assert found[-1][1] == 3


def test_a_figure_alone_is_no_group_line():
    # f: a one-cell FIGURE line is a value (a record's wrapped amount), not a
    # group head; it does not stretch the look to a total line further down
    rows = [["Account Type", "Account Number", "Amount"],
            [None, None, "379.92"],
            ["Check 000676976", "Bank Chk"],
            [],
            ["TOTAL:", "379.92"]]
    assert chk.heading_rows(_wb(rows, bold_rows=(1, 5)))[0] == 0
