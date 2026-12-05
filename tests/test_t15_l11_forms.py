"""RUN T15 (L11): two-side forms (T-shaped: label/value groups on the left
and on the right) use the minimum columns that hold their groups, with no
empty column between groups. Organized: structure_engine._pack_form_page
packs a form row reaching past the page's body width (the last column
FORM_WIDTH_ROWS rows reach) into it, as L4 packs a header block, and removes
a column no cell occupies. As Printed: a cell that is only a currency sign
(the `$` of a blank amount box) makes no grid line of its own
(as_printed.LONE_SIGN)."""
from __future__ import annotations

from pathlib import Path

import pytest

from tests.harness import bootstrap as bs

bs.bootstrap()

import as_printed as AP  # noqa: E402
import structure_engine as S  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "local_docs" / "DocAgent_testdocs"


def _c(row, col, text, role="value", rk="form", rid="r1"):
    return {"row": row, "col": col, "text": text, "value": text, "role": role,
            "_rk": rk, "_rid": rid}


def _form(rows=6):
    """Two groups on the left (A:B), two on the right (C:D, E:F)."""
    cs = []
    for r in range(rows):
        cs += [_c(r, 0, "L%d" % r, "label"), _c(r, 1, "v%d" % r),
               _c(r, 2, "M%d" % r, "label"), _c(r, 3, "w%d" % r),
               _c(r, 4, "N%d" % r, "label"), _c(r, 5, "%d.00" % r)]
    return cs


def _at(cells, text):
    c = next(c for c in cells if c["text"] == text)
    return c["row"], c["col"]


def test_a_strip_of_boxes_past_the_form_width_is_packed_into_it():
    cells = _form() + [_c(6, 4, "5 State tax", "label"), _c(6, 6, "6 State no.", "label"),
                       _c(6, 8, "7 State income", "label"), _c(7, 0, "Account", "label")]
    msgs = S._pack_form_page(cells)
    assert msgs
    assert max(c["col"] for c in cells) == 5            # the form's six columns, not nine
    # the three boxes do not fit from column E: they move left, side by side
    assert [_at(cells, t) for t in ("5 State tax", "6 State no.", "7 State income")]         == [(6, 0), (6, 1), (6, 2)]
    assert _at(cells, "Account") == (7, 0)
    assert len({(c["row"], c["col"]) for c in cells}) == len(cells)


def test_units_that_do_not_fit_on_the_row_go_on_a_new_row():
    cells = _form() + [_c(6, 0, "a", "label"), _c(6, 1, "10.50"), _c(6, 6, "b", "label"),
                       _c(6, 7, "20.50"), _c(6, 8, "c", "label"), _c(6, 9, "30.50"),
                       _c(6, 10, "d", "label"), _c(6, 11, "40.50"), _c(7, 0, "Account", "label")]
    S._pack_form_page(cells)
    assert [_at(cells, t) for t in ("a", "b", "c", "d")] == [(6, 0), (6, 2), (6, 4), (7, 0)]
    assert _at(cells, "40.50") == (7, 1)
    assert _at(cells, "Account") == (8, 0)              # rows below move down
    assert max(c["col"] for c in cells) == 5


def test_a_label_keeps_its_value_beside_it_when_packed():
    cells = _form() + [_c(6, 0, "Box 9", "label"), _c(6, 7, "Box 10", "label"), _c(6, 8, "12.50")]
    S._pack_form_page(cells)
    r, k = _at(cells, "Box 10")
    assert _at(cells, "12.50") == (r, k + 1)
    assert max(c["col"] for c in cells) == 5


def test_an_empty_column_between_two_groups_is_removed():
    cells = []
    for r in range(6):
        cells += [_c(r, 0, "L%d" % r, "label"), _c(r, 1, "v%d" % r),
                  _c(r, 3, "M%d" % r, "label"), _c(r, 4, "w%d" % r)]
    msgs = S._pack_form_page(cells)
    assert any("empty column" in m for m in msgs)
    assert _at(cells, "M0") == (0, 2) and _at(cells, "w5") == (5, 3)


def test_pages_with_a_table_short_blocks_and_non_form_rows_are_untouched():
    table = [_c(r, k, "t", "value", "table", "t") for r in range(3) for k in range(3)]
    cells = _form() + table + [_c(9, 8, "far", "label")]
    S._pack_form_page(cells)
    assert _at(cells, "far") == (9, 8)                  # a table page is L4's business
    footer = [_c(0, 0, "Report generated:", "label", "kv"), _c(0, 1, "06/24/2026", "value", "kv"),
              _c(0, 3, "Page", "text", "kv"), _c(0, 4, "8", "value", "kv"),
              _c(1, 0, "User:", "label", "kv"), _c(1, 2, "910513287", "value", "kv"),
              _c(2, 0, "Program ID:", "label", "kv"), _c(2, 2, "apinvlst", "value", "kv")]
    S._pack_form_page(footer)
    assert _at(footer, "8") == (0, 4)                   # a 3-line footer is not a form
    short = _form(3) + [_c(3, 8, "far", "label")]
    S._pack_form_page(short)
    assert _at(short, "far") == (3, 8)                  # fewer than FORM_MIN_ROWS form rows


def test_a_lone_currency_sign_is_recognised():
    for t in ("$", " $ ", "£", "€"):
        assert AP.LONE_SIGN.match(t), t
    for t in ("$5", "USD", "$ 750.00", "", "-"):
        assert not AP.LONE_SIGN.match(t), t


def _pdf(stem):
    hits = sorted(DOCS.rglob(stem + ".pdf")) if DOCS.exists() else []
    if not hits:
        pytest.skip("local corpus not present")
    return hits[0]


@pytest.mark.parametrize("renderer,most", [("as_printed", 8), ("regular", 7)])
def test_probe_garcia_minimum_columns_no_empty_column(renderer, most):
    from app.services.excel_organized import structure_result
    wb, _n, _missed = structure_result([("garcia", None, _pdf("irs6744_1099NEC_1099K_garcia"))],
                                       renderer=renderer)
    ws = wb.worksheets[0]
    assert ws.max_column <= most, (renderer, ws.max_column)
    covered = set()
    for m in ws.merged_cells.ranges:
        covered.update(range(m.min_col, m.max_col + 1))
    for k in range(1, ws.max_column + 1):
        has = any(ws.cell(r, k).value not in (None, "") for r in range(1, ws.max_row + 1))
        assert has or k in covered, (renderer, "empty column", k)
    texts = [str(ws.cell(r, k).value) for r in range(1, ws.max_row + 1)
             for k in range(1, ws.max_column + 1) if ws.cell(r, k).value is not None]
    for need in ("1000", "5000", "8525", "MARTA GARCIA"):
        assert any(need in t.replace(",", "").replace("$", "") for t in texts), (renderer, need)
