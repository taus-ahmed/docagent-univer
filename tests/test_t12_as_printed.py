"""RUN T12: As Printed - borders as printed (A9), the Regular borders option
(A10) and the layout rules of T12. Synthetic pages only (not the corpus),
at least three per rule."""
from __future__ import annotations

from pathlib import Path

import pytest

from tests.harness import bootstrap as bs

bs.bootstrap()

FONTS = {"R": "Helvetica", "B": "Helvetica-Bold", "M": "Courier"}


def make_pdf(path, items, w=612.0, h=792.0):
    """items: ("t", x, y, size, text, font), ("l", x1, y1, x2, y2, width),
    ("b", x, y, w, h) a stroked box, ("r", x, y, w, h) a stroked ROUNDED
    box (Bezier corners), ("f", x, y, w, h, (r, g, b)) a filled box,
    ("raw", ops) operators written as given."""
    from pypdf import PdfWriter
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
    writer = PdfWriter()
    fonts = {k: writer._add_object(DictionaryObject({
        NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"),
        NameObject("/BaseFont"): NameObject("/" + base),
        NameObject("/Encoding"): NameObject("/WinAnsiEncoding")})) for k, base in FONTS.items()}
    ops = []
    for it in items:
        if it[0] == "t":
            x, y, size, text, font = it[1:6]
            esc = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
            ops.append(f"BT /F{font} {size} Tf 1 0 0 1 {x} {y} Tm ({esc}) Tj ET")
        elif it[0] == "l":
            ops.append(f"{it[5]} w {it[1]} {it[2]} m {it[3]} {it[4]} l S")
        elif it[0] == "b":
            ops.append(f"0.8 w {it[1]} {it[2]} {it[3]} {it[4]} re S")
        elif it[0] == "f":
            r, g, b = it[5]
            ops.append(f"{r} {g} {b} rg {it[1]} {it[2]} {it[3]} {it[4]} re f 0 0 0 rg")
        elif it[0] == "raw":          # RUN T13: content-stream operators as given
            ops.append(it[1])
        elif it[0] == "r":
            x, y, ww, hh = it[1:5]
            k = 4.0
            ops.append(
                f"0.5 w {x + k} {y} m {x + ww - k} {y} l {x + ww} {y} {x + ww} {y} {x + ww} {y + k} c "
                f"{x + ww} {y + hh - k} l {x + ww} {y + hh} {x + ww} {y + hh} {x + ww - k} {y + hh} c "
                f"{x + k} {y + hh} l {x} {y + hh} {x} {y + hh} {x} {y + hh - k} c "
                f"{x} {y + k} l {x} {y} {x} {y} {x + k} {y} c S")
    page = writer.add_blank_page(w, h)
    page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): DictionaryObject(
        {NameObject(f"/F{k}"): v for k, v in fonts.items()})})
    s = DecodedStreamObject()
    s.set_data("\n".join(ops).encode("cp1252", "replace"))
    page[NameObject("/Contents")] = writer._add_object(s)
    with open(path, "wb") as fh:
        writer.write(fh)
    return Path(path)


def build(tmp_path, items, name="p"):
    import as_printed as AP
    import perception as P
    pdf = make_pdf(tmp_path / f"{name}.pdf", items)
    perc = P.read_document(pdf, ocr=False)
    ld = AP.build(perc, name)
    cells = [c for b in ld["sheets"][0]["blocks"] for c in b["cells"]]
    return perc, ld, cells


def workbook(ld):
    import openpyxl
    from app.services.excel_as_printed import write_as_printed
    wb = openpyxl.Workbook()
    write_as_printed(wb.active, ld)
    return wb.active


def border_counts(perc, ld):
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
    import border_check as BC
    return BC.check(perc, ld, workbook(ld))


def cell(cells, text):
    hit = [c for c in cells if c["text"] == text]
    assert hit, (text, [c["text"] for c in cells])
    return hit[0]


# A9 - borders as printed -----------------------------------------------------

@pytest.mark.parametrize("n", [2, 3, 4])
def test_a_row_of_rounded_cards_is_separate_boxes_with_spacers(tmp_path, n):
    items = [("t", 40, 760, 14, "Statement", "B")]
    for k in range(n):
        x = 40 + 120 * k
        items += [("r", x, 600, 100, 40), ("t", x + 8, 626, 8, f"Label {k}", "R"),
                  ("t", x + 8, 610, 10, f"{k + 1},000.00", "B")]
    perc, ld, cells = build(tmp_path, items)
    st = perc["pages"][0]["strokes"]
    assert len(st["outlines"]) == n                      # rounded = plain boxes
    r = border_counts(perc, ld)
    assert r["missing"] == 0 and r["extra"] == 0, r
    spans = []
    for k in range(n):
        lab, val = cell(cells, f"Label {k}"), cell(cells, f"{k + 1},000.00")
        assert val["row"] == lab["row"] + 1               # label over value, 2 rows
        spans.append((lab["col"], lab["col"] + lab["colspan"]))
    for a, b in zip(spans, spans[1:]):
        # RUN T15 (L1): the gutter between two cards is no column of its
        # own (no spacer / empty columns) - the cards never share a column
        assert a[1] <= b[0]


