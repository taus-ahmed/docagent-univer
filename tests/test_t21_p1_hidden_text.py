"""RUN T21 P1 (E6): text a page holds but does not show is never read as printed.

An older version of a page can lie under the new one: cut off by a clip path,
or painted over by an opaque box. Every word reader returns both. The page's
own drawing order says which one is printed (engine/hidden_text.py); anything
uncertain stays. Synthetic pages, invented values.
"""
from __future__ import annotations

import pytest

from tests.harness import bootstrap as bs
from tests.test_t12_as_printed import make_pdf


@pytest.fixture(autouse=True)
def _boot():
    bs.bootstrap()


HEAD = ("t", 40, 760, 12, "Statement", "B")


def _text(x, y, text, size=9):
    return ("raw", f"BT /FR {size} Tf 1 0 0 1 {x} {y} Tm ({text}) Tj ET")


def _box(x, y, w, h, colour="1 1 1 rg", paint="f"):
    return ("raw", f"q {colour} {x} {y} {w} {h} re {paint} Q")


def _read(tmp_path, items):
    import perception as P
    page = P.read_document(make_pdf(tmp_path / "p.pdf", [HEAD] + items), ocr=False)["pages"][0]
    return ([w["text"] for w in page["words"]],
            {w["text"]: w["why"] for w in page.get("hidden") or []}
            or {r["text"]: r["reasons"][0] for r in page["removed"]})


def test_a_value_painted_over_gives_way_to_the_one_printed_there(tmp_path):
    """The old figure, a white box over it, the new figure on the box: one
    value is printed. Together they used to read as one jumbled word."""
    words, removed = _read(tmp_path, [
        _text(60, 700, "Account"), _text(200, 700, "0000112233", 10),
        _box(195, 696, 80, 14), _text(199, 700.3, "0000445566", 10.8),
        _text(60, 680, "Balance"), _text(200, 680, "1,250.00")])
    assert "0000445566" in words and "1,250.00" in words
    assert "0000112233" not in words
    assert removed["0000112233"] == "painted over"


def test_covered_text_is_counted_but_never_written_out(tmp_path):
    """The Layout check says that the page holds covered text and how much, in
    both downloads; it does not print what somebody covered."""
    import as_printed as AP
    import perception as P
    import structure_engine as S
    pdf = make_pdf(tmp_path / "p.pdf", [
        HEAD, _text(60, 700, "Account"), _text(200, 700, "0000112233", 10),
        _box(195, 696, 80, 14), _text(199, 700.3, "0000445566", 10.8)])
    perc = P.read_document(pdf, ocr=False)
    for built in (AP.build(perc), S.layout_document(perc)):
        assert "0000112233" not in repr(built)
        assert any("1 word, not shown" in str(e.get("text")) and "painted over" in str(e.get("reason"))
                   for e in built["excluded"])


def test_text_outside_its_clip_is_not_printed(tmp_path):
    words, removed = _read(tmp_path, [
        _text(60, 700, "Balance"), _text(200, 700, "1,250.00"),
        ("raw", "q 40 400 300 100 re W n BT /FR 9 Tf 1 0 0 1 200 640 Tm (9,999.00) Tj "
                "1 0 0 1 200 450 Tm (75.00) Tj ET Q")])
    assert "75.00" in words and "9,999.00" not in words
    assert "outside" in removed["9,999.00"]


@pytest.mark.parametrize("cover", [
    _box(195, 696, 80, 14, paint="S"),                       # an outline, not a fill
    ("raw", "q 1 1 1 rg 195 696 m 275 696 l 275 710 l f Q"),   # not a rectangle
    _box(195, 696, 20, 14),                                  # over a part of it only
    _box(195, 705, 80, 14),                                  # across its upper edge only
])
def test_a_drawing_that_does_not_cover_the_value_hides_nothing(tmp_path, cover):
    words, removed = _read(tmp_path, [
        _text(60, 700, "Balance"), _text(200, 700, "1,250.00"), cover,
        _text(60, 680, "Deposits"), _text(200, 680, "80.00")])
    assert "1,250.00" in words and not removed


WAVE = "40 720 m 320 720 l 320 660 l 250 640 120 690 40 655 c h"


@pytest.mark.parametrize("item,why", [
    (("raw", f"q 1 1 1 rg {WAVE} f Q"), "painted over"),
    (None, "outside")])
def test_a_sheet_with_a_wavy_edge_covers_and_clips_like_a_box(tmp_path, item, why):
    """A pictured page torn along a curve: what it covers, and what lies
    under its edge, is not printed; what it holds is."""
    old = _text(200, 700, "9,999.00") if item else (
        "raw", f"q {WAVE} W n BT /FR 9 Tf 1 0 0 1 200 620 Tm (9,999.00) Tj "
               "1 0 0 1 200 690 Tm (75.00) Tj ET Q")
    words, removed = _read(tmp_path, [_text(60, 600, "Balance"), _text(200, 600, "1,250.00"), old]
                           + ([item, _text(200, 690, "75.00")] if item else []))
    assert {"75.00", "1,250.00"} <= set(words) and "9,999.00" not in words
    assert why in removed["9,999.00"]


def test_a_fill_painted_before_its_text_hides_nothing(tmp_path):
    """Shaded rows and heading bars are painted first, the text on them."""
    words, removed = _read(tmp_path, [
        _box(40, 690, 400, 20, "0.2 0.4 0.6 rg"), _text(60, 700, "Balance"),
        _text(200, 700, "1,250.00"), _text(60, 680, "Deposits"), _text(200, 680, "80.00")])
    assert {"Balance", "1,250.00", "Deposits", "80.00"} <= set(words) and not removed


def test_two_versions_of_a_line_a_hair_apart_are_told_apart(tmp_path):
    """The old line clipped away, the new one 0.03 pt beside its baseline: a
    glyph belongs to the text whose baseline it stands on."""
    words, _removed = _read(tmp_path, [
        ("raw", "q 40 300 400 50 re W n BT /FR 9 Tf 1 0 0 1 60 700.03 Tm (Ada Vera Longname) Tj ET Q"),
        _text(64, 700, "Ada B. Customer Account 0000"), _text(60, 680, "Balance")])
    assert words.count("Ada") == 1 and "Customer" in words
    assert not {"Vera", "Longname"} & set(words)


def test_a_word_cut_at_its_edge_is_read_whole(tmp_path):
    """A clip that cuts the first letter off a heading leaves the heading."""
    words, _removed = _read(tmp_path, [
        ("raw", "q 66 690 300 30 re W n BT /FR 9 Tf 1 0 0 1 60 700 Tm (Deposits) Tj ET Q"),
        _text(200, 700, "80.00")])
    assert "Deposits" in words


def test_a_page_with_nothing_hidden_is_read_from_the_same_page(tmp_path):
    """No hidden text: the reader gets the page object itself, so nothing
    about such a page can change."""
    import pdfplumber

    import perception as P
    pdf = make_pdf(tmp_path / "n.pdf", [HEAD, _text(60, 700, "Balance"), _text(200, 700, "1,250.00")])
    with pdfplumber.open(str(pdf)) as d:
        assert P._shown_part(d.pages[0], 1) == (d.pages[0], [])
