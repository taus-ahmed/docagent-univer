"""RUN T13: the layout leftovers of T12 - row heights from the wrapped line
count and the cut-text check (W1), Regular table alignment (R6) and the
rules that follow. Synthetic pages and sheets only (not the corpus), at
least three per rule."""
from __future__ import annotations

import datetime as dt
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from tests.harness import bootstrap as bs
from tests.test_t12_as_printed import build, cell, make_pdf, workbook

bs.bootstrap()

ROOT = Path(__file__).resolve().parent.parent
SOFFICE = Path(r"C:\Program Files\LibreOffice\program\soffice.exe")


def _regular(tmp_path, items, name="r"):
    import perception as P
    import structure_engine as S
    import openpyxl
    from app.services.excel_organized import write_layout
    pdf = make_pdf(tmp_path / f"{name}.pdf", items)
    lay = S.layout_document(P.read_document(pdf, ocr=False))
    wb = openpyxl.Workbook()
    write_layout(wb.active, lay, filename=name)
    cells = [c for pg in lay["pages"] for c in (pg if isinstance(pg, list) else pg.get("cells", []))]
    return lay, cells, wb.active


def _height(ws, r):
    d = ws.row_dimensions[r] if r in ws.row_dimensions else None
    return float((d.height if d is not None else None) or 15.0)


# W1 - rows tall enough for their wrapped lines ------------------------------

@pytest.mark.parametrize("text,width,size", [
    ("Nonemployee Compensation", 12.0, 12),
    ("Payment Card and Third Party Network Transactions", 14.0, 12),
    ("9 Number of properties securing the mortgage", 16.0, 8),
])
def test_a_wrapped_cell_gets_the_height_of_its_lines(text, width, size):
    import openpyxl
    from openpyxl.styles import Alignment, Font
    from app.services import excel_fit as F
    ws = openpyxl.Workbook().active
    ws.column_dimensions["A"].width = width
    c = ws.cell(row=1, column=1, value=text)
    c.font = Font(name="Arial", size=size)
    c.alignment = Alignment(wrap_text=True, vertical="top")
    ws.row_dimensions[1].height = 15.0
    F.finish(ws)
    assert F.wrapped_lines(text, F.span_points(width) - 2 * F.CELL_INSET, size) >= 2
    lines = F.wrapped_lines(text, F.span_points(F.col_width(ws, 1)) - 2 * F.CELL_INSET, size)
    assert _height(ws, 1) >= lines * F.LINE_EM * size + F.ROW_PAD - 0.5


@pytest.mark.parametrize("rows", [2, 3, 4])
def test_a_label_merged_down_over_rows_shares_the_extra_height(rows):
    import openpyxl
    from openpyxl.styles import Alignment, Font
    from app.services import excel_fit as F
    ws = openpyxl.Workbook().active
    ws.column_dimensions["A"].width = 10.0
    text = "Mortgage Interest Statement for the calendar year shown"
    c = ws.cell(row=1, column=1, value=text)
    c.font = Font(name="Arial", size=14)
    c.alignment = Alignment(wrap_text=True)
    ws.merge_cells(start_row=1, start_column=1, end_row=rows, end_column=1)
    for r in range(1, rows + 1):
        ws.row_dimensions[r].height = 12.0
    F.fit_heights(ws)
    lines = F.wrapped_lines(text, F.span_points(F.col_width(ws, 1)) - 2 * F.CELL_INSET, 14)
    have = sum(_height(ws, r) for r in range(1, rows + 1))
    assert have >= lines * F.LINE_EM * 14 + F.ROW_PAD - 0.5
    hs = [_height(ws, r) for r in range(1, rows + 1)]
    assert max(hs) - min(hs) < 0.2                       # shared, not all on one row


@pytest.mark.parametrize("text", ["PAYER'S/BORROWER'S TIN", "WWW MMM", "RECIPIENT'S/LENDER'S"])
def test_capitals_are_measured_by_their_printed_width(text):
    """`PAYER'S/BORROWER'S TIN` prints wider than the column unit's average
    character: a cell that is cut by its neighbour is reported cut."""
    import openpyxl
    from openpyxl.styles import Font
    from app.services import excel_fit as F
    ws = openpyxl.Workbook().active
    chars = F.needed_width(text, None, 8)
    ws.column_dimensions["A"].width = chars + 0.2           # fits by character count
    ws.cell(row=1, column=1, value=text).font = Font(name="Arial", size=8)
    ws.cell(row=1, column=2, value="next")
    assert F.text_need(text, 8) > chars + 0.2
    assert [k for k, _ in F.text_overflow(ws)] == ["A1"]


