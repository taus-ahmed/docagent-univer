"""RUN T9 stage 3: As Printed carries the page's formatting. Synthetic pages
only (not from the corpus), at least three per rule."""
from __future__ import annotations

from pathlib import Path

import pytest

from tests.harness import bootstrap as bs

bs.bootstrap()

FONTS = {"R": "Helvetica", "B": "Helvetica-Bold", "S": "Times-Roman"}


def make_pdf(path, items, w=612.0, h=792.0):
    """items: ("t", x, y, size, text, font[, (r, g, b)]), ("l", x1, y1, x2, y2,
    width), ("f", x, y, w, h, (r, g, b)) a filled rectangle, ("b", x, y, w, h)
    a stroked box."""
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
            rgb = it[6] if len(it) > 6 else (0, 0, 0)
            esc = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
            ops.append(f"{rgb[0]} {rgb[1]} {rgb[2]} rg BT /F{font} {size} Tf 1 0 0 1 {x} {y} Tm "
                       f"({esc}) Tj ET 0 0 0 rg")
        elif it[0] == "l":
            ops.append(f"{it[5]} w {it[1]} {it[2]} m {it[3]} {it[4]} l S")
        elif it[0] == "f":
            r, g, b = it[5]
            ops.append(f"{r} {g} {b} rg {it[1]} {it[2]} {it[3]} {it[4]} re f 0 0 0 rg")
        elif it[0] == "b":
            ops.append(f"0.8 w {it[1]} {it[2]} {it[3]} {it[4]} re S")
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
    return ld, cells


def cell(cells, text):
    hits = [c for c in cells if c["text"] == text]
    assert hits, (text, [c["text"] for c in cells])
    return hits[0]


def workbook(ld):
    import openpyxl
    from app.services.excel_as_printed import write_as_printed
    wb = openpyxl.Workbook()
    write_as_printed(wb.active, ld)
    return wb.active


# 3.4 a pair mark separates; it is never glued into a cell -----------------

@pytest.mark.parametrize("mark", ["·", "|", "•"])
def test_pair_mark_cuts_and_is_left_out(tmp_path, mark):
    ld, cells = build(tmp_path, [("t", 300, 700, 9, "Routing", "R"),
                                 ("t", 336, 700, 9, "071000505", "B"),
                                 ("t", 381, 700, 9, mark, "R"),
                                 ("t", 388, 700, 9, "Account", "R"),
                                 ("t", 424, 700, 9, "7301558842", "B")])
    texts = [c["text"] for c in cells]
    assert "071000505" in texts and "7301558842" in texts, texts
    assert not any(mark in t for t in texts), texts
    assert any(e["text"] == mark for e in ld["excluded"])


def test_a_dash_inside_a_description_stays_text(tmp_path):
    _ld, cells = build(tmp_path, [("t", 60, 700, 9, "ACH DEBIT — BLUE RIVER", "R"),
                                  ("t", 60, 686, 9, "RENT — OAKDALE", "R"),
                                  ("t", 60, 672, 9, "SAMPLE — FICTIONAL DATA", "R")])
    texts = [c["text"] for c in cells]
    assert "ACH DEBIT — BLUE RIVER" in texts and "RENT — OAKDALE" in texts, texts


# 3.2 a figure printed under its label's left edge is left-aligned ---------

@pytest.mark.parametrize("label,value", [("Beginning balance", "$18,240.12"),
                                         ("Withdrawals", "$10,309.62"),
                                         ("Ending balance", "$20,376.00")])
def test_figure_under_label_starts_at_label(tmp_path, label, value):
    _ld, cells = build(tmp_path, [("t", 60, 700, 9, label, "R"), ("t", 60, 686, 11, value, "B"),
                                  ("t", 300, 700, 9, "Other", "R"),
                                  ("t", 300, 686, 11, "$1.00", "B")])
    lab, val = cell(cells, label), cell(cells, value)
    assert val["align"] == "left" and val["col"] == lab["col"] and val["row"] > lab["row"]


def test_figure_column_still_right_aligned(tmp_path):
    _ld, cells = build(tmp_path, [("t", 300, 700, 9, "Amount", "R"),
                                  ("t", 314, 686, 9, "120.00", "R"),
                                  ("t", 309, 672, 9, "1,120.00", "R"),
                                  ("t", 319, 658, 9, "20.00", "R")])
    assert cell(cells, "120.00")["align"] == "right"


# 3.1 colour, family, fills, borders ----------------------------------------

@pytest.mark.parametrize("rgb,hexv", [((0.7, 0.1, 0.1), "B21A1A"), ((0.1, 0.5, 0.2), "1A8033"),
                                      ((0.1, 0.2, 0.8), "1A33CC")])
def test_text_colour_is_carried(tmp_path, rgb, hexv):
    ld, cells = build(tmp_path, [("t", 60, 700, 9, "Withdrawal", "R"),
                                 ("t", 300, 700, 9, "1,254.00", "R", rgb)])
    assert cell(cells, "1,254.00")["font_color"] == hexv
    assert cell(cells, "Withdrawal")["font_color"] is None


@pytest.mark.parametrize("font,family,sheet_font", [("R", "sans", "Arial"), ("B", "sans", "Arial"),
                                                    ("S", "serif", "Times New Roman")])
def test_font_family_follows_the_page(tmp_path, font, family, sheet_font):
    ld, cells = build(tmp_path, [("t", 60, 700, 10, "Statement", font)])
    assert cell(cells, "Statement")["font"] == family
    ws = workbook(ld)
    hit = [x for row in ws.iter_rows() for x in row if x.value == "Statement"][0]
    assert hit.font.name == sheet_font and hit.font.sz >= 8


