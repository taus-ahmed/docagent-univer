"""RUN T21 Phase 4: a right-aligned heading over figures, printed beside a
heading whose own column holds no figure, is not pushed one column right by
the pack (and every heading after it with it): it asks the grid solver for a
line at its own left edge (`grid_solver` `torn`). A word of one printed
phrase, a column nobody else uses and a chain packed inside one column keep
the old pack. Invented rows only."""
from __future__ import annotations

from tests.harness import bootstrap as bs

bs.bootstrap()

import grid_solver as GS  # noqa: E402


def L(row, x0, x1, **kw):
    d = dict(row=row, x0=x0, x1=x1, align="left", left=x0)
    d.update(kw)
    return d


def R(row, x0, x1, **kw):
    d = dict(row=row, x0=x0, x1=x1, align="right", right=x1)
    d.update(kw)
    return d


def _solve(cells):
    return GS.solve(cells, tol=5, micro=6, fixed=[], snap=5, min_support=3, pack=True)


def _page(head_gap=29.0):
    """Description | Hours (empty column) | Earnings | Hours | Earnings, four
    value rows: the second Hours column is empty on every row."""
    e0 = 238.0 + head_gap
    # lines above the table share the empty column's left edge
    cells = [L(-2, 29, 60), L(-2, 216, 250), L(-1, 29, 60), L(-1, 216, 242)]
    cells += [L(0, 29, 67), L(0, 217, 238), R(0, e0, 297), R(0, 338, 360), R(0, 409, 440)]
    for r in range(1, 5):
        cells += [L(r, 29, 54), R(r, e0 + 3, 297), R(r, 339, 359), R(r, 413, 440)]
    return cells


def _both(cells):
    real = GS._pack_rows
    try:
        GS._pack_rows = lambda *a, **k: real(*a, **{**k, "torn": None})
        off = _solve(cells)
    finally:
        GS._pack_rows = real
    return _solve(cells), off


def _cols(cells, spans, row):
    return [spans[i][0] for i, c in enumerate(cells) if c["row"] == row]


def test_heading_over_figures_keeps_their_column():
    cells = _page()
    lines, spans = _solve(cells)
    head = _cols(cells, spans, 0)
    body = _cols(cells, spans, 1)
    # Earnings, Hours, Earnings stand in the columns of the figures under them
    assert head[2:] == body[1:], (lines, head, body)
    # the empty Hours heading has a column of its own, left of Earnings
    assert head[1] < head[2]


def test_rule_off_pushed_every_heading_right():
    """What the rule fixes: without the torn list the pack moves the headings."""
    cells = _page()
    _on, (lines, spans) = _both(cells)
    assert _cols(cells, spans, 0)[2:] != _cols(cells, spans, 1)[1:]


def test_one_phrase_is_not_torn():
    """A right-aligned word a word gap after the text before it: one printed
    phrase, the grid is the old pack's."""
    on, off = _both(_page(head_gap=2.0))
    assert on == off


def test_a_column_nobody_else_uses_makes_no_line():
    """A small right-aligned mark beside a label, no figure ends under it."""
    cells = [L(-1, 29, 60), L(-1, 216, 242), L(-2, 29, 60), L(-2, 216, 250),
             L(0, 29, 67), L(0, 217, 238), R(0, 266, 272)]
    for r in range(1, 4):
        cells += [L(r, 29, 54), R(r, 330, 360)]
    on, off = _both(cells)
    assert on == off


def test_a_figure_is_never_torn():
    cells = _page()
    for c in cells:
        if c["row"] == 0 and c["align"] == "right":
            c["figure"] = True
    on, off = _both(cells)
    assert on == off


def test_a_push_that_moves_nothing_after_it_makes_no_line():
    """Label | value with nothing else on the row: the pair stays packed."""
    cells = [L(-2, 29, 60), L(-2, 216, 250), L(-1, 29, 60), L(-1, 216, 242),
             L(0, 217, 238), R(0, 267, 297)]
    for r in range(1, 5):
        cells += [L(r, 29, 54), R(r, 270, 297)]
    on, off = _both(cells)
    assert on == off


def test_a_lone_sign_makes_no_line():
    cells = _page()
    cells[6]["loose"] = False          # the Earnings heading
    on, off = _both(cells)
    assert on == off
