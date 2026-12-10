"""RUN T14 N1: neighbouring cells that look glued in Regular.

A cell showing its text against its right edge (right-aligned, or a number
Excel right-aligns by itself) next to a cell showing its text against its
left edge reads as one item (`180$5,760`, `0 01/01/17`). The right cell
gets one indent level; values, rows and columns do not move.

Three synthetic sheet pages (Regular blocks, not from the corpus) plus the
guards: right next to right, centred, merged and left-then-right pairs are
left alone; column widths make room for the indent.
"""
from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tests.harness import bootstrap as bs  # noqa: E402

bs.bootstrap()


def _cell(row, col, value, **kw):
    return {"row": row, "col": col, "value": value, "text": str(value), **kw}


def _render(blocks, rule=True, monkeypatch=None):
    import openpyxl
    from app.services import excel_organized as EO
    if not rule:
        monkeypatch.setattr(EO, "_separate_touching", lambda ws: None)
    wb = openpyxl.Workbook()
    EO.render_regular(wb.active, {"sheets": [{"blocks": [{"cells": b} for b in blocks]}]})
    return wb.active


def _touching(ws):
    sys.path.insert(0, str(ROOT / "tools"))
    import t14_touching as T
    return T.touching(ws)


def _earnings():
    """An earnings table: Hours printed right-aligned, Current printed
    left-aligned (`$5,760` under `Current`)."""
    cells = [_cell(0, 0, "Earnings"), _cell(0, 1, "Hours", align="right"),
             _cell(0, 2, "Current"), _cell(0, 3, "YTD", align="right")]
    for r, (n, h, a, y) in enumerate([("Regular", 180, 5760.0, 46080.0),
                                      ("Other", 10, 60.0, 480.0)], start=1):
        cells += [_cell(r, 0, n), _cell(r, 1, h, align="right", number_format="#,##0"),
                  _cell(r, 2, a, align="left", number_format='"$"#,##0'),
                  _cell(r, 3, y, number_format='"$"#,##0')]
    return cells


def _header_row():
    """A header strip: an id printed right, then a date range as text, then
    a date with no printed alignment (written left)."""
    return [_cell(0, 0, "Seq #"), _cell(0, 1, "Pay Period"), _cell(0, 2, "Date"),
            _cell(1, 0, "0", align="right", as_text=True),
            _cell(1, 1, "01/01/17 - 01/31/17"),
            _cell(1, 2, dt.datetime(2017, 1, 31), number_format="mm/dd/yyyy"),
            _cell(1, 3, "Check", align="left")]


def _numbers_then_text():
    """A number with no alignment (Excel right-aligns it) next to plain
    text - the general case of a figure followed by a label."""
    return [_cell(0, 0, 1600.0, number_format="#,##0.00"), _cell(0, 1, "14H"),
            _cell(1, 0, 52.0, number_format="#,##0.00"), _cell(1, 1, "Other deductions")]


def test_earnings_page_touching_without_rule_separated_with_it(monkeypatch):
    # RUN T20 Phase 3 (rule 1, F4/F18): a number is right-aligned whatever the
    # page's left edge, so the figures no longer touch, with or without N1
    ws0 = _render([_earnings()], rule=False, monkeypatch=monkeypatch)
    assert _touching(ws0) == []
    monkeypatch.undo()
    ws = _render([_earnings()])
    assert _touching(ws) == []
    assert ws["C2"].alignment.horizontal == "right"
    assert ws["C2"].value == 5760.0 and ws["B2"].value == 180


def test_header_strip_id_then_text(monkeypatch):
    # RUN T20 Phase 3: an identifier stays TEXT and text is left-aligned, so
    # the id no longer touches the text after it
    ws0 = _render([_header_row()], rule=False, monkeypatch=monkeypatch)
    assert "A2" not in {p[0] for p in _touching(ws0)}
    monkeypatch.undo()
    ws = _render([_header_row()])
    assert _touching(ws) == []
    assert ws["A2"].alignment.horizontal == "left" and not ws["B2"].alignment.indent
    # the date is written LEFT (T13 R6); 'Check' after it is not touching
    assert not ws["D2"].alignment.indent


def test_number_then_text(monkeypatch):
    ws0 = _render([_numbers_then_text()], rule=False, monkeypatch=monkeypatch)
    assert len(_touching(ws0)) == 2
    monkeypatch.undo()
    ws = _render([_numbers_then_text()])
    assert _touching(ws) == []
    # RUN T20 Phase 3: the gap is the figure's indent from its right edge;
    # the labels keep indent 0 (rule 2)
    assert ws["A1"].alignment.indent == 1 and ws["A2"].alignment.indent == 1
    assert not ws["B1"].alignment.indent and not ws["B2"].alignment.indent


def test_guards_leave_other_pairs_alone():
    cells = [_cell(0, 0, 1.0), _cell(0, 1, 2.0),                       # right, right
             _cell(1, 0, "Label"), _cell(1, 1, 3.0),                   # left, right
             _cell(2, 0, 4.0), _cell(2, 1, "Mid", align="center")]     # right, centre
    ws = _render([cells])
    for ref in ("B1", "B2", "B3", "A2"):
        assert not ws[ref].alignment.indent, ref


def test_values_and_columns_unchanged(monkeypatch):
    blocks = [_earnings(), _header_row(), _numbers_then_text()]
    ws0 = _render(blocks, rule=False, monkeypatch=monkeypatch)
    monkeypatch.undo()
    ws = _render(blocks)
    v0 = {c.coordinate: c.value for r in ws0.iter_rows() for c in r if c.value is not None}
    v1 = {c.coordinate: c.value for r in ws.iter_rows() for c in r if c.value is not None}
    assert v0 == v1 and ws0.max_column == ws.max_column


def test_edge_pure():
    import openpyxl
    from openpyxl.styles import Alignment
    from app.services.excel_organized import _edge
    ws = openpyxl.Workbook().active
    ws["A1"] = 5
    ws["A2"] = "text"
    ws["A3"] = "x"
    ws["A3"].alignment = Alignment(horizontal="center")
    ws["A4"] = "y"
    ws["A4"].alignment = Alignment(horizontal="left", indent=1)
    ws["A5"] = 7
    ws["A5"].alignment = Alignment(horizontal="left")
    assert [_edge(ws[f"A{i}"]) for i in range(1, 6)] == ["right", "left", None, None, "left"]
