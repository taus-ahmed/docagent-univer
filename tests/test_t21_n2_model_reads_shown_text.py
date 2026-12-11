"""RUN T21, owner decision N2: text the page holds but does not show is not
given to the model by the template download or Download Excel, nor kept in the
word list a value is checked against. Everything the page shows is read as
before, byte for byte. Synthetic pages, invented values."""
from __future__ import annotations

import pytest

from tests.harness import bootstrap as bs
from tests.test_t12_as_printed import make_pdf
from tests.test_t21_p1_hidden_text import HEAD, _box, _text


@pytest.fixture(autouse=True)
def _boot():
    bs.bootstrap()


def _read(tmp_path, items):
    import pdfplumber
    import text_layer as TL
    stats = {}
    with pdfplumber.open(str(make_pdf(tmp_path / "p.pdf", [HEAD] + items))) as pdf:
        plain = pdf.pages[0].extract_text()
        text, lines, _r = TL.read_page(pdf.pages[0], stats=stats)
    return text, [w["text"] for ln in lines for w in ln], stats, plain


def test_a_covered_account_number_is_not_in_the_prompt(tmp_path):
    text, words, stats, _plain = _read(tmp_path, [
        _text(60, 700, "Account"), _text(200, 700, "0000112233", 10),
        _box(195, 696, 80, 14), _text(199, 700.3, "0000445566", 10.8),
        _text(60, 680, "Balance"), _text(200, 680, "1,250.00")])
    assert "0000445566" in text and "0000445566" in words and "1,250.00" in text
    assert "112233" not in text and not any("112233" in w for w in words)
    assert stats["hidden_glyphs"] == 10


def test_a_white_minus_sign_does_not_turn_the_amount(tmp_path):
    text, words, _s, _p = _read(tmp_path, [
        _text(60, 700, "Deposit"), _text(200, 700, "80.00"),
        ("raw", "BT 1 1 1 rg /FR 9 Tf 1 0 0 1 197 700 Tm (-) Tj 0 0 0 rg ET")])
    assert "80.00" in words and "-80.00" not in text


def test_a_real_bill_gives_the_printed_account_number_only(pdf_dir):
    """The file holds a second account number under the one it prints."""
    import pdfplumber
    import text_layer as TL
    with pdfplumber.open(pdf_dir / "round2" / "SampleBill.pdf") as pdf:
        text, lines, _r = TL.read_page(pdf.pages[3])
    words = [w["text"] for ln in lines for w in ln]
    assert "0000123456" in text and "0000123456" in words
    assert "0000158659" not in text and "0000158659" not in words


def test_a_page_that_shows_all_its_text_is_read_as_before(tmp_path):
    text, _w, stats, plain = _read(tmp_path, [
        _text(60, 700, "Balance"), _text(200, 700, "1,250.00"), _box(60, 650, 80, 14)])
    assert text == plain and "hidden_glyphs" not in stats