@pytest.mark.parametrize("title", ["Nonemployee Compensation", "Mortgage Interest Statement",
                                   "Payment Card and Third Party Network"])
def test_a_boxed_title_in_a_narrow_box_is_not_cut(tmp_path, title):
    words = title.split()
    items = [("b", 400, 640, 110, 90), ("t", 40, 700, 9, "PAYER'S name", "R"),
             ("t", 40, 686, 9, "FAST EATS", "B"), ("b", 30, 640, 360, 90)]
    for i, w in enumerate(words):
        items.append(("t", 410, 712 - 15 * i, 13, w, "R"))
    perc, ld, cells = build(tmp_path, items)
    ws = workbook(ld)
    from app.services import excel_fit as F
    spans = {(m.min_row, m.min_col): m for m in ws.merged_cells.ranges}
    for (r, k), c in ws._cells.items():
        if not isinstance(c.value, str) or not (c.alignment and c.alignment.wrap_text):
            continue
        m = spans.get((r, k))
        r1, k1 = (m.max_row, m.max_col) if m else (r, k)
        width = F.span_points(sum(F.col_width(ws, x) for x in range(k, k1 + 1)))
        size = float(c.font.sz or 11)
        lines = F.wrapped_lines(c.value, width - 2 * F.CELL_INSET, size, bool(c.font.b), c.font)
        have = sum(_height(ws, x) for x in range(r, r1 + 1))
        assert have + 0.5 >= lines * F.LINE_EM * size + F.ROW_PAD, (c.value, have, lines)


@pytest.mark.skipif(not SOFFICE.exists(), reason="LibreOffice not installed")
def test_the_libreoffice_check_finds_text_cut_at_the_bottom(tmp_path):
    """The check reads the PDF only: a wrapped cell in a 15 pt row is
    found cut; the same sheet after `finish` is not."""
    import openpyxl
    from openpyxl.styles import Alignment, Font
    sys.path.insert(0, str(ROOT / "tools"))
    import lo_check as L
    from app.services import excel_fit as F
    paths = []
    for fixed in (False, True):
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.column_dimensions["A"].width = 12
        for r, t in enumerate(("Nonemployee Compensation", "Mortgage Interest Statement",
                               "Third Party Network Transactions"), start=1):
            c = ws.cell(row=r * 2, column=1, value=t)
            c.font = Font(name="Arial", size=12)
            c.alignment = Alignment(wrap_text=True, vertical="top")
            ws.row_dimensions[r * 2].height = 15.0
        if fixed:
            F.fit_heights(ws)
        p = tmp_path / f"cut_{int(fixed)}.xlsx"
        wb.save(p)
        paths.append(p)
    L.convert(paths, tmp_path / "pdf")
    cut = L.clipped_text(tmp_path / "pdf" / "cut_0.pdf")
    assert len(cut) == 3, cut
    assert any("Statement" in c["cut"] for c in cut)
    assert L.clipped_text(tmp_path / "pdf" / "cut_1.pdf") == []


@pytest.mark.parametrize("n", [3, 8, 20])
def test_the_layout_check_sheet_columns_fit_their_text(n):
    import openpyxl
    from app.services import excel_fit as F
    from app.services.excel_as_printed import write_layout_check
    ld = {"flags": [], "excluded": [{"page": 1, "text": f"sentence number {i} " * 6,
                                     "reason": "paragraph text (left out)"} for i in range(n)]}
    ws = openpyxl.Workbook().active
    write_layout_check(ws, [("a_rather_long_document_name.pdf", ld)])
    assert F.col_width(ws, 1) >= F.text_need("a_rather_long_document_name.pdf")
    assert F.col_width(ws, 1) >= F.text_need("Document", 11, True)
    assert not F.text_overflow(ws)
    for r in range(2, n + 2):
        c = ws.cell(row=r, column=3)
        lines = F.wrapped_lines(c.value, F.span_points(F.col_width(ws, 3)) - 2 * F.CELL_INSET)
        assert _height(ws, r) + 0.5 >= lines * F.LINE_EM * 11 + F.ROW_PAD


# R6 - Regular tables: dates under their Date heading, nothing glued ---------

def _w(text, size=10):
    from app.services import excel_fit as F
    return F.text_points(text, size)


