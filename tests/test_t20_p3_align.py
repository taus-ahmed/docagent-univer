"""RUN T20 Phase 3: alignment, indent, wrap, widths (findings F3, F4, F5,
F12, F18, F19).

Unit tests of each rule on tiny sheets, then the PROPERTY over the real
documents of the ratchet subset: no alignment, indent-base, one-line-wrap or
width breach (I12, I13, I14, I16) in Organized or As Printed."""
from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path

import openpyxl
import pytest
from openpyxl.styles import Alignment

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app.services import excel_align as EA  # noqa: E402
from app.services import excel_fit as XF  # noqa: E402


def _ws():
    return openpyxl.Workbook().active


def _put(ws, ref, v, h=None, indent=0, wrap=False):
    ws[ref] = v
    ws[ref].alignment = Alignment(horizontal=h, indent=indent, wrap_text=wrap)
    return ws[ref]


def test_numbers_right_text_left_in_one_column():
    ws = _ws()
    _put(ws, "B1", 10.5, "center")
    _put(ws, "B2", 7.25, "left")
    _put(ws, "B3", "Fees", "right")
    _put(ws, "B4", "Total", "center")
    EA.normalise(ws, as_printed=True)
    assert [ws[f"B{r}"].alignment.horizontal for r in range(1, 5)] == ["right", "right", "left", "left"]


def test_a_dash_among_figures_is_right_and_stays_a_dash():
    ws = _ws()
    _put(ws, "C1", 1.0)
    _put(ws, "C2", "-", "left")
    _put(ws, "C3", 3.0)
    EA.normalise(ws, as_printed=False)
    assert ws["C2"].value == "-" and ws["C2"].alignment.horizontal == "right"


def test_table_dates_are_left_a_lone_header_date_follows_the_page():
    ws = _ws()
    _put(ws, "A1", dt.date(2024, 1, 2), "right")
    _put(ws, "A2", dt.date(2024, 1, 3), "right")
    _put(ws, "D9", dt.date(2024, 2, 1), "right")       # its own block, one date
    EA.normalise(ws, as_printed=True)
    assert ws["A1"].alignment.horizontal == ws["A2"].alignment.horizontal == "left"
    assert ws["D9"].alignment.horizontal == "right"


def test_a_centred_heading_merged_over_a_span_stays_centred():
    ws = _ws()
    _put(ws, "A1", "Summary", "center")
    ws.merge_cells("A1:C1")
    _put(ws, "A2", "a")
    EA.normalise(ws, as_printed=True)
    assert ws["A1"].alignment.horizontal == "center"


def test_organized_title_alone_on_its_row_is_left():
    ws = _ws()
    _put(ws, "A1", "Summary", "center")
    ws.merge_cells("A1:C1")
    EA.normalise(ws, as_printed=False)
    assert ws["A1"].alignment.horizontal == "left"


def test_shallowest_label_has_indent_zero_steps_kept():
    ws = _ws()
    for r, (t, i) in enumerate([("Assets", 3), ("Cash", 5), ("Bank", 5), ("Liabilities", 3)], 1):
        _put(ws, f"A{r}", t, "left", indent=i)
    EA.normalise(ws, as_printed=True)
    assert [ws[f"A{r}"].alignment.indent for r in range(1, 5)] == [0, 2, 2, 0]


def test_an_indent_no_other_cell_shares_is_dropped():
    ws = _ws()
    for r, (t, i) in enumerate([("Assets", 0), ("Cash", 4), ("Bank", 0)], 1):
        _put(ws, f"A{r}", t, "left", indent=i)
    EA.normalise(ws, as_printed=True)
    assert ws["A2"].alignment.indent == 0


def test_one_line_text_is_widened_not_wrapped():
    ws = _ws()
    ws.column_dimensions["A"].width = 10
    ws.column_dimensions["B"].width = 10
    _put(ws, "A1", "Minimum payment due", "left")
    _put(ws, "B1", 25.0)
    XF.fit_text(ws)
    assert not ws["A1"].alignment.wrap_text and not ws["A1"].alignment.shrink_to_fit
    assert XF.text_cut(ws) == []


def test_text_wider_than_the_cap_still_wraps():
    ws = _ws()
    ws.column_dimensions["A"].width = 10
    _put(ws, "A1", "word " * 40, "left")
    _put(ws, "B1", 25.0)
    XF.fit_text(ws)
    assert ws["A1"].alignment.wrap_text or ws["A1"].alignment.shrink_to_fit


def test_every_used_column_gets_a_width_set_ones_kept():
    ws = _ws()
    ws.column_dimensions["A"].width = 40
    ws["A1"] = "x"
    ws["C1"] = "a fairly long line of text"
    ws["D1"] = 1234567.25
    ws["D1"].number_format = "#,##0.00"
    XF.width_every_column(ws)
    assert ws.column_dimensions["A"].width == 40
    assert ws.column_dimensions["C"].width >= len("a fairly long line of text")
    assert 8 <= ws.column_dimensions["D"].width <= 100


def test_download_excel_without_template_has_widths_template_untouched():
    from app.services import excel_download as ED
    wb = openpyxl.Workbook()
    wb.active["B2"] = "a label that would be cut"
    ED._widths_without_template(wb, None)
    assert "B" in wb.active.column_dimensions
    wb2 = openpyxl.Workbook()
    wb2.active["B2"] = "a label"
    ED._widths_without_template(wb2, {"cells": {}})
    assert "B" not in wb2.active.column_dimensions


@pytest.fixture(scope="module")
def measured():
    from tests.test_fidelity_invariants import SUBSET, measure_subset
    if not all((ROOT / r).exists() for r in SUBSET):
        pytest.skip("ratchet documents not on disk")
    return measure_subset()


@pytest.mark.parametrize("inv", ["I12", "I13", "I14", "I16"])
def test_no_layout_breach_on_real_documents(measured, inv):
    bad = {(doc, kind): row[kind][inv] for doc, row in measured.items()
           for kind in ("organized", "as_printed") if row[kind].get(inv)}
    assert not bad, bad
