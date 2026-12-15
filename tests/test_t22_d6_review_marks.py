"""RUN T22 D6: review marks and Legend honesty in the layout downloads
(Organized, As Printed). Synthetic values and cells, neutral text.

- a doubt about the whole document is said once per sheet, never as a note
  on every value cell;
- "no cell of this sheet shows it" is said only after the sheet's own cells
  were searched (a cell already used by an equal value, a heading cell);
- a geometry-only download carries no DRAFT banner and no model name;
  Download Excel (no `_organized_marks`) keeps both.
"""
from __future__ import annotations

import contextlib
import io
from types import SimpleNamespace

import openpyxl
import pytest

from tests.contract import run_a_driver as D  # noqa: F401  (bootstraps imports)


def _value(v, reasons, status="grounded", page=1):
    return {"value": v, "page": page, "status": status, "reasons": list(reasons),
            "resolved": False, "kind": "field"}


def _sheet(cells):
    """[(page index, cell dict, openpyxl cell)] for a one-page sheet."""
    wb = openpyxl.Workbook()
    ws = wb.active
    out = []
    for r, c in enumerate(cells, 1):
        cell = ws.cell(row=r, column=1, value=c.get("value", c.get("text")))
        out.append((0, c, cell))
    return out


@pytest.fixture
def values(monkeypatch):
    from app.core import review as R
    box = []
    monkeypatch.setattr(R, "export_values", lambda ed: list(box))
    return box


def _mark(written, values_box, vals):
    from app.services.excel_organized import mark_review_cells
    values_box[:] = vals
    lay = {"plan_source": {1: "geometry"}, "flags": []}
    out = mark_review_cells(written, lay, {"x": 1})
    return out, lay


def test_a_document_doubt_is_one_line_not_a_note_on_every_cell(values):
    written = _sheet([{"value": float(i), "text": f"{i}.00", "role": "cell"} for i in range(1, 6)])
    vals = [_value(f"{i}.00", ["possible_multiple_documents"]) for i in range(1, 6)]
    out, lay = _mark(written, values, vals)
    assert [cell.comment for _p, _c, cell in written] == [None] * 5
    notes = [f for f in lay["flags"] if f.startswith("The whole document")]
    assert len(notes) == 1
    assert out["marked"] + len(out["unplaced"]) + len(out.get("agreed", [])) == out["counted"] == 5
    assert out["unplaced"] == []


def test_a_value_in_a_heading_cell_is_not_said_to_be_in_no_cell(values):
    written = _sheet([{"value": None, "text": "Alpha Beta", "role": "header"},
                      {"value": 7.0, "text": "7.00", "role": "cell"}])
    out, _lay = _mark(written, values, [_value("Alpha Beta", ["grounding_failed"], status="low")])
    assert out["unplaced"] == []
    assert out["marked"] == 1
    assert written[0][2].comment is not None


def test_an_equal_value_twice_marks_the_cell_that_shows_it(values):
    written = _sheet([{"value": 12.5, "text": "12.50", "role": "cell"}])
    vals = [_value("12.50", ["grounding_failed"], status="low"),
            _value("12.50", ["grounding_failed"], status="low")]
    out, _lay = _mark(written, values, vals)
    assert out["unplaced"] == []
    assert out["marked"] == 2


def test_a_value_no_cell_shows_is_still_named(values):
    written = _sheet([{"value": 3.0, "text": "3.00", "role": "cell"}])
    out, _lay = _mark(written, values, [_value("99.00", ["grounding_failed"], status="low")])
    assert len(out["unplaced"]) == 1 and out["marked"] == 0


def test_a_value_printed_in_its_own_cell_is_not_marked_low(values):
    """Run 2: the cell is made of the page's own text-layer words and holds
    the value, so "not found on the page as quoted" is disproved."""
    written = _sheet([{"value": 45.0, "text": "45.00", "role": "cell", "word_ids": ["w1"]}])
    out, lay = _mark(written, values, [_value("45.00", ["grounding_failed"], status="low")])
    assert out["marked"] == 0 and written[0][2].comment is None
    assert written[0][2].fill.fgColor.rgb in (None, "00000000")
    assert len(out.get("agreed", [])) == 1 and out["unplaced"] == []
    assert sum("not marked" in f for f in lay["flags"]) == 1


def test_a_scan_reading_does_not_settle_it(values):
    from app.services.excel_organized import mark_review_cells
    written = _sheet([{"value": 45.0, "text": "45.00", "role": "cell", "word_ids": ["w1"]}])
    values[:] = [_value("45.00", ["grounding_failed"], status="low")]
    perc = {"pages": [{"words": [{"id": "w1", "origin": "ocr"}]}]}
    out = mark_review_cells(written, {"plan_source": {1: "g"}, "flags": []}, {"x": 1}, perc=perc)
    assert out["marked"] == 1


def test_another_doubt_beside_grounding_keeps_the_mark(values):
    written = _sheet([{"value": 45.0, "text": "45.00", "role": "cell", "word_ids": ["w1"]},
                      {"value": 46.0, "text": "46.00", "role": "cell", "word_ids": ["w2"]}])
    vals = [_value("45.00", ["grounding_failed", "wrong_label"], status="low"),
            _value("46.00", ["grounding_failed", "totals_mismatch: x"], status="low")]
    out, _lay = _mark(written, values, vals)
    assert out["marked"] == 2          # 46.00 is not the sum of the figure above it


def _legend(wb, monkeypatch):
    from app.core import review as R
    from app.services import excel_cells as XC
    monkeypatch.setattr(R, "attention_open", lambda ed: [{"text": "a table is missing"}])
    docs = [SimpleNamespace(filename="a.pdf", model_used="model-x-001",
                            get_extracted_data=lambda: {"extracted_fields": {}})]
    with contextlib.redirect_stdout(io.StringIO()):
        XC._add_review_legend(wb, docs)
    return [str(c.value) for row in wb["Legend"].iter_rows() for c in row if c.value]


def test_a_layout_download_has_no_draft_banner_and_no_model_name(monkeypatch):
    wb = openpyxl.Workbook()
    wb._organized_marks = {}
    text = _legend(wb, monkeypatch)
    assert not any(t.startswith("DRAFT") for t in text)
    assert not any(t.startswith("Extracted by") for t in text)
    assert any("completeness reason" in t for t in text)      # still counted


def test_download_excel_keeps_both(monkeypatch):
    text = _legend(openpyxl.Workbook(), monkeypatch)
    assert any(t.startswith("DRAFT") for t in text)
    assert "Extracted by: model-x-001" in text