@pytest.mark.parametrize("rows", [3, 5, 8])
def test_a_table_with_only_horizontal_rules_gets_only_horizontal_borders(tmp_path, rows):
    items = [("t", 60, 700, 9, "Date", "B"), ("t", 200, 700, 9, "Description", "B"),
             ("t", 420, 700, 9, "Amount", "B"), ("l", 55, 696, 480, 696, 1.5)]
    for k in range(rows):
        y = 684 - 14 * k
        items += [("t", 60, y, 9, f"07/{k + 1:02d}", "R"), ("t", 200, y, 9, f"Item {k}", "R"),
                  ("t", 440, y, 9, f"{10 + k}.00", "R"), ("l", 55, y - 4, 480, y - 4, 0.5)]
    perc, ld, _cells = build(tmp_path, items)
    bs_ = ld["sheets"][0]["borders"]
    assert bs_ and all(b["kind"] == "h" for b in bs_)
    heavy = [b for b in bs_ if b["style"] == "medium"]
    assert len(heavy) == 1                                # the heading rule keeps its weight
    r = border_counts(perc, ld)
    assert r["missing"] == 0 and r["extra"] == 0, r


@pytest.mark.parametrize("ncol", [2, 3, 4])
def test_a_grid_table_gets_its_grid(tmp_path, ncol):
    items = []
    for r in range(3):
        for k in range(ncol):
            x, y = 60 + 110 * k, 640 - 20 * r
            items += [("b", x, y, 110, 20), ("t", x + 4, y + 6, 9, f"R{r}C{k}", "R")]
    perc, ld, _cells = build(tmp_path, items)
    kinds = {b["kind"] for b in ld["sheets"][0]["borders"]}
    assert kinds == {"h", "v"}
    r = border_counts(perc, ld)
    assert r["missing"] == 0 and r["extra"] == 0, r


@pytest.mark.parametrize("w", [0.5, 1.2, 2.5])
def test_line_weight_follows_the_drawn_width(tmp_path, w):
    perc, ld, _cells = build(tmp_path, [("t", 60, 704, 9, "Total", "B"),
                                        ("t", 300, 704, 9, "45.00", "R"),
                                        ("l", 55, 700, 340, 700, w)])
    want = "thin" if w < 1 else "medium" if w < 2 else "thick"
    assert [b["style"] for b in ld["sheets"][0]["borders"]] == [want]


# A10 - Regular borders option ----------------------------------------------

def _regular(tmp_path, items, on, monkeypatch):
    import openpyxl
    import perception as P
    import structure_engine as S
    from app.services import excel_organized as EO
    monkeypatch.setattr(EO, "regular_table_borders", lambda: on)
    pdf = make_pdf(tmp_path / f"reg{int(on)}.pdf", items)
    lay = S.layout_document(P.read_document(pdf, ocr=False))
    wb = openpyxl.Workbook()
    EO.write_layout(wb.active, lay)
    ws = wb.active
    vals = {(c.row, c.column): c.value for row in ws.iter_rows() for c in row if c.value is not None}
    borders = sum(1 for row in ws.iter_rows() for c in row
                  if c.border is not None and any(getattr(c.border, s).style
                                                   for s in ("left", "right", "top", "bottom")))
    return vals, borders


@pytest.mark.parametrize("rows", [3, 4, 6])
def test_regular_table_borders_only_when_on_and_values_unchanged(tmp_path, monkeypatch, rows):
    items = [("t", 60, 740, 9, "Account number", "R"), ("t", 160, 740, 9, "7301558842", "R"),
             ("t", 60, 700, 9, "Date", "B"), ("t", 200, 700, 9, "Description", "B"),
             ("t", 420, 700, 9, "Amount", "B")]
    for k in range(rows):
        y = 684 - 14 * k
        items += [("t", 60, y, 9, f"07/{k + 1:02d}/2026", "R"), ("t", 200, y, 9, f"Deposit {k}", "R"),
                  ("t", 430, y, 9, f"{100 + k}.00", "R")]
    v_off, b_off = _regular(tmp_path, items, False, monkeypatch)
    v_on, b_on = _regular(tmp_path, items, True, monkeypatch)
    assert v_off == v_on                                  # value identity
    assert b_off == 0 and b_on > 0


# T12 layout rules -----------------------------------------------------------

