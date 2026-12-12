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


def test_switch_is_off_until_checked_by_eye():
    assert AP.TALL_CELL_ROW is False


def test_two_rows_holding_its_centre_is_ambiguous():
    cells, bodies, band = _page()
    band[3] = (62.0, 77.0)                             # a second row level with it
    keep = copy.deepcopy(cells)
    AP._tall_cell_rows(cells, bodies, band, {})
    assert cells == keep