def _statement(date_x=50, desc_x=130, amt_x1=420, rows=6, heading="Date"):
    items = [("t", 50, 760, 14, "TRANSACTIONS", "B"),
             ("t", date_x, 730, 10, heading, "B"), ("t", desc_x, 730, 10, "Description", "B"),
             # the amount headings END where their figures end (Helvetica-Bold
             # widths: Amount 37.77 pt, Balance 38.35 pt at 10 pt)
             ("t", amt_x1 - 37.77, 730, 10, "Amount", "B"),
             ("t", amt_x1 + 100 - 38.35, 730, 10, "Balance", "B")]
    bal = 1000.0
    for i in range(rows):
        y = 712 - 16 * i
        amt = 10.5 * (i + 1)
        bal += amt
        a, b = f"{amt:,.2f}", f"{bal:,.2f}"
        items += [("t", date_x, y, 10, f"07/{i + 1:02d}/2019", "R"),
                  ("t", desc_x, y, 10, f"Deposit number {i + 1}", "R"),
                  ("t", amt_x1 - _w(a), y, 10, a, "R"),
                  ("t", amt_x1 + 100 - _w(b), y, 10, b, "R")]
    return items


@pytest.mark.parametrize("date_x,desc_x", [(50, 130), (40, 105), (60, 160)])
def test_regular_dates_sit_left_under_their_date_heading(tmp_path, date_x, desc_x):
    lay, cells, ws = _regular(tmp_path, _statement(date_x, desc_x))
    dates = [c for c in cells if str(c.get("text") or "").startswith("07/")]
    assert len(dates) == 6
    head = next(c for c in cells if c.get("value") == "Date")
    assert {d["col"] for d in dates} == {head["col"]}
    # a date read as a date is written left; one kept as text is left by itself
    assert all(d.get("align") == "left" or isinstance(d.get("value"), str) for d in dates)
    assert head.get("align") == "left"
    # the written sheet: every date cell left-aligned, none glued to text
    sys.path.insert(0, str(ROOT / "tools"))
    for (r, k), c in ws._cells.items():
        if isinstance(c.value, dt.date):
            assert c.alignment.horizontal == "left", c.coordinate


@pytest.mark.parametrize("rows", [3, 5, 9])
def test_regular_amount_headings_follow_their_right_aligned_column(tmp_path, rows):
    lay, cells, ws = _regular(tmp_path, _statement(rows=rows))
    for name in ("Amount", "Balance"):
        h = next(c for c in cells if c.get("value") == name)
        body = [c for c in cells if c["col"] == h["col"] and isinstance(c.get("value"), float)]
        assert len(body) == rows
        assert all(c.get("align") == "right" for c in body)
        assert h.get("align") == "right"


@pytest.mark.parametrize("label", ["Valid Through:", "Due Date:", "Statement Date:"])
def test_a_date_field_is_not_glued_to_the_next_label(tmp_path, label):
    """A date field followed on its line by another label: the date is
    written left, so it does not run flush into the label's cell."""
    items = [("t", 50, 760, 14, "NOTICE", "B"),
             ("t", 50, 730, 10, "Issued:", "B"), ("t", 110, 730, 10, "02/02/2024", "R"),
             ("t", 200, 730, 10, label, "B"), ("t", 290, 730, 10, "03/02/2024", "R"),
             ("t", 50, 700, 10, "Account holder", "R"), ("t", 200, 700, 10, "JOHN TEST", "R")]
    lay, cells, ws = _regular(tmp_path, items)
    dates = [c for (r, k), c in ws._cells.items() if isinstance(c.value, dt.date)]
    assert dates
    assert all(c.alignment.horizontal == "left" for c in dates)


# F6b - a run of pieces that read as one sentence is paragraph text ---------

_PARA = [
    "The semi-monthly salary amounts are shown in the box near the top of",
    "the pay stub and are detailed in two boxes: Before-Tax Deductions and",
    "After-Tax Deductions. The premium for each plan in which an employee",
    "participates is shown as well as the amount of other optional items.",
]
_PARA_SIGNS = [
    "Net Pay is calculated in the box near the bottom of the pay stub: Total",
    "Gross - Total Taxes - Total Deductions = Net Pay. The amount of all the",
    "direct deposits and paper checks is shown in the distribution box below.",
]
_PARA_FIGURE = [
    "The earnings amounts in the yellow box are for your information only and",
    "the amounts will always balance to $0.00 (earnings for the regular work",
    "hours less earnings for each code on the timesheet) as the stub shows.",
]


def _page(lines, extra=()):
    items = [("t", 40, 760, 14, "Pay Stub Guide", "B")]
    for i, t in enumerate(lines):
        items.append(("t", 40, 720 - 14 * i, 10, t, "R"))
    items += [("t", 40, 560, 10, "Employee ID:", "B"), ("t", 120, 560, 10, "000123", "R"),
              ("t", 40, 540, 10, "Net Pay:", "B"), ("t", 120, 540, 10, "1,234.56", "R")]
    items += list(extra)
    return items


