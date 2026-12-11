"""RUN T21 Phase 2: figures printed on one edge stand in one sheet column
(Organized; engine/column_ladder.py). Invented pages only."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend" / "engine"))

import column_ladder as CL  # noqa: E402


def text(page, row, col, t, x0, x1=None, **kw):
    return {"page": page, "row": row, "col": col, "text": t, "value": t,
            "x0": x0, "x1": x1 or x0 + 5 * len(t), **kw}


def fig(page, row, col, v, x1, **kw):
    t = str(v)
    return {"page": page, "row": row, "col": col, "text": t, "value": v, "x0": x1 - 5 * len(t), "x1": x1, **kw}


def col_of(cells, row, page=0):
    return [c["col"] for c in sorted(cells, key=lambda c: c["x0"]) if (c["page"], c["row"]) == (page, row)]


def release():
    """Two years over two columns; the first part of the page was given its
    columns one to the left of the part that has a note column."""
    return [text(0, 1, 3, "This year", 285, 340), text(0, 1, 4, "Last year", 385, 440),
            text(0, 3, 0, "Net result", 10), fig(0, 3, 2, 19694, 330), fig(0, 3, 3, 37574, 430),
            text(0, 4, 0, "Other", 10), fig(0, 4, 2, 516, 330), fig(0, 4, 3, 290, 430),
            text(0, 7, 2, "Rail", 120), fig(0, 7, 3, 1278, 330), fig(0, 7, 4, 1355, 430)]


def test_every_figure_stands_under_its_own_heading():
    cells = release()
    CL.one_edge_one_column(cells)
    for r in (3, 4, 7):
        assert col_of(cells, r)[1:] == [3, 4]
    assert len({(c["row"], c["col"]) for c in cells}) == len(cells)


def test_a_statement_that_runs_over_a_page_keeps_its_column():
    cells = [c for r in range(3) for c in (text(0, r, 0, "Item", 10), fig(0, r, 2, 100 + r, 400))]
    cells += [c for r in range(3) for c in (text(1, r, 0, "Item", 10), fig(1, r, 3, 200 + r, 400))]
    CL.one_edge_one_column(cells)
    assert {c["col"] for c in cells if isinstance(c["value"], int)} == {3}


def test_two_printed_edges_stay_two_columns():
    cells = [c for r in range(3) for c in (text(0, r, 0, "Item", 10), fig(0, r, 2, 100 + r, 300))]
    cells += [c for r in range(3) for c in (text(1, r, 0, "Item", 10), fig(1, r, 3, 200 + r, 400))]
    assert CL.one_edge_one_column(cells) == 0


def test_a_taken_place_stops_the_whole_group():
    cells = release() + [text(0, 4, 4, "*", 445)]
    assert CL.one_edge_one_column(cells) == 0


def test_numbers_printed_alone_are_no_column():
    cells = [fig(0, r, 1 + r // 2, r, 300) for r in range(4)] + [text(0, 9, 0, "Guide", 10), text(0, 9, 3, "End", 500)]
    assert CL.one_edge_one_column(cells) == 0


def test_a_table_keeps_the_columns_of_its_headings():
    cells = [dict(c, _rk="table") for c in release()]
    assert CL.one_edge_one_column(cells) == 0


def test_the_heading_decides_which_column_and_strays_come_to_it():
    cells = [text(0, 0, 0, "Work", 10), text(0, 0, 2, "Amount", 360, 400)]
    cells += [fig(0, r, 2, 10 + r, 440) for r in range(1, 5)]
    cells += [text(0, 6, 1, "Sum", 300), fig(0, 6, 3, 50, 440), text(0, 7, 1, "Tax", 300), fig(0, 7, 3, 5, 440)]
    CL.one_edge_one_column(cells)
    assert {c["col"] for c in cells if isinstance(c["value"], int)} == {2}


def test_a_period_stands_over_the_first_of_its_years():
    cells = [text(0, 0, 1, "Quarter", 310, 350), text(0, 0, 3, "Year", 515, 545),
             fig(0, 1, 2, 2031, 305), fig(0, 1, 3, 2030, 395), fig(0, 1, 4, 2031, 490), fig(0, 1, 5, 2030, 590)]
    CL.headings_over_years(cells)
    assert col_of(cells, 0) == [2, 4]


def test_a_label_beside_a_line_of_figures_is_not_a_heading():
    cells = [text(0, 0, 0, "Quarter", 310, 350), text(0, 1, 0, "Result", 10),
             fig(0, 1, 2, 2031, 305), fig(0, 1, 3, 2030, 395)]
    assert CL.headings_over_years(cells) == 0
