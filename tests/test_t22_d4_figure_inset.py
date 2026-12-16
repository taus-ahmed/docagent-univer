"""RUN T22 D4 (cell alignment and inset): a right-aligned figure touches the
right edge of its cell as printed; an inset exists only where the page
prints a gap between the figure and the shared right edge of its own
block-column. Synthetic geometry, neutral text. The old writer gave a figure
one character of inset whenever a left-aligned cell stood beside it, so in
one printed column some figures were inset and others were not."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "backend", ROOT / "backend" / "engine"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import as_printed as AP  # noqa: E402


def _sheet(edge_inset, monkeypatch, figs, per_column=False):
    """Column A: right-aligned figures (value, printed right end x1); column
    B: a left-aligned label on some rows only. 10 pt type: 5 pt characters."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment
    from app.services import excel_as_printed as XAP, excel_align
    monkeypatch.setattr(AP, "FIGURE_EDGE_INSET", edge_inset)
    monkeypatch.setattr(AP, "FIGURE_GAP_PER_COLUMN", per_column)
    cells = []
    for r, (val, x1, label) in enumerate(figs):
        cells.append({"row": r, "col": 0, "value": val, "align": "right",
                      "x0": x1 - 20.0, "x1": x1, "pt": 10.0, "page": 1})
        if label:
            cells.append({"row": r, "col": 1, "value": label, "align": "left",
                          "x0": x1 + 15.0, "x1": x1 + 60.0, "pt": 10.0, "page": 1})
    ws = Workbook().active
    for c in cells:
        x = ws.cell(row=c["row"] + 1, column=c["col"] + 1, value=c["value"])
        x.alignment = Alignment(horizontal=c["align"])
    XAP._gutters(ws, {"blocks": [{"cells": cells}]})
    excel_align.normalise(ws, as_printed=True)
    XAP.column_gaps(ws, {"blocks": [{"cells": cells}]})
    return [int(ws.cell(row=r + 1, column=1).alignment.indent or 0) for r in range(len(figs))]


# one printed column: every figure ends at x=200; two have a label beside them
COLUMN = [(10.0, 200.0, "first label"), (20.0, 200.0, None),
          (30.0, 200.0, "third label"), (40.0, 200.0, None)]


def test_figures_on_one_printed_edge_are_all_flush(monkeypatch):
    assert _sheet(True, monkeypatch, COLUMN) == [0, 0, 0, 0]


def test_the_old_neighbour_rule_made_the_column_ragged(monkeypatch):
    """The fault: inset where a label stands beside, flush where none does."""
    assert _sheet(False, monkeypatch, COLUMN) == [1, 0, 1, 0]


def test_a_printed_gap_from_the_column_edge_is_kept(monkeypatch):
    """A figure printed 15 pt (three characters) left of its column's
    shared right edge keeps that inset; 3 pt (0.6 of a character) is the
    same edge; 100 pt (20 characters) is another position, not an inset."""
    figs = [(10.0, 200.0, None), (20.0, 185.0, "a label"), (30.0, 197.0, None),
            (40.0, 100.0, None), (50.0, 200.0, None)]
    assert _sheet(True, monkeypatch, figs) == [0, 3, 0, 0, 0]


def test_each_block_has_its_own_edge(monkeypatch):
    """A blank row ends a block: a figure ending further left in the next
    block is flush on that block's own edge."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment
    from app.services import excel_as_printed as XAP
    monkeypatch.setattr(AP, "FIGURE_EDGE_INSET", True)
    cells = [{"row": 0, "col": 0, "value": 1.0, "align": "right", "x1": 300.0, "pt": 10.0, "page": 1},
             {"row": 1, "col": 0, "value": 2.0, "align": "right", "x1": 300.0, "pt": 10.0, "page": 1},
             {"row": 3, "col": 0, "value": 3.0, "align": "right", "x1": 250.0, "pt": 10.0, "page": 1},
             {"row": 4, "col": 0, "value": 4.0, "align": "right", "x1": 250.0, "pt": 10.0, "page": 1}]
    ws = Workbook().active
    for c in cells:
        ws.cell(row=c["row"] + 1, column=1, value=c["value"]).alignment = Alignment(horizontal="right")
    XAP._gutters(ws, {"blocks": [{"cells": cells}]})
    assert [int(ws.cell(row=r, column=1).alignment.indent or 0) for r in (1, 2, 4, 5)] == [0, 0, 0, 0]


def test_checker_i30_sees_a_ragged_figure_column():
    """Checker refinement: I12 judged each figure alone (right-aligned is
    right), so a column with some figures inset and others flush had 0
    breaches. I30 judges the block-column."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment
    import fidelity_invariants as FI
    ws = Workbook().active
    for r, ind in enumerate((1, 0, 1, 0), 1):
        ws.cell(row=r, column=1, value=float(r)).alignment = Alignment(horizontal="right", indent=ind)
    assert FI.ragged_figures([ws.cell(row=r, column=1) for r in range(1, 5)])
    for r in range(1, 5):
        ws.cell(row=r, column=1).alignment = Alignment(horizontal="right")
    assert not FI.ragged_figures([ws.cell(row=r, column=1) for r in range(1, 5)])
    # a column the page prints wholly inset is not judged here
    for r in range(1, 5):
        ws.cell(row=r, column=1).alignment = Alignment(horizontal="right", indent=2)
    assert not FI.ragged_figures([ws.cell(row=r, column=1) for r in range(1, 5)])


