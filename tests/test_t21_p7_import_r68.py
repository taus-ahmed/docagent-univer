"""RUN T21 Phase 7 item 1, run 68.

IMPORT (template import only): the FIRST record of a listing printed under a
bold heading row whose second column stands further right (`Leave Type | ... |
Balance`) was read as one form record under bold labels - its word taken as
the value of the heading cell above and emptied - while the next record's
label stayed. A line whose next line repeats its shape (words and figures in
the same columns) is a listing's record: its word stays as its label.

CHECKER correction (reported apart): `kept_blocks` looks for a heading's typed
texts at the heading cells' own column offsets (a printed heading may skip
columns), not side by side."""
from __future__ import annotations

import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "backend" / "engine", ROOT / "backend", ROOT / "tools"):
    sys.path.insert(0, str(p))

import openpyxl  # noqa: E402
from openpyxl.styles import Font  # noqa: E402

import app.services.paths  # noqa: E402,F401
from app.services.template_import import import_file  # noqa: E402

import t19_import_check as chk  # noqa: E402
from template_sheets import sheets_of  # noqa: E402


def _wb(rows, bold_rows=()):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Stub"
    for r, vals in enumerate(rows, start=1):
        for c, v in enumerate(vals, start=1):
            if v is not None:
                ws.cell(row=r, column=c, value=v)
                if r in bold_rows:
                    ws.cell(row=r, column=c).font = Font(bold=True)
    return wb


def _typed(wb):
    buf = io.BytesIO()
    wb.save(buf)
    got = import_file("stub.xlsx", buf.getvalue())
    out = set()
    for _n, g in sheets_of(got["grid"]):
        out |= {" ".join(str(c.get("value") or "").split()) for c in g["cells"].values()}
    return out


ROWS = [
    ["Employee", "Staff ID", None, "Pay Date"],
    ["Pat Doe", "000000123", None, "2017-01-31"],
    [],
    ["Leave Type", None, "Balance"],
    ["Annual Leave", None, 127.24],
    ["Sick Leave", None, 91.58],
    ["Document Type", "Bank Name", None, "Amount"],
    [],
    ["Direct", "My Bank", None, 2694.01],
    ["Deposit"],
]


def test_one_form_record_under_bold_labels_is_still_emptied():
    typed = _typed(_wb(ROWS, bold_rows=(1, 4, 7)))
    assert "Pat Doe" not in typed            # a value of `Employee`, one record only


def test_checker_kept_block_heading_with_skipped_columns():
    wb = _wb(ROWS, bold_rows=(1, 4, 7))
    grid = {"cells": {"7,0": {"value": "Leave Type"}, "7,2": {"value": "Balance"},
                      "8,0": {"value": "Annual Leave"}}, "regions": []}
    found = [("Stub", 4, ["Leave Type", "Balance"])]
    assert chk.kept_blocks(wb, found, grid, sheets_of) == 1
    grid["cells"]["7,1"] = grid["cells"].pop("7,2")              # typed side by side: not the heading
    assert chk.kept_blocks(wb, found, grid, sheets_of) == 0


# The payslip's own shape (run 69 leftover): a heading row of many bold cells
# over one record, then `Leave Type` over two leave lines whose figure stands
# far right (A and F), then the next bold heading row at once, with no blank.
STUB = [
    ["Employee", "UNM ID", "Pay #", "Seq", "Pay Period", "Date", "Doc #", "Gross", "Net Amount"],
    ["John Q. Doe", "000000000", "5R 01", "0", "01/01/17 - 01/31/17", "2017-01-31", "0000000", 4313.54, 2694.01],
    [],
    ["Leave Type", None, None, None, None, "Balance"],
    ["Annual Leave", None, None, None, None, 127.24],
    ["Sick Minor", None, None, None, None, 91.58],
    ["Document Type", "Bank Name", None, None, None, None, "Account Type", "Amount"],
    [],
    ["Direct", "My Bank", None, None, None, None, "Checking", 2694.01],
    ["Deposit"],
]


def _stub(merged):
    wb = _wb(STUB, bold_rows=(1, 4, 7))
    if merged:                               # the heading and the figures merged across F:I
        for r in (4, 5, 6):
            wb.active.merge_cells(start_row=r, start_column=6, end_row=r, end_column=9)
        wb.active.merge_cells(start_row=4, start_column=1, end_row=4, end_column=5)
    return wb


def test_listing_first_record_keeps_its_word_synthetic():
    # RUN T21 P7 (run 73): the synthetic reproduction of run 68's fault. Bold
    # labels (`Leave Type:` / `Balance:`, no table: they end in ":") over two
    # records of the same shape. Without the rule the FIRST record's word is
    # read as the value of the label above and emptied while the second's
    # stays (one listing, two readings); with it both stay labels.
    from app.services import template_structure as ts
    rows = [["Leave Type:", "Balance:"], ["Annual Leave", 127.24], ["Sick Minor", 91.58]]
    try:
        ts.LISTING_RECORD = False
        off = _typed(_wb(rows, bold_rows=(1,)))
        ts.LISTING_RECORD = True
        on = _typed(_wb(rows, bold_rows=(1,)))
    finally:
        ts.LISTING_RECORD = True
    assert "Annual Leave" not in off and "Sick Minor" in off      # the T21 run-68 fault
    assert "Annual Leave" in on and "Sick Minor" in on


def test_two_column_listing_is_one_table_merged_or_not():
    # RUN T21 P7 (run 71): merging the heading cell across columns must not
    # change what the listing is. Both are a table: the leave lines are its
    # records (slots), the one record under the first heading row a value.
    for merged in (False, True):
        typed = _typed(_stub(merged))
        assert "Leave Type" in typed and "Balance" in typed, merged
        assert "Annual Leave" not in typed and "Sick Minor" not in typed, merged
        assert "John Q. Doe" not in typed, merged
