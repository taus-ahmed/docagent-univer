"""RUN T20 Phase 5 - types and shown text (F8, F13, F21; I2, I3, I15).

Unit tests of the rules; the property over real documents is the ratchet
(tests/test_fidelity_invariants.py) and the DEV checker run."""
from __future__ import annotations

import io
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "backend", ROOT / "backend" / "engine"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import checkboxes  # noqa: E402
import fidelity_invariants as FI  # noqa: E402
import organized_layout as OL  # noqa: E402


# ---- F21: an empty box is an empty cell, a tick the check-mark symbol
@pytest.mark.parametrize("text", ["[ ] Single [X] Married", "VOID [ ]", "[ ]", "Corrected [X]"])
def test_no_word_is_added_for_a_box(text):
    got = checkboxes.said(text)
    assert "checked" not in got.lower() and "[" not in got
    # every word written is a word of the page text
    assert set(FI._LETTERS.findall(got)) <= set(FI._LETTERS.findall(text))


def test_an_empty_box_alone_is_an_empty_cell_and_a_tick_keeps_its_cell():
    cells = [{"row": 0, "col": 0, "value": "[ ]"}, {"row": 0, "col": 1, "value": "Single"},
             {"row": 1, "col": 0, "value": "[X]"}, {"row": 1, "col": 1, "value": "Married"}]
    got = {(c["row"], c["col"]): c["value"] for c in checkboxes.tidy_cells(cells, [])}
    assert got == {(0, 1): "Single", (1, 0): checkboxes.TICKED, (1, 1): "Married"}


# ---- F8: an identifier stays text, without Excel's marker
def test_identifier_marker_is_suppressed_and_nothing_else_changes(tmp_path):
    import openpyxl
    from app.services import excel_ignore
    wb = openpyxl.Workbook()
    ws = wb.active
    ws["A1"], ws["A2"], ws["A3"], ws["B1"], ws["C5"] = "0025", "6547", "x", 12.5, "123456789"
    ws.merge_cells("D1:E1")
    buf = io.BytesIO()
    excel_ignore.save(wb, buf)
    xml = zipfile.ZipFile(io.BytesIO(buf.getvalue())).read("xl/worksheets/sheet1.xml").decode()
    assert 'sqref="A1:A2 C5"' in xml and 'numberStoredAsText="1"' in xml
    assert xml.index("<ignoredErrors") > xml.index("<mergeCells")      # schema order
    back = openpyxl.load_workbook(io.BytesIO(buf.getvalue())).active
    assert (back["A1"].value, back["A2"].value, back["B1"].value) == ("0025", "6547", 12.5)
    p = tmp_path / "x.xlsx"
    p.write_bytes(buf.getvalue())
    assert FI.ignored_text_numbers(p) == {0}


def test_a_workbook_without_identifiers_is_saved_unchanged():
    import openpyxl
    from app.services import excel_ignore
    wb = openpyxl.Workbook()
    wb.active["A1"] = "Total"
    buf = io.BytesIO()
    excel_ignore.save(wb, buf)
    xml = zipfile.ZipFile(io.BytesIO(buf.getvalue())).read("xl/worksheets/sheet1.xml")
    assert b"ignoredErrors" not in xml


# ---- I2: the shown text equals the printed token
@pytest.mark.parametrize("printed", [".00", ".50", "$.75"])
def test_a_figure_printed_without_its_zero_shows_without_it(printed):
    v, f = OL.typed(printed)
    assert isinstance(v, float) and FI.display(v, f) == printed


@pytest.mark.parametrize("printed,order", [("01/31/17", "MDY"), ("4/15/2013", "MDY"), ("5/1/13", "MDY"),
                                           ("1/2/2024", "DMY"),("January 15, 2024", None),
                                           ("Jan 15, 2024", None), ("14 Mar 2031", "DMY"),
                                           ("$5760", None), ("$46,080", None), ("44629.35", None)])
def test_organized_cell_shows_as_printed(printed, order):
    import structure_engine as S
    c = S._cell(0, 0, [], 11, order, text=printed)
    assert not isinstance(c["value"], str), c
    assert FI.norm(FI.display(c["value"], c["number_format"])) == FI.norm(printed)


# ---- F13: a lone dash stays a dash
@pytest.mark.parametrize("dash", ["-", "–", "—"])
def test_a_lone_dash_is_never_a_number(dash):
    v, f = OL.typed(dash)
    assert v == dash and f is None


# ---- F17: a divider glyph between two runs parts two facts
@pytest.mark.xfail(strict=True, reason="RUN T20 P5: F17 NOT DONE - splitting at a divider in "
                   "Organized added columns on 25 DEV documents (I18 72 -> 101, above its limit); "
                   "needs the new cell placed in an existing column. See T20_PROGRESS.md")
def test_a_divider_between_two_runs_makes_two_cells_and_is_no_content():
    import structure_geometry as G
    texts = [("EIN:", 13, 29), ("47-3821654", 31, 73), ("|", 78, 80), ("(212)", 84, 103),
             ("555-0148", 105, 139)]
    words = [{"id": f"w{i}", "text": t, "x0": a, "x1": b, "top": 10, "bottom": 18, "size": 8}
             for i, (t, a, b) in enumerate(texts)]
    page = {"words": words, "lines": [], "_body_size": 8.0}
    line = {"word_ids": [w["id"] for w in words], "text": " ".join(t for t, _a, _b in texts)}
    segs = G.segments(page, line, gut=20)
    assert [[w["text"] for w in s] for s in segs] == [["EIN:", "47-3821654"], ["(212)", "555-0148"]]


def test_a_leading_bullet_is_kept():
    import structure_geometry as G
    words = [{"id": "a", "text": "•", "x0": 10, "x1": 13, "top": 10, "bottom": 18},
             {"id": "b", "text": "Item", "x0": 16, "x1": 40, "top": 10, "bottom": 18}]
    page = {"words": words, "lines": [], "_body_size": 8.0}
    segs = G.segments(page, {"word_ids": ["a", "b"], "text": "• Item"}, gut=20)
    assert [[w["text"] for w in s] for s in segs] == [["•", "Item"]]


def test_checker_reads_a_figure_glued_to_its_leaders():
    page = {"page": 1, "words": [
        {"id": "a", "text": "Dividends", "x0": 10, "x1": 60, "top": 10, "bottom": 20},
        {"id": "b", "text": "........300.00", "x0": 62, "x1": 140, "top": 10, "bottom": 20}]}
    import openpyxl
    wb = openpyxl.Workbook()
    wb.active["A1"], wb.active["B1"] = "Dividends", 300.0
    wb.active["B1"].number_format = "#,##0.00"
    assert FI.measure([page], wb)["I2"]["breaches"] == 0
