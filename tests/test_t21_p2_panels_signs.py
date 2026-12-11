"""RUN T21 Phase 2 (run 25): panels longer than their first boxes, a minus one
word space before its amount, an amount broken inside its box, push buttons,
one printed edge beside a grid line. Invented pages only."""
from __future__ import annotations

import pytest

from tests.harness import bootstrap as bs

bs.bootstrap()

import as_printed as AP  # noqa: E402
import perception as P  # noqa: E402
import structure_engine as S  # noqa: E402
from tests.test_t9_stage3_as_printed import build  # noqa: E402


def _panel(*ids):
    return {"word_ids": list(ids)}


def test_boxes_inside_two_longer_panels_give_way_to_them():
    gap = [_panel(*range(0, 50)), _panel(*range(50, 99))]
    assert S._bands_within([[_panel(1, 2, 3), _panel(51, 52)]], gap)
    assert S._bands_within([], gap)


@pytest.mark.parametrize("band", [
    [_panel(1, 2), _panel(49, 50)],          # a box over the gap
    [_panel(1, 2), _panel(50, 120)],         # a box that runs on past the panel
])
def test_a_box_not_whole_inside_one_side_keeps_the_boxes(band):
    assert not S._bands_within([band], [_panel(*range(0, 50)), _panel(*range(50, 99))])


def _cells(rows):
    """[(row, col, value, x0, x1)] -> cells and their words."""
    by, out = {}, []
    for i, (r, c, v, x0, x1) in enumerate(rows):
        by[i] = {"id": i, "x0": x0, "x1": x1}
        out.append({"row": r, "col": c, "value": v, "text": str(v), "word_ids": [i]})
    return out, by


def test_amounts_on_a_panels_outer_edge_stand_in_one_column():
    cells, by = _cells([(0, 0, "Fee", 10, 40), (0, 1, 413.0, 180, 200),
                        (1, 0, "Tax", 10, 40), (1, 1, "12 months", 100, 150), (1, 2, 211.0, 180, 200),
                        (2, 0, "Other", 10, 40), (2, 1, 17.0, 185, 200)])
    S._outer_figures(cells, by)
    assert {c["col"] for c in cells if isinstance(c["value"], float)} == {2}


def test_figures_with_text_printed_right_of_them_stay():
    cells, by = _cells([(0, 0, "Fee", 10, 40), (0, 1, 413.0, 180, 200),
                        (1, 0, "Tax", 10, 40), (1, 1, 211.0, 180, 200), (1, 2, "YES", 210, 230),
                        (2, 0, "Other", 10, 40), (2, 1, 17.0, 185, 200)])
    assert S._outer_figures(cells, by) == 0


@pytest.mark.parametrize("sign,amt,want", [("-", "$10,000", -10000.0), ("−", "35.00", -35.0),
                                           ("-", "1,250.50", -1250.5)])
def test_a_minus_one_word_space_before_its_amount_is_its_sign(tmp_path, sign, amt, want):
    _ld, cells = build(tmp_path, [("t", 60, 700, 9, "Deposit", "R"), ("t", 60, 686, 9, "Credits", "R"),
                                  ("t", 300, 686, 9, "0.00", "R"), ("t", 300, 700, 9, "- " + amt, "R")])
    got = [c["value"] for c in cells if isinstance(c["value"], (int, float))]
    assert want in got and -want not in got, got


@pytest.mark.parametrize("gap,pieces", [(2.5, 1), (9.0, 2)])
def test_a_minus_set_apart_stays_an_operator(gap, pieces):
    ws = [{"text": "–", "x0": 300, "x1": 304, "size": 10},
          {"text": "$40", "x0": 304 + gap, "x1": 330, "size": 10}]
    assert len(S._operators_apart([(ws, "text")])) == pieces


def _seg(text, line, x0, x1, base, box, size=10.0):
    return {"words": [{"text": text, "x0": x0, "x1": x1, "baseline": base}], "text": text, "line": line,
            "x0": x0, "x1": x1, "top": base - 9, "bottom": base + 2, "baseline": base, "size": size, "box": box}


