"""RUN T23 R4 (D1, Organized half): a label printed one step deeper than the
labels around it stays in their column with an indent, decided per block
(one page, one region), never as a whole-column fold. Synthetic geometry,
neutral text. The old Organized sheet put the deeper labels in their own
column (B) beside an empty A."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "backend", ROOT / "backend" / "engine"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import structure_engine as SE  # noqa: E402


def cell(row, col, x0, value, rid="r1"):
    return {"row": row, "col": col, "x0": x0, "x1": x0 + 60, "value": value,
            "text": str(value), "_rid": rid, "word_ids": []}


def page():
    # body 10 pt -> one character 5 pt; items printed 15 pt (3 chars) deeper
    return [
        cell(0, 1, 200, "Heading text", rid="r0"),     # a title in column 1, own block
        cell(2, 0, 100, "Group one:"),
        cell(3, 1, 115, "first item"), cell(3, 2, 300, 10.0),
        cell(4, 1, 115, "second item"), cell(4, 2, 300, 20.0),
        cell(5, 0, 100, "Group total"), cell(5, 3, 360, 30.0),
    ]


def test_deeper_labels_between_their_level_fold_with_an_indent():
    cs = page()
    n = SE._indent_fold_block([c for c in cs if c["_rid"] == "r1"], 5.0, 12, cs)
    assert n == 2
    items = [c for c in cs if c["value"] in ("first item", "second item")]
    assert all(c["col"] == 0 and c["indent"] == 3 for c in items)
    # the title of another block keeps its column: never a whole-column fold
    assert next(c for c in cs if c["value"] == "Heading text")["col"] == 1


def test_a_column_not_between_its_level_rows_stays():
    cs = page()
    cs = [c for c in cs if c["value"] != "Group total"]   # nothing below the items
    SE._indent_fold_block([c for c in cs if c["_rid"] == "r1"], 5.0, 12, cs)
    assert next(c for c in cs if c["value"] == "first item")["col"] == 1


def test_a_column_holding_a_figure_or_far_away_text_stays():
    cs = page()
    cs.append(cell(3, 1, 400, 5.0))                          # column 1 holds a figure
    cs = [c for c in cs if not (c["value"] == "first item")]
    SE._indent_fold_block([c for c in cs if c["_rid"] == "r1"], 5.0, 12, cs)
    assert next(c for c in cs if c["value"] == "second item")["col"] == 1
    far = page()
    for c in far:
        if c["value"] in ("first item", "second item"):
            c["x0"] = 100 + 5.0 * 13                         # 13 characters: a second column
    SE._indent_fold_block([c for c in far if c["_rid"] == "r1"], 5.0, 12, far)
    assert next(c for c in far if c["value"] == "first item")["col"] == 1


def test_a_step_under_one_character_is_the_same_edge():
    cs = page()
    for c in cs:
        if c["value"] in ("first item", "second item"):
            c["x0"] = 104
    SE._indent_fold_block([c for c in cs if c["_rid"] == "r1"], 5.0, 12, cs)
    it = next(c for c in cs if c["value"] == "first item")
    assert it["col"] == 0 and it["indent"] == 0


def test_the_writer_shows_the_indent():
    from openpyxl import Workbook
    from app.services import excel_organized as XO
    cs = page()
    SE._indent_fold_block([c for c in cs if c["_rid"] == "r1"], 5.0, 12, cs)
    for c in cs:
        c.pop("x0"), c.pop("x1")
    ws = Workbook().active
    XO.render_regular(ws, {"sheets": [{"blocks": [{"cells": cs}]}]})
    got = {ws.cell(row=r, column=1).value: ws.cell(row=r, column=1).alignment.indent
           for r in range(1, 8) if ws.cell(row=r, column=1).value}
    assert got["first item"] == 3 and got["second item"] == 3 and got["Group one:"] == 0


def test_the_same_level_already_in_one_column_gets_the_same_indent():
    # the twin reading: the solver put the deeper items in the level's column
    cs = page()
    for c in cs:
        if c["value"] in ("first item", "second item"):
            c["col"] = 0
    SE._indent_fold_block([c for c in cs if c["_rid"] == "r1"], 5.0, 12, cs)
    items = [c for c in cs if c["value"] in ("first item", "second item")]
    assert all(c["col"] == 0 and c["indent"] == 3 for c in items)
    assert not next(c for c in cs if c["value"] == "Group one:").get("indent")


def test_a_heading_with_text_left_of_it_is_no_deeper_level():
    # a matrix heading row: `Name | Count | Amount` - the deeper-printed
    # `Count` has text left of it on its row; it is a heading, not an indent
    cs = [
        cell(0, 1, 200, "Panel title"),
        cell(1, 2, 230, "This period"),
        cell(2, 0, 50, "Name"), cell(2, 2, 232, "Count"), cell(2, 3, 300, "Amount"),
        cell(3, 0, 50, "Kind"), cell(3, 1, 200, "Count"),
    ]
    SE._indent_fold_block(cs, 5.0, 12, cs)
    assert [c["col"] for c in cs if c["row"] in (1, 2) and 230 <= c["x0"] < 300] == [2, 2]
    assert not any(c.get("indent") for c in cs)


def test_the_writer_leaves_no_alignment_when_the_indent_is_reset():
    from openpyxl import Workbook
    from app.services import excel_organized as XO
    cs = page()
    SE._indent_fold_block([c for c in cs if c["_rid"] == "r1"], 5.0, 12, cs)
    next(c for c in cs if c["value"] == "second item")["indent"] = 5   # now a lone indent
    for c in cs:
        c.pop("x0"), c.pop("x1")
    ws = Workbook().active
    XO.render_regular(ws, {"sheets": [{"blocks": [{"cells": cs}]}]})
    for r in range(1, 8):
        c = ws.cell(row=r, column=1)
        if c.value in ("first item", "second item"):
            assert not c.alignment.indent and c.alignment.horizontal is None


def test_a_value_shaped_text_is_no_deeper_level():
    cs = page()
    for c in cs:
        if c["value"] in ("first item", "second item"):
            c["value"] = c["text"] = "12-345XXXX"
    SE._indent_fold_block([c for c in cs if c["_rid"] == "r1"], 5.0, 12, cs)
    assert all(c["col"] == 1 for c in cs if c["value"] == "12-345XXXX")
