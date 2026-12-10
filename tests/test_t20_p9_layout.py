"""RUN T20 Phase 9 - layout verification: rules fixed while verifying.

I12: a text cell is left-aligned. `scan_rules` (Organized, scans) turns a
"date" standing in a column of amounts back into the text as read; it runs
after the alignment pass, so the text kept the date's right alignment
(isu_paycheck, photo carson on DEV). Property test on a built sheet, no
document named."""
from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path

import openpyxl
from openpyxl.styles import Alignment

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "backend", ROOT / "backend" / "engine"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))


def _sheet():
    wb = openpyxl.Workbook()
    ws = wb.active
    written, words = [], []
    for r in range(1, 6):
        wid = f"w{r}"
        words.append({"id": wid, "origin": "ocr", "text": "x"})
        lab = ws.cell(row=r, column=1, value="Item")
        written.append((0, {"value": "Item", "text": "Item", "word_ids": [f"l{r}"]}, lab))
        if r == 3:
            c = {"value": dt.datetime(2000, 4, 13), "text": "13-4.00", "word_ids": [wid]}
        else:
            c = {"value": 12.5 + r, "text": f"{12.5 + r:.2f}", "word_ids": [wid]}
        cell = ws.cell(row=r, column=2, value=c["value"])
        cell.alignment = Alignment(horizontal="right")
        written.append((0, c, cell))
    return ws, written, {"pages": [{"page": 1, "words": words}]}


def test_text_back_from_a_misread_date_is_left_aligned():
    from app.services.excel_organized import scan_rules
    ws, written, perc = _sheet()
    out = scan_rules(written, perc)
    cell = ws.cell(row=3, column=2)
    assert cell.value == "13-4.00" and cell.data_type == "s"
    assert cell.alignment.horizontal == "left"
    assert any(c is cell for c, _why in out)             # still flagged
    for r in (1, 2, 4, 5):                               # the figures keep right
        assert ws.cell(row=r, column=2).alignment.horizontal == "right"


def test_no_ocr_no_change():
    from app.services.excel_organized import scan_rules
    ws, written, perc = _sheet()
    for w in perc["pages"][0]["words"]:
        w["origin"] = "text"
    assert scan_rules(written, perc) == []
    assert isinstance(ws.cell(row=3, column=2).value, dt.datetime)
    assert ws.cell(row=3, column=2).alignment.horizontal == "right"


# ---------------------------------------------------------------- F1 / I4
def _fold_cells(icon):
    """a title one step in with an icon glyph at the margin on its row, then
    labels at the margin and values: three columns, the first two share a row
    only through the icon"""
    cells = [{"row": 0, "col": 0, "text": icon}, {"row": 0, "col": 1, "text": "Handout title"}]
    for r in range(1, 5):
        cells.append({"row": r, "col": 0, "text": f"Label {r}"})
        cells.append({"row": r, "col": 2, "text": f"value {r}"})
    return cells


def _fold(cells):
    import column_fold as CF
    n = [3]

    def merged(lo):
        n[0] -= 1
    CF.fold_columns(cells, lambda: n[0], merged)


def test_an_unreadable_glyph_holds_no_column():
    for icon in ("", "�", "(cid:12)"):
        cells = _fold_cells(icon)
        _fold(cells)
        assert {c["col"] for c in cells if c["text"].startswith(("Label", "Handout"))} == {0}, icon


def test_a_readable_cell_still_keeps_its_column():
    cells = _fold_cells("*")                 # a printed character is content
    _fold(cells)
    title = {c["col"] for c in cells if c["text"] == "Handout title"}
    assert title != {c["col"] for c in cells if c["text"] == "Label 1"}


# ---------------------------------------------- P9 attempt 2: the I4 page budget
def _words(items):
    """(text, x0, top) -> page words, 6 units a character, 10 high."""
    return {"page": 1, "removed": [], "words": [
        {"id": f"w{i}", "text": t, "x0": x, "x1": x + 6 * len(t), "top": top, "bottom": top + 10,
         "size": 10, "bold": False, "origin": "text"} for i, (t, x, top) in enumerate(items)]}


def test_budget_counts_fields_printed_beside_each_other():
    """A form whose fields each sit at their own x (every edge used once) but
    share printed lines needs a column per field position (Phase 1 rule 4:
    a cluster that shares a row with its neighbour earns its place; one that
    shares no line with its neighbour folds into it: Ann/X1, Date/Bank,
    May/Main each make ONE column, the margin a fourth)."""
    import fidelity_invariants as FI
    page = _words([("Name", 10, 10), ("Ann", 100, 10), ("Date", 200, 10), ("May", 300, 10),
                   ("Ref", 10, 40), ("X1", 140, 40), ("Bank", 240, 40), ("Main", 340, 40)])
    assert FI.page_levels(page)[2] == 4
    # three fields beside each other on lines of their own, at x no other line uses
    page = _words([("A", 10, 10), ("B", 100, 10), ("C", 200, 10), ("D", 300, 10),
                   ("E", 10, 40), ("F", 150, 40), ("G", 250, 40), ("H", 350, 40),
                   ("I", 10, 70), ("J", 120, 70)])
    assert FI.page_levels(page)[2] >= 4


def test_budget_folds_an_indent_and_a_margin():
    """An indent step or a lone offset label that shares no line with its
    neighbour does not earn a column."""
    import fidelity_invariants as FI
    page = _words([("Assets", 10, 10), ("Cash", 30, 30), ("1,000.00", 300, 30),
                   ("Fees", 10, 50), ("12.00", 324, 50), ("Note", 60, 70)])
    assert FI.page_levels(page)[2] <= 3
