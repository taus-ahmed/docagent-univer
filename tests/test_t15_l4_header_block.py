"""RUN T15 (L4): header blocks. The label/value pairs printed above a
page's main table are packed inside the table's own columns: a header
block never widens the sheet. Pairs keep their column when they still fit,
otherwise they move next to the pair before them; pairs that do not fit on
the row go on a new row under it (structure_engine._pack_header_block,
Organized). As Printed fixes its grid from the table's lines (L1), so its
header blocks already pack; the probe test checks both layouts."""
from __future__ import annotations

from pathlib import Path

import pytest

from tests.harness import bootstrap as bs

bs.bootstrap()

import structure_engine as S  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "local_docs" / "DocAgent_testdocs"


def _c(row, col, text, role="value", rk="kv", rid="r1"):
    return {"row": row, "col": col, "text": text, "value": text, "role": role,
            "_rk": rk, "_rid": rid}


def _table(top, rows, width, rid="t"):
    cs = [_c(top, k, "H%d" % k, "header", "table", rid) for k in range(width)]
    for r in range(top + 1, top + 1 + rows):
        cs += [_c(r, k, "%d.00" % (r * 10 + k), "value", "table", rid) for k in range(width)]
    return cs


def _at(cells, text):
    c = next(c for c in cells if c["text"] == text)
    return c["row"], c["col"]


def test_a_pair_right_of_the_table_moves_next_to_the_pair_before_it():
    cells = [_c(0, 0, "Opening balance:", "label"), _c(0, 1, "4210.55"),
             _c(0, 5, "Closing balance:", "label"), _c(0, 6, "14269.35")] + _table(2, 3, 5)
    S._pack_header_block(cells)
    assert _at(cells, "Closing balance:") == (0, 2)
    assert _at(cells, "14269.35") == (0, 3)
    assert _at(cells, "Opening balance:") == (0, 0)
    assert max(c["col"] for c in cells) == 4          # the table's width, not 7
    assert _at(cells, "H0") == (2, 0)                  # no row added


def test_pairs_that_do_not_fit_go_on_new_rows_and_rows_below_move_down():
    cells = [_c(0, 0, "Opening", "label"), _c(0, 1, "4312.88"), _c(0, 2, "Closing", "label"),
             _c(0, 3, "8469.03"), _c(0, 4, "12 transactions", "text")] + _table(2, 2, 2)
    reg = {"_last_record_row": 4, "_trailing_group_row": None}
    S._pack_header_block(cells, [reg])
    assert _at(cells, "Opening") == (0, 0) and _at(cells, "4312.88") == (0, 1)
    assert _at(cells, "Closing") == (1, 0) and _at(cells, "8469.03") == (1, 1)
    assert _at(cells, "12 transactions") == (2, 0)
    assert _at(cells, "H0") == (4, 0)                  # two rows inserted above the table
    assert reg["_last_record_row"] == 6
    assert max(c["col"] for c in cells) == 1
    assert len({(c["row"], c["col"]) for c in cells}) == len(cells)


def test_a_pair_that_still_fits_keeps_its_column():
    cells = [_c(0, 0, "Account:", "label"), _c(0, 1, "XXXX"), _c(0, 3, "Period:", "label"),
             _c(0, 4, "08/01"), _c(0, 6, "Page", "label"), _c(0, 7, "1")] + _table(2, 2, 6)
    S._pack_header_block(cells)
    assert _at(cells, "Period:") == (0, 2)             # moved: the pair after it would not fit
    assert _at(cells, "Page") == (0, 4) and _at(cells, "1") == (0, 5)
    cells = [_c(0, 0, "Account:", "label"), _c(0, 1, "XXXX"), _c(0, 3, "Period:", "label"),
             _c(0, 4, "08/01"), _c(0, 6, "x", "text")] + _table(2, 2, 7)
    S._pack_header_block(cells)
    assert _at(cells, "Period:") == (0, 3)             # nothing reaches past column G: untouched


def test_rows_below_the_main_table_and_pages_without_a_table_are_untouched():
    form = [_c(0, 0, "Name", "label", "form"), _c(0, 1, "MARTA"), _c(1, 8, "7 State income", "label", "form")]
    S._pack_header_block(form)
    assert _at(form, "7 State income") == (1, 8)
    cells = _table(0, 3, 3) + [_c(5, 0, "Total", "label"), _c(5, 6, "99.00")]
    S._pack_header_block(cells)
    assert _at(cells, "99.00") == (5, 6)               # a footer row is not a header block


def test_the_main_table_is_the_one_with_most_rows():
    cells = _table(0, 1, 2, "small") + [_c(3, 0, "Period", "label"), _c(3, 4, "Aug")] \
        + _table(5, 6, 4, "main")
    S._pack_header_block(cells)
    assert _at(cells, "Aug") == (3, 1)


def test_probe_mammoth_closing_balance_inside_the_table_both_layouts():
    hits = sorted(DOCS.rglob("mammoth_2pg.pdf")) if DOCS.exists() else []
    if not hits:
        pytest.skip("local corpus not present")
    from app.services.excel_organized import structure_result
    for renderer in ("as_printed", "regular"):
        wb, _n, _missed = structure_result([("mammoth", None, hits[0])], renderer=renderer)
        ws = wb.worksheets[0]
        head = next(r for r in range(1, ws.max_row + 1)
                    if [ws.cell(r, k).value for k in range(1, 3)] == ["Date", "Description"])
        width = max(k for k in range(1, ws.max_column + 1) if ws.cell(head, k).value)
        found = [(r, k) for r in range(1, head) for k in range(1, ws.max_column + 1)
                 if str(ws.cell(r, k).value or "").startswith("Closing balance")]
        assert found, renderer
        r, k = found[0]
        assert k < width, (renderer, k, width)        # a value column follows, inside the table
        opening = [kk for kk in range(1, ws.max_column + 1)
                   if str(ws.cell(r, kk).value or "").startswith("Opening balance")]
        assert opening, (renderer, "closing balance on the opening balance row")
        assert ws.max_column == width, (renderer, ws.max_column, width)