# RUN T22 D4 run 2: the separation gap (a figure never touches the
# left-aligned item after it, T12 A7 / T14 N1) is decided per block-column


def test_the_gap_is_one_decision_per_block_column(monkeypatch):
    """Two of four figures have a label beside them: all four get the gap
    (one right edge); the old per-cell rule gave [1, 0, 1, 0]."""
    assert _sheet(False, monkeypatch, COLUMN, per_column=True) == [1, 1, 1, 1]


def test_a_column_with_no_neighbour_stays_flush(monkeypatch):
    figs = [(10.0, 200.0, None), (20.0, 200.0, None), (30.0, 200.0, None)]
    assert _sheet(False, monkeypatch, figs, per_column=True) == [0, 0, 0]


def test_each_block_and_page_decides_alone(monkeypatch):
    """A blank row ends a block, a new page is another group: a figure
    column with no neighbour there stays flush."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment
    from app.services import excel_as_printed as XAP
    monkeypatch.setattr(AP, "FIGURE_EDGE_INSET", False)
    monkeypatch.setattr(AP, "FIGURE_GAP_PER_COLUMN", True)
    cells = [{"row": 0, "col": 0, "value": 1.0, "align": "right", "page": 1},
             {"row": 0, "col": 1, "value": "a label", "align": "left", "page": 1},
             {"row": 1, "col": 0, "value": 2.0, "align": "right", "page": 1},
             {"row": 3, "col": 0, "value": 3.0, "align": "right", "page": 1},
             {"row": 4, "col": 0, "value": 4.0, "align": "right", "page": 1},
             {"row": 5, "col": 0, "value": 5.0, "align": "right", "page": 2}]
    ws = Workbook().active
    for c in cells:
        ws.cell(row=c["row"] + 1, column=c["col"] + 1, value=c["value"]).alignment =             Alignment(horizontal=c["align"])
    XAP._gutters(ws, {"blocks": [{"cells": cells}]})
    XAP.column_gaps(ws, {"blocks": [{"cells": cells}]})
    got = [int(ws.cell(row=r, column=1).alignment.indent or 0) for r in (1, 2, 4, 5, 6)]
    assert got == [1, 1, 0, 0, 0]
    assert not ws.cell(row=1, column=2).alignment.indent


def _organized(monkeypatch, per_column):
    import openpyxl
    from app.services import excel_organized as EO
    monkeypatch.setattr(AP, "FIGURE_GAP_PER_COLUMN", per_column)
    ws = openpyxl.Workbook().active
    # column A: four figures; column B: a label beside two of them
    for r, (v, lab) in enumerate([(1.0, "first label"), (2.0, None),
                                  (3.0, "third label"), (4.0, None)], 1):
        ws.cell(row=r, column=1, value=v)
        if lab:
            ws.cell(row=r, column=2, value=lab)
    EO._separate_touching(ws)
    return [int(ws.cell(row=r, column=1).alignment.indent or 0) for r in range(1, 5)]


def test_organized_gap_is_one_decision_per_block_column(monkeypatch):
    assert _organized(monkeypatch, True) == [1, 1, 1, 1]


def test_organized_old_rule_was_ragged(monkeypatch):
    assert _organized(monkeypatch, False) == [1, 0, 1, 0]


def test_text_the_sheet_writes_left_gets_no_gap(monkeypatch):
    """A cell the layout lays out right but the sheet shows left (text)
    takes no gap from its column: an indent on a left-aligned cell reads as
    a printed level."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment
    from app.services import excel_as_printed as XAP
    monkeypatch.setattr(AP, "FIGURE_EDGE_INSET", False)
    monkeypatch.setattr(AP, "FIGURE_GAP_PER_COLUMN", True)
    cells = [{"row": 0, "col": 0, "value": 1.0, "align": "right", "page": 1},
             {"row": 0, "col": 1, "value": "a label", "align": "left", "page": 1},
             {"row": 1, "col": 0, "value": "some words", "align": "right", "page": 1}]
    ws = Workbook().active
    ws["A1"], ws["B1"], ws["A2"] = 1.0, "a label", "some words"
    ws["A1"].alignment = Alignment(horizontal="right")
    ws["B1"].alignment = Alignment(horizontal="left")
    ws["A2"].alignment = Alignment(horizontal="left")      # the sheet's final choice
    XAP.column_gaps(ws, {"blocks": [{"cells": cells}]})
    assert ws["A1"].alignment.indent == 1
    assert not ws["A2"].alignment.indent and not ws["B1"].alignment.indent


