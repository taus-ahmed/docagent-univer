"""RUN T11 R2: boxed forms on synthetic pages (not from the corpus).
Classes: a value printed as CODE + AMOUNT is one cell per code and per amount;
amounts printed SMALLER than the box label, in another print, are still the
box's values (with the codes beside them); a box's own number (a bare small
integer) is never a value; a form printed twice side by side keeps each copy
in the same columns on every row, however wide one of its fields is (boxes
with one left edge share a column)."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tests.harness import bootstrap as bs  # noqa: E402

bs.bootstrap()

from tests import t7_pdf  # noqa: E402

TOP = 760.0


def _lab(x, y, text, size=6.5):
    return {"x": x, "y": y, "text": text, "size": size}


def _val(x, y, text, size=9):
    return {"x": x, "y": y, "text": text, "size": size}


def _box(x, top, w, h):
    return (x, top - h, w, h)


def _form(x0, copy_tag=""):
    """One copy: band 1 = `1 Wages` 41,200.00 | `12a Code` E 4107.00 | `2 Tax`
    3,950.10; band 2 = `14 Other` with two small amount+code lines | `9` (a
    blank box: its number only) | `4 Rent` 75.25."""
    items, strokes = [], []
    w = 85
    top = TOP
    for k, (lab, vals) in enumerate([("1 Wages paid", [(20, "41,200.00")]),
                                     ("12a See instructions", [(10, "E"), (50, "4107.00")]),
                                     ("2 Tax withheld", [(20, "3,950.10")])]):
        x = x0 + w * k
        strokes.append(_box(x, top, w, 40))
        items.append(_lab(x + 4, top - 10, lab))
        for dx, t in vals:
            items.append(_val(x + dx, top - 30, t))
    top = TOP - 40
    x = x0
    strokes.append(_box(x, top, w, 40))
    items.append(_lab(x + 4, top - 10, "14 Other"))
    items.append(_val(x + 36, top - 10, "1600.00", 5.0))
    items.append(_val(x + 68, top - 10, "14H", 5.0))
    items.append(_val(x + 36, top - 20, "52.00", 5.0))
    items.append(_val(x + 68, top - 20, "14X", 5.0))
    strokes.append(_box(x + w, top, w, 40))
    items.append(_lab(x + w + 4, top - 10, "9", 6.0))
    strokes.append(_box(x + 2 * w, top, w, 40))
    items.append(_lab(x + 2 * w + 4, top - 10, "4 Rent received"))
    items.append(_val(x + 2 * w + 20, top - 30, "75.25"))
    return items, strokes


def _layout(tmp_path, copies=1):
    import perception as P
    import structure_engine as S
    items, strokes = [], []
    for c in range(copies):
        it, st = _form(15 + 300 * c)
        items += it
        strokes += st
    pdf = t7_pdf.make(tmp_path / "form.pdf", [{"items": items, "strokes": strokes}])
    lay = S.layout_document(P.read_document(pdf))
    return lay["pages"][0]


def _at(cells):
    out = {}
    for c in cells:
        out.setdefault(str(c.get("text")), []).append((c["row"], c["col"], c.get("role")))
    return out


def test_code_and_amount_are_separate_cells(tmp_path):
    at = _at(_layout(tmp_path))
    assert "E" in at and "4107.00" in at, sorted(at)
    (re_, ce, _), (ra, ca, _) = at["E"][0], at["4107.00"][0]
    assert re_ == ra and ca == ce + 1
    assert not any("E 4107" in k or "4107.00 E" in k for k in at)


def test_small_amounts_with_codes_are_the_boxs_values_one_cell_each(tmp_path):
    at = _at(_layout(tmp_path))
    for t in ("1600.00", "14H", "52.00", "14X"):
        assert t in at and at[t][0][2] == "value", (t, sorted(at))
    assert "14 Other" in at                       # the label alone
    cols = [at[t][0][1] for t in ("1600.00", "14H", "52.00", "14X")]
    assert cols == sorted(cols) and len(set(cols)) == 4


def test_a_box_number_is_never_a_value(tmp_path):
    cells = _layout(tmp_path)
    assert not [c for c in cells if str(c.get("text")) == "9" and c.get("role") == "value"]


def test_boxes_with_one_left_edge_share_a_column_on_every_row(tmp_path):
    """The `12a` box (band 1) and the `9` box (band 2) start at one left
    edge: one column, though band 2's `14 Other` box before it needs five
    cells (label, two amounts, two codes) and band 1's first box two. Placed
    one after another they would drift apart - copies of a form printed side
    by side would not keep their columns."""
    at = _at(_layout(tmp_path))
    assert at["12a See instructions"][0][1] == at["9"][0][1], at
    assert at["2 Tax withheld"][0][1] == at["4 Rent received"][0][1], at