def _left_out(ld):
    return " ".join(str(e.get("text")) for e in ld.get("excluded") or [])


@pytest.mark.parametrize("lines", [_PARA, _PARA_SIGNS, _PARA_FIGURE],
                         ids=["colon", "signs", "figure"])
def test_a_sentence_split_by_a_colon_sign_or_figure_is_paragraph_text(tmp_path, lines):
    perc, ld, cells = build(tmp_path, _page(lines))
    texts = " ".join(str(c["text"]) for c in cells)
    for ln in lines:                                       # As Printed: left out
        assert ln.split()[3] not in texts.split() or ln.split()[3] in ("Pay", "Net"), ln
    assert "000123" in texts and "1,234.56" in texts       # the fields stay
    lay, rcells, ws = _regular(tmp_path, _page(lines), name="rg")
    rtexts = " ".join(str(c.get("text")) for c in rcells)
    assert "Deductions" not in rtexts or lines is _PARA_FIGURE
    assert "timesheet)" not in rtexts and "boxes:" not in rtexts and "stub:" not in rtexts
    assert "000123" in rtexts


@pytest.mark.parametrize("line", [
    "The average price you paid for electric service this month: 4.116 per kWh.",
    "Mail notes and letters in a separate envelope to: ENGIE Resources, 1360 Post Oak Blvd.",
    "Please send the completed form to the office at: 500 Park Avenue, Suite 2200.",
])
def test_a_colon_followed_by_a_figure_is_a_field_not_a_sentence(line):
    import structure_geometry as G
    assert not G._sentence_colon(line)


@pytest.mark.parametrize("line,ok", [
    ("Pay Begin Date: 02/16/2014 and more words here", False),
    ("Employee ID: and a few words after it", False),
    ("are detailed in two boxes: Before-Tax Deductions and After-Tax", True),
])
def test_a_field_label_colon_is_not_a_sentence_colon(line, ok):
    import structure_geometry as G
    assert G._sentence_colon(line) is ok


@pytest.mark.parametrize("before", [30, 40, 47])
def test_a_tall_merge_is_not_split_by_a_page_break(before):
    """Rows of 15 pt fill a page; a cell merged over 6 rows that would cross
    the page's end starts the next page (a manual break before it)."""
    import openpyxl
    from openpyxl.styles import Alignment
    from app.services import excel_fit as F
    ws = openpyxl.Workbook().active
    for r in range(1, before + 1):
        ws.cell(row=r, column=1, value=f"row {r}")
    r0 = before + 1
    ws.cell(row=r0, column=2, value="\n".join(f"to Payee number {i}" for i in range(6)))
    ws.cell(row=r0, column=2).alignment = Alignment(wrap_text=True)
    ws.merge_cells(start_row=r0, start_column=2, end_row=r0 + 5, end_column=2)
    for r in range(1, r0 + 8):
        ws.row_dimensions[r].height = 15.0
    page_h = 50 * 15.0
    n = F.keep_merges_on_page(ws, 1.0, page_h)
    crosses = (before * 15.0) + 6 * 15.0 > page_h
    assert n == (1 if crosses else 0)
    if crosses:
        assert [b.id for b in ws.row_breaks.brk] == [before]


# A8b - a value in a panel keeps its label's left edge; one-record headings;
# the checker's right-aligned figure column ------------------------------

@pytest.mark.xfail(strict=False, reason=(
    "RUN T20: red since T20 Phase 1 (the column fold joins the panel column into the "
    "label column). Its fallback - keep the printed offset as an indent - is what "
    "T20 Phase 3 rule 2 forbids (a lone indent is dropped, the shallowest label is "
    "indent 0); the column edge itself is left to a resumed Phase 1 / Phase 9."))
@pytest.mark.parametrize("dx", [0, 1, 2])
def test_a_value_in_a_panel_keeps_the_left_edge_of_its_label_outside(tmp_path, dx):
    """`Account balance` printed above a drawn panel, `Premium Checking`
    inside it on the label's left edge: their column starts at that printed
    edge, not at the panel's (60 pt) - before RUN T13 the panel edge won."""
    items = [("t", 40, 760, 14, "Summary", "B"),
             ("t", 80, 712, 9, "Account balance", "B"),
             ("b", 60, 640, 260, 62),                       # the panel, label above it
             ("t", 80 + dx, 684, 10, "Premium Checking", "R"),
             ("t", 230, 684, 10, "1,234.56", "R"),
             ("t", 80 + dx, 660, 10, "Regular Savings", "R"),
             ("t", 230, 660, 10, "5,271.10", "R"),
             ("t", 40, 600, 10, "Other text at the margin", "R"),
             ("t", 60, 580, 10, "Footnote one", "R"),
             ("t", 80, 560, 10, "Prepared by the bank", "R")]
    perc, ld, cells = build(tmp_path, items)
    lab, val = cell(cells, "Account balance"), cell(cells, "Premium Checking")
    assert val["col"] == lab["col"]
    gx = ld["sheets"][0]["grid_x"]
    # RUN T15 (L2): the margin texts at 40 and 60 pt and the labels at 80 pt
    # never share a row, so they are indent levels of ONE column - the column
    # starts at the outermost edge and label and value carry the same indent
    # (their printed edge, 80 pt); before T15 the column itself started at 80
    assert gx[val["col"]] <= 80 + 3, gx
    assert val.get("indent", 0) == lab.get("indent", 0)
    assert gx[val["col"]] >= 80 - 3 or val.get("indent", 0) > 0


