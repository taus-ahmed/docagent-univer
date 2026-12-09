"""RUN T15 (L7): field consistency. A value never changes column between
rows, and a total sits in the column it totals.

- As Printed (grid_solver._pack_rows): two texts sharing one table column
  on a row (a glued number/name run and the figure printed beside it) split
  at the later text's start when the earlier text only reaches a little
  into that column (OVERRUN_MAX) - before, the later text and every cell
  after it moved one column right on that row only.
- Organized (structure_engine._snap_totals): a figure equal to the sum of
  the run of 2+ figures directly above it in another column, its own column
  empty over the run and unheaded, moves into that column."""
from __future__ import annotations

import datetime
from pathlib import Path

import pytest

from tests.harness import bootstrap as bs

bs.bootstrap()

import grid_solver as GS  # noqa: E402
import structure_engine as S  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "local_docs" / "DocAgent_testdocs"


def _probe(stem):
    hits = sorted(DOCS.rglob(stem + ".pdf")) if DOCS.exists() else []
    if not hits:
        pytest.skip("local corpus not present")
    return hits[0]


def _gc(row, x0, x1, left, right, align="left"):
    return dict(row=row, x0=x0, x1=x1, align=align, left=left, right=right, boxed=True)


def test_two_texts_in_one_table_column_split_at_the_later_text():
    # row 0: a glued `26003220Name` run reaching 6 pt past the 110 line and
    # the P.O. inside 110-160, both mapped to the table column 35-160; row 1
    # prints them apart. The P.O. keeps column 1 on both rows.
    cells = [_gc(0, 36, 116, 35, 160), _gc(0, 125, 158, 35, 160, "right"), _gc(0, 163, 205, 160, 226),
             _gc(1, 36, 70, 35, 110), _gc(1, 125, 158, 110, 160, "right"), _gc(1, 163, 205, 160, 226)]
    lines, spans = GS.solve(cells, tol=3.0, micro=4.0, fixed=[35, 110, 160, 226], snap=6.0,
                            min_support=2, pack=True)
    assert len(lines) == 4
    assert spans[1] == spans[4] == (1, 1)
    assert spans[2] == spans[5] == (2, 1)


def test_a_text_much_wider_than_its_column_still_pushes_the_next_one():
    # the earlier text covers 1.6x its column: it is not shrunk into one
    cells = [_gc(0, 36, 156, 35, 160), _gc(0, 125, 158, 35, 160, "right")]
    _lines, spans = GS.solve(cells, tol=3.0, micro=4.0, fixed=[35, 110, 160, 226], snap=6.0,
                             min_support=2, pack=True)
    assert spans[1][0] == 2


def _c(row, col, value, role="value"):
    return {"row": row, "col": col, "text": str(value), "value": value, "role": role}


def test_a_total_offset_right_moves_into_the_column_it_totals():
    cells = [_c(0, 0, "Sales"), _c(0, 1, 100.0), _c(1, 0, "Services"), _c(1, 1, 50.5),
             _c(2, 0, "Total"), _c(2, 2, 150.5),
             _c(4, 0, "Rent"), _c(4, 1, 10.0), _c(5, 0, "Wages"), _c(5, 1, 20.0),
             _c(6, 0, "Total"), _c(7, 2, 30.0)]           # one blank row under the run
    assert S._snap_totals(cells) == 1
    at = {(c["row"], c["col"]): c["value"] for c in cells}
    assert at[(2, 1)] == 150.5
    assert at[(7, 2)] == 30.0                              # row 6 is not blank: no run


def test_a_figure_that_is_not_the_sum_or_sits_beside_figures_stays():
    cells = [_c(0, 1, 100.0), _c(1, 1, 50.0), _c(2, 2, 151.0)]      # not the sum
    assert S._snap_totals(cells) == 0
    cells = [_c(0, 1, 100.0), _c(0, 2, 100.0), _c(1, 1, 50.0), _c(1, 2, 150.0),
             _c(2, 2, 150.0)]                                         # a running balance column
    assert S._snap_totals(cells) == 0
    cells = [_c(0, 2, "Total", "header"), _c(1, 1, 100.0), _c(2, 1, 50.0), _c(3, 2, 150.0)]
    assert S._snap_totals(cells) == 0                                 # a headed total column
    cells = [_c(0, 1, 100.0), _c(1, 2, 100.0)]                        # a run of one
    assert S._snap_totals(cells) == 0


def test_probe_bancofcal_totals_in_the_amounts_column_organized():
    from app.services.excel_organized import structure_result
    wb, _n, _missed = structure_result([("bancofcal", None, _probe("bancofcal_xyz"))], renderer="regular")
    ws = wb.worksheets[0]

    def fig_col(label):
        r = next(r for r in range(1, ws.max_row + 1) if ws.cell(r, 1).value == label)
        cols = [k for k in range(2, ws.max_column + 1) if isinstance(ws.cell(r, k).value, (int, float))]
        assert len(cols) == 1, (label, cols)
        return cols[0]
    assert fig_col("Total Income") == fig_col("Sales")
    # RUN T20 (F10): the page prints the expense items (right edge ~396)
    # and their total (~507) as two amount levels - two columns, total right
    assert fig_col("Total Expenses") > fig_col("Accounting")


def test_probe_vendor_list_dates_never_change_column_as_printed():
    from app.services.excel_organized import structure_result
    wb, _n, _missed = structure_result([("vendors", None, _probe("mobile_vendor_list_8pg"))],
                                       renderer="as_printed")
    ws = wb.worksheets[0]
    head = next(r for r in range(1, ws.max_row + 1)
                if any(ws.cell(r, k).value == "INV DATE" for k in range(1, ws.max_column + 1)))
    names = {ws.cell(head, k).value: k for k in range(1, ws.max_column + 1) if ws.cell(head, k).value}
    allowed = {names["INV DATE"], names["DUE DATE"], 2}   # 2: the `CHECK DATE:` line's value
    bad = [ws.cell(r, k).coordinate for r in range(head + 1, ws.max_row + 1)
           for k in range(1, ws.max_column + 1)
           if isinstance(ws.cell(r, k).value, (datetime.date, datetime.datetime)) and k not in allowed]
    assert not bad, bad[:10]
