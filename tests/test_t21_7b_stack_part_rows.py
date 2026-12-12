"""RUN T21 7B (run 87): a form box of stacked printed texts (`OMB No. <id>` /
`Form <id>` / `(Rev. <date>)`) taller than its row puts each text on the form
row it is printed level with (`structure_engine._stack_part_rows`).

Synthetic boxes and words (not from the corpus)."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tests.harness import bootstrap as bs  # noqa: E402

bs.bootstrap()

import structure_engine as SE  # noqa: E402


def _w(text, x0, top, base, size=7.0):
    return {"text": text, "x0": x0, "x1": x0 + 6 * len(text), "top": top,
            "baseline": base, "size": size}


def _field(box, labs=(), vals=()):
    return {"box": list(box), "label_ids": [], "value_ids": []}


def _plan(f, labs=(), vals=(), parts=None):
    parts = parts if parts is not None else ([list(labs)] if labs else [])
    width = max(1, len(parts)) + 1
    return (f, list(labs), list(vals), parts, None, width, float(f["box"][0]))


def _form(stack_box, part_tops, row2_top=66.0, row3_top=110.0, row2_x=300.0):
    """Row 0: a name box at x 50 and the stack at x 400; row 1: a box at
    row2_x; row 2: a box at x 300."""
    name = _field((50, 35, 290, 65))
    stack = _field(stack_box)
    parts = [[_w(t, 400, top, top + 7)] for t, top in part_tops]
    b1 = _field((row2_x, row2_top, 395, row3_top))
    b2 = _field((300, row3_top, 395, row3_top + 30))
    rows = [[name, stack], [b1], [b2]]
    plans = [[_plan(name, [_w("NAME", 54, 38, 45)]), _plan(stack, parts=parts)],
             [_plan(b1, [_w("1 Income", 301, 74, 81)])],
             [_plan(b2, [_w("2 Penalty", 301, 112, 119)])]]
    return rows, plans


PAGE = {"words": [{"size": 7.0}]}


def test_parts_go_to_the_rows_they_are_printed_level_with():
    rows, plans = _form((398, 35, 470, 120), [("OMB", 38), ("2014", 74), ("Form", 98)])
    starts = SE._form_field_columns(plans)
    new, st, moves = SE._stack_part_rows(PAGE, rows, plans, starts)
    assert moves[(0, 1)] == [(0, 0), (1, 0), (1, 1)]
    # the stack's column is free on row 1 (its box is right of the row's box)
    assert st[(0, 1)] >= st[(1, 0)] + new[1][0][5]


def test_a_box_that_does_not_reach_the_next_row_stays_side_by_side():
    rows, plans = _form((398, 35, 470, 64), [("OMB", 38), ("Form", 50), ("Rev", 58)])
    starts = SE._form_field_columns(plans)
    new, st, moves = SE._stack_part_rows(PAGE, rows, plans, starts)
    assert moves == {} and new is plans and st == starts


def test_a_part_never_lands_on_a_column_another_field_uses():
    # row 1's box starts at the stack's own edge: the stack's column is taken
    rows, plans = _form((398, 35, 470, 120), [("OMB", 38), ("Form", 70)], row2_x=399.0)
    starts = SE._form_field_columns(plans)
    _new, _st, moves = SE._stack_part_rows(PAGE, rows, plans, starts)
    assert moves == {}


def test_a_box_with_a_value_is_not_a_stack():
    rows, plans = _form((398, 35, 470, 120), [("OMB", 38), ("Form", 70)])
    f, labs, _vals, parts, pieces, width, x0 = plans[0][1]
    plans[0][1] = (f, labs, [_w("392", 420, 90, 97)], parts, pieces, width, x0)
    starts = SE._form_field_columns(plans)
    _new, _st, moves = SE._stack_part_rows(PAGE, rows, plans, starts)
    assert moves == {}


def test_parts_side_by_side_are_no_stack():
    # a box number with a small word beside it (not under it) stays one row
    rows, plans = _form((398, 35, 470, 120), [("OMB", 38), ("Form", 70)])
    f, labs, vals, _parts, pieces, width, x0 = plans[0][1]
    parts = [[_w("12b", 400, 38, 45)], [_w("Code", 430, 70, 77, size=5.0)]]
    plans[0][1] = (f, labs, vals, parts, pieces, width, x0)
    starts = SE._form_field_columns(plans)
    _new, _st, moves = SE._stack_part_rows(PAGE, rows, plans, starts)
    assert moves == {}


def test_a_word_printed_sideways_is_no_line_of_a_stack():
    # `12b` over an upright `Code` (two 3.5 pt pieces, narrower than tall)
    rows, plans = _form((398, 35, 470, 120), [("OMB", 38), ("Form", 70)])
    f, labs, vals, _parts, pieces, width, x0 = plans[0][1]
    side = [{"text": "Co", "x0": 401.0, "x1": 403.6, "top": 64.0, "bottom": 70.3,
             "baseline": 69.0, "size": 3.5},
            {"text": "de", "x0": 401.2, "x1": 403.4, "top": 70.2, "bottom": 76.5,
             "baseline": 75.1, "size": 3.5}]
    parts = [[_w("12b", 400, 38, 45)], side]
    plans[0][1] = (f, labs, vals, parts, pieces, width, x0)
    starts = SE._form_field_columns(plans)
    _new, _st, moves = SE._stack_part_rows(PAGE, rows, plans, starts)
    assert moves == {}


def test_switch_is_off_until_the_dev_build():
    assert SE.STACK_PART_ROWS is False