@pytest.mark.parametrize("y0", [700, 500, 300])
def test_touching_glyphs_of_one_size_join_across_bands(tmp_path, y0):
    # `202` and a `6` drawn 3 pt lower, small text between the baselines
    _p, _ld, cells = build(tmp_path, [("t", 100, y0, 19, "202", "B"),
                                      ("t", 100 + 3 * 0.556 * 19, y0 - 3, 19, "6", "B"),
                                      ("t", 102, y0 - 2, 5, "OMB No. 1545", "R"),
                                      ("t", 40, y0 + 40, 9, "Title", "B")])
    assert any(c["text"].startswith("2026") or c["text"] == "2026" for c in cells), \
        [c["text"] for c in cells]


@pytest.mark.parametrize("font,family", [("M", "mono"), ("R", "sans"), ("B", "sans")])
def test_fixed_pitch_page_font_stays_fixed_pitch(tmp_path, font, family):
    _p, ld, cells = build(tmp_path, [("t", 60, 700, 9, "INVOICE", font)])
    assert cell(cells, "INVOICE")["font"] == family
    ws = workbook(ld)
    hit = [x for row in ws.iter_rows() for x in row if x.value == "INVOICE"][0]
    assert (hit.font.name == "Courier New") == (family == "mono")


@pytest.mark.parametrize("n", [8, 10, 12])
def test_a_side_column_of_sentences_behind_a_drawn_line_is_a_paragraph(tmp_path, n):
    items = [("l", 430, 760, 430, 380, 0.5), ("t", 40, 760, 12, "Form 1098", "B")]
    for k in range(10):
        items += [("t", 40 + 190 * (k % 2), 740 - 30 * (k // 2), 8,
                   f"{k + 1} Mortgage interest box label", "R"),
                  ("t", 100 + 190 * (k % 2), 728 - 30 * (k // 2), 9, f"{100 * (k + 1)}.00", "R")]
    words = ("the information in these boxes is important tax information and is being "
             "furnished to the agency if you are required to file a return").split()
    for k in range(n):
        items.append(("t", 440, 747 - 11 * k, 7, " ".join(words[(2 * k) % 20:(2 * k) % 20 + 4]), "R"))
    items.append(("t", 440, 747 - 11 * n, 7, "item.", "R"))
    perc, _ld, cells = build(tmp_path, items)
    assert perc["pages"][0]["side_split"]
    assert not any(c["x0"] >= 435 for c in cells), [c["text"] for c in cells if c["x0"] >= 435]


@pytest.mark.parametrize("label", ["3 Social security wages", "12a See instructions", "7 Allocated tips"])
def test_a_box_number_and_its_label_are_one_cell(tmp_path, label):
    num, rest = label.split(" ", 1)
    _p, _ld, cells = build(tmp_path, [("b", 50, 680, 180, 30),
                                      ("t", 53, 700, 6, num, "R"),
                                      ("t", 53 + 6 * 0.556 * len(num) + 6, 700, 6, rest, "B"),
                                      ("t", 150, 684, 9, "48736.35", "B")])
    assert cell(cells, label)


@pytest.mark.parametrize("pairs", [2, 3, 4])
def test_every_cell_lies_inside_the_grid(tmp_path, pairs):
    # label/value pills beside each other over a long table column: the
    # solver's conflict pass gives each pill its own columns
    items = []
    for k in range(pairs):
        x = 40 + 95 * k
        items += [("t", x, 720, 8, "Opening", "B"), ("t", x + 40, 720, 8, f"${k + 4},312.88", "B")]
    for k in range(4):
        items += [("t", 48, 690 - 20 * k, 9, f"Card payment {k}", "R"),
                  ("t", 520, 690 - 20 * k, 9, f"-{k + 4}.60", "R")]
    _p, ld, cells = build(tmp_path, items)
    ncol = len(ld["sheets"][0]["col_widths"])
    assert all(c["col"] + c["colspan"] <= ncol for c in cells)
    for c in cells:
        if c["text"].startswith("$"):
            lab = [o for o in cells if o["row"] == c["row"] and o["text"] == "Opening"
                   and o["col"] < c["col"]]
            assert lab and max(o["col"] + o["colspan"] for o in lab) <= c["col"]


# T12 A8 general causes ---------------------------------------------------------

@pytest.mark.parametrize("dx", [120, 160, 200])
def test_a_heading_inside_a_framed_table_keeps_its_own_column(tmp_path, dx):
    # a table in a drawn frame: the frame's left edge is the first column's,
    # not the edge of a heading printed further right
    items = [("b", 40, 560, 500, 120), ("t", 50 + dx, 660, 9, "Annual", "B"),
             ("t", 50, 646, 9, "Date", "B"), ("t", 50 + dx, 646, 9, "Rate", "B")]
    for k in range(3):
        items += [("t", 50, 630 - 14 * k, 9, f"07/0{k + 1}/2019", "R"),
                  ("t", 50 + dx, 630 - 14 * k, 9, "18.00000%", "R")]
    _p, _ld, cells = build(tmp_path, items)
    ann, date = cell(cells, "Annual"), cell(cells, "Date")
    assert ann["col"] > date["col"]
    assert all(c["col"] == ann["col"] for c in cells if c["text"] == "18.00000%")


@pytest.mark.parametrize("n", [2, 3, 5])
def test_list_markers_on_their_heading_left_edge_are_left_aligned(tmp_path, n):
    items = [("t", 320, 700, 8, "INTEREST CHARGE may be determined as follows:", "R")]
    for k in range(n):
        items += [("t", 320, 688 - 12 * k, 8, f"{k + 1}.", "R"),
                  ("t", 338, 688 - 12 * k, 8, f"Step number {k + 1} of the method", "R")]
    _p, _ld, cells = build(tmp_path, items)
    assert cell(cells, "1.")["align"] == "left"


@pytest.mark.parametrize("gap", [140, 180, 220])
def test_cells_sharing_a_box_on_one_line_are_aligned_as_free_text(tmp_path, gap):
    items = [("b", 38, 600, 360 + gap, 50)]
    for k, (lab, val) in enumerate([("Period (From)", "08/01/2020"), ("Period (To)", "08/31/2020")]):
        x = 48 + gap * k
        items += [("t", x, 632, 9, lab, "B"), ("t", x, 614, 9, val, "R")]
    _p, _ld, cells = build(tmp_path, items)
    assert cell(cells, "08/31/2020")["align"] == "left"


@pytest.mark.parametrize("pad", [0.5, 1.0, 2.0])
def test_a_label_ending_just_inside_a_right_aligned_column_stays_in_its_own(tmp_path, pad):
    items = [("t", 36, 700, 8, "INVOICE", "B"), ("t", 95, 700, 8, "P.O.", "B"),
             ("t", 162, 700, 8, "INV DATE", "B"), ("t", 300, 700, 8, "AMOUNT", "B")]
    for k in range(4):
        y = 686 - 24 * k
        items += [("t", 36, y, 8, f"00{k}5", "R"), ("t", 120, y, 8, f"{k}471", "R"),
                  ("t", 162, y, 8, f"06/2{k}/2026", "R"), ("t", 310, y, 8, f"{k + 1}5.00", "R")]
        # `CHECK DATE:` set 46.4 pt wide (Helvetica 6.9 pt), its right
        # edge `pad` pt past the P.O. column's start
        items += [("t", 95 + pad - 46.4, y - 12, 6.9, "CHECK DATE:", "R"),
                  ("t", 103, y - 12, 8, f"06/2{k + 4}/2026", "R")]
    _p, _ld, cells = build(tmp_path, items)
    po = cell(cells, "P.O.")
    for c in cells:
        if c["text"].startswith("06/24"):
            assert c["col"] <= po["col"] + po["colspan"] - 1, (c, po)


@pytest.mark.parametrize("late", [300, 400, 500])
def test_an_unsolvable_conflict_does_not_stop_the_solve(late):
    import grid_solver as GS
    cells = [
        # row 0: two cells closer than the smallest column - cannot be solved
        {"row": 0, "x0": 100, "x1": 103, "left": 100, "align": "left"},
        {"row": 0, "x0": 104, "x1": 107, "left": 104, "align": "left"},
        # row 1: two dates at the right edge - solvable with one more line
        {"row": 1, "x0": 50, "x1": 90, "left": 50, "align": "left"},
        {"row": 1, "x0": late, "x1": late + 40, "left": late, "align": "left"},
        {"row": 1, "x0": late + 45, "x1": late + 85, "left": late + 45, "align": "left"},
        {"row": 2, "x0": 50, "x1": 90, "left": 50, "align": "left"},
        {"row": 2, "x0": late, "x1": late + 85, "right": late + 85, "align": "right"},
    ]
    lines, spans = GS.solve(cells, tol=5, micro=9, fixed=[], snap=10, min_support=3)
    n = len(lines) - 1
    assert all(s + w <= n for s, w in spans[2:]), (lines, spans)


@pytest.mark.parametrize("col", [(1, 1, 1), (0.2, 0.2, 0.8), (0.9, 0.1, 0.1)])
def test_a_callout_number_in_another_colour_is_not_a_box_number(tmp_path, col):
    import as_printed as AP
    num = {"text": "1", "x0": 50, "x1": 54, "size": 8, "color": list(col)}
    lab = {"text": "Your", "x0": 60, "x1": 75, "size": 6, "color": [0, 0, 0]}
    box = {"x0": 40, "x1": 200, "top": 0, "bottom": 50}
    assert not AP._box_number_label([num], lab, box, box)
    assert AP._box_number_label([dict(num, color=[0, 0, 0])], lab, box, box)