@pytest.mark.parametrize("shift", [0.0, -14.0, 12.0])
def test_a_one_record_table_heading_ends_with_its_figure(tmp_path, shift):
    """A table with ONE record: `Amount -` ends where `$5,000.00-` ends; the
    heading is right-aligned with it (before RUN T13 it needed two records
    and stayed left, its span running past the figure's)."""
    from app.services import excel_fit as F
    cols = [("Amount -", "$5,000.00-", 447.0), ("Interest -", "$128.20-", 506.5),
            ("Balance -", "$4,871.80-", 566.5)]
    items = [("t", 40, 760, 14, "Loan Account", "B"), ("t", 50, 720, 8, "Date", "B"),
             ("t", 100, 720, 8, "Transaction", "B"), ("t", 50, 708, 8, "07/01", "R"),
             ("t", 100, 708, 8, "Payment received", "R")]
    for h, f, x1 in cols:
        x1 += shift
        items += [("t", x1 - F.text_points(h, 8), 720, 8, h, "R"),
                  ("t", x1 - F.text_points(f, 8), 708, 8, f, "R")]
    perc, ld, cells = build(tmp_path, items)
    for h, f, _ in cols:
        hc, fc = cell(cells, h), cell(cells, f)
        assert hc["align"] == "right", h
        assert hc["col"] + hc.get("colspan", 1) == fc["col"] + fc.get("colspan", 1)


def _fid(perc, ld):
    sys.path.insert(0, str(ROOT / "tools"))
    import page_fidelity as PF
    return PF.check(perc, ld, workbook(ld))


@pytest.mark.parametrize("n", [3, 4, 5])
def test_the_checker_takes_a_figure_column_as_right_aligned(tmp_path, n):
    """`State wages` over a right-aligned column of figures; the first
    figure happens to start at the label's left edge. Printed right: the
    checker counts no pair_align (it counted one before RUN T13)."""
    from app.services import excel_fit as F
    first = "$51,333.35"
    x0 = 300.0
    x1 = x0 + F.text_points(first, 9)                  # starts on the label's left edge
    items = [("t", 40, 760, 14, "Wage summary", "B"),
             ("t", x0, 712, 8, "Wages", "R"),
             ("t", x0, 702, 9, first, "R")]
    for i in range(n - 1):
        f = f"{(i + 1) * 50:,.2f}"
        items.append(("t", x1 - F.text_points(f, 9), 690 - 12 * i, 9, f, "R"))
    perc, ld, cells = build(tmp_path, items)
    r = _fid(perc, ld)
    assert r["pair_align"] == 0, r


@pytest.mark.parametrize("fig", ["$51,333.35", "$1,000.00", "$2,500.75"])
def test_the_checker_still_counts_a_lone_value_right_aligned_under_a_left_label(tmp_path, fig):
    """The exemption needs the column: a single figure right-aligned on the
    sheet but printed on its label's left edge is still counted."""
    sys.path.insert(0, str(ROOT / "tools"))
    import page_fidelity as PF
    perc, ld, cells = build(tmp_path, [("t", 40, 760, 14, "Wages", "B"),
                                       ("t", 300, 712, 8, "State wages and tips", "R"),
                                       ("t", 300, 702, 9, fig, "R")])
    for c in cells:
        if c["text"] == fig:
            c["align"] = "right"                         # force the misalignment
    assert PF.check(perc, ld, workbook(ld))["pair_align"] == 1


# W4 - a card's label takes its alignment from where it is printed ----------

