"""RUN T21 phase 1 (run 17): one printed text is one cell. Invented values.

  - a list mark stays with the text it introduces;
  - a title printed over several lines is one cell (Organized as As Printed);
  - a small word before a mark in large type is one text with it, and that
    mark does not cut the two-line title beside it;
  - labels set side by side in one form box are read column by column, each
    with its own tick;
  - checker C18: a value's OTHER print is no fault, a moved value still is."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tests.test_fidelity_invariants import _boot  # noqa: E402

_boot()
import openpyxl  # noqa: E402

import as_printed as AP  # noqa: E402
import fidelity_invariants as FI  # noqa: E402
import structure_engine as S  # noqa: E402
import title_lines as TL  # noqa: E402
from tests.test_t21_p1_forms import _page, _w  # noqa: E402


def _cells(*specs):
    """(row, col, role, word, ...) -> placed cells."""
    return [{"row": r, "col": k, "role": role, "text": " ".join(w["text"] for w in ws),
             "value": " ".join(w["text"] for w in ws), "word_ids": [w["id"] for w in ws]}
            for r, k, role, *ws in specs]


def _join(cells, page, forms=((0, 792),)):
    """`title_lines.join` with a form drawn over the whole page."""
    return TL.join(cells, page, forms)


# -- a list mark ---------------------------------------------------------------

def _pieces(words):
    page = _page(words, [words])
    return [" ".join(w["text"] for w in ws) for ws, _b in AP._segments(page, page["lines"][0], [], 12.0)]


@pytest.mark.parametrize("mark", ["*", "•"])
def test_a_list_mark_stays_with_its_text_whatever_its_weight(mark):
    ws = [_w(1, mark, 40, 100), _w(2, "Payment", 48, 100, bold=True), _w(3, "due", 86, 100, bold=True)]
    assert _pieces(ws) == [f"{mark} Payment due"]


def test_a_mark_between_two_pieces_still_separates_them():
    ws = [_w(1, "Phone", 40, 100), _w(2, "•", 68, 100), _w(3, "Fax", 76, 100)]
    assert len(_pieces(ws)) == 3


def test_a_mark_before_a_figure_is_not_a_list_mark():
    ws = [_w(1, "*", 40, 100), _w(2, "12.50", 48, 100, bold=True)]
    assert _pieces(ws) == ["*", "12.50"]


# -- a title over several lines --------------------------------------------------

def _title(gap=13, bold=True, low="Compensation"):
    a = _w(1, "Nonemployee", 480, 80, 12.0, bold=bold)
    b = _w(2, low, 480, 80 + gap, 12.0, bold=bold)
    body = [_w(10 + i, "label", 40, 200 + 14 * i, 8.0) for i in range(6)]
    return a, b, body


def test_the_lines_of_a_title_are_one_cell_and_no_empty_row_stays():
    a, b, body = _title()
    cells = _cells((1, 2, "text", a), (5, 8, "label", b), (6, 0, "label", body[0]))
    assert _join(cells, _page([a, b] + body)) == 1
    assert [(c["row"], c["text"]) for c in cells] == [(1, "Nonemployee\nCompensation"), (5, "label")]


def test_captions_set_apart_or_with_a_value_beside_stay_two_cells():
    a, b, body = _title(gap=20)
    assert _join(_cells((1, 2, "text", a), (2, 2, "text", b)), _page([a, b] + body)) == 0
    a, b, body = _title()
    v = _w(3, "500.00", 560, 93, 12.0, bold=True)
    cells = _cells((1, 2, "text", a), (2, 2, "label", b), (2, 3, "value", v))
    assert _join(cells, _page([a, b, v] + body)) == 0


def test_stacked_texts_that_are_no_title_stay_apart():
    a, b, body = _title()
    cells = _cells((1, 2, "text", a), (2, 2, "text", b))
    assert _join(cells, _page([a, b] + body), forms=()) == 0               # no form beside it
    for upper, lower in (("Reference:", "Order:"), ("Darla", "•")):
        a, b, body = _title(low=lower)
        a["text"] = upper
        cells = _cells((1, 2, "text", a), (2, 2, "text", b))
        assert _join(cells, _page([a, b] + body)) == 0


@pytest.mark.parametrize("mark,bold,label,one", [
    ("b", True, "Employer", True), ("15", True, "State", True), ("11", True, "1st", True),
    ("15", False, "Widgets", False), ("3", True, "12.50", False)])
def test_a_bold_box_mark_stays_with_its_label_in_an_open_box(mark, bold, label, one):
    a = _w(1, mark, 40, 100, 7.0, bold=bold)
    assert AP._box_number_label([a], _w(2, label, 50, 100, 7.0), None, None) is one


def test_a_small_word_and_its_large_mark_are_one_text():
    form, big = _w(1, "Form", 36, 355, 7.0), _w(2, "X-9", 56, 340, 24.0)
    t1, t2 = _w(3, "Yearly", 100, 341, 11.0, bold=True), _w(4, "Summary", 100, 351.5, 11.0, bold=True)
    body = [_w(10 + i, "label", 40, 100 + 14 * i, 7.0) for i in range(8)]
    page = _page([form, big, t1, t2] + body, [[big, t1], [form, t2]] + [[w] for w in body])
    cells = _cells((1, 0, "text", t1), (3, 1, "text", big), (4, 0, "text", form), (4, 2, "text", t2))
    _join(cells, page)
    assert sorted(c["text"] for c in cells) == ["Form X-9", "Yearly\nSummary"]
    printed, _left = AP.page_cells(page, {}, {})[:2]
    texts = {c["text"] for c in printed}
    assert {"Form X-9", "Yearly\nSummary"} <= texts


# -- labels side by side in one box ------------------------------------------------

def _box13():
    return [_w(1, "13", 340, 100, 7.0), _w(2, "Yearly", 354, 100, 5.0), _w(3, "worker", 354, 105, 5.0),
            _w(4, "Pension", 390, 100, 5.0), _w(5, "plan", 390, 105, 5.0),
            _w(6, "Outside", 430, 100, 5.0), _w(7, "pay", 430, 105, 5.0)]


def test_labels_side_by_side_are_read_column_by_column_with_their_own_tick():
    ws = _box13()
    tick = _w(8, "X", 394, 114, 8.0, origin="widget")
    by = {w["id"]: w for w in ws + [tick]}
    f = {"box": [335, 98, 470, 126], "label_ids": [w["id"] for w in ws], "value_ids": ["w8"], "dropped_ids": []}
    got = S._side_by_side_labels(f, by)
    assert [" ".join(by[i]["text"] for i in g["label_ids"]) for g in got] == \
        ["13 Yearly worker", "Pension plan", "Outside pay"]
    assert [g["value_ids"] for g in got] == [[], ["w8"], []]


def test_one_wrapped_label_is_one_field():
    ws, x = [], 0
    for i, t in enumerate(["Wages", "tips", "and", "other", "pay", "earned", "for", "the", "year"]):
        x = 340 if i % 5 == 0 else x
        ws.append(_w(i, t, x, 100 + 8 * (i // 5), 7.0))
        x = ws[-1]["x1"] + 2.0
    assert S._label_columns(ws) is None


# -- checker C18 ---------------------------------------------------------------------

def _i5(lines, rows):
    ws, n = [], 0
    for top, texts in lines:
        x = 40.0
        for t in texts:
            n += 1
            ws.append(_w(n, t, x, top))
            x += 5 * len(t) + 60
    wb = openpyxl.Workbook()
    sh = wb.active
    for r, vals in enumerate(rows, 1):
        for k, v in enumerate(vals, 1):
            if v is not None:
                sh.cell(r, k, v)
    pages = [{"page": 1, "words": ws, "width": 612, "height": 792}]
    return FI.measure(pages, wb, kind="as_printed")["I5"]["breaches"]


def test_c18_a_moved_value_is_still_a_fault():
    page = [(100, ["Alpha", "111.11"]), (120, ["Beta", "222.22"]), (140, ["Gamma", "333.33"])]
    good = [["Alpha", "111.11"], ["Beta", "222.22"], ["Gamma", "333.33"]]
    assert _i5(page, good) == 0
    assert _i5(page, [["Alpha", "111.11"], ["Beta", None], ["Gamma", "222.22"], [None, "333.33"]]) >= 1
    # written twice, printed once: the second one is no other print
    assert _i5(page, [["Alpha", "111.11"], ["Beta", "222.22"], ["Gamma", None, "222.22"]]) >= 1


def test_c19_a_wrapped_print_is_the_cells_own_place():
    """`Yearly Summary` printed over two lines at the top and on one line in
    the footer: the top cell is no fault; printed once and written twice is."""
    words = [_w(1, "Yearly", 40, 100), _w(2, "Summary", 40, 111), _w(3, "Alpha", 40, 300),
             _w(4, "Yearly", 100, 300), _w(5, "Summary", 135, 300), _w(6, "Omega", 250, 300)]

    def run(ws):
        wb = openpyxl.Workbook()
        for r, vals in enumerate([["Yearly Summary"], ["Alpha", "Yearly Summary", "Omega"]], 1):
            for k, v in enumerate(vals, 1):
                wb.active.cell(r, k, v)
        pages = [{"page": 1, "words": ws, "width": 612, "height": 792}]
        return FI.measure(pages, wb, kind="as_printed")["I5"]["breaches"]
    assert run(words) == 0
    assert run(words[2:]) >= 1


# -- the row of a large mark -----------------------------------------------------------

def _rows(cells):
    return [(c["row"], c["col"], c["text"]) for c in sorted(cells, key=lambda c: (c["row"], c["col"]))]


def test_pieces_within_a_large_marks_height_share_its_row_in_printed_order():
    big = _w(1, "X-9", 56, 340, 24.0)
    title, office = _w(2, "Summary", 110, 346, 10.0), _w(3, "Office", 400, 341, 6.0)
    body = [_w(10 + i, "label", 40, 100 + 14 * i, 7.0) for i in range(8)]
    cells = _cells((0, 4, "label", body[0]), (5, 0, "text", big), (6, 3, "text", office), (7, 0, "text", title))
    _join(cells, _page([big, title, office] + body))
    assert _rows(cells) == [(0, 4, "label"), (5, 0, "X-9"), (5, 1, "Summary"), (5, 3, "Office")]


@pytest.mark.parametrize("top,role", [(366, "text"), (346, "header")])
def test_a_row_below_the_mark_or_holding_a_heading_stays(top, role):
    big, low = _w(1, "X-9", 56, 340, 24.0), _w(2, "Summary", 110, top, 10.0)
    body = [_w(10 + i, "label", 40, 100 + 14 * i, 7.0) for i in range(8)]
    cells = _cells((0, 4, "label", body[0]), (5, 0, "text", big), (6, 1, role, low))
    _join(cells, _page([big, low] + body))
    assert [c["row"] for c in cells] == [0, 5, 6]


# -- bold by its short names -------------------------------------------------------------

@pytest.mark.parametrize("font,bold", [
    ("ABCDEF+SomeNeueLTStd-Bd", True), ("SomeNeueLTStd-BdOu", True), ("SomeStd-BlkCn", True),
    ("SomeGothicStd-Demi", True), ("Some-BoldMT", True), ("SomeGothicStd-BkCd", False),
    ("SomeStd-Roman", False), ("SomeStd-Med", False), ("SomeAbduction", False), ("Some-Book", False)])
def test_a_fonts_short_name_for_bold_is_bold(font, bold):
    import perception as P
    assert P._font_flags(font)[0] is bold
