"""RUN T15 (L5): page furniture and omitted text.

* A page number at a page's edge is left out on ANY page count, in both
  layouts (structure_engine._edge_page_numbers via page_furniture): a page
  count on its own (`Page 1 of 2`, `1 of 1`) in the top or bottom band, or a
  bare number that is the page's first/last line, alone on its row, centred
  or at a margin. Listed on the Layout check.
* Organized only: a page that prints paragraphs and is left with no figure,
  date, amount or digit once they are out is left out whole
  (structure_engine._prose_out, TEXT_ONLY_PAGE_REASON); As Printed keeps it.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from tests.harness import bootstrap as bs

bs.bootstrap()

import structure_engine as S  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "local_docs" / "DocAgent_testdocs"


def _ln(lid, text, top, x0, x1, size=10.0):
    return {"id": lid, "text": text, "top": top, "bottom": top + size, "x0": x0, "x1": x1,
            "size": size, "word_ids": []}


def _perc(lines, h=792.0, w=612.0):
    return {"pages": [{"page": 1, "height": h, "width": w, "lines": lines, "words": []}]}


def _body():
    return [_ln("b%d" % k, "Line of body text %d.00" % k, 100 + 20 * k, 60, 400) for k in range(20)]


def test_a_page_count_in_the_foot_band_of_a_single_page_is_furniture():
    furn = S.page_furniture(_perc(_body() + [_ln("p", "Page 1 of 2", 740, 63, 119)]))
    assert "p" in furn and "page number" in furn["p"]
    furn = S.page_furniture(_perc(_body() + [_ln("p", "1 of 1", 717, 527, 558),
                                             _ln("f", "Sample statement Summer 2022", 730, 338, 558)]))
    assert "p" in furn and "f" not in furn


def test_a_bare_number_alone_at_the_foot_centred_or_at_a_margin_is_furniture():
    assert "n" in S.page_furniture(_perc(_body() + [_ln("n", "100", 763, 290, 303)]))
    assert "n" in S.page_furniture(_perc(_body() + [_ln("n", "- 7 -", 763, 540, 560)]))
    assert "n" in S.page_furniture(_perc([_ln("n", "12", 30, 296, 310)] + _body()))


def test_a_bare_number_that_is_not_placed_like_a_page_number_is_kept():
    # off-centre, away from the margins
    assert not S.page_furniture(_perc(_body() + [_ln("n", "100", 763, 400, 420)]))
    # shares its row with other text
    assert not S.page_furniture(_perc(_body() + [_ln("n", "100", 763, 290, 303),
                                                 _ln("t", "Total", 762, 60, 90)]))
    # not the last line of the page
    assert not S.page_furniture(_perc(_body() + [_ln("n", "100", 740, 290, 303),
                                                 _ln("t", "Thank you", 760, 60, 120)]))
    # in the middle of the page
    assert not S.page_furniture(_perc([_ln("n", "100", 400, 290, 303)]))
    # five digits is an amount or an ID, not a page number
    assert not S.page_furniture(_perc(_body() + [_ln("n", "10000", 763, 290, 320)]))


def _cell(row, col, text, value=None):
    return {"row": row, "col": col, "text": text, "value": text if value is None else value}


def test_a_text_only_page_is_left_out_of_organized_and_listed():
    para = "you must tell us about the error within sixty days of the statement date."
    page_text = [_cell(0, 0, "Account Reconciliation Form"),
                 _cell(2, 0, para), _cell(3, 0, para), _cell(4, 0, para),
                 _cell(5, 0, "information."), _cell(7, 1, "What To Do If You Find A Mistake")]
    page_figs = [_cell(0, 0, "Statement summary"), _cell(2, 0, para), _cell(3, 0, para),
                 _cell(4, 0, para), _cell(6, 0, "Closing balance"), _cell(6, 1, "99.00", 99.0)]
    out = {"pages": [page_figs, page_text], "excluded": [], "plan_source": {1: "g", 2: "g"}}
    S._prose_out(out)
    assert out["pages"][1] == []
    assert [c["text"] for c in out["pages"][0]] == ["Statement summary", "Closing balance", "99.00"]
    reasons = [e["reason"] for e in out["excluded"] if e["page"] == 2]
    assert S.TEXT_ONLY_PAGE_REASON in reasons
    assert any("Account Reconciliation Form" in e["text"] for e in out["excluded"]
               if e["reason"] == S.TEXT_ONLY_PAGE_REASON)


def test_a_date_or_id_in_paragraph_text_keeps_its_cell_and_the_page():
    para = "you must tell us about the error within sixty days of the statement date."
    dated = "we must hear from you on or before 07/31/2019 about the error."
    page = [_cell(0, 0, "Reconciliation"), _cell(2, 0, para), _cell(3, 0, para),
            _cell(4, 0, para), _cell(5, 0, dated)]
    out = {"pages": [page], "excluded": [], "plan_source": {1: "g"}}
    S._prose_out(out)
    assert [c["text"] for c in out["pages"][0]] == ["Reconciliation", dated]


def test_a_small_count_in_a_sentence_is_wording_not_data():
    para = "you must tell us about the error within sixty days of the statement date."
    page = [_cell(0, 0, "Reconciliation"), _cell(2, 0, para), _cell(3, 0, para),
            _cell(4, 0, "we may take up to 45 days to investigate your question.")]
    figs = [_cell(0, 0, "Balance"), _cell(0, 1, "99.00", 99.0)]
    out = {"pages": [figs, page], "excluded": [], "plan_source": {1: "g", 2: "g"}}
    S._prose_out(out)
    assert out["pages"][1] == []


def test_a_document_that_is_all_prose_keeps_its_headings():
    para = "you must tell us about the error within sixty days of the statement date."
    page = [_cell(0, 0, "Reconciliation"), _cell(2, 0, para), _cell(3, 0, para), _cell(4, 0, para)]
    out = {"pages": [page], "excluded": [], "plan_source": {1: "g"}}
    S._prose_out(out)
    assert [c["text"] for c in out["pages"][0]] == ["Reconciliation"]


def _probe(stem):
    hits = sorted(DOCS.rglob(stem + ".pdf")) if DOCS.exists() else []
    if not hits:
        pytest.skip("local corpus not present")
    return hits[0]


def _texts(ws):
    return [str(c.value) for r in ws.iter_rows() for c in r if c.value is not None]


def _layout_check(wb):
    return [" ".join(str(x) for x in row if x is not None)
            for row in wb["Layout check"].iter_rows(values_only=True)] \
        if "Layout check" in wb.sheetnames else []


@pytest.mark.parametrize("stem,numbers", [
    ("irs6744_brokerage_1099DIV_MISC_INT_B", ["Page 1 of 2", "101"]),
    ("irs6744_1099NEC_1099K_garcia", ["100"]),
    ("cfpb_handout", ["1 of 1"]),
])
def test_probe_page_numbers_left_out_and_listed_both_layouts(stem, numbers):
    from app.services.excel_organized import structure_result
    pdf = _probe(stem)
    for renderer in ("as_printed", "regular"):
        wb, _n, _missed = structure_result([(stem, None, pdf)], renderer=renderer)
        texts = _texts(wb.worksheets[0])
        listed = _layout_check(wb)
        for n in numbers:
            assert n not in texts, (renderer, n)
            assert any(n in ln and ("page number" in ln or "page furniture" in ln)
                       for ln in listed), (renderer, n)


def test_probe_carson_text_only_last_page_kept_as_printed_dropped_organized():
    from app.services.excel_organized import structure_result
    pdf = _probe("carson_bank_6pg")
    wb, _n, _m = structure_result([("carson", None, pdf)], renderer="as_printed")
    assert any("Account Reconciliation Form" in t for t in _texts(wb.worksheets[0]))
    wb, _n, _m = structure_result([("carson", None, pdf)], renderer="regular")
    assert not any("Account Reconciliation Form" in t for t in _texts(wb.worksheets[0]))
    assert any("Account Reconciliation Form" in ln and "only paragraphs" in ln
               for ln in _layout_check(wb))
