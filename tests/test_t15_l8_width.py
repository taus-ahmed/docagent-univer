"""RUN T15 (L8): Organized width and formats.

- excel_organized._fit: a column is as wide as its content, at most
  MAX_COLUMN_CHARS (40); longer text wraps inside its cell or merge.
- excel_fit.room / _merge_room: a cell holding the number 0 is FULL - a
  label beside a zero value was judged to have room and was cut (and could
  have been merged over the zero).
- structure_engine.date_format: the sheet's date format comes from the way
  the document prints its dates; a day-month-year document never shows
  mm/dd/yyyy."""
from __future__ import annotations

import datetime
from pathlib import Path

import pytest

from tests.harness import bootstrap as bs

bs.bootstrap()

import organized_layout as OL  # noqa: E402
import structure_engine as S  # noqa: E402
from app.services import excel_fit as X  # noqa: E402
from app.services import excel_organized as EO  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "local_docs" / "DocAgent_testdocs"
PROBES = ["irs6744_1099NEC_1099K_garcia", "irs_1098_joe_angela",
          "irs6744_brokerage_1099DIV_MISC_INT_B", "flowparse_bank_us", "flowparse_neobank",
          "carson_bank_6pg", "mammoth_2pg", "cfpb_handout", "flowparse_card_us",
          "bancofcal_xyz", "tcnj_financials", "mobile_vendor_list_8pg"]


def _probe(stem):
    hits = sorted(DOCS.rglob(stem + ".pdf")) if DOCS.exists() else []
    if not hits:
        pytest.skip("local corpus not present")
    return hits[0]


def _perc(*texts):
    return {"pages": [{"page": 1, "words": [{"text": t} for t in " ".join(texts).split(" ")]}]}


def test_day_first_named_dates_give_a_day_first_format():
    assert S.date_format(_perc("Opening 01 Oct 2026", "Closing 31 Oct 2026")) == S.DATE_DAY_FIRST


def test_numeric_day_month_year_order_gives_a_day_first_format():
    assert S.date_format(_perc("31/10/2026"), order="DMY") == S.DATE_DAY_FIRST


def test_month_day_year_numeric_keeps_the_sheet_format():
    assert S.date_format(_perc("09/01/2026 to 09/30/2026", "July 31, 2019")) == OL.DATE_FORMAT


def test_month_first_named_dates_only():
    assert S.date_format(_perc("Year Ended September 30, 2021")) == S.DATE_MONTH_FIRST_NAMED


def test_iso_dates():
    assert S.date_format(_perc("2026-10-01 2026-10-02")) == S.DATE_ISO


def test_no_dates_and_non_dates_keep_the_sheet_format():
    # a sort code shaped like a date is not one (month 00)
    assert S.date_format(_perc("Sort code 04-00-72")) == OL.DATE_FORMAT
    assert S.date_format({}) == OL.DATE_FORMAT


def test_date_formats_rewrites_only_sheet_dates():
    out = {"pages": [[{"number_format": OL.DATE_FORMAT}, {"number_format": "#,##0.00"}]]}
    S._date_formats(out, S.DATE_DAY_FIRST)
    assert [c["number_format"] for c in out["pages"][0]] == [S.DATE_DAY_FIRST, "#,##0.00"]


def _sheet():
    from openpyxl import Workbook
    return Workbook().active


def test_a_column_is_capped_at_40_and_its_long_text_wraps():
    ws = _sheet()
    ws["A1"] = "A label that is very much longer than forty characters in all"
    ws["B1"] = 12.5
    ws["A2"] = "Short"
    ws["B2"] = 3.0
    EO._fit(ws)
    X.finish(ws)
    # RUN T20 Phase 3 (rule 3, F3): a one-line text past 40 characters is no
    # longer wrapped - its column grows, up to excel_fit.ONE_LINE_CAP
    assert EO.MAX_COLUMN_CHARS < ws.column_dimensions["A"].width <= X.ONE_LINE_CAP
    assert not ws["A1"].alignment.wrap_text
    assert not X.text_overflow(ws)


def test_a_zero_beside_a_label_is_a_full_cell():
    ws = _sheet()
    ws.column_dimensions["A"].width = 10
    ws.column_dimensions["B"].width = 10
    ws["A1"] = "Capital gains that represent"
    ws["B1"] = 0
    assert X.room(ws, ws["A1"], 1, 1) == 10
    assert X.text_overflow(ws)
    X.finish(ws)
    assert ws["B1"].value == 0 and not ws.merged_cells.ranges


@pytest.mark.parametrize("stem", PROBES)
def test_probe_no_organized_column_wider_than_40_and_nothing_cut(stem):
    from app.services.excel_organized import structure_result
    wb, _n, _missed = structure_result([(stem, None, _probe(stem))], renderer="regular")
    ws = wb.worksheets[0]
    # RUN T20 Phase 3: the cap is excel_fit.ONE_LINE_CAP (one-line text widens)
    wide = {k: d.width for k, d in ws.column_dimensions.items() if d.width and d.width > X.ONE_LINE_CAP}
    assert not wide, wide
    # a text at most WRAP_OVER too wide is shown shrunk (L6), not cut
    cut = [a for a, _t in X.text_overflow(ws) if not ws[a].alignment.shrink_to_fit]
    assert not cut, cut


def test_probe_neobank_dates_day_first():
    from app.services.excel_organized import structure_result
    wb, _n, _missed = structure_result([("neo", None, _probe("flowparse_neobank"))], renderer="regular")
    fmts = {c.number_format for row in wb.worksheets[0].iter_rows() for c in row
            if isinstance(c.value, (datetime.date, datetime.datetime))}
    assert fmts == {S.DATE_DAY_FIRST}
