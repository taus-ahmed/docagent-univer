"""RUN T14 (AUD): the general causes of the defects found on five NEW
scripted documents (tools/t14_new_docs.py), each tested on its own synthetic
page - invented text, not the five documents themselves.

- D-a: a numbering column (`1`..`4`, one width) printed LEFT under a left
  heading is not taken for a right-aligned column (Regular);
- D-f: a table whose rows hold only whole numbers (readings, counts) is a
  table: each figure under its own heading (Regular);
- (found on the way) a text cell is a right-aligned heading only when the
  figures are DIRECTLY below it, not past a blank row and another section;
- D-b: in a panel (a box) holding a table, a figure column printed on one
  right edge stays right-aligned (As Printed);
- D-d: a colon label whose value is a sentence left out as paragraph
  text leaves WITH it (Regular) - never a label shown with no value; both
  are listed on Layout check;
- D-e: a Regular column holding text that must fit is wide enough for its
  printed width - no cell is shrunk to a smaller font.
"""
from __future__ import annotations

import contextlib
import io

from tests.harness import bootstrap as bs

bs.bootstrap()

from tests.test_t12_as_printed import build, make_pdf  # noqa: E402

_W = {**{d: 0.556 for d in "0123456789$-"}, ",": 0.278, ".": 0.278, " ": 0.278}


def _rt(x, y, size, text, font="R"):
    w = size * sum(_W.get(ch, 0.6 if ch.isupper() else 0.5) for ch in text)
    return ("t", round(x - w, 2), y, size, text, font)


def _regular(tmp_path, items, name="p"):
    import perception as P
    import structure_engine as S
    pdf = make_pdf(tmp_path / f"{name}.pdf", items)
    with contextlib.redirect_stdout(io.StringIO()):
        lay = S.layout_document(P.read_document(pdf, ocr=False))
    return lay


def _cells(lay):
    return {c["text"]: c for cells in lay["pages"] for c in cells}


# ── D-a ──────────────────────────────────────────────────────────────────────

def _numbered(tmp_path, right_heading):
    """a fully ruled grid: a narrow numbering column, then a wide one"""
    it = [("t", 40, 760, 16, "SPARE PARTS REQUEST", "B")]
    xs = [40, 76, 320, 400, 560]
    rows = (("Hinge pin", "12", "4.10"), ("Gasket set", "15", "12.75"),
            ("Cam follower", "30", "31.00"), ("Spring clip", "18", "0.95"))
    top, rh, n = 700, 18, len(rows) + 1
    for k in range(n + 1):
        it.append(("l", xs[0], top - k * rh, xs[-1], top - k * rh, 0.6))
    for x in xs:
        it.append(("l", x, top, x, top - n * rh, 0.6))
    it += [_rt(xs[1] - 4, top - 13, 9, "No", "B") if right_heading
           else ("t", xs[0] + 4, top - 13, 9, "No", "B"),
           ("t", xs[1] + 4, top - 13, 9, "Part", "B"),
           _rt(xs[3] - 4, top - 13, 9, "Count", "B"), _rt(xs[4] - 4, top - 13, 9, "Price", "B")]
    for k, (part, cnt, price) in enumerate(rows, 1):
        y = top - k * rh - 13
        num = str(k)
        it += [_rt(xs[1] - 4, y, 9, num) if right_heading else ("t", xs[0] + 4, y, 9, num, "R"),
               ("t", xs[1] + 4, y, 9, part, "R"), _rt(xs[3] - 4, y, 9, cnt),
               _rt(xs[4] - 4, y, 9, price)]
    return _regular(tmp_path, it)


def test_numbering_column_printed_left_stays_under_its_heading(tmp_path):
    cs = _cells(_numbered(tmp_path, right_heading=False))
    assert cs["1"]["col"] == cs["4"]["col"] == cs["No"]["col"]
    assert cs["Hinge pin"]["col"] == cs["Part"]["col"] != cs["No"]["col"]
    assert cs["1"].get("align") != "right"


def test_numbering_column_printed_right_stays_right(tmp_path):
    """guard: under a heading ending on the numbers' right edge the column
    is right-aligned as before."""
    cs = _cells(_numbered(tmp_path, right_heading=True))
    assert cs["1"]["col"] == cs["No"]["col"]
    assert cs["1"].get("align") == "right"


# ── D-f ──────────────────────────────────────────────────────────────────────

