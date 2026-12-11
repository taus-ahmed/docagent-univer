"""RUN T21 Phase 2 (run 27): a tick box's sides are not its field's sides, and
pages that cannot agree on one column keep it page by page. Invented data only."""
from __future__ import annotations

from tests.harness import bootstrap as bs

bs.bootstrap()

import column_ladder as CL  # noqa: E402
import form_boxes as FB  # noqa: E402


def _tick_form(tick_top):
    """A field 100 x 24 at (10, 90); a 10 pt square at x 30 drawn as rules."""
    h = [(10, 110, 90), (10, 110, 114), (30, 40, tick_top), (30, 40, tick_top + 10)]
    v = [(90, 114, 10), (90, 114, 110), (tick_top, tick_top + 10, 30), (tick_top, tick_top + 10, 40)]
    return {"edges": {"h": h, "v": v}, "boxes": [dict(x0=10, x1=110, top=90, bottom=114)]}


def test_the_top_of_a_tick_box_is_not_the_bottom_of_its_field():
    page = _tick_form(102)
    over = dict(x0=28, x1=44, top=93, bottom=98)        # right above the square
    beside = dict(x0=60, x1=90, top=93, bottom=98)
    assert FB.box_of(over, page["edges"]) != FB.box_of(beside, page["edges"])
    e = FB._field_edges(page)
    assert FB.box_of(over, e) == FB.box_of(beside, e) == (10, 90, 110, 114)


def test_a_square_outside_every_field_keeps_its_sides():
    page = _tick_form(202)
    assert FB._field_edges(page) is page["edges"]


def _amounts(first_page_col):
    """Page 1: a table's amounts. Page 2: the same edge, one amount alone and
    two in the column of a wider part of the page."""
    def c(page, row, col, value, x0, x1, **kw):
        return dict(page=page, row=row, col=col, value=value, text=str(value), x0=x0, x1=x1, **kw)
    cells = [x for r in range(3) for x in (c(0, r, 0, "Item", 10, 40, role="table_body"),
                                           c(0, r, 2, 10 + r, 280, 300, role="table_body"))]
    cells += [c(0, 5, 0, "All", 10, 40), c(0, 5, 2, 33, 280, 300)]
    cells += [c(1, 0, 0, "Net", 10, 40), c(1, 0, first_page_col, 7, 280, 300)]
    cells += [x for r in (2, 3) for x in (c(1, r, 0, "Due", 10, 40), c(1, r, 1, "from", 60, 80),
                                          c(1, r, 3, 20 + r, 280, 300))]
    return cells


def _col(cells, page, row):
    return next(c["col"] for c in cells if c["page"] == page and c["row"] == row and isinstance(c["value"], int))


def test_an_amount_in_its_column_of_the_page_before_stays_there():
    for cells in (_amounts(2), [c for c in _amounts(2) if (c["page"], c["row"]) != (0, 5)]):
        CL.one_edge_one_column(cells)         # the second: only a table is on page 1
        assert _col(cells, 1, 0) == 2


def test_pages_that_cannot_agree_keep_one_column_page_by_page():
    cells = _amounts(1)
    CL.one_edge_one_column(cells)
    assert _col(cells, 1, 0) == _col(cells, 1, 2) == 3 and _col(cells, 0, 5) == 2
