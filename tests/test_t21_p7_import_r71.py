"""RUN T21 Phase 7 item 1, run 71.

IMPORT (template import only): panels printed side by side whose headings
start again with no blank column between them (`Date | Amount | Date |
Amount`) were one segment, so one table took the next panel's first column.
A heading that repeats the segment's FIRST heading starts a new table.

CHECKER correction l (reported apart): such a row heads k panels, k tables -
k heading rows by position, one by its texts."""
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


def _regions(rows, bold_rows=(1,)):
    wb = openpyxl.Workbook()
    ws = wb.active
    for r, vals in enumerate(rows, start=1):
        for c, v in enumerate(vals, start=1):
            if v is not None:
                ws.cell(row=r, column=c, value=v)
                if r in bold_rows:
                    ws.cell(row=r, column=c).font = Font(bold=True)
    buf = io.BytesIO()
    wb.save(buf)
    got = import_file("panels.xlsx", buf.getvalue())
    return sorted((g["c1"], g["c2"]) for _n, s in sheets_of(got["grid"]) for g in s.get("regions") or [])


PANELS = [
    ["Description", "Current", "YTD", "Description", "Current", "YTD"],
    ["Health plan", 97.0, 485.0, "Life cover", 2.52, 12.6],
    ["Dental plan", 7.3, 36.5, "Disability", 12.19, 50.73],
    ["Pension", 27.03, 137.84, "Vision", 6.32, 31.6],
]


def test_headings_starting_again_part_two_panels():
    assert _regions(PANELS) == [(0, 2), (3, 5)]


def test_one_table_whose_heading_repeats_a_later_word_stays_one():
    rows = [["Date", "Description", "Amount", "Description"],     # not the FIRST heading again
            ["2024-01-02", "Deposit", 100.0, "Branch"],
            ["2024-01-03", "Fee", 2.5, "Online"],
            ["2024-01-04", "Card", 9.99, "Shop"]]
    assert _regions(rows) == [(0, 3)]


def test_checker_counts_repeated_headings_per_panel():
    assert chk._repeats(("date", "amount", "date", "amount", "date", "amount")) == 3
    assert chk._repeats(("description", "current", "ytd")) == 1
    assert chk._repeats(("date", "amount", "date")) == 1


def _rows_of(rows, bold_rows=()):
    wb = openpyxl.Workbook()
    ws = wb.active
    for r, vals in enumerate(rows, start=1):
        for c, v in enumerate(vals, start=1):
            if v is not None:
                ws.cell(row=r, column=c, value=v)
                if r in bold_rows:
                    ws.cell(row=r, column=c).font = Font(bold=True)
    return wb


def test_checker_form_copies_side_by_side_are_no_heading_rows():
    # checker correction c: one form printed three times, the same values in each copy
    rows = [["Employee name", "Code", "Employee name", "Code", "Employee name", "Code"],
            ["Pat Doe", "X-0001", "Pat Doe", "X-0001", "Pat Doe", "X-0001"],
            ["12 Main St", "Z-77", "12 Main St", "Z-77", "12 Main St", "Z-77"]]
    at, _seen = chk.heading_rows(_rows_of(rows, bold_rows=(1,)))
    assert at == 0
    # panels with DIFFERENT records are panels, still counted (correction l: 3)
    rows = [["Date", "Amount"] * 3,
            ["2024-01-01", 1.0, "2024-01-05", 2.0, "2024-01-09", 3.0],
            ["2024-01-02", 4.0, "2024-01-06", 5.0, "2024-01-10", 6.0]]
    at, seen = chk.heading_rows(_rows_of(rows, bold_rows=(1,)))
    assert at == 3 and len(seen) == 1


def test_checker_box_labels_over_one_value_each_are_no_heading_row():
    rows = [["b Employer id", None, "a Employee number"],
            ["XX-0001", None, "XXX-1234"],
            ["1 Wages paid", None, "2 Tax withheld"],
            [44629.35, None, 7631.62]]
    at, _seen = chk.heading_rows(_rows_of(rows, bold_rows=(1, 3)))
    assert at == 0
    rows = [["Item", None, "Amount"],                        # a heading over records
            ["Widget", None, 4.5],
            ["Gadget", None, 7.25],
            ["Gizmo", None, 1.0]]
    at, _seen = chk.heading_rows(_rows_of(rows, bold_rows=(1,)))
    assert at == 1


def _typed(rows, bold_rows=()):
    wb = _rows_of(rows, bold_rows)
    buf = io.BytesIO()
    wb.save(buf)
    got = import_file("sections.xlsx", buf.getvalue())
    return [" ".join(str(c.get("value") or "").split()) for _n, g in sheets_of(got["grid"]) for c in g["cells"].values()]


def test_a_heading_printed_again_over_each_section_keeps_every_word():
    # IMPORT (run 71): a word printed 3+ times down a column was taken for data
    # and, beside a label, emptied as its value; a whole LINE of words printed
    # again each time is a heading printed again, its words stay
    head = ["Description", "Previous Year", "Current Year"]
    rows = [["Current assets:"], head, ["Cash", 213789, 267984], ["Investments"], ["Inventories", 11368, 17246],
            ["Receivable", 6122, 8462], ["Other"],
            ["Fixed assets:"], head, ["Property", 35476, 38914], ["Leasehold"], ["Equity"], ["Less depreciation"],
            ["Total fixed assets", 35476, 38914],
            ["Other assets:"], head, ["Goodwill", 4200, 4500], ["Total other assets", 4200, 4500],
            ["Current liabilities:"], head, ["Accounts payable", 6158, 6296], ["Accrued wages"],
            ["Accrued pay", 1900, 1924], ["Unearned revenue", 1876, 1925], ["Other"],
            ["Owner's equity:"], head, ["Capital", 150000, 155000], ["Retained", 63718, 99475],
            ["Total owner's equity", 213718, 254475]]
    typed = _typed(rows)
    assert typed.count("Previous Year") == typed.count("Description") == typed.count("Current Year")