def test_table_of_whole_numbers_keeps_figures_under_headings(tmp_path):
    it = [("t", 40, 760, 16, "Gauge log", "B"), ("t", 40, 720, 10, "Tank readings", "B")]
    for x, h in ((40, "Tank"), (150, "Product"), (300, "Opening"), (400, "Closing"), (480, "Change")):
        it.append(("t", x, 700, 9, h, "B"))
    for k, row in enumerate((("T-04", "Diesel", "18,330", "17,902", "428 L"),
                             ("T-11", "Kerosene", "6,015", "5,884", "131 L"))):
        y = 684 - 14 * k
        it += [("t", 40, y, 9, row[0], "R"), ("t", 150, y, 9, row[1], "R"),
               _rt(345, y, 9, row[2]), _rt(440, y, 9, row[3]), _rt(545, y, 9, row[4])]
    cs = _cells(_regular(tmp_path, it))
    assert cs["18,330"]["col"] == cs["6,015"]["col"] == cs["Opening"]["col"]
    assert cs["17,902"]["col"] == cs["Closing"]["col"]
    assert cs["428 L"]["col"] == cs["Change"]["col"]
    assert cs["Diesel"]["col"] == cs["Product"]["col"]


def test_grid_row_needs_one_piece_per_heading_in_order():
    """guard (pure): two pieces under one heading, or a line of no figure,
    is no row of the table."""
    import structure_geometry as G

    def w(x0, x1, t):
        return {"x0": x0, "x1": x1, "text": t}

    def f(segs, digits=True):
        return {"segs": segs, "seg_texts": [" ".join(x["text"] for x in s) for s in segs],
                "n_amounts": 0, "n_nil": 0, "date": False, "digits": digits,
                "prose": False, "pair": False, "furniture": False}
    head = f([[w(40, 70, "Tank")], [w(150, 190, "Opening")], [w(300, 340, "Closing")]],
             digits=False)
    good = f([[w(40, 60, "T-04")], [w(150, 185, "18,330")], [w(310, 345, "17,902")]])
    two_under_one = f([[w(40, 60, "T-04")], [w(300, 320, "18")], [w(330, 345, "330")]])
    words = f([[w(40, 60, "Tank")], [w(150, 180, "Diesel")], [w(310, 345, "full")]])
    # a line of names taken for a heading over `ID  12345` (two pieces)
    id_line = f([[w(40, 60, "ID")], [w(150, 185, "12345")]])
    # an address line starts with a house number: no figure
    address = f([[w(40, 50, "4"), w(52, 60, "321"), w(62, 90, "Elm"), w(92, 110, "Rd.")],
                 [w(150, 160, "12"), w(162, 190, "Mill"), w(192, 220, "Street")],
                 [w(310, 345, "17,902")]])
    fs = [head, good]
    G.mark_grid_rows([None] * 2, fs)
    assert G.is_row_line(good)
    for bad in (two_under_one, words, id_line, address):
        fs = [dict(head), bad]
        G.mark_grid_rows([None] * 2, fs)
        assert not G.is_row_line(bad)


def test_heading_alignment_needs_figures_directly_below():
    from app.services.excel_organized import _heading_align
    lab = {"row": 0, "col": 1, "value": "Kerosene"}
    other = [{"row": 2, "col": 0, "value": "Charges"}, {"row": 3, "col": 1, "value": 12.5},
             {"row": 4, "col": 1, "value": 7.25}]
    assert _heading_align(lab, [lab] + other) is None
    head = {"row": 0, "col": 1, "value": "Closing"}
    under = [{"row": 1, "col": 1, "value": 17902.0}, {"row": 2, "col": 1, "value": 5884.0}]
    assert _heading_align(head, [head] + under) == "right"
    spaced = [{"row": 2, "col": 1, "value": 17902.0}, {"row": 3, "col": 1, "value": 5884.0}]
    assert _heading_align(head, [head] + spaced) == "right"     # one blank row


# ── D-b ──────────────────────────────────────────────────────────────────────

def test_figure_column_in_a_panel_stays_right(tmp_path):
    it = [("t", 40, 760, 16, "Shift summary", "B"), ("b", 40, 560, 300, 160),
          ("t", 46, 700, 8, "Task", "B"), _rt(180, 700, 8, "Hours", "B"),
          _rt(260, 700, 8, "Paid", "B")]
    for k, (task, units, paid) in enumerate((("Loading", "40.00", "520.00"),
                                             ("Sorting", "7.50", "97.50"),
                                             ("Cleaning", "12.25", "159.25"))):
        y = 684 - 14 * k
        it += [("t", 46, y, 8, task, "R"), _rt(180, y, 8, units), _rt(260, y, 8, paid)]
    # `Hours` is set right on 180 by its regular width; bold prints wider,
    # so it starts on `40.00`'s left edge and ends past it
    _perc, _ld, cells = build(tmp_path, it)
    al = {c["text"]: c["align"] for c in cells}
    assert al["40.00"] == al["7.50"] == al["12.25"] == "right"


# ── D-d ──────────────────────────────────────────────────────────────────────