@pytest.mark.parametrize("a,b,whole", [("$87,500.", "00", "$87,500.00"), ("$144,58", "3.00", "$144,583.00"),
                                       ("1,268.7", "5", "1,268.75")])
def test_an_amount_broken_inside_its_box_is_one_figure(a, b, whole):
    box = {"x0": 90, "x1": 140}
    segs = [_seg("Wages", 0, 92, 110, 98, box), _seg(a, 1, 100, 135, 100, box), _seg(b, 2, 120, 135, 113, box)]
    got = AP._wrapped_figures(segs)
    assert [s["text"] for s in got] == ["Wages", whole]
    assert got[1]["line"] == 1


def test_a_broken_amount_stands_on_the_row_of_its_label():
    box = {"x0": 90, "x1": 140}
    segs = [_seg("$87,500.", 1, 100, 135, 100, box), _seg("State wages", 2, 92, 110, 110, box),
            _seg("00", 3, 120, 135, 113, box)]
    fig = [s for s in AP._wrapped_figures(segs) if s["text"] == "$87,500.00"]
    assert fig and fig[0]["line"] == 2


def test_two_entries_of_a_column_are_never_joined():
    box = {"x0": 90, "x1": 140}
    assert len(AP._wrapped_figures([_seg("12.5", 0, 100, 135, 100, None), _seg("0", 1, 120, 135, 113, None)])) == 2
    assert len(AP._wrapped_figures([_seg("12.50", 0, 100, 135, 100, box), _seg("10", 1, 120, 135, 113, box)])) == 2


def _form(path, flags):
    from pypdf import PdfWriter
    from pypdf.generic import ArrayObject, DictionaryObject, FloatObject, NameObject, NumberObject
    w = PdfWriter()
    page = w.add_blank_page(300, 300)
    annots = ArrayObject()
    for i, ff in enumerate(flags):
        annots.append(w._add_object(DictionaryObject({
            NameObject("/Type"): NameObject("/Annot"), NameObject("/Subtype"): NameObject("/Widget"),
            NameObject("/FT"): NameObject("/Btn"), NameObject("/Ff"): NumberObject(ff),
            NameObject("/Rect"): ArrayObject(FloatObject(v) for v in (20, 20 + 40 * i, 34, 34 + 40 * i))})))
    page[NameObject("/Annots")] = annots
    with open(path, "wb") as fh:
        w.write(fh)
    return str(path)


def test_a_push_button_is_no_tick_box(tmp_path):
    path = _form(tmp_path / "f.pdf", [0, 1 << 16, (1 << 16) | 1])
    assert [w["text"] for w in P.widget_words(path, 1)] == ["[ ]"]


def test_figures_on_one_edge_keep_one_column_beside_a_grid_line():
    def fig(row, x1):
        return {"page": 0, "row": row, "col": 1, "colspan": 2, "align": "right", "value": 1.0 + row,
                "text": str(row), "x0": x1 - 15, "x1": x1}
    cells = [fig(0, 459.1), fig(1, 460.6), fig(2, 459.1), fig(5, 460.8)]
    AP._one_column_figures(cells, [[0.0, 400.0, 460.7, 500.0, 600.0]], [{0}])
    assert {c["col"] for c in cells} == {1}


def test_two_edges_of_one_span_stay_two_columns():
    def fig(row, x1):
        return {"page": 0, "row": row, "col": 1, "colspan": 2, "align": "right", "value": 1.0 + row,
                "text": str(row), "x0": x1 - 15, "x1": x1}
    cells = [fig(0, 430.0), fig(1, 430.0), fig(2, 495.0)]
    AP._one_column_figures(cells, [[0.0, 400.0, 460.7, 500.0, 600.0]], [{0}])
    assert [c["col"] for c in cells] == [1, 1, 2]