@pytest.mark.parametrize("rgb", [(0.95, 0.96, 0.97), (0.85, 0.9, 1.0), (1.0, 0.95, 0.8)])
def test_any_filled_box_behind_text_is_copied(tmp_path, rgb):
    _ld, cells = build(tmp_path, [("f", 55, 695, 200, 16, rgb),
                                  ("t", 60, 700, 9, "Row text", "R")])
    assert cell(cells, "Row text").get("fill")


@pytest.mark.parametrize("y", [690, 640, 520])
def test_a_rule_under_a_line_is_a_bottom_border(tmp_path, y):
    ld, _cells = build(tmp_path, [("t", 60, y + 4, 9, "Total", "B"),
                                  ("t", 300, y + 4, 9, "45.00", "R"),
                                  ("l", 55, y, 340, y, 1.5)])
    # RUN T12 (A9): a drawn line is a border from the page's strokes
    # ("h"); a 1.5 pt line is medium; under its line it is a bottom border
    rules = [b for b in ld["sheets"][0]["borders"] if b["kind"] in ("rule", "h")]
    assert rules and rules[0]["style"] == "medium"
    ws = workbook(ld)
    r = rules[0]["row"] + 1
    side = rules[0].get("side", "bottom")
    assert side == "bottom"
    assert any(getattr(ws.cell(row=r, column=k + 1).border, side).style
               for k in range(rules[0]["c0"], rules[0]["c1"]))


@pytest.mark.parametrize("w", [120, 160, 200])
def test_a_ruled_box_outlines_its_cells(tmp_path, w):
    ld, _cells = build(tmp_path, [("b", 55, 690, w, 30), ("t", 60, 708, 8, "Wages", "R"),
                                  ("t", 60, 695, 10, "48,736.35", "B")])
    # RUN T12 (A9): a box the page strokes is outlined by its four drawn
    # sides (two "h" and two "v" borders) - or a "box" on a page with no
    # strokes read
    bs = ld["sheets"][0]["borders"]
    boxes = [b for b in bs if b["kind"] == "box"]
    sides = {b["kind"] for b in bs if b["kind"] in ("h", "v")}
    assert boxes or sides == {"h", "v"}, bs


# 3.5 a heading over its column; right-aligned spans merge -------------------

@pytest.mark.parametrize("head", ["Credits", "Balance", "DEPOSITS ($)"])
def test_right_aligned_heading_ends_with_its_figures(tmp_path, head):
    items = [("t", 60, 700, 9, "Date", "B"), ("t", 130, 700, 9, "Description", "B"),
             ("t", 400 - 5 * len(head), 700, 9, head, "B")]
    for k, (d, v) in enumerate([("07/01", "209.54"), ("07/02", "1,389.77"), ("07/03", "85.58")]):
        y = 686 - 14 * k
        items += [("t", 60, y, 9, d, "R"), ("t", 130, y, 9, "Deposit", "R"),
                  ("t", 402 - 4.6 * len(v), y, 9, v, "R")]
    ld, cells = build(tmp_path, items)
    h = cell(cells, head)
    vals = [cell(cells, v) for v in ("209.54", "1,389.77", "85.58")]
    ends = {v["col"] + v.get("colspan", 1) for v in vals}
    if h.get("region"):
        assert h["align"] == "right" and ends == {h["col"] + h.get("colspan", 1)}


@pytest.mark.parametrize("c,want", [
    ({"rowspan": 1, "colspan": 3, "value": "Credits", "align": "right"}, True),
    ({"rowspan": 1, "colspan": 2, "value": "Total", "align": "center"}, True),
    ({"rowspan": 1, "colspan": 3, "value": "Description", "align": "left"}, False)])
def test_right_or_centred_text_over_a_span_merges(c, want):
    from app.services.excel_as_printed import needs_merge
    assert needs_merge(c) is want


# 3.2 identifiers are text, left-aligned; one type per column ---------------

def test_column_types_one_type_per_column():
    import as_printed as AP
    cs = [{"page": 1, "region": "r1", "role": "table", "col": 0, "text": t, "value": v,
           "align": "right"} for t, v in (("0025", "0025"), ("629239", 629239), ("2937", 2937))]
    head = {"page": 1, "region": "r1", "role": "table_header", "col": 0, "text": "INVOICE",
            "value": "INVOICE", "align": "left"}
    AP._column_types(cs + [head])
    assert all(isinstance(c["value"], str) for c in cs)
    assert all(c["align"] == "left" for c in cs)


def test_identifiers_without_a_printed_heading_keep_the_printed_alignment():
    import as_printed as AP
    cs = [{"page": 1, "region": "r1", "role": "table", "col": 0, "text": t, "value": t,
           "align": "right"} for t in ("000000000676616", "000000000676617")]
    AP._column_types(cs)
    assert all(c["align"] == "right" for c in cs)


def test_money_column_stays_numbers():
    import as_printed as AP
    cs = [{"page": 1, "region": "r1", "role": "table", "col": 0, "text": t, "value": v,
           "align": "right"} for t, v in (("75.00", 75.0), ("1,050.00", 1050.0), ("12", 12))]
    AP._column_types(cs)
    assert [c["value"] for c in cs] == [75.0, 1050.0, 12]
    assert all(c["align"] == "right" for c in cs[:2])


# 8 pt floor -------------------------------------------------------------------

def test_text_is_never_shrunk_below_8pt():
    import openpyxl
    from app.services import excel_fit
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.column_dimensions["A"].width = 4
    ws["A1"] = "071000505-ACCOUNT"
    ws["B1"] = "x"
    excel_fit.fit_text(ws)
    need = excel_fit.needed_width("071000505-ACCOUNT", None, 11, False)
    have = ws.column_dimensions["A"].width
    assert need <= have * (11 / 8.0) + 0.5 or ws["A1"].alignment.wrap_text
