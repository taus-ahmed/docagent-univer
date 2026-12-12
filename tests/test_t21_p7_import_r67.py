"""RUN T21 Phase 7 item 1, run 67.

IMPORT (engine side, template import only): the look for more records under a
listing's totals ends where the listing's own headings are printed again - a
statement of sections each headed `Description | Amount` was read as one
list running through the next section's title and heading, its values then
mixed figures and dates, and no table was declared.

CHECKER corrections (reported apart from the import): (h) a two-column
heading under a section title in a plain export; (d) a heading kept as a
statement block is its table; (j) the same heading printed again over a
one-record section counts by position."""
from __future__ import annotations

import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "backend" / "engine", ROOT / "backend", ROOT / "tools"):
    sys.path.insert(0, str(p))

import openpyxl  # noqa: E402

import app.services.paths  # noqa: E402,F401
from app.services import template_structure as ts  # noqa: E402
from app.services.template_import import import_file  # noqa: E402

import t19_import_check as chk  # noqa: E402
from template_sheets import sheets_of  # noqa: E402


def _wb(rows):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Statement"
    for r, vals in enumerate(rows, start=1):
        for c, v in enumerate(vals, start=1):
            if v is not None:
                ws.cell(row=r, column=c, value=v)
    return wb


def _bytes(wb):
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


SECTIONS = [
    ["Holder", "Pat Doe"],
    ["Card", "12345-67"],
    [],
    ["Account Summary"],
    ["Description", "Amount"],
    ["Previous Balance", 482.42],
    ["Payments", -350.42],
    ["Purchases", 1258.56],
    ["Fees Charged", 0],
    ["Interest Charged", 2.15],
    ["New Balance", 1392.71],
    ["Payment Information"],
    ["Description", "Amount"],
    ["New Balance", 1392.71],
    ["Payment Due Date", "1/23/XX"],
    ["Minimum Payment Due", 25],
]


def _regions(data, name="s.xlsx"):
    got = import_file(name, data)
    out = []
    for _n, g in sheets_of(got["grid"]):
        for x in g.get("regions") or []:
            out.append((x["r1"], x["r2"], x["c1"], x["c2"]))
    return out


def test_heading_again_ends_the_look_under_totals(monkeypatch):
    data = _bytes(_wb(SECTIONS))
    monkeypatch.setattr(ts, "HEADS_AGAIN_END", True)
    on = _regions(data)
    monkeypatch.setattr(ts, "HEADS_AGAIN_END", False)
    off = _regions(data)
    assert len(on) == len(off) + 1          # the summary section is now a table
    assert any(c1 == 0 and c2 == 1 for _r1, _r2, c1, c2 in on)


def test_checker_h_two_column_heading_under_title():
    found = []
    at, seen = chk.heading_rows(_wb(SECTIONS), found=found)
    rows = [r for _s, r, t in found if "(panel titles, not counted)" not in t]
    assert 5 in rows                         # `Description | Amount` under its title
    assert ("description", "amount") in seen


def test_checker_h_pair_lines_are_no_heading():
    rows = [["Statement Title", "Income Statement"], ["For the Year Ended", "Sept 30"],
            ["Revenue", 2750], ["Operating Income", 1390], ["Tax", 405]]
    at, _seen = chk.heading_rows(_wb(rows))
    assert at == 0                           # a pair line over a text line, not a heading


def test_checker_h_label_with_colon_is_no_heading():
    rows = [["Totals"], ["Account:", "Amount"], ["Fees", 10], ["Tax", 3]]
    assert chk.heading_rows(_wb(rows))[0] == 0


def test_checker_j_same_heading_again_over_one_record():
    rows = [["Income"], ["Description", "Amount"], ["Sales", 100], ["Services", 50],
            ["Other"], ["Description", "Amount"], ["Interest", 4], ["Expenses"],
            ["Description", "Amount"], ["Wages", 30], ["Rent", 20]]
    found = []
    at, seen = chk.heading_rows(_wb(rows), found=found)
    assert at == 3 and len(seen) == 1
    assert any("(again, one record)" in t for _s, _r, t in found)


def test_checker_d_kept_block_counts_as_table():
    grid = {"cells": {"4,0": {"value": "Description"}, "4,1": {"value": "Amount"},
                      "5,0": {"value": "Previous Balance"}, "6,0": {"value": "Payments"}},
            "regions": []}
    wb = _wb(SECTIONS)
    found = [("Statement", 5, ["Description", "Amount"])]
    assert chk.kept_blocks(wb, found, grid, sheets_of) == 1
    grid["regions"] = [{"r1": 4, "r2": 6, "c1": 0, "c2": 1}]
    assert chk.kept_blocks(wb, found, grid, sheets_of) == 0   # inside a table: not a block
