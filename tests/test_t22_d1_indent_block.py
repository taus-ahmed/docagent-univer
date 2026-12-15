"""RUN T22 D1 (indent): the indent of a cell counts from the left edge of its
OWN block (page, column, run of occupied rows), never from the shallowest
text of the column over the whole document. Synthetic geometry, neutral
text. The old rule took one base for the folded column across all pages: a
label printed further left on another page made the shallow level of this
block indented and pushed its deeper level past INDENT_MAX_CHARS (no indent):
the levels came out inverted."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "backend", ROOT / "backend" / "engine"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import as_printed as AP  # noqa: E402


def cell(page, row, x0, text):
    return {"page": page, "row": row, "col": 0, "colspan": 1, "x0": x0,
            "align": "left", "text": text, "value": text}


def build():
    # page 1: a block whose headings start at 100 and whose items start at
    # 135 (seven characters of a 10 pt body deeper); page 2: a label at 70
    cells = [
        cell(1, 0, 100, "Alpha group"),
        cell(1, 1, 135, "first item"),
        cell(1, 2, 135, "second item"),
        cell(1, 3, 100, "Beta group"),
        cell(1, 4, 135, "third item"),
        cell(1, 5, 135, "fourth item"),
        cell(2, 8, 70, "Gamma label"),
        cell(2, 9, 70, "Delta label"),
    ]
    grids = [[50.0, 300.0, 400.0]]
    return cells, grids


def run(own_block):
    cells, grids = build()
    old = AP.INDENT_OWN_BLOCK
    AP.INDENT_OWN_BLOCK = own_block
    try:
        AP._indent_columns(cells, grids, [[1, 2]], 10.0, [{0}])
    finally:
        AP.INDENT_OWN_BLOCK = old
    return {c["text"]: c.get("indent") or 0 for c in cells}


def test_the_edge_of_the_block_is_indent_zero_and_deeper_lines_keep_their_step():
    ind = run(True)
    assert ind["Alpha group"] == 0 and ind["Beta group"] == 0
    assert ind["first item"] == 7 and ind["fourth item"] == 7
    assert ind["Gamma label"] == 0 and ind["Delta label"] == 0


def test_the_old_document_wide_base_inverted_the_levels():
    ind = run(False)
    # headings indented, items flush: inverted (this is the fault)
    assert ind["Alpha group"] == 6
    assert ind["first item"] == 0


def test_an_edge_less_than_one_character_deeper_is_the_same_edge(monkeypatch):
    """A block whose lines start a fraction of a character apart (a scan's
    jitter; a 10 pt body has 5 pt characters, so 3.5 pt is 0.7 of one) is
    ONE edge: no line of it is indented. Run 12's rule rounded 0.7 up to an
    indent of 1. A real step of one character and more is kept."""
    monkeypatch.setattr(AP, "INDENT_OWN_BLOCK", True)
    cells = [cell(1, 0, 100.0, "one"), cell(1, 1, 103.5, "two"),
             cell(1, 2, 101.0, "three"), cell(1, 3, 106.5, "four"),
             cell(1, 4, 100.5, "five")]
    AP._indent_columns(cells, [[50.0, 300.0, 400.0]], [[1]], 10.0, [{0}])
    ind = {c["text"]: c.get("indent") or 0 for c in cells}
    assert ind["two"] == 0 and ind["three"] == 0 and ind["five"] == 0
    assert ind["four"] == 1          # 6.5 pt = 1.3 characters: a real step


@pytest.mark.parametrize("shift", [0, 200])
def test_the_indent_does_not_depend_on_where_the_block_sits(shift, monkeypatch):
    monkeypatch.setattr(AP, "INDENT_OWN_BLOCK", True)
    cells, grids = build()
    for c in cells:
        if c["page"] == 1:
            c["x0"] += shift
    AP._indent_columns(cells, grids, [[1, 2]], 10.0, [{0}])
    ind = {c["text"]: c.get("indent") or 0 for c in cells}
    assert ind["Alpha group"] == 0 and ind["first item"] == 7


def _gutter_sheet(own_block, monkeypatch):
    """A column of right-aligned figures with a column of labels printed at
    ONE edge to their right; one label has no figure beside it. Writes the
    cells as the As Printed writer does, then its gutter and block passes."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment
    from app.services import excel_as_printed as XAP, excel_align
    monkeypatch.setattr(AP, "INDENT_OWN_BLOCK", own_block)
    # the old writer: the per-cell gutter (before RUN T22 D4 run 2)
    monkeypatch.setattr(AP, "FIGURE_GAP_PER_COLUMN", own_block)
    cells = []
    rows = [("10", "first label"), ("20", "second label"),
            (None, "third label"), ("40", "fourth label")]
    for r, (fig, lab) in enumerate(rows):
        if fig:
            cells.append({"row": r, "col": 0, "value": float(fig), "align": "right"})
        cells.append({"row": r, "col": 1, "value": lab, "align": "left", "indent": 0})
    sh = {"blocks": [{"cells": cells}]}
    ws = Workbook().active
    for c in cells:
        x = ws.cell(row=c["row"] + 1, column=c["col"] + 1, value=c["value"])
        x.alignment = Alignment(horizontal=c["align"], indent=int(c.get("indent") or 0))
    XAP._gutters(ws, sh)
    excel_align.normalise(ws, as_printed=True)
    XAP.column_gaps(ws, sh)          # RUN T22 D4: the writer's next pass
    labels = {}
    for r in range(1, 5):
        x = ws.cell(row=r, column=2)
        labels[x.value] = int(x.alignment.indent or 0)
    figures = [int(ws.cell(row=r, column=1).alignment.indent or 0) for r in (1, 2, 4)]
    return labels, figures


def test_the_own_block_indent_ships_on():
    assert AP.INDENT_OWN_BLOCK is True


def test_the_gap_beside_a_figure_is_not_an_indent_level(monkeypatch):
    """The labels are printed at one edge: none is indented. The gap that
    keeps a figure off the label beside it goes to the figure's cell."""
    labels, figures = _gutter_sheet(True, monkeypatch)
    assert set(labels.values()) == {0}, labels
    assert figures == [1, 1, 1]


def test_the_old_gutter_made_a_false_level(monkeypatch):
    """Old writer: the gap went to BOTH cells; the block pass read the
    labels' gap as a level, kept because three labels shared it, and the
    label with no figure beside it was the only one at the edge."""
    labels, _ = _gutter_sheet(False, monkeypatch)
    assert labels["first label"] == 1 and labels["third label"] == 0
