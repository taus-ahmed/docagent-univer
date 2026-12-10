"""RUN T20 Phase 7 - flags (F14; I8).

A figure that the page's own column proves a total is never marked because
an arithmetic check or two disagreeing readers doubted it; the reason goes to
the Layout check in plain words. Unit tests of the one rule (`adds_up`) and of
`mark_review_cells`; the property over real documents is the DEV checker run
and the ratchet (tests/test_fidelity_invariants.py)."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "backend", ROOT / "backend" / "engine"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import openpyxl  # noqa: E402

import fidelity_invariants as FI  # noqa: E402

RED, AMBER = "FFFFC7CE", "FFFFEB9C"


def _sheet(col):
    wb = openpyxl.Workbook()
    ws = wb.active
    for r, v in enumerate(col, 1):
        if v is not None:
            ws.cell(r, 2, v)
    return ws


def _written(ws, page_words=None):
    out = []
    for row in ws.iter_rows():
        for cell in row:
            if cell.value is None:
                continue
            c = {"value": cell.value, "text": f"{cell.value:,.2f}" if isinstance(cell.value, float)
                 else str(cell.value), "role": "value"}
            if page_words and (cell.row, cell.column) in page_words:
                c["word_ids"] = (page_words[(cell.row, cell.column)],)
            out.append((0, c, cell))
    return out


def _ed(value, reasons, level="low"):
    return {"extracted_fields": {"B9": value},
            "slot_map": {"fields": [{"ref": "B9", "row_label": "Total"}]},
            "field_provenance": {"B9": {"page": 1, "review_required": True,
                                        "review_reasons": reasons}},
            "validation": {"confidence_map": {"B9": level}}}


def _rgb(cell):
    return str(cell.fill.fgColor.rgb) if cell.fill is not None and cell.fill.fill_type == "solid" else ""


# ----------------------------------------------------------- the one rule
def test_adds_up_needs_evidence():
    ws = _sheet([298583.0, 38914.0, 4500.0, 341997.0])
    assert FI.adds_up(ws, ws.cell(4, 2)) == 3
    ws = _sheet([26.19, 0.35, 26.54])
    assert FI.adds_up(ws, ws.cell(3, 2)) == 2
    ws = _sheet([0.0, 0.0, 0.0])               # a run of zeros proves nothing
    assert FI.total_of_above(ws, ws.cell(3, 2)) == 2
    assert FI.adds_up(ws, ws.cell(3, 2)) == 0
    ws = _sheet([10, None, 21, 31])            # small whole numbers add up by chance
    assert FI.adds_up(ws, ws.cell(4, 2)) == 0
    ws = _sheet([298583.0, 38914.0, 4500.0, 341990.0])
    assert FI.adds_up(ws, ws.cell(4, 2)) == 0


def test_dash_counts_as_zero_text_ends_the_run():
    ws = _sheet([100.5, "-", 20.25, 120.75])
    assert FI.adds_up(ws, ws.cell(4, 2)) == 3
    ws = _sheet([5.0, 100.5, "Subtotal", 20.25, 125.75])   # 5 + 100.5 + 20.25 only across the text
    assert FI.adds_up(ws, ws.cell(5, 2)) == 0


# -------------------------------------------------- export: record flags
def test_failed_identity_on_a_total_the_page_proves_is_not_marked():
    from app.services.excel_organized import mark_review_cells
    ws = _sheet([298583.0, 38914.0, 4500.0, 341997.0])
    lay = {"plan_source": {1: 0}}
    m = mark_review_cells(_written(ws), lay, _ed("341,997", ["assets_not_equal_liabilities_plus_equity"]))
    cell = ws.cell(4, 2)
    assert m["marked"] == 0 and cell.comment is None and _rgb(cell) == ""
    assert m["counted"] == len(m["agreed"]) == 1          # the Legend's sum still balances
    note = " ".join(lay["flags"])
    assert "failed on 341,997," in note and "sum of the 3 figures above" in note and "not marked" in note
    assert "do not balance" in note                       # the check's own plain reason


def test_failed_check_on_a_figure_that_does_not_add_up_stays_marked():
    from app.services.excel_organized import mark_review_cells
    ws = _sheet([298583.0, 38914.0, 4500.0, 341990.0])
    lay = {"plan_source": {1: 0}}
    m = mark_review_cells(_written(ws), lay, _ed("341,990", ["totals_mismatch"]))
    assert m["marked"] == 1 and _rgb(ws.cell(4, 2)) == RED
    assert not lay.get("flags")


def test_a_misread_is_still_marked_on_a_total():
    """Only an ARITHMETIC doubt is settled by arithmetic: a value that failed
    grounding is marked even where its column adds up."""
    from app.services.excel_organized import mark_review_cells
    ws = _sheet([298583.0, 38914.0, 4500.0, 341997.0])
    lay = {"plan_source": {1: 0}}
    m = mark_review_cells(_written(ws), lay, _ed("341,997", ["totals_mismatch", "ungrounded"]))
    assert m["marked"] == 1 and _rgb(ws.cell(4, 2)) == RED


# ----------------------------------------------- export: scan reading doubt
def test_disagreeing_readings_on_a_total_that_adds_up_are_a_note():
    from app.services.excel_organized import mark_review_cells
    ws = _sheet([26.19, 0.35, 26.54])
    words = {(1, 2): "w1", (2, 2): "w2", (3, 2): "w3"}
    doubt = {1: [{"id": "w1", "text": "$26.19", "other": "G2. 1.9"},
                 {"id": "w3", "text": "$26.54", "other": "O20. Sé,"}]}
    mark_review_cells(_written(ws, words), {"plan_source": {1: 0}}, None, doubt=doubt)
    total, item = ws.cell(3, 2), ws.cell(1, 2)
    assert _rgb(total) == "" and "sum of the 2 figures above" in total.comment.text
    assert not FI.is_marked(total)
    assert _rgb(item) == AMBER and FI.is_marked(item)     # the items stay in doubt


def test_is_marked_needs_a_review_fill():
    from openpyxl.comments import Comment
    from openpyxl.styles import PatternFill
    ws = _sheet([1.0])
    c = ws.cell(1, 2)
    c.comment = Comment("This page is a picture. The first reading says ...", "x")
    assert FI.is_flagged(c) and not FI.is_marked(c)
    c.fill = PatternFill(fill_type="solid", fgColor=AMBER)
    assert FI.is_marked(c)
    c.comment = Comment("“Total 1.00” - quoted from page 1", "x")   # provenance, not a flag
    assert not FI.is_marked(c)
