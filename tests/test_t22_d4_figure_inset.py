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


def _sheet(edge_inset, monkeypatch, figs):
    """Column A: right-aligned figures (value, printed right end x1); column
    B: a left-aligned label on some rows only. 10 pt type: 5 pt characters."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment
    from app.services import excel_as_printed as XAP, excel_align
    monkeypatch.setattr(AP, "FIGURE_EDGE_INSET", edge_inset)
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
