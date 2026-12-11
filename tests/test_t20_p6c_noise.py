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


# The rule that left a disputed figure empty is withdrawn (RUN T21, owner
# decision); what replaced it is tested in test_t21_p4_spots.py.
