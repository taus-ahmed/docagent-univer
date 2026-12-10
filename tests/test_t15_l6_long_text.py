"""RUN T15 (L6): long text wraps inside a merge across the table width.

* The sheet's last column is the table's right edge: a text never runs on
  past it (excel_fit.room no longer counts the empty sheet beyond as
  unlimited room). A text that needs more is merged over the empty cells to
  its right (up to the last column) and wrapped; its row grows.
* A text of several words is shrunk only while it needs at most
  excel_fit.WRAP_OVER more than its room; longer, it wraps (prose stays at
  its own size). A one- or two-word label still shrinks.
"""
from __future__ import annotations

import sys
from pathlib import Path

import openpyxl
import pytest
from openpyxl.styles import Font

from tests.harness import bootstrap as bs

bs.bootstrap()
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import t15_audit as A  # noqa: E402
from app.services import excel_fit as F  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "local_docs" / "DocAgent_testdocs"
PROSE = "While you do not have to pay the amount in question, you are responsible"
#: RUN T20 Phase 3 (rule 3): a one-line text up to excel_fit.ONE_LINE_CAP is
#: widened for, not wrapped - the wrap rules below are about text longer
#: (RUN T20 P3 resumed: the cap is per column of the span, so the text must
#: pass 3 x ONE_LINE_CAP for the 3-column merge below)
LONG = (PROSE + " ") * 5


def _sheet(cells, widths, merges=()):
    from openpyxl.utils import get_column_letter
    ws = openpyxl.Workbook().active
    for (r, c), v in cells.items():
        ws.cell(row=r, column=c, value=v).font = Font(name="Arial", size=11)
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    for m in merges:
        ws.merge_cells(m)
    return ws


def _merges(ws):
    return set(str(m) for m in ws.merged_cells.ranges)


def test_text_in_the_last_columns_never_spills_past_the_table():
    # the row's own cell starts in column C; D is the last column
    ws = _sheet({(1, 1): "x", (1, 4): "y", (2, 3): LONG}, [10, 10, 14, 14])
    assert [k for k, _ in F.text_overflow(ws)] == ["C2"]
    F.finish(ws)
    assert "C2:D2" in _merges(ws)
    assert ws["C2"].alignment.wrap_text and not ws["C2"].alignment.shrink_to_fit
    assert ws.row_dimensions[2].height > 15
    assert not A.check_overflow(A.sheet_model(ws))


def test_prose_cut_in_its_merge_wraps_instead_of_shrinking():
    ws = _sheet({(1, 1): LONG, (1, 4): "z"}, [16, 16, 16, 8], merges=["A1:C1"])
    assert F.text_need(LONG) > F.WRAP_OVER * 48
    F.finish(ws)
    assert ws["A1"].alignment.wrap_text and not ws["A1"].alignment.shrink_to_fit
    assert ws.row_dimensions[1].height > 15
    assert not A.check_overflow(A.sheet_model(ws))


def test_a_short_label_a_little_too_wide_is_widened_not_shrunk():
    # RUN T20 Phase 3 (rule 3, F3): one line at its own size - the column grows
    ws = _sheet({(1, 1): "Minimum payment", (1, 2): "$64.00"}, [13, 10])
    need = F.text_need("Minimum payment")
    assert 13 < need <= 13 * min(F.SHRINK_MAX, 11 / 8.0)
    F.finish(ws)
    assert not ws["A1"].alignment.shrink_to_fit and not ws["A1"].alignment.wrap_text
    assert ws.column_dimensions["A"].width >= need - 1e-6
    assert not A.check_overflow(A.sheet_model(ws))


def test_text_running_into_empty_cells_inside_the_table_is_left_alone():
    ws = _sheet({(1, 1): "A long label running on", (1, 4): "x"}, [6, 14, 14, 6])
    assert F.text_overflow(ws) == []


def _probe(stem):
    hits = sorted(DOCS.rglob(stem + ".pdf")) if DOCS.exists() else []
    if not hits:
        pytest.skip("local corpus not present")
    return hits[0]


@pytest.mark.parametrize("stem", ["carson_bank_6pg", "irs6744_1099NEC_1099K_garcia",
                                  "flowparse_neobank", "cfpb_handout"])
def test_probe_no_text_spills_or_is_cut_in_either_layout(stem):
    from app.services.excel_organized import structure_result
    pdf = _probe(stem)
    for renderer in ("as_printed", "regular"):
        wb, _n, _m = structure_result([(stem, None, pdf)], renderer=renderer)
        assert A.check_overflow(A.sheet_model(wb.worksheets[0])) == [], renderer