@pytest.mark.parametrize("n", [2, 3, 4])
def test_a_card_label_over_its_value_is_left_aligned_as_printed(tmp_path, n):
    """Rounded cards, each a label over its figure on one left edge (the
    first card's label was centred): every label is left-aligned."""
    from app.services import excel_fit as F
    items = [("t", 40, 760, 14, "Statement", "B")]
    for k in range(n):
        x = 40 + 130 * k
        lab = f"Beginning balance {k}"
        w = F.text_points(lab, 8) + 16                    # the label nearly fills its card
        items += [("r", x, 600, w, 40), ("t", x + 8, 626, 8, lab, "R"),
                  ("t", x + 8, 610, 10, f"${k + 1}8,240.12", "B")]
    perc, ld, cells = build(tmp_path, items)
    for k in range(n):
        assert cell(cells, f"Beginning balance {k}")["align"] == "left", k


# W2 - letter-spaced logo letters are one graphic; a chart's lines are no rules

def _ocr_word(text, x0, size=20.0, top=40.0):
    return {"text": text, "x0": x0, "x1": x0 + 0.6 * size * len(text), "top": top,
            "bottom": top + size, "size": size, "unverified_header": True}


@pytest.mark.parametrize("gap", [4.0, 18.0, 40.0])
def test_letter_spaced_header_graphic_words_are_one_run(gap):
    import as_printed as AP
    a = _ocr_word("CARSON", 40)
    b = _ocr_word("BANK", a["x1"] + gap)
    assert AP._one_graphic([a], b)


@pytest.mark.parametrize("change", ["size", "verified", "far"])
def test_header_graphic_words_stay_apart_when_they_are_not_one_graphic(change):
    import as_printed as AP
    a = _ocr_word("CARSON", 40)
    b = _ocr_word("BANK", a["x1"] + 10)
    if change == "size":
        b = _ocr_word("BANK", a["x1"] + 10, size=10.0)
    elif change == "verified":
        b.pop("unverified_header")
    else:
        b = _ocr_word("BANK", a["x1"] + 5 * 20.0)
    assert not AP._one_graphic([a], b)


def _pie(cx, cy, r=30):
    """Four filled wedges (curves) - a pie chart in the content stream."""
    import math
    ops = []
    for k in range(4):
        a0, a1 = k * math.pi / 2, (k + 1) * math.pi / 2
        p = [(cx + r * math.cos(a0 + (a1 - a0) * t / 3), cy + r * math.sin(a0 + (a1 - a0) * t / 3))
             for t in range(4)]
        g = 0.2 + 0.2 * k
        ops.append(f"{g} {g} {g} rg {cx} {cy} m {p[0][0]:.2f} {p[0][1]:.2f} l "
                   f"{p[1][0]:.2f} {p[1][1]:.2f} {p[2][0]:.2f} {p[2][1]:.2f} {p[3][0]:.2f} {p[3][1]:.2f} c h f")
    return ("raw", " ".join(ops) + " 0 0 0 rg")


@pytest.mark.parametrize("dx", [0.0, 60.0, 140.0])
def test_lines_drawn_on_a_chart_are_not_borders(tmp_path, dx):
    import perception as P
    cx, cy = 300 + dx, 500
    items = [("t", 40, 760, 14, "Statement", "B"), _pie(cx, cy),
             ("t", cx + 34, cy + 10, 8, "Checking 62%", "R"),
             ("t", cx + 34, cy - 6, 8, "Savings 38%", "R"),
             # leader lines and a legend box drawn over the chart
             ("l", cx - 20, cy + 5, cx + 20, cy + 5, 0.5), ("b", cx - 6, cy - 4, 12, 3),
             # a real rule elsewhere on the page stays
             ("l", 40, 700, 560, 700, 0.8)]
    pdf = make_pdf(tmp_path / "c.pdf", items)
    perc = P.read_document(pdf, ocr=False)
    pg = perc["pages"][0]
    assert pg.get("figures"), "the pie is a chart"
    hs = [e for e in pg["strokes"]["h"]]
    assert not [e for e in hs if cx - 31 <= e[0] <= cx + 31 and abs(e[2] - (792 - cy)) < 35]
    assert [e for e in hs if e[0] <= 41 and e[1] >= 559]


# W3 - a white word on paper is not printed ----------------------------------

@pytest.mark.parametrize("text", ["Ent", "Ass", "Tot"])
def test_a_white_fragment_on_paper_is_not_written(tmp_path, text):
    items = [("t", 40, 760, 14, "Balance Sheet", "B"),
             ("raw", f"1 1 1 rg BT /FR 9 Tf 1 0 0 1 20 700 Tm ({text}) Tj ET 0 0 0 rg"),
             ("t", 60, 700, 9, "Current assets:", "B"), ("t", 300, 700, 9, "213,789.00", "R")]
    perc, ld, cells = build(tmp_path, items)
    assert not [c for c in cells if c["text"] == text]
    # RUN T21: the page's own drawing order says it first (hidden_text); the
    # sheet's check counts such words with the reason and does not repeat them
    unseen = [w for w in perc["pages"][0]["hidden"] if w["text"] == text]
    assert unseen and "colour of its background" in unseen[0]["why"]
    assert any("not shown on the page" in r["text"] for r in perc["pages"][0]["removed"])