def _pages_sheet(monkeypatch, across, cells):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment
    from app.services import excel_as_printed as XAP
    monkeypatch.setattr(AP, "FIGURE_EDGE_INSET", False)
    monkeypatch.setattr(AP, "FIGURE_GAP_PER_COLUMN", True)
    monkeypatch.setattr(AP, "FIGURE_GAP_ACROSS_PAGES", across)
    ws = Workbook().active
    for c in cells:
        ws.cell(row=c["row"] + 1, column=c["col"] + 1, value=c["value"]).alignment = \
            Alignment(horizontal=c["align"])
    XAP.column_gaps(ws, {"blocks": [{"cells": cells}]})
    return [int(ws.cell(row=c["row"] + 1, column=1).alignment.indent or 0)
            for c in cells if c["col"] == 0]


def _fig(r, page, x1=300.0):
    return {"row": r, "col": 0, "value": float(r + 1), "align": "right",
            "x1": x1, "pt": 10.0, "page": page}


LABEL = {"row": 0, "col": 1, "value": "a label", "align": "left", "page": 1}


def test_a_column_running_on_in_one_block_takes_one_gap(monkeypatch):
    """T23 R5 (ii): the sheet joins two pages with no blank row (the table
    continues). The page-1 figures get the gap from a neighbour; the page-2
    figures of the same column did not (I30 ragged [0, 1])."""
    cells = [_fig(0, 1), LABEL, _fig(1, 1), _fig(2, 2), _fig(3, 2)]
    assert _pages_sheet(monkeypatch, False, cells) == [1, 1, 0, 0]
    assert _pages_sheet(monkeypatch, True, cells) == [1, 1, 1, 1]


def test_a_column_on_the_same_edge_after_a_page_break_takes_one_gap(monkeypatch):
    """A blank row between the pages, the figures end at the same printed x
    (within one character): one column, one decision."""
    cells = [_fig(0, 1), LABEL, _fig(1, 1), _fig(3, 2, 302.0), _fig(4, 2, 302.0)]
    assert _pages_sheet(monkeypatch, False, cells) == [1, 1, 0, 0]
    assert _pages_sheet(monkeypatch, True, cells) == [1, 1, 1, 1]


def test_another_edge_after_a_page_break_is_another_column(monkeypatch):
    """Two characters (10 pt) apart, or not on the next page: separate."""
    cells = [_fig(0, 1), LABEL, _fig(1, 1), _fig(3, 2, 290.0), _fig(4, 2, 290.0)]
    assert _pages_sheet(monkeypatch, True, cells) == [1, 1, 0, 0]
    cells = [_fig(0, 1), LABEL, _fig(1, 1), _fig(3, 3), _fig(4, 3)]
    assert _pages_sheet(monkeypatch, True, cells) == [1, 1, 0, 0]


def test_a_lone_figure_or_a_mid_page_block_does_not_run_on(monkeypatch):
    """One figure on the next page is no column (a callout number at the
    same x); a block that is not the page's last does not run across the
    break."""
    cells = [_fig(0, 1), LABEL, _fig(1, 1), _fig(3, 2)]
    assert _pages_sheet(monkeypatch, True, cells) == [1, 1, 0]
    other = {"row": 3, "col": 1, "value": "words", "align": "left", "page": 1, "x1": 400.0}
    cells = [_fig(0, 1), LABEL, _fig(1, 1), other, _fig(5, 2), _fig(6, 2)]
    assert _pages_sheet(monkeypatch, True, cells) == [1, 1, 0, 0]


def test_the_per_column_gap_ships_on():
    assert AP.FIGURE_GAP_PER_COLUMN is True
    assert AP.FIGURE_GAP_ACROSS_PAGES is True
