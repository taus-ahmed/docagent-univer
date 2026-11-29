"""RUN T7b Stage 2: a flattened boxed form (tax-form class) in Regular, on
synthetic pages that do not come from the corpus. Each drawn box is one unit:
its label (small print) then its value (the fill-in print); boxes side by side
on one band are one row of label/value pairs; a blank box is a label with an
empty value; a value typed in colour is the box's value, not markup; a ruled
table with one print style per cell is not a form."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tests.harness import bootstrap as bs  # noqa: E402

bs.bootstrap()

import boxed_form as BF  # noqa: E402
import perception as P  # noqa: E402
import structure_engine as S  # noqa: E402
from tests import t7_pdf  # noqa: E402

TOP = 760.0


def _lab(x, y, text):
    return {"x": x, "y": y, "text": text, "size": 6.5}


def _val(x, y, text, rgb=None):
    it = {"x": x, "y": y, "text": text, "size": 9}
    if rgb:
        it["rgb"] = rgb
    return it


def _box(x, top, w, h):
    """A stroked box given by its TOP edge (points from the bottom)."""
    return (x, top - h, w, h)


def _rows(tmp_path, page):
    perc = P.read_document(t7_pdf.make(tmp_path / "f.pdf", [page]))
    lay = S.layout_document(perc)
    rows = {}
    for c in lay["pages"][0]:
        rows.setdefault(c["row"], []).append((c["col"], c["text"]))
    return perc, [[t for _c, t in sorted(r)] for _k, r in sorted(rows.items())], lay


def _pairs(rows):
    """{label: the cell right of it on its row}."""
    out = {}
    for r in rows:
        for a, b in zip(r, r[1:] + [None]):
            out.setdefault(a, b)
    return out


def _grid_form(rgb=None, blank=("Box 3 Other income",)):
    """Two bands of three boxes (label at the top, value under it), plus a
    title above the boxes. A box named in `blank` prints no value."""
    names = [["Box 1 Wages paid", "Box 2 Tax withheld", "Box 3 Other income"],
             ["Box 4 Rent received", "Box 5 Royalties", "Box 6 Fishing proceeds"]]
    vals = [["41,200.00", "3,950.10", "880.00"], ["12,000.00", "75.25", "2,300.00"]]
    items, strokes = [{"x": 60, "y": TOP + 10, "text": "Statement of Payments", "size": 12}], []
    for r in range(2):
        top = TOP - 40 * r
        for k in range(3):
            x = 50 + 170 * k
            strokes.append(_box(x, top, 170, 40))
            items.append(_lab(x + 4, top - 10, names[r][k]))
            if names[r][k] not in blank:
                items.append(_val(x + 20, top - 30, vals[r][k], rgb))
    return {"items": items, "strokes": strokes}, names, vals


def test_each_box_is_a_label_then_its_value_and_a_band_is_one_row(tmp_path):
    page, names, vals = _grid_form()
    perc, rows, _lay = _rows(tmp_path, page)
    assert BF.boxed_values(perc["pages"][0]) is not None
    pairs = _pairs(rows)
    for r in range(2):
        for k in range(3):
            if names[r][k] == "Box 3 Other income":
                continue
            assert pairs[names[r][k]] == vals[r][k], rows
    # the three boxes of a band are on ONE sheet row, left to right
    for r in range(2):
        row = next(x for x in rows if names[r][0] in x)
        got = [t for t in row if t in names[r]]
        assert got == names[r], rows


def test_a_blank_box_is_kept_as_a_label_with_an_empty_value(tmp_path):
    page, _n, _v = _grid_form()
    _perc, rows, lay = _rows(tmp_path, page)
    row = next(x for x in rows if "Box 3 Other income" in x)
    assert row[-1] == "Box 3 Other income"          # nothing invented after it
    assert not any("Box 3" in f for f in lay["flags"])


def test_values_typed_in_colour_are_values_not_markup(tmp_path):
    page, names, vals = _grid_form(rgb=(0.1, 0.2, 0.9), blank=())
    perc, rows, lay = _rows(tmp_path, page)
    pairs = _pairs(rows)
    for r in range(2):
        for k in range(3):
            assert pairs[names[r][k]] == vals[r][k], rows
    assert not [e for e in lay["excluded"] if "markup" in str(e.get("reason"))]


def test_a_wide_box_is_wider_not_a_new_row_and_stacked_labels_split(tmp_path):
    """A band: one box spanning two columns' width holding a name and an
    address (two labels, each with its value under it), then a narrow box."""
    items = [{"x": 60, "y": TOP + 10, "text": "Notice of Award", "size": 12}]
    strokes = [_box(50, TOP, 340, 70), _box(390, TOP, 170, 70)]
    items += [_lab(54, TOP - 10, "Recipient name"), _val(60, TOP - 24, "Ann Example"),
              _lab(54, TOP - 38, "Street address"), _val(60, TOP - 52, "9 Sample Road"),
              _lab(394, TOP - 10, "Award amount"), _val(420, TOP - 30, "1,500.00")]
    # a second band so the page has enough filled boxes to be a form
    for k, (n, v) in enumerate([("Code A", "77"), ("Code B", "12"), ("Code C", "40")]):
        x = 50 + 170 * k
        strokes.append(_box(x, TOP - 70, 170, 30))
        items += [_lab(x + 4, TOP - 80, n), _val(x + 20, TOP - 95, v)]
    _perc, rows, _lay = _rows(tmp_path, {"items": items, "strokes": strokes})
    pairs = _pairs(rows)
    assert pairs["Recipient name"] == "Ann Example", rows
    assert pairs["Street address"] == "9 Sample Road", rows
    assert pairs["Award amount"] == "1,500.00", rows
    first = next(x for x in rows if "Recipient name" in x)
    assert "Award amount" in first                   # the wide box's band is one row


def test_two_labels_printed_apart_in_one_box_take_the_values_under_them(tmp_path):
    items, strokes = [], []
    strokes.append(_box(50, TOP, 300, 30))
    items += [_lab(54, TOP - 10, "15 Region"), _lab(140, TOP - 10, "Office ID number"),
              _val(60, TOP - 24, "NW"), _val(150, TOP - 24, "88-1234567")]
    for k, (n, v) in enumerate([("Code A", "77"), ("Code B", "12"), ("Code C", "40"),
                                ("Code D", "9")]):
        x = 50 + 130 * k
        strokes.append(_box(x, TOP - 30, 130, 30))
        items += [_lab(x + 4, TOP - 40, n), _val(x + 20, TOP - 55, v)]
    _perc, rows, _lay = _rows(tmp_path, {"items": items, "strokes": strokes})
    pairs = _pairs(rows)
    assert pairs["15 Region"] == "NW", rows
    assert pairs["Office ID number"] == "88-1234567", rows


def test_a_ruled_table_in_one_print_style_is_not_a_form(tmp_path):
    xs = [50, 150, 300, 450]
    ys = [TOP - 20 * i for i in range(7)]
    items = []
    for i in range(6):
        y = ys[i] - 14
        for k, t in enumerate(["01/0%d/2031" % (i + 1), "Item %d" % i, "%d.00" % (10 * i + 5)]):
            items.append({"x": xs[k] + 4, "y": y, "text": t, "size": 9})
    perc = P.read_document(t7_pdf.make(tmp_path / "t.pdf",
                                       [{"items": items, "lines": t7_pdf.grid_lines(xs, ys)}]))
    assert BF.boxed_values(perc["pages"][0]) is None


def test_a_figure_wrapped_inside_its_box_is_one_figure():
    j = S._join_wrapped_figure
    assert j("$87,500. 00") == "$87,500.00"
    assert j("$144,58 3.00") == "$144,583.00"
    assert j("$5,425.0 0") == "$5,425.00"
    # two whole figures, a count and a code are never joined
    assert j("$1,000.00 250.00") == "$1,000.00 250.00"
    assert j("12 34") == "12 34"
    assert j("Box 15 NY") == "Box 15 NY"


def _hand_page(bold_value):
    """Six boxes; each prints a code and a name (7 pt, regular); when
    `bold_value` is a font, a value under the name in that font."""
    words, boxes, n = [], [], 0
    for k in range(6):
        x, top = 50.0 + 170 * (k % 3), 50.0 + 40 * (k // 3)
        boxes.append({"x0": x, "top": top, "x1": x + 170, "bottom": top + 40})

        def w(text, x0, base, font, size):
            nonlocal n
            n += 1
            words.append({"id": n, "text": text, "x0": x0, "x1": x0 + 5 * len(text),
                          "top": base - size, "bottom": base, "baseline": base,
                          "size": size, "font": font, "color": [0.0]})
        w("abcdef"[k], x + 4, top + 10, "ABCDEF+Helvetica-Bd", 7.0)
        w("Boxname", x + 14, top + 10, "ABCDEF+Helvetica-Roman", 7.0)
        if bold_value:
            w(f"{k + 1}0.00", x + 20, top + 30, bold_value, 7.0)
    return {"page": 1, "width": 612.0, "height": 792.0, "words": words, "lines": [],
            "boxes": boxes}


def test_a_blank_form_with_bold_box_codes_is_not_read_as_values():
    """A blank form prints each box's code bold and its name regular, same
    size: one label in two weights - no box holds a value."""
    assert BF.boxed_values(_hand_page(None)) is None
    # a value in another family is a fill-in, even at the label's size
    assert BF.boxed_values(_hand_page("ABCDEF+Courier")) is not None