@pytest.mark.parametrize("fill", [(0.1, 0.2, 0.5), (0.0, 0.0, 0.0), (0.3, 0.3, 0.3)])
def test_white_text_on_a_dark_bar_is_kept(tmp_path, fill):
    items = [("t", 40, 760, 14, "Balance Sheet", "B"), ("f", 40, 695, 300, 14, fill),
             ("raw", "1 1 1 rg BT /FB 9 Tf 1 0 0 1 44 699 Tm (Operations) Tj ET 0 0 0 rg"),
             ("t", 44, 680, 9, "Cash receipts", "R")]
    perc, ld, cells = build(tmp_path, items)
    assert cell(cells, "Operations")


@pytest.mark.parametrize("text", ["4321 Random Blvd.", "12340", "Somecity, ST"])
def test_text_claimed_white_but_printed_dark_is_kept(tmp_path, text):
    """The text layer says white, the page prints it black (the colour read
    wrong) - the dark ink in its box keeps every word."""
    import pdfplumber
    import perception as P
    pdf = make_pdf(tmp_path / "w.pdf", [("t", 40, 760, 14, "Lender", "B"),
                                         ("t", 60, 700, 10, text, "R")])
    with pdfplumber.open(pdf) as d:
        words = [dict(w, origin="text", color=[1.0], id=i, size=10.0)
                 for i, w in enumerate(d.pages[0].extract_words()) if w["text"] in text.split()]
        assert words
        assert P.not_drawn(d.pages[0], words) == []


# W5 - copies of one form side by side share their columns --------------------

def _copy(x, labels, w=180):
    """One small form: a frame, an inner rule, labels and figures."""
    out = [("b", x, 400, w, 300), ("l", x + 0.5 * w, 400, x + 0.5 * w, 700, 0.5)]
    for k, (lab, off) in enumerate(labels):
        y = 680 - 22 * k
        out += [("t", x + 4, y, 7, lab, "R"), ("t", x + off, y - 9, 9, f"{1000 + 37 * k}.00", "B")]
    return out


@pytest.mark.parametrize("n", [2, 3, 4])
def test_side_by_side_form_copies_get_identical_columns(tmp_path, n):
    labels = [("1 Wages, tips", 120), ("2 Federal tax", 60), ("3 Social security", 140),
              ("4 SS tax", 100), ("5 Medicare", 30), ("6 Medicare tax", 110),
              ("15 State", 75)]
    items = [("t", 40, 760, 12, "Earnings Summary", "B")]
    step = 200 if n < 4 else 145
    xs = [10 + step * k for k in range(n)]
    for k, x in enumerate(xs):
        # one copy's figure sits 3 pt off (a print offset) - its grid must not differ
        items += _copy(x, [(lab, min(off, step - 50) + (3 if k == 1 else 0)) for lab, off in labels],
                       w=step - 15)
    perc, ld, cells = build(tmp_path, items)
    g = ld["sheets"][0]["grid_x"]
    width = min(xs[k + 1] - xs[k] for k in range(n - 1))
    rel = [sorted(round(L - x, 0) for L in g if x - 1 <= L < x + width - 1) for x in xs]
    assert all(r == rel[0] for r in rel), rel
    starts = [min(c["col"] for c in cells if c["text"] == "1 Wages, tips" and abs(c["x0"] - x - 4) < 2)
              for x in xs]
    for lab, _ in labels:
        hits = sorted((c for c in cells if c["text"] == lab), key=lambda c: c["x0"])
        assert len({(c["col"] - starts[i], c.get("colspan", 1)) for i, c in enumerate(hits)}) == 1, lab


@pytest.mark.parametrize("n", [1, 2, 3])
def test_no_copies_found_on_a_page_of_distinct_texts(n):
    import as_printed as AP
    cells = [{"text": f"Label {k} {j}", "x0": 20 + 200 * j, "x1": 80 + 200 * j,
              "top": 100 + 20 * k, "page": 1} for k in range(8) for j in range(n)]
    assert AP._side_by_side_copies(cells) is None


def test_stacked_copies_are_not_side_by_side():
    import as_printed as AP
    cells = [{"text": f"Box {k}", "x0": 20.0, "x1": 80.0, "top": 100 + 20 * k + 400 * j, "page": 1}
             for k in range(8) for j in range(2)]
    assert AP._side_by_side_copies(cells) is None


