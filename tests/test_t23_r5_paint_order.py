"""RUN T23 R5 (i): the filled box painted LAST over a sheet position decides
its fill. Synthetic geometry only: a dark frame with a lighter panel painted
on top of it, a panel under a later dark bar, and old boxes with no paint
order (the T22 behaviour, kept)."""
import os
import sys

sys.path[:0] = [os.path.join(os.path.dirname(__file__), "..", "backend", "engine"),
                os.path.join(os.path.dirname(__file__), "..", "backend")]

import pytest

import as_printed as A


def _setup(boxes):
    lines_x = [0.0, 100.0, 200.0, 300.0, 400.0]
    out_cells, src = [], []
    for r, top in enumerate((20.0, 40.0, 60.0, 80.0)):
        out_cells.append({"page": 1, "row": r, "col": 0, "rowspan": 1})
        src.append({"top": top, "bottom": top + 8.0, "_grid": lines_x})
    perc = {"pages": [{"page": 1, "boxes": boxes}]}
    return out_cells, src, [lines_x], perc


def _sheet(fills):
    got = {}
    for f in fills:
        for r in range(f["row"], f["row"] + f["rowspan"]):
            for k in range(f["col"], f["col"] + f["colspan"]):
                got[(r, k)] = f["fill"]
    return got


def _box(x0, top, x1, bottom, fill, z=None):
    b = {"x0": x0, "top": top, "x1": x1, "bottom": bottom, "fill": fill, "source": "fill"}
    if z is not None:
        b["z"] = z
    return b


@pytest.fixture
def on(monkeypatch):
    monkeypatch.setattr(A, "PAINT_ORDER_FILLS", True)


FRAME = [0.0, 0.0, 0.0, 1.0]          # CMYK black
PANEL = [0.0, 0.0, 0.0, 0.0]          # CMYK white


def test_a_white_panel_painted_over_a_dark_frame_is_a_white_ground(on):
    boxes = [_box(0, 10, 400, 100, FRAME, z=0), _box(0, 10, 300, 90, PANEL, z=1)]
    fills = []
    A._page_fills(*_setup(boxes), fills)
    got = _sheet(fills)
    # the panel covers rows 0-3, columns 0-2: no fill there; the frame shows
    # only in column 3 (the shadow strip right of the panel)
    assert all((r, k) not in got for r in range(4) for k in range(3))
    assert all(got[(r, 3)] == "000000" for r in range(4))


def test_the_old_picker_paints_the_frame_under_the_panel(monkeypatch):
    """What T22 wrote (and still writes with the switch OFF): black over the
    whole frame, so the writer's contrast repair then made the text white."""
    monkeypatch.setattr(A, "PAINT_ORDER_FILLS", False)
    boxes = [_box(0, 10, 400, 100, FRAME, z=0), _box(0, 10, 300, 90, PANEL, z=1)]
    fills = []
    A._page_fills(*_setup(boxes), fills)
    assert _sheet(fills)[(0, 0)] == "000000"


def test_a_bar_painted_after_its_panel_shows_on_top(on):
    grey, blue = [0.9], [0.2, 0.3, 0.8]
    # the bar (row 1 only) is painted after the panel: row 1 is blue,
    # the other rows keep the grey panel
    boxes = [_box(0, 10, 400, 100, grey, z=3), _box(0, 38, 400, 50, blue, z=7)]
    fills = []
    A._page_fills(*_setup(boxes), fills)
    got = _sheet(fills)
    assert {got[(1, k)] for k in range(4)} == {A.hex_fill(blue)}
    assert {got[(r, k)] for r in (0, 2, 3) for k in range(4)} == {A.hex_fill(grey)}


def test_a_panel_painted_after_the_bar_hides_it(on):
    grey, blue = [0.9], [0.2, 0.3, 0.8]
    boxes = [_box(0, 38, 400, 50, blue, z=1), _box(0, 10, 400, 100, grey, z=2)]
    fills = []
    A._page_fills(*_setup(boxes), fills)
    assert set(_sheet(fills).values()) == {A.hex_fill(grey)}


def test_boxes_without_paint_order_keep_the_old_fills(on):
    boxes = [_box(0, 10, 400, 100, FRAME), _box(0, 10, 300, 90, PANEL)]
    fills = []
    A._page_fills(*_setup(boxes), fills)
    assert _sheet(fills)[(0, 0)] == "000000"


def test_without_overlap_the_fills_are_the_old_ones(on, monkeypatch):
    a, b = [0.8, 0.9, 1.0], [1.0, 0.9, 0.8]
    boxes = [_box(0, 10, 200, 100, a, z=0), _box(200, 10, 400, 100, b, z=1)]
    new = []
    A._page_fills(*_setup(boxes), new)
    monkeypatch.setattr(A, "PAINT_ORDER_FILLS", False)
    old = []
    A._page_fills(*_setup(boxes), old)
    assert _sheet(new) == _sheet(old)
