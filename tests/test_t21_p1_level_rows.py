"""RUN T21 phase 1 (run 18): order and rows.
  - two texts printed level are on one sheet row (`level_rows`);
  - a figure printed left of its unit stays left of it (`_stack_columns`);
  - a table heading printed again is kept when something of its page stands
    between it and the table's first part (E5), in both downloads;
  - I24: a figure under another drawn column's heading is counted."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tests.test_t2_structure_fixes import _find, _headers, _lay, _right  # noqa: E402
from tests.test_t8_layout_rules import _ap, _table, _texts  # noqa: E402
from tests.test_t21_new_invariants import _wb  # noqa: E402
from tests.test_t21_p1_drawn_table import HEAD, ROWS, _ruled  # noqa: E402
from tests.test_t21_p1_forms import _w  # noqa: E402

import fidelity_invariants as FI  # noqa: E402
import level_rows as LR  # noqa: E402
import structure_engine as S  # noqa: E402


def _sheet(*cells):
    """cells: (region, sheet row, sheet column, word)."""
    words = [w for _g, _r, _k, w in cells]
    out = [dict(row=r, col=k, _rid=g, word_ids=[w["id"]], text=w["text"]) for g, r, k, w in cells]
    return dict(page=1, words=words), out


def test_a_title_printed_level_with_the_name_is_on_its_row():
    page, cells = _sheet(("a", 0, 0, _w(1, "Harbour Ltd", 40, 40)), ("b", 2, 0, _w(2, "ORDER 7", 400, 37, 15.0)),
                         ("c", 4, 0, _w(3, "Terms", 40, 80)), ("c", 4, 1, _w(4, "30 days", 120, 80)))
    regions = [dict(id="a", kind="kv", anchor="A1"), dict(id="b", kind="title", anchor="A3"),
               dict(id="c", kind="kv", anchor="A5")]
    assert LR.join_level_rows(page, cells, regions, 8.0) == 1
    assert [(c["row"], c["col"]) for c in cells] == [(0, 0), (0, 1), (2, 0), (2, 1)]
    assert regions[2]["anchor"] == "A3"


def test_lines_not_level_tables_and_wider_sheets_are_left_alone():
    regions = [dict(id="a", kind="kv", anchor="A1"), dict(id="b", kind="kv", anchor="A3")]
    apart = _sheet(("a", 0, 0, _w(1, "Harbour Ltd", 40, 40)), ("a", 1, 1, _w(5, "x1", 90, 54)),
                   ("b", 3, 0, _w(2, "ORDER 7", 400, 52)))
    assert LR.join_level_rows(*apart, regions, 8.0) == 0
    # the only column of the sheet: joining would make the sheet wider
    one = _sheet(("a", 0, 0, _w(1, "Harbour Ltd", 40, 40)), ("b", 2, 0, _w(2, "ORDER 7", 400, 40)))
    assert LR.join_level_rows(*one, regions, 8.0) == 0
    table = [dict(regions[0], kind="table"), regions[1]]
    rows = _sheet(("a", 0, 0, _w(1, "Pens", 40, 40)), ("a", 1, 1, _w(5, "x1", 90, 54)),
                  ("b", 3, 0, _w(2, "ORDER 7", 400, 40)))
    assert LR.join_level_rows(*rows, table, 8.0) == 0


def test_a_figure_stays_left_of_its_unit():
    """`@ $ 2.40/G` and `GAL` end on one x, so they made one column; its left
    edge stood before the figure's and the unit was written first."""
    def cell(r, k, w):
        return {"_ws": [w], "_r": r, "_col": k, "_label": None, "_role": "text"}
    long = _w(2, "@2.4/G", 200, 100)
    long["x1"] = 420.0
    unit = _w(5, "GAL", 380, 120)
    unit["x1"] = 420.0
    cells = [cell(0, 0, _w(1, "REG", 40, 100)), cell(0, 1, long),
             cell(1, 0, _w(3, "VOL", 40, 120)), cell(1, 1, _w(4, "10.655", 230, 120)), cell(1, 2, unit)]
    S._stack_columns(cells, 8.0)
    row = [c["_ws"][0]["text"] for c in sorted(cells, key=lambda c: c["_col"]) if c["_r"] == 1]
    assert row == ["VOL", "10.655", "GAL"]


_ROWS = [("Bolts", "4", "1.25", "5.00"), ("Nuts", "10", "0.40", "4.00"), ("Pins", "3", "0.50", "1.50")]


def test_as_printed_keeps_a_repeated_heading_under_the_pages_own_title(tmp_path):
    p1 = _table(700, [60, 220, 320, 440], _ROWS)
    p2 = [(60, 760, "Branch Nine")] + _table(700, [60, 220, 320, 440], _ROWS[::-1])
    _p, ld = _ap(tmp_path, [p1, p2])
    assert _texts(ld).count("Qty") == 2


def test_organized_keeps_a_repeated_heading_under_the_pages_own_title(tmp_path):
    def page(first, title=()):
        items = list(title) + [(40, 720, "Date"), (110, 720, "Detail"), (300, 720, "Amount")]
        for i in range(3):
            y = 706 - 14 * i
            items += [(40, y, f"02/0{first + i}/2030"), (110, y, f"Item {first + i}"),
                      _right(330, y, f"{first + i}.00")]
        return items
    lay, _ = _lay(tmp_path, [page(1), page(4, [(40, 780, "Branch Nine")])])
    assert len(_headers(lay["pages"][1])) == 3
    assert _find(lay["pages"][1], "4.00")["row"] > _headers(lay["pages"][1])[0]["row"]


def _i24(shift):
    page = _ruled([HEAD] + ROWS)
    rows = [[HEAD[0]] + HEAD[1]]
    for label, figures in ROWS:
        got = [float(t.strip("$")) if t else None for t in figures] + [None] * (5 - len(figures))
        rows.append([label] + (got[-1:] + got[:-1] if shift and label == "02 Report" else got))
    wb = _wb(rows)
    for row in wb.active.iter_rows():
        for c in row:
            if isinstance(c.value, float):
                c.number_format = '"$"0.00'
    return FI.measure([page], wb, kind="as_printed")["I24"]["breaches"]


def test_i24_a_figure_under_another_drawn_columns_heading():
    assert _i24(False) == 0
    assert _i24(True) == 1


def _i24_panels(wrong):
    """Two panel titles, each drawn over a label column and a figure column."""
    body = [["Goods", "$405.00", "Owed", "$29.80"], ["Fees", "$20.00", "Least", "$31.75"]]
    page = _ruled([("", ["Summary", "", "Payments", ""])] + [("", r) for r in body], edges=[40, 120, 200, 280, 360])
    wb = _wb([["Summary", None, "Payments", None]]
             + [[a, None, float(f[1:]), b] if wrong else [a, float(f[1:]), b, float(g[1:])] for a, f, b, g in body])
    for row in wb.active.iter_rows():
        for c in row:
            if isinstance(c.value, float):
                c.number_format = '"$"0.00'
    wb.active.merge_cells("A1:B1")
    wb.active.merge_cells("C1:D1")
    return FI.measure([page], wb, kind="as_printed")["I24"]["breaches"]


def test_i24_a_title_merged_over_its_unnamed_figure_column_is_no_breach():
    assert _i24_panels(False) == 0
    assert _i24_panels(True) == 2             # its figures under the other panel's title