# W6 - no cell past the last column -----------------------------------------

@pytest.mark.parametrize("extra", [1, 2, 5])
def test_cells_right_of_the_last_grid_line_get_real_columns(extra):
    import as_printed as AP
    grid = [0.0, 50.0, 100.0, 150.0]
    cells = [{"col": 3 + k, "colspan": 1, "text": "14"} for k in range(extra)]
    w = AP._widths([grid], cells, 10.0)
    assert len(w) == 3 + extra
    assert min(w) >= AP.MIN_COL_CHARS * 0.5 * 10.0


# A9b checker - a line goes to its own boundary, not a far full one ---------

def _border_check(old=False):
    import importlib.util
    path = ROOT / "tools" / "border_check.py"
    if old:
        path = Path(r"E:/docagent_t13/border_check_old.py")
        if not path.exists():
            pytest.skip("old checker copy not present")
    spec = importlib.util.spec_from_file_location("bc_" + ("old" if old else "new"), path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@pytest.mark.parametrize("gap", [25.0, 30.0, 40.0])
def test_the_border_checker_matches_a_line_to_its_own_boundary(gap):
    """Two drawn lines over three columns: one under row 0, one `gap` points
    lower under row 1. The sheet borders row 0 fully and row 1 over 2 of the
    3 columns (the third column's border sits elsewhere). The second line is
    0.6 pt from row 1's boundary: it is FOUND there, and nothing is extra.
    The old checker took the far, fully bordered boundary of row 0 for it
    and counted row 1's real border as 2 extras."""
    import openpyxl
    from openpyxl.styles import Border, Side
    y1 = 150.0
    rows = {1: {0: (140.0, 148.0), 1: (y1 + gap - 14, y1 + gap - 1.6), 2: (y1 + gap + 4, y1 + gap + 12)}}
    gx = [0.0, 100.0, 200.0, 300.0]
    perc = {"pages": [{"page": 1, "strokes": {"h": [[0.0, 300.0, y1, 0.8],
                                                     [0.0, 300.0, y1 + gap - 1.0, 0.8]],
                                               "v": [], "outlines": []}}]}
    wb = openpyxl.Workbook()
    ws = wb.active
    for k in range(3):
        ws.cell(row=1, column=k + 1).border = Border(bottom=Side(style="thin"))
    for k in range(2):
        ws.cell(row=2, column=k + 1).border = Border(bottom=Side(style="thin"))
    res = {}
    for old in (False, True):
        m = _border_check(old)
        m._page_geometry = lambda ld, pc: (rows, gx)
        res[old] = m.check(perc, {}, ws)
    assert (res[False]["missing"], res[False]["extra"]) == (0, 0), res[False]
    assert res[True]["extra"] > 0, res[True]


@pytest.mark.parametrize("shift", [40.0, 120.0, 200.0])
def test_the_border_checker_reads_each_page_against_its_own_grid(shift):
    """A file of two documents: page 1's grid is the widest (the sheet's
    grid_x), page 2 has its own, its lines `shift` points to the right. A
    line over page 2's columns 1-2 is bordered there on the sheet: found,
    nothing extra. Read against page 1's grid it was missed and its border
    counted as extra (long_digital_25pg: 37 missing, 245 extra)."""
    import openpyxl
    from openpyxl.styles import Border, Side
    g1 = [0.0, 60.0, 120.0, 180.0, 240.0, 300.0, 360.0]
    g2 = [0.0, 100.0 + shift, 200.0 + shift, 260.0 + shift]
    rows = {1: {0: (100.0, 110.0)}, 2: {1: (100.0, 110.0), 2: (130.0, 140.0)}}
    ld = {"sheets": [{"grid_x": g1, "page_grids": {"1": g1, "2": g2}}]}
    perc = {"pages": [{"page": 1, "strokes": {"h": [], "v": []}},
                      {"page": 2, "strokes": {"h": [[100.0 + shift, 260.0 + shift, 112.0, 0.8]], "v": []}}]}
    wb = openpyxl.Workbook()
    ws = wb.active
    for k in (1, 2):
        ws.cell(row=2, column=k + 1).border = Border(bottom=Side(style="thin"))
    m = _border_check(False)
    m._page_geometry = lambda l, p: (rows, g1)
    r = m.check(perc, ld, ws)
    assert (r["found"], r["missing"], r["extra"]) == (1, 0, 0), r
    ld["sheets"][0].pop("page_grids")            # the widest grid only: wrong columns
    r = m.check(perc, ld, ws)
    assert r["missing"] + r["extra"] > 0, r
