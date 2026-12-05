"""RUN T15 (L2): indent levels are cell indent, not columns. Synthetic
financial-statement pages: labels printed at two or three left edges that
never share a row are one column whose cells carry `indent`; a label and a
value side by side on one row stay two columns; a notes column far to the
right of the labels stays its own column."""
from __future__ import annotations

import pytest

from tests.harness import bootstrap as bs

bs.bootstrap()

import as_printed as AP  # noqa: E402
from tests.test_t12_as_printed import build, cell, workbook  # noqa: E402


def _statement(levels, figures=True):
    """Labels at the x of each level in turn (a heading, then its items),
    a figure column on the right."""
    items = [("t", 200, 760, 14, "Cash Flow Statement", "B")]
    y = 700
    k = 0
    for lv, x in enumerate(levels):
        items.append(("t", x, y, 10, "Heading %d" % lv, "B"))
        y -= 14
        for i in range(3):
            items.append(("t", x + (levels[lv + 1] - x if lv + 1 < len(levels) else 0), y, 10,
                          "Item %d" % k, "R"))
            if figures:
                items.append(("t", 470, y, 10, "%d,%03d" % (k + 1, 100 + k), "R"))
            y -= 14
            k += 1
    return items


def test_indent_levels_are_one_column_with_cell_indent(tmp_path):
    _perc, ld, cells = build(tmp_path, _statement([60, 90, 120]))
    labels = [c for c in cells if str(c["text"]).startswith(("Heading", "Item"))]
    assert len(set(c["col"] for c in labels)) == 1          # one label column
    h0, i0 = cell(cells, "Heading 0"), cell(cells, "Item 0")
    assert h0.get("indent", 0) == 0
    assert i0.get("indent", 0) > h0.get("indent", 0)       # deeper text, deeper indent
    assert cell(cells, "Item 6").get("indent", 0) == cell(cells, "Heading 2").get("indent", 0)
    assert len(ld["sheets"][0]["grid_x"]) - 1 == 2          # labels | figures
    ws = workbook(ld)
    hit = [x for row in ws.iter_rows() for x in row if x.value == "Item 0"]
    assert hit and hit[0].alignment.indent == i0["indent"]  # written as cell indent


def test_label_and_value_side_by_side_stay_two_columns(tmp_path):
    """`Less:` and `Accumulated depreciation` on one row: two texts side by
    side are two columns, never one with an indent."""
    items = _statement([60, 90]) + [("t", 60, 500, 10, "Less:", "R"),
                                    ("t", 90, 500, 10, "Accumulated depreciation", "R"),
                                    ("t", 470, 500, 10, "(1,300)", "R")]
    _perc, ld, cells = build(tmp_path, items)
    a, b = cell(cells, "Less:"), cell(cells, "Accumulated depreciation")
    assert a["col"] < b["col"]
    assert cell(cells, "Heading 0")["col"] == a["col"]


def test_a_notes_column_far_right_is_not_an_indent(tmp_path):
    """Texts 200 pt right of the labels, never on a label's row: a column
    of their own (an indent is a few characters, not a block)."""
    items = _statement([60, 90], figures=False)
    items += [("t", 300, 700 - 14 * k - 7, 10, "Note %d" % k, "R") for k in range(4)]
    _perc, ld, cells = build(tmp_path, items)
    labels = set(c["col"] for c in cells if str(c["text"]).startswith(("Heading", "Item")))
    notes = set(c["col"] for c in cells if str(c["text"]).startswith("Note"))
    assert len(labels) == 1 and not (labels & notes)


def test_a_gutter_indent_keeps_a_deeper_level(tmp_path):
    """A right-aligned figure directly left of an indented label: the
    gutter rule gives one character, the level's own indent stays."""
    items = [("t", 60, 700, 10, "Heading", "B"), ("t", 90, 686, 10, "Item", "R"),
             ("t", 40, 672, 10, "12.50", "R"), ("t", 90, 672, 10, "Item two", "R"),
             ("t", 60, 658, 10, "Heading two", "B")]
    _perc, ld, cells = build(tmp_path, items)
    ws = workbook(ld)
    two = [x for row in ws.iter_rows() for x in row if x.value == "Item two"][0]
    one = [x for row in ws.iter_rows() for x in row if x.value == "Item"][0]
    assert two.alignment.indent >= max(1, one.alignment.indent)
