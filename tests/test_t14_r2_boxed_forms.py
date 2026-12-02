"""RUN T14 R2: boxed forms on synthetic pages (not from the corpus).

Classes:
- a form's text line that runs on, apart, to text printed BESIDE the form
  (outside every box) keeps the form's values in their boxes; the outside
  text is its own cells on that row, `Label: value` as label and value;
- a box that prints only its code (`9`, a blank box whose dividing rule is
  not drawn) and then another coded label (`11 Plans`) is two boxes, two
  rows; a code followed by an uncoded word (`Code`) stays one box;
- text printed beside the form, first on its row, never lands in the form's
  first column.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tests.harness import bootstrap as bs  # noqa: E402

bs.bootstrap()

from tests import t7_pdf  # noqa: E402

TOP = 760.0
W, H = 95, 30


def _lab(x, y, text, size=6.5):
    return {"x": x, "y": y, "text": text, "size": size}


def _val(x, y, text, size=9):
    return {"x": x, "y": y, "text": text, "size": size}


def _box(x, top, w, h):
    return (x, top - h, w, h)


def _grid(x0, rows, beside=None, val_dy=22):
    """rows: [(label, value) | None per column] per band; `beside`:
    {band: [(x, text), ...]} printed on the VALUE line of that band, right of
    the form, outside every box."""
    items, strokes = [], []
    for r, band in enumerate(rows):
        top = TOP - H * r
        for c, cell in enumerate(band):
            x = x0 + W * c
            strokes.append(_box(x, top, W, H))
            if cell is None:
                continue
            lab, val = cell
            items.append(_lab(x + 3, top - 8, lab))
            if val:
                items.append(_val(x + 30, top - val_dy, val))
        for bx, text in (beside or {}).get(r, []):
            items.append(_val(bx, top - val_dy, text))
    return items, strokes


def _cells(tmp_path, items, strokes):
    import perception as P
    import structure_engine as S
    pdf = t7_pdf.make(tmp_path / "form.pdf", [{"items": items, "strokes": strokes}])
    lay = S.layout_document(P.read_document(pdf))
    return lay["pages"][0]


def _row_of(cells, text):
    return next(c["row"] for c in cells if c["text"] == text)


def _col_of(cells, text):
    return next(c["col"] for c in cells if c["text"] == text)


ROWS = [[("1 Wages paid", "41,200.00"), ("2 Tax withheld", "3,950.10")],
        [("3 Rent received", "820.00"), ("4 Royalties", "75.25")],
        [("5 Fishing income", "300.00"), ("6 Medical payments", "12.40")],
        [("7 Other income", "18.00"), ("8 Substitute payments", "9.99")]]


def _beside_case(tmp_path, band, beside):
    items, strokes = _grid(15, ROWS, beside={band: beside})
    # lines printed across the whole width (a page heading, a footer): the
    # text beside the form is no side column of the page
    items.append(_val(15, TOP + 30, "2026 EARNINGS SUMMARY FOR THE EMPLOYEE AND ALL OF THE "
                      "STATEMENTS PRINTED ON THIS PAGE BELOW", 12))
    items.append(_val(15, TOP - 5 * H, "Keep this statement with your records; it is not "
                      "filed with your return and is sent to you by your employer", 9))
    return _cells(tmp_path, items, strokes)


def test_value_line_running_to_text_beside_form_keeps_values_in_boxes(tmp_path):
    # the value line of band 2 also prints `PAGE 01 OF 01` far right
    cells = _beside_case(tmp_path, 1, [(400, "PAGE"), (430, "01"), (450, "OF"), (470, "01")])
    for lab, val in ROWS[1]:
        assert _row_of(cells, val) == _row_of(cells, lab), (lab, val)
    assert _col_of(cells, "820.00") > _col_of(cells, "3 Rent received")


def test_label_colon_value_beside_form_is_label_and_value(tmp_path):
    cells = _beside_case(tmp_path, 2, [(360, "Reference"), (404, "Number:"), (444, "XX-0000")])
    r = _row_of(cells, "300.00")
    assert _row_of(cells, "Reference Number:") == r
    assert _row_of(cells, "XX-0000") == r
    assert _col_of(cells, "XX-0000") == _col_of(cells, "Reference Number:") + 1
    # the text beside the form is right of the form's boxes, never column A
    assert _col_of(cells, "Reference Number:") > _col_of(cells, "6 Medical payments")


def test_two_texts_beside_form_on_first_band(tmp_path):
    cells = _beside_case(tmp_path, 0, [(360, "Copy"), (387, "B"), (480, "Account:"), (520, "99-1")])
    assert _row_of(cells, "41,200.00") == _row_of(cells, "1 Wages paid")
    assert _row_of(cells, "3,950.10") == _row_of(cells, "2 Tax withheld")
    assert _col_of(cells, "Copy B") > _col_of(cells, "2 Tax withheld")


def _bare_code_page(tmp_path, second):
    """Band 3's left box prints `9` and, lower in the same drawn box,
    `second` (no rule between them)."""
    rows = [list(b) for b in ROWS]
    rows[2][0] = None
    items, strokes = _grid(15, rows)
    top = TOP - 2 * H
    items.append(_lab(18, top - 7, "9"))
    items.append(_lab(18, top - 20, second))
    return _cells(tmp_path, items, strokes)


def test_bare_box_code_then_coded_label_is_two_boxes(tmp_path):
    cells = _bare_code_page(tmp_path, "11 Nonqualified plans")
    assert _row_of(cells, "9") < _row_of(cells, "11 Nonqualified plans")
    assert _col_of(cells, "9") == _col_of(cells, "11 Nonqualified plans")


def test_bare_box_code_then_other_coded_label(tmp_path):
    cells = _bare_code_page(tmp_path, "14b Tipped occupation")
    assert _row_of(cells, "9") < _row_of(cells, "14b Tipped occupation")


def test_box_code_then_uncoded_word_stays_one_box(tmp_path):
    cells = _bare_code_page(tmp_path, "Code")
    texts = [c["text"] for c in cells]
    # one box: `9` and `Code` are never two rows of their own
    assert not ("9" in texts and "Code" in texts and _row_of(cells, "9") != _row_of(cells, "Code"))


def test_box_code_pure():
    import boxed_form as BF
    assert BF._box_code("9") and BF._box_code("12a") and BF._box_code("14")
    assert not BF._box_code("Code") and not BF._box_code("1234") and not BF._box_code("a1")


def test_loose_pieces_pure():
    import boxed_form as BF

    def w(t, x):
        return {"text": t, "x0": x, "x1": x + 6 * len(t), "top": 0, "bottom": 9, "size": 9}
    out = BF._loose_pieces([w("Ref:", 300), w("A-1", 330), w("PAGE", 420), w("1", 452)])
    assert [([a["text"] for a in l], [b["text"] for b in v]) for l, v in out] == [
        (["Ref:"], ["A-1"]), (["PAGE", "1"], [])]
    out = BF._loose_pieces([w("Total", 300), w("due", 333)])
    assert [([a["text"] for a in l], v) for l, v in out] == [(["Total", "due"], [])]
    # a colon on the last word is a label with no value
    out = BF._loose_pieces([w("Name:", 300)])
    assert [([a["text"] for a in l], v) for l, v in out] == [(["Name:"], [])]


def test_apart_pieces_pure():
    import boxed_form as BF

    def w(i, t, x):
        return {"id": i, "text": t, "x0": x, "x1": x + 6 * len(t), "top": 0, "bottom": 9,
                "size": 9}
    ws = [w("a", "E", 100), w("b", "41.00", 140), w("c", "PAGE", 400), w("d", "1", 432)]
    by = {x["id"]: x for x in ws}
    ln = {"word_ids": ["a", "b", "c", "d"]}
    assert BF._apart_pieces(ln, [0, 0, None, None], 0, by)
    # a piece mixing boxed and unboxed words: not the form's line
    assert not BF._apart_pieces(ln, [0, 0, 0, None], 0, by)
    ws2 = [w("a", "E", 100), w("b", "41.00", 108), w("c", "PAGE", 400)]
    by2 = {x["id"]: x for x in ws2}
    ln2 = {"word_ids": ["a", "b", "c"]}
    assert not BF._apart_pieces(ln2, [0, None, None], 0, by2)   # `E 41.00` touches, mixed
    assert not BF._apart_pieces(ln2, [0, 0, 1], 0, by2)          # another form's words
    assert not BF._apart_pieces(ln2, [0, 0, 0], 0, by2)          # wholly the form's
