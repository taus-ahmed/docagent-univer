"""RUN T20 P6 attempt 3 (rule 5, F23): scan noise.

Properties of an OCR reading only; a text layer is returned verbatim."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend" / "engine"))
sys.path.insert(0, str(ROOT / "backend"))

import scan_noise  # noqa: E402


def _w(i, text, origin="ocr"):
    return {"id": i, "text": text, "origin": origin, "x0": 0, "x1": 1, "top": 0, "bottom": 1}


def _perc(*words):
    return {"pages": [{"page": 1, "words": list(words),
                       "lines": [{"word_ids": [w["id"] for w in words], "text": " ".join(w["text"] for w in words)}]}]}


def test_confusable_equals_is_equals():
    p = scan_noise.clean(_perc(_w(1, "Deposit"), _w(2, "≈"), _w(3, "131")))
    assert [w["text"] for w in p["pages"][0]["words"]] == ["Deposit", "=", "131"]
    assert p["pages"][0]["words"][1]["read_as"] == "≈"
    assert p["pages"][0]["lines"][0]["text"] == "Deposit = 131"


def test_diacritic_resolved_by_the_documents_own_spelling():
    p = scan_noise.clean(_perc(_w(1, "períod"), _w(2, "Period")))
    assert p["pages"][0]["words"][0]["text"] == "period"


def test_diacritic_kept_when_the_document_never_prints_the_plain_word():
    perc = _perc(_w(1, "José"), _w(2, "Street"))
    assert scan_noise.clean(perc) is perc


def test_text_layer_is_never_touched():
    perc = _perc(_w(1, "≈", origin="text"), _w(2, "períod", origin="text"), _w(3, "period", origin="text"))
    assert scan_noise.clean(perc) is perc


def test_a_sign_inside_a_longer_word_is_left():
    perc = _perc(_w(1, "≈131"))
    assert scan_noise.clean(perc) is perc


@pytest.mark.parametrize("pdf", sorted((ROOT / "tests" / "test_pdfs" / "round2").glob("*.pdf"))[:4])
def test_digital_ratchet_pdfs_returned_verbatim(pdf):
    import perception as P
    perc = P.read_document(str(pdf))
    assert scan_noise.clean(perc) is perc


def test_untrusted_readings():
    from app.services import excel_organized as EO
    assert not EO._untrusted({"text": "4,980.00", "why": "ink"})       # a mark is no second reading
    assert not EO._untrusted({"text": "09/16/03", "other": "09/7;.6/1)3"})  # noise is no reading
    assert EO._untrusted({"text": "6666", "other": "9995"})
    # notation is not a disagreement: the digits carry the value
    assert not EO._untrusted({"text": "02/05/2016", "other": "0205-2016"})
    assert not EO._untrusted({"text": "$1.265", "other": "1,265"})
    assert EO._untrusted({"text": "$14.305.21", "other": "$04.306.21"})
    assert EO._untrusted({"text": "$18.50", "other": "$78.90"})
    assert not EO._untrusted({"text": "$18.50", "other": "$18.30"})   # one character: kept, marked
    assert not EO._untrusted({"text": "$18.50", "other": ""})         # nothing to disagree with
    assert EO._edits("$1,234.00", "$1, 234.00") == 0
    # a label is kept (marked); a figure the extraction settled is kept
    assert not EO._untrusted({"text": "Department:", "other": "Oepertrrent"})
    assert not EO._untrusted({"text": "2366", "other": "24%", "why": "extraction", "now": "236.46"})
    assert not EO._untrusted({"text": "$18.50", "other": "$78.90", "says": "18.50"})
    # OCR's letter-for-digit confusions are one reading, not a disagreement
    assert not EO._untrusted({"text": "1,005.00", "other": "1,OO5.OO"})


def test_junk_ocr_cell_left_empty_and_flagged():
    from openpyxl import Workbook
    from app.services import excel_organized as EO
    ws = Workbook().active
    junk, good = ws.cell(1, 1, "~=~~"), ws.cell(1, 2, "Deposit")
    written = [(0, {"word_ids": [1], "text": "~=~~"}, junk), (0, {"word_ids": [2], "text": "Deposit"}, good)]
    perc = {"pages": [{"page": 1, "words": [_w(1, "~=~~"), _w(2, "Deposit")]}]}
    EO.mark_review_cells(written, {"plan_source": {1: "as_printed"}}, None, {}, perc)
    assert junk.value is None and junk.comment is not None and "left empty" in junk.comment.text
    assert good.value == "Deposit" and good.comment is None


def test_disagreeing_readings_left_empty_one_character_kept():
    from openpyxl import Workbook
    from app.services import excel_organized as EO
    ws = Workbook().active
    far, near = ws.cell(1, 1, 18.5), ws.cell(2, 1, 7.5)
    far.number_format = near.number_format = "$#,##0.00"
    written = [(0, {"word_ids": [1], "text": "$18.50", "value": 18.5}, far),
               (0, {"word_ids": [2], "text": "$7.50", "value": 7.5}, near)]
    perc = {"pages": [{"page": 1, "words": [_w(1, "$18.50"), _w(2, "$7.50")]}]}
    doubt = {1: [{"id": 1, "text": "$18.50", "other": "$78.90"}, {"id": 2, "text": "$7.50", "other": "$7.80"}]}
    EO.mark_review_cells(written, {"plan_source": {1: "as_printed"}}, None, doubt, perc)
    assert far.value is None and "left empty" in far.comment.text and "$78.90" in far.comment.text
    assert near.value == 7.5 and near.comment is not None and "left empty" not in near.comment.text
