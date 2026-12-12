"""RUN T21 7B (run 93): As Printed - a TALL piece standing level with the row
above its line's body takes that row (`as_printed._tall_cell_rows`).

Geometry is a real page's: a 20 pt figure (60.9-81.7) set at the end of a
7 pt caption line (74.5-81.5), level with a 12 pt line and a 14 pt title
(61.8-78.0) above it."""
import copy

from tests.harness import bootstrap as bs

bs.bootstrap()
import as_printed as AP  # noqa: E402


def _w(i, x0, x1, top, bot, origin=None):
    return {"id": i, "x0": x0, "x1": x1, "top": top, "bottom": bot, "text": f"w{i}", "origin": origin}


def _page(origin=None, fig_x=(406.0, 458.0), fig_box=(60.9, 81.7)):
    cap = [_w(1, 301.2, 305.1, 74.5, 81.5), _w(2, 307.0, 330.5, 74.5, 81.5), _w(3, 332.4, 355.4, 74.5, 81.5)]
    fig = _w(4, fig_x[0], fig_x[1], fig_box[0], fig_box[1], origin)
    left = _w(5, 55.0, 291.8, 61.8, 73.8)
    title = _w(6, 471.0, 576.0, 64.0, 78.0)
    cells = [
        {"words": [left], "line": 10, "row": 4},
        {"words": [title], "line": 11, "row": 4},
        {"words": cap, "line": 12, "row": 5},
        {"words": [fig], "line": 12, "row": 5},
    ]
    bodies = {10: {"top": 61.8, "bottom": 73.8}, 11: {"top": 64.0, "bottom": 78.0},
              12: {"top": 74.5, "bottom": 81.5}}
    band = {4: (61.8, 78.0), 5: (74.5, 81.5)}
    return cells, bodies, band


def _texts(cells):
    return sorted(w["text"] for c in cells for w in c["words"])


def test_tall_piece_takes_the_row_it_stands_level_with():
    cells, bodies, band = _page()
    before = _texts(cells)
    AP._tall_cell_rows(cells, bodies, band, {})
    assert [c["row"] for c in cells] == [4, 4, 5, 4]
    assert _texts(cells) == before                     # nothing lost or added


def test_caption_cells_keep_their_row():
    cells, bodies, band = _page()
    AP._tall_cell_rows(cells, bodies, band, {})
    assert cells[2]["row"] == 5


def test_ocr_piece_is_untouched():
    cells, bodies, band = _page(origin="ocr")
    AP._tall_cell_rows(cells, bodies, band, {})
    assert cells[3]["row"] == 5


def test_piece_not_twice_the_body_stays():
    cells, bodies, band = _page(fig_box=(66.0, 79.0))   # 13 pt < 2 x 7 pt
    AP._tall_cell_rows(cells, bodies, band, {})
    assert cells[3]["row"] == 5


def test_piece_centred_in_its_own_body_stays():
    cells, bodies, band = _page(fig_box=(64.0, 92.0))   # centre 78 inside 74.5-81.5
    AP._tall_cell_rows(cells, bodies, band, {})
    assert cells[3]["row"] == 5


def test_piece_not_covering_the_row_stays():
    cells, bodies, band = _page(fig_box=(63.0, 81.7))   # band starts 61.8
    AP._tall_cell_rows(cells, bodies, band, {})
    assert cells[3]["row"] == 5


def test_occupied_place_across_stays():
    cells, bodies, band = _page(fig_x=(470.0, 500.0))   # under the title
    AP._tall_cell_rows(cells, bodies, band, {})
    assert cells[3]["row"] == 5


def test_switch_is_on_after_the_by_eye_check():
    assert AP.TALL_CELL_ROW is True


def test_two_rows_holding_its_centre_is_ambiguous():
    cells, bodies, band = _page()
    band[3] = (62.0, 77.0)                             # a second row level with it
    keep = copy.deepcopy(cells)
    AP._tall_cell_rows(cells, bodies, band, {})
    assert cells == keep


# --- run 94: the piece's INK (baseline up one cap height), and fillable fields

def _tall(top, bot, base, size, origin=None):
    w = _w(9, 355.1, 396.8, top, bot, origin)
    w.update(baseline=base, size=size)
    return w


def _two_rows(piece, own, other):
    """A tall piece on a line whose body is `own`; `other` is the row above."""
    cap = _w(1, 72.7, 109.5, own[0], own[1])
    above = _w(2, 326.8, 344.6, other[0], other[1])
    cells = [{"words": [above], "line": 1, "row": 0},
             {"words": [cap], "line": 2, "row": 1},
             {"words": [piece], "line": 2, "row": 1}]
    bodies = {1: {"top": other[0], "bottom": other[1]}, 2: {"top": own[0], "bottom": own[1]}}
    return cells, bodies, {0: other, 1: own}


def test_piece_on_its_own_baseline_stays():
    """A real form's 16 pt year whose type box reaches the row above but whose
    ink (107.0-118.4) stands more level with its own 5.7 pt caption line."""
    cells, bodies, band = _two_rows(_tall(101.5, 118.4, 118.4, 16.34), (113.38, 119.09), (102.875, 110.225))
    AP._tall_cell_rows(cells, bodies, band, {})
    assert cells[2]["row"] == 1


def test_piece_across_both_rows_stays():
    """A real 20.6 pt callout number whose ink stands as much level with one
    line as with the other (5.65 against 5.53 pt): a tie keeps its own line."""
    cells, bodies, band = _two_rows(_tall(154.2, 174.8, 174.8, 20.64), (168.05, 173.58), (160.375, 166.05))
    AP._tall_cell_rows(cells, bodies, band, {})
    assert cells[2]["row"] == 1


def test_piece_with_baseline_still_moves():
    """The run-93 figure with its real baseline and size: ink 67.7-81.7 is
    10.3 pt level with the row above, 7.0 with its own captions."""
    cells, bodies, band = _page()
    cells[3]["words"][0].update(baseline=81.68, size=20.0)
    AP._tall_cell_rows(cells, bodies, band, {})
    assert cells[3]["row"] == 4


def test_fillable_field_is_untouched():
    """A field's box is the widget's rectangle, not its ink."""
    cells, bodies, band = _page(origin="widget")
    AP._tall_cell_rows(cells, bodies, band, {})
    assert cells[3]["row"] == 5
