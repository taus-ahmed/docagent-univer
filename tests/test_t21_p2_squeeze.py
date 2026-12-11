"""RUN T21 P2: a sheet wider than its rung of the ladder gives up columns by
moves of several cells (`engine/column_squeeze.py`). Synthetic cells only:
every case states a property of the rule."""
from __future__ import annotations

import copy

import pytest

from tests.harness import bootstrap as bs

bs.bootstrap()
import column_squeeze as CS  # noqa: E402

G = [0, 100, 200, 300, 400, 500, 600]


def cell(row, col, text, x0=None, width=None, **kw):
    x0 = G[col] + 3 * row if x0 is None else x0      # no two rows share an edge by chance
    c = {"page": 1, "row": row, "col": col, "text": text, "value": text, "x0": x0,
         "x1": x0 + (width or 5 * len(text)), "align": "left", "role": "text"}
    c.update(kw)
    return c


def run(cells, g=None):
    g = list(g or G)
    before = copy.deepcopy(cells)
    gone = CS.squeeze(cells, [g], [{1}])
    assert [c["text"] for c in cells] == [c["text"] for c in before]
    assert [c["row"] for c in cells] == [c["row"] for c in before]
    for r in {c["row"] for c in cells}:
        order = sorted((c for c in cells if c["row"] == r), key=lambda c: c["col"])
        assert [c["x0"] for c in order] == sorted(c["x0"] for c in order), "a row changed its order"
        assert len({c["col"] for c in order}) == len(order)
    return gone, g


def loose():
    """A line of four facts in columns 0 2 3 5 and, far below, one of 0 1 4."""
    return [cell(0, 0, "alpha", 0), cell(0, 2, "beta", 210), cell(0, 3, "gamma", 305), cell(0, 5, "delta", 520),
            cell(9, 0, "one", 40), cell(9, 1, "two", 130), cell(9, 4, "three", 450)]


def test_a_sheet_goes_down_to_its_rung_and_keeps_every_cell():
    cells = loose()
    assert CS.allowed(cells, 5.0) == 4
    gone, g = run(cells)
    assert gone == 2 and len({c["col"] for c in cells}) == 4 and len(g) == len(G) - 2


def test_a_sheet_at_its_rung_is_not_touched():
    cells = [cell(0, 0, "alpha"), cell(0, 1, "beta"), cell(0, 2, "gamma"), cell(5, 0, "one")]
    before = copy.deepcopy(cells)
    assert run(cells)[0] == 0 and cells == before


def test_a_cell_of_a_table_never_moves():
    cells = loose()
    cells += [cell(r, k, f"{r}{k}", role="table", x0=G[k] + r) for r in (20, 21) for k in range(6)]
    before = copy.deepcopy(cells)
    assert run(cells)[0] == 0 and cells == before


def test_cells_of_one_printed_edge_stay_in_one_column():
    cells = loose() + [cell(15, 2, "edge a", 204), cell(17, 2, "edge b", 204)]
    run(cells)
    assert len({c["col"] for c in cells if c["text"].startswith("edge")}) == 1


def test_a_name_stays_over_its_caption():
    cells = loose() + [cell(15, 3, "name", 320), cell(16, 3, "caption text", 300)]
    run(cells)
    assert len({c["col"] for c in cells if c["text"] in ("name", "caption text")}) == 1


def test_a_label_does_not_move_away_from_its_value():
    cells = loose() + [cell(15, 2, "Label:", 235), cell(15, 3, "value", 340)]
    run(cells)
    at = {c["text"]: c["col"] for c in cells}
    assert at["value"] - at["Label:"] == 1


def test_a_text_that_fills_its_place_keeps_it():
    """Two texts as wide as their columns: neither may run under the other."""
    cells = [cell(0, k, "w" * 10, G[k], width=98) for k in (0, 1, 3)] + \
            [cell(8, k, "v" * 10, G[k] + 40, width=98) for k in (0, 2, 4)]
    run(cells)
    for r in (0, 8):
        row = sorted((c for c in cells if c["row"] == r), key=lambda c: c["col"])
        assert all(b["col"] > a["col"] for a, b in zip(row, row[1:]))


def test_the_last_column_may_start_at_the_last_grid_line():
    cells = loose()
    g = G[:6]                                        # column 5 starts where the grid ends
    gone, g = run(cells, g)
    assert gone == 2 and len(g) == 4


@pytest.mark.parametrize("rows,want", [((0, 1), 3), ((0, 0), 2)])
def test_allowed_counts_edges_of_two_rows_only(rows, want):
    cells = [cell(rows[0], 0, "a", 10), cell(rows[1], 1, "b", 10)]
    assert CS.allowed(cells, 5.0) == want
