"""RUN T21 Phase 4: a right-aligned text that spans columns only because its
left edge starts a little before a grid line stands in the column its right
edge shares with the right-aligned cells over and under it
(`column_ladder.end_with_neighbours`). Invented pages only."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend" / "engine"))

import column_ladder as CL  # noqa: E402


def cell(row, col, text, x0, x1=None, **kw):
    c = {"row": row, "col": col, "text": text, "value": text, "page": 1, "align": "left",
         "colspan": 1, "rowspan": 1, "role": "kv", "x0": x0, "x1": x1 or x0 + 5 * len(text)}
    c.update(kw)
    return c


def right(row, col, text, x1, **kw):
    return cell(row, col, text, x1 - 5 * len(text), x1, align="right", **kw)


def block(mid_span=2, above=True, below=True, mid_x1=300.0, **kw):
    """Labels on the left; a right-aligned column ending at x300. The middle
    row's text is wider and its left edge falls in the column before."""
    cells = [cell(0, 0, "Kind:", 100), cell(1, 0, "Status:", 100), cell(2, 0, "Count:", 100)]
    if above:
        cells.append(right(0, 3, "Upper", 300.0))
    cells.append(right(1, 4 - mid_span, "Wide middle", mid_x1, colspan=mid_span, **kw))
    if below:
        cells.append(right(2, 3, "0", 300.5))
    return cells


def mid(cells):
    return next(c for c in cells if c["text"] == "Wide middle")


def test_right_edge_shared_over_and_under_takes_their_column():
    cells = block()
    assert CL.end_with_neighbours(cells) == 1
    c = mid(cells)
    assert (c["col"], c["colspan"]) == (3, 1)
    assert c["text"] == "Wide middle" and c["row"] == 1          # nothing else changes


def test_only_one_neighbour_is_no_evidence():
    for cells in (block(above=False), block(below=False)):
        assert CL.end_with_neighbours(cells) == 0
        assert (mid(cells)["col"], mid(cells)["colspan"]) == (2, 2)


def test_a_different_right_edge_stays_spread():
    cells = block(mid_x1=330.0)
    assert CL.end_with_neighbours(cells) == 0


def test_table_cells_and_single_column_cells_are_left_alone():
    assert CL.end_with_neighbours(block(role="table_cell")) == 0
    cells = block(mid_span=1)
    assert CL.end_with_neighbours(cells) == 0
    assert mid(cells)["col"] == 3


def test_a_left_aligned_text_is_not_moved():
    cells = block()
    mid(cells)["align"] = "left"
    assert CL.end_with_neighbours(cells) == 0
