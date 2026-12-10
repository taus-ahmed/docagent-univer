"""RUN T14 (V2): the three layout items the AUD log left open, fixed by
their general cause, each tested on invented pages (not the five scripted
documents themselves):

- a label/value block whose values are printed RIGHT-aligned (an id, an
  amount, a date ending on one x) is one value column in Regular, and a
  figure printed in a LEFT-aligned value column stays in it, written left;
- a column of quantities with their unit (`618 kWh`, `39 m3`) printed
  right-aligned is right-aligned in both layouts - written left it sits
  against the figure column before it;
- a counter (`SHEET 1 OF 1`, `Statement 2 of 4`) is one text, never a
  label and a value, in either layout;
- a text printed on ONE line that the sheet would wrap one word per line
  (`TOTAL` / `DEBITS`) widens its column instead.
"""
from __future__ import annotations

import contextlib
import io

import pytest
from pdfminer.fontmetrics import FONT_METRICS

from tests.harness import bootstrap as bs

bs.bootstrap()

from tests.test_t12_as_printed import build, make_pdf  # noqa: E402

_BASE = {"R": "Helvetica", "B": "Helvetica-Bold", "M": "Courier"}


def _rt(x, y, size, text, font="R"):
    """text ending exactly on x (the font's own metrics)"""
    w = size * sum(FONT_METRICS[_BASE[font]][1].get(ch, 556) for ch in text) / 1000.0
    return ("t", round(x - w, 2), y, size, text, font)


def _regular(tmp_path, items, name="p"):
    import perception as P
    import structure_engine as S
    pdf = make_pdf(tmp_path / f"{name}.pdf", items)
    with contextlib.redirect_stdout(io.StringIO()):
        return S.layout_document(P.read_document(pdf, ocr=False))


def _cells(lay):
    return {c["text"]: c for cells in lay["pages"] for c in cells}


# ── a value column printed right-aligned (Regular) ───────────────────────────

_RIGHT_BLOCKS = [
    # (title, [(label, value, font)], left block lines): an id, a date range,
    # a bold amount and a date, all ending on one x
    ("POLICY DETAILS", [("Policy number", "POL-88-1192", "R"),
                        ("Cover", "01/07/2026 - 30/06/2027", "R"),
                        ("Premium", "$2,410.00", "B"), ("Renewal", "07/01/2027", "R")],
     ["Ada Brennan", "4 Quarry Lane"]),
    ("ORDER SUMMARY", [("Order", "SO-55120", "R"), ("Period", "11/01/2026 - 11/30/2026", "R"),
                       ("Total", "$88.10", "B"), ("Shipped", "11/12/2026", "R")],
     ["Fenwick Tools", "Unit 9 Canal Yard"]),
    ("LOAN", [("Reference", "LN-4410-22", "R"), ("Term", "01/02/2026 - 01/01/2031", "R"),
              ("Balance", "$12,904.55", "B"), ("Next payment", "02/05/2027", "R")],
     ["T. Osei", "18 Hill Road", "Leeds"]),
]


@pytest.mark.parametrize("k", range(3))
def test_right_aligned_value_column_is_one_column(tmp_path, k):
    title, pairs, left = _RIGHT_BLOCKS[k]
    it = [("t", 40, 760, 16, "Riverside Services", "B"), ("t", 330, 760, 9, title, "B")]
    for j, line in enumerate(left):
        it.append(("t", 40, 730 - 14 * j, 9, line, "R"))
    for j, (lab, val, font) in enumerate(pairs):
        y = 740 - 14 * j
        it += [("t", 330, y, 9, lab, font), _rt(560, y, 9, val, font)]
    cells = _cells(_regular(tmp_path, it, f"r{k}"))
    # a range is two cells (its first date heads it); every other value,
    # and the range's first date, start one column
    heads = [v.split(" - ")[0] for _l, v, _f in pairs]
    cols = {cells[v]["col"] for v in heads}
    assert len(cols) == 1, {v: cells[v]["col"] for v in heads}
    assert cells[pairs[0][0]]["col"] < cells[heads[0]]["col"]


@pytest.mark.parametrize("k", range(3))
def test_figure_in_left_aligned_value_column_stays_in_it(tmp_path, k):
    sets = [[("Account number", "7120-44-01"), ("Amount due", "$61.20")],
            [("Member number", "M-20031"), ("Dues", "45.00")],
            [("Invoice", "INV-30021"), ("Balance", "$1,250.00")]]
    pairs = sets[k]
    it = [("t", 40, 760, 12, "REMITTANCE", "B")]
    for j, (lab, val) in enumerate(pairs):
        y = 740 - 14 * j
        it += [("t", 40, y, 9, lab, "R"), ("t", 140, y, 9, val, "R"),
               ("t", 330, y, 9, ("Riverside Services", "PO Box 77", "Dover")[j], "R")]
    cells = _cells(_regular(tmp_path, it, f"l{k}"))
    assert len({cells[v]["col"] for _l, v in pairs}) == 1
    figs = [v for _l, v in pairs if v[:1] in "$0123456789" and "/" not in v and "-" not in v]
    for v in figs:
        assert cells[v].get("align") == "left", v


# ── quantities with their unit, printed right-aligned ────────────────────────

