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
