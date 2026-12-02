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
    assert abs(gx[val["col"]] - 80) <= 3, gx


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