_UNITS = [("Usage", ["618 kWh", "39 m3"]), ("Qty", ["12 pcs", "4 boxes", "150 g"]),
          ("Time", ["3 hrs", "45 min"])]


def _unit_table(k, right=True):
    head, vals = _UNITS[k]
    it = [("t", 40, 760, 12, "Readings", "B"), ("t", 40, 730, 9, "Item", "B"),
          _rt(330, 730, 9, "Before", "B"), _rt(410, 730, 9, "After", "B"),
          ("t", 440, 730, 9, head, "B")]
    for j, v in enumerate(vals):
        y = 714 - 14 * j
        it += [("t", 40, y, 9, f"Line {chr(65 + j)}", "R"), _rt(330, y, 9, f"{41208 + 37 * j:,}"),
               _rt(410, y, 9, f"{41826 + 41 * j:,}"),
               _rt(520, y, 9, v) if right else ("t", 440, y, 9, v, "R")]
    return it, vals


@pytest.mark.parametrize("k", range(3))
def test_quantity_with_unit_column_is_right_aligned_regular(tmp_path, k):
    it, vals = _unit_table(k)
    cells = _cells(_regular(tmp_path, it, f"u{k}"))
    assert all(cells[v].get("align") == "right" for v in vals), \
        {v: cells[v].get("align") for v in vals}


@pytest.mark.parametrize("k", range(3))
def test_quantity_with_unit_column_is_right_aligned_as_printed(tmp_path, k):
    it, vals = _unit_table(k)
    _perc, _ld, cells = build(tmp_path, it, f"a{k}")
    al = {c["text"]: c["align"] for c in cells}
    assert all(al[v] == "right" for v in vals), {v: al[v] for v in vals}


def test_quantity_with_unit_printed_left_stays_left(tmp_path):
    it, vals = _unit_table(1, right=False)
    cells = _cells(_regular(tmp_path, it, "ul"))
    assert all(cells[v].get("align") != "right" for v in vals)
    _perc, _ld, apc = build(tmp_path, it, "al")
    assert all(c["align"] == "left" for c in apc if c["text"] in vals)


# ── a counter is one text ────────────────────────────────────────────────────

@pytest.mark.parametrize("line,counter", [
    ("ACCOUNT 0044-918273       SHEET 1 OF 1", "SHEET 1 OF 1"),
    ("REF 7731       STATEMENT 2 OF 4", "STATEMENT 2 OF 4"),
    ("BRANCH 12       LEAF 3 OF 9", "LEAF 3 OF 9"),
])
def test_counter_is_one_cell_in_both_layouts(tmp_path, line, counter):
    it = [("t", 40, 760, 12, "HARBOUR TRUST", "M"), ("t", 40, 740, 9, line, "M"),
          ("t", 40, 700, 9, "DATE      DETAILS                 AMOUNT", "M"),
          ("t", 40, 686, 9, "01JAN26   OPENING                 100.00", "M"),
          ("t", 40, 672, 9, "02JAN26   FEE                       2.50", "M")]
    _perc, _ld, cells = build(tmp_path, it, "c")
    assert counter in [c["text"] for c in cells]
    assert counter in _cells(_regular(tmp_path, it, "cr"))


def test_label_with_a_count_is_still_split():
    """guard: `Count of Parcels 6` stays a label and its value"""
    import structure_engine as S
    ws = [{"text": t, "x0": 10.0 * i, "x1": 10.0 * i + 8} for i, t in
          enumerate(["Count", "of", "Parcels", "6"])]
    assert [r for _w, r in S.split_pairs(ws)] == ["label", "value"]


# ── one line is not wrapped one word per line ────────────────────────────────

def _fit_sheet(text, width):
    import openpyxl
    from openpyxl.styles import Font
    from app.services.excel_fit import fit_text
    wb = openpyxl.Workbook()
    ws = wb.active
    ws["A1"] = text
    ws["A1"].font = Font(name="Courier New", size=11)
    ws["B1"] = 1764.0
    ws.column_dimensions["A"].width = width
    ws.column_dimensions["B"].width = 12
    fit_text(ws)
    return ws


@pytest.mark.parametrize("text", ["TOTAL DEBITS", "NET PAY", "CLOSING BALANCE"])
def test_short_line_widens_instead_of_one_word_per_line(text):
    from openpyxl.styles import Font
    from app.services.excel_fit import text_need
    # a column each word fits but the line needs 1.6 times: too wide to
    # shrink (at most 11/8), so it was wrapped one word per line
    width = text_need(text, 11, False, Font(name="Courier New", size=11), 0) / 1.6
    ws = _fit_sheet(text, width)
    assert not ws["A1"].alignment.wrap_text
    assert ws.column_dimensions["A"].width > width


def test_long_line_still_wraps():
    # RUN T20 Phase 3 (rule 3): a one-line text up to ONE_LINE_CAP widens its
    # column and stays one line; only a longer one wraps
    ws = _fit_sheet("Interest is charged daily on the closing balance of every day", 18.0)
    assert not ws["A1"].alignment.wrap_text and ws.column_dimensions["A"].width > 18.0
    ws = _fit_sheet("Interest is charged daily on the closing balance of every day " * 3, 18.0)
    assert ws["A1"].alignment.wrap_text or ws["A1"].alignment.shrink_to_fit