def test_colon_label_leaves_with_its_sentence_value(tmp_path):
    it = [("t", 40, 760, 16, "Field service report", "B"),
          ("t", 40, 720, 9, "Job number", "R"), ("t", 160, 720, 9, "FS-2210", "R"),
          ("t", 40, 704, 9, "Visit date", "R"), ("t", 160, 704, 9, "05/06/2026", "R"),
          ("t", 40, 660, 9, "Access notes: gate code changes monthly. Call the site office first.", "R")]
    lay = _regular(tmp_path, it)
    texts = [c["text"] for cells in lay["pages"] for c in cells]
    assert "Access notes:" not in texts
    assert not any(t.startswith("gate code") for t in texts)
    assert any(e["text"].startswith("Access notes: gate code changes monthly")
               for e in lay["excluded"])
    # guard: a label with a short value stays
    assert "Job number" in texts and "FS-2210" in texts


# ── D-e ──────────────────────────────────────────────────────────────────────

def test_regular_column_fits_capitals_without_shrinking(tmp_path):
    import openpyxl
    import perception as P
    import structure_engine as S
    from app.services.excel_organized import write_layout
    it = [("t", 40, 760, 12, "COLDWATER CREDIT UNION", "M")]
    for x, h in ((40, "DATE"), (120, "DETAILS"), (380, "AMOUNT"), (470, "BALANCE")):
        it.append(("t", x, 720, 9, h, "M"))
    for k, (d, det, amt, bal) in enumerate((("02FEB26", "POS 7781 HARDWARE DEPOT WW", "63.10", "940.12"),
                                            ("05FEB26", "ATM CASH", "40.00", "900.12"),
                                            ("09FEB26", "DD WATER BOARD", "28.40", "871.72"))):
        y = 704 - 14 * k
        it += [("t", 40, y, 9, d, "M"), ("t", 120, y, 9, det, "M"),
               ("t", 380, y, 9, amt, "M"), ("t", 470, y, 9, bal, "M")]
    pdf = make_pdf(tmp_path / "s.pdf", it)
    with contextlib.redirect_stdout(io.StringIO()):
        lay = S.layout_document(P.read_document(pdf, ocr=False))
    wb = openpyxl.Workbook()
    write_layout(wb.active, lay, filename="s.pdf")
    shrunk = [c.coordinate for row in wb.active.iter_rows() for c in row
              if c.value is not None and c.alignment is not None and c.alignment.shrink_to_fit]
    assert shrunk == []


# ── D-b narrowed (V2 check: shared-box cells as free text moved columns on
# 40 of the 140, fidelity 530 -> 539): only a FIGURE column on one right
# edge in the box is taken out of its box alignment ──────────────────────────

def _cell(text, x0, x1, line, box, top):
    return {"text": text, "x0": x0, "x1": x1, "line": line, "page": 1,
            "box": box, "size": 10.0, "top": top, "bottom": top + 10}


def _aligned(cells):
    from engine import as_printed as AP
    AP._alignments(cells)
    return [c["align"] for c in cells]


def test_shared_box_figure_column_is_right():
    box = {"x0": 0.0, "x1": 400.0, "top": 90.0, "bottom": 130.0}
    cells = [_cell("Basic pay", 10, 60, 1, box, 100), _cell("80.00", 150, 180, 1, box, 100),
             _cell("Overtime", 10, 55, 2, box, 112), _cell("6.50", 155, 180, 2, box, 112)]
    assert _aligned(cells)[1] == "right" and _aligned(cells)[3] == "right"


def test_shared_box_text_keeps_box_alignment():
    from engine import as_printed as AP
    box = {"x0": 0.0, "x1": 400.0, "top": 90.0, "bottom": 130.0}
    cells = [_cell("From", 150, 180, 1, box, 100), _cell("To", 300, 315, 1, box, 100),
             _cell("Date", 150, 180, 2, box, 112), _cell("Place", 300, 330, 2, box, 112)]
    want = [AP._align_in_box(c, box) for c in cells]
    assert _aligned(cells) == want


def test_shared_box_lone_figure_and_digit_groups_keep_box_alignment():
    from engine import as_printed as AP
    box = {"x0": 0.0, "x1": 400.0, "top": 90.0, "bottom": 130.0}
    # one figure with no figure on its right edge on another line; a card
    # number in digit groups is not one figure
    cells = [_cell("Total", 10, 40, 1, box, 100), _cell("12.00", 150, 180, 1, box, 100),
             _cell("Card", 10, 35, 2, box, 112), _cell("0000 9999", 120, 180, 2, box, 112)]
    want = [AP._align_in_box(c, box) for c in cells]
    got = _aligned(cells)
    assert got[1] == want[1] and got[3] == want[3]
