"""RUN T21 7B (run 91): a one-line title printed beside a FORM, level with one
of its printed rows, joins that form row (`level_rows._title_beside_form`,
switch TITLE_BESIDE_FORM). Before, it was a region of its own written above
or under the whole form, rows away from the line it stands beside."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tests.test_t21_p1_forms import _w  # noqa: E402

import level_rows as LR  # noqa: E402


def _form(title_kind="title", title_row=12, title_x=471, title_top=64.0, size=14.0, fcol=True):
    """Three form rows (boxes with printed edges: `_fcol`), a fourth reaching
    column 4, and a title alone on its row."""
    words = [_w(1, "Payer", 54, 40, 7.0), _w(2, "RTN", 301, 40, 7.0), _w(3, "2014", 406, 61, 20.0),
             _w(4, "1", 301, 61, 7.0), _w(5, "Interest", 306, 61, 7.0), _w(6, "392", 301, 96),
             _w(7, "Form", 401, 96), _w(8, "Penalty", 301, 115, 7.0), _w(9, "State", 480, 300, 7.0),
             _w(10, "Interest", title_x, title_top, size), _w(11, "Income", title_x + 60, title_top, size),
             _w(12, "Code", 480, 115, 7.0)]
    cells = [dict(row=0, col=0, _rid="f", word_ids=["w1"], text="Payer"),
             dict(row=0, col=2, _rid="f", word_ids=["w2"], text="RTN"),
             dict(row=0, col=3, _rid="f", word_ids=["w3"], text="2014"),
             dict(row=1, col=1, _rid="f", word_ids=["w4", "w5"], text="1 Interest"),
             dict(row=1, col=2, _rid="f", word_ids=["w6"], text="392"),
             dict(row=1, col=3, _rid="f", word_ids=["w7"], text="Form"),
             dict(row=2, col=1, _rid="f", word_ids=["w8"], text="Penalty"),
             dict(row=3, col=4, _rid="f", word_ids=["w9"], text="State"),
             dict(row=2, col=4, _rid="f", word_ids=["w12"], text="Code"),
             dict(row=title_row, col=0, _rid="t", word_ids=["w10", "w11"], text="Interest Income")]
    for c in cells:
        if c["_rid"] == "f" and fcol:
            c["_fcol"] = True
    regions = [dict(id="f", kind="form", anchor="A1"), dict(id="t", kind=title_kind, anchor=f"A{title_row + 1}")]
    return dict(page=1, words=words), cells, regions


@pytest.fixture
def on():
    was = LR.TITLE_BESIDE_FORM
    LR.TITLE_BESIDE_FORM = True
    yield
    LR.TITLE_BESIDE_FORM = was


def _title(cells):
    return next((c["row"], c["col"]) for c in cells if c["text"] == "Interest Income")


def test_title_joins_the_form_row_holding_most_of_its_line(on):
    page, cells, regions = _form()
    assert LR.join_level_rows(page, cells, regions, 8.0) == 1
    # row 1 holds `1 Interest` (2 words beside it), row 0 only `2014`
    assert _title(cells) == (1, 4)
    assert cells[-1]["_fcol"] is True


def test_a_key_value_title_above_the_form_joins_too(on):
    page, cells, regions = _form(title_kind="kv", title_row=0)
    for c in cells[:-1]:
        c["row"] += 2
    assert LR.join_level_rows(page, cells, regions, 8.0) == 1
    assert _title(cells) == (1, 4)          # its own row closed, the form moved up


def test_switch_off_leaves_it(on):
    LR.TITLE_BESIDE_FORM = False
    page, cells, regions = _form()
    assert LR.join_level_rows(page, cells, regions, 8.0) == 0
    assert _title(cells) == (12, 0)


def test_not_level_stays(on):
    page, cells, regions = _form(title_top=200.0)
    assert LR.join_level_rows(page, cells, regions, 8.0) == 0


def test_overlapping_across_stays(on):
    page, cells, regions = _form(title_x=300)
    assert LR.join_level_rows(page, cells, regions, 8.0) == 0


def test_no_free_used_column_stays(on):
    page, cells, regions = _form()
    cells[7]["col"] = cells[8]["col"] = 3     # nothing reaches column 4: the sheet would widen
    assert LR.join_level_rows(page, cells, regions, 8.0) == 0


def test_column_past_the_forms_body_width_stays(on):
    # only ONE form row reaches column 4: the form's packing folds it away
    # later, and a title left there would widen the sheet (run 91's 7 -> 8)
    page, cells, regions = _form()
    del cells[8]
    assert LR.join_level_rows(page, cells, regions, 8.0) == 0


def test_form_without_printed_box_edges_stays(on):
    page, cells, regions = _form(fcol=False)
    assert LR.join_level_rows(page, cells, regions, 8.0) == 0


def test_no_word_lost(on):
    page, cells, regions = _form()
    before = sorted(i for c in cells for i in c["word_ids"])
    LR.join_level_rows(page, cells, regions, 8.0)
    assert sorted(i for c in cells for i in c["word_ids"]) == before


def test_switch_is_on_after_the_dev_build():
    # run 91: full DEV Organized build dev122
    assert LR.TITLE_BESIDE_FORM is True
