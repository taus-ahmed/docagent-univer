"""RUN T21 7B (run 90): a 13 pt callout number printed 8 pt left of its 10 pt
heading line, top-aligned with it, was chained by its BASELINE into a
footnote line 213 pt to its left: its box is level with both lines, so the
height cannot say which, and `_beside_their_words` asked for the baseline
within the tolerance. Switch BESIDE_LEVEL_BOX: a word level with BOTH lines
by its box, within one type size of one line and far from its own, at an
END of both lines and in type of that line's size, is that line's. Real
geometry of the page; words set between a line's words, display words and
OCR words are left alone."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend" / "engine"))
import perception as P  # noqa: E402

_n = [0]


def _w(text, x0, x1, top, base, size, origin=None):
    _n[0] += 1
    w = {"id": f"w{_n[0]}", "text": text, "x0": x0, "x1": x1, "top": top,
         "bottom": base, "baseline": base, "size": size, "rotation": 0}
    if origin:
        w["origin"] = origin
    return w


HEAD = [("This", 384.40, 401.26), ("section", 403.54, 432.25), ("gives", 434.53, 455.50),
        ("you", 457.78, 472.36), ("various", 474.64, 503.81), ("payment", 506.09, 539.81),
        ("options", 542.09, 571.70), ("if", 573.98, 578.99)]
FOOT = [("*", 38.43, 43.80), ("Fed.", 46.46, 67.95), ("I.D.", 71.04, 87.75), ("76-0685946.", 90.83, 151.26)]


def _page(origin=None, mark=("14", 364.11, 375.97, 13.0), extra=()):
    ws = [_w(t, a, b, 716.4, 726.4, 10.0, origin) for t, a, b in HEAD]
    ws += [_w(t, a, b, 721.6, 732.3, 10.74, origin) for t, a, b in FOOT]
    t, a, b, s = mark
    ws.append(_w(t, a, b, 730.7 - s, 730.7, s, origin))
    ws += [_w(t, a, b, top, base, s, origin) for t, a, b, top, base, s in extra]
    return ws


@pytest.fixture
def on():
    was = P.BESIDE_LEVEL_BOX
    P.BESIDE_LEVEL_BOX = True
    yield
    P.BESIDE_LEVEL_BOX = was


def _line_of(lines, text):
    return next([w["text"] for w in sorted(ln, key=lambda w: w["x0"])] for ln in lines
                if any(w["text"] == text for w in ln))


def test_number_joins_the_line_it_stands_beside(on):
    lines = P.lines_of(_page())
    assert _line_of(lines, "14") == ["14"] + [t for t, _a, _b in HEAD]
    assert _line_of(lines, "Fed.") == [t for t, _a, _b in FOOT]


def test_switch_off_keeps_the_baseline_chain():
    was = P.BESIDE_LEVEL_BOX
    P.BESIDE_LEVEL_BOX = False
    try:
        lines = P.lines_of(_page())
    finally:
        P.BESIDE_LEVEL_BOX = was
    assert "14" in _line_of(lines, "Fed.")


def test_no_word_lost_or_doubled(on):
    ws = _page()
    lines = P.lines_of([dict(w) for w in ws])
    assert sorted(w["id"] for ln in lines for w in ln) == sorted(w["id"] for w in ws)


def test_word_between_its_own_lines_words_stays(on):
    # a word of the footnote line further right: the number is no longer at
    # an END of its own line, so it is read with it
    lines = P.lines_of(_page(extra=[("x", 600.0, 610.0, 721.6, 732.3, 10.74)]))
    assert "14" in _line_of(lines, "Fed.")


def test_word_that_would_land_between_the_lines_words_stays(on):
    # a word of the heading line to the number's LEFT: joining would set the
    # number between that line's words (a figure and the callout after it)
    # (the switch then changes nothing: the lines equal those it builds OFF)
    ws = _page(extra=[("Note", 250.0, 276.0, 716.4, 726.4, 10.0)])
    on_ = sorted(sorted(w["id"] for w in ln) for ln in P.lines_of([dict(w) for w in ws]))
    P.BESIDE_LEVEL_BOX = False
    off = sorted(sorted(w["id"] for w in ln) for ln in P.lines_of([dict(w) for w in ws]))
    assert on_ == off


def test_display_word_stays(on):
    # three times the heading's type size: a display word level with the
    # small lines, not a word of either
    lines = P.lines_of(_page(mark=("14", 360.0, 375.97, 30.0)))
    assert "14" not in _line_of(lines, "This")


def test_far_word_stays(on):
    # more than one of the heading's type sizes away
    lines = P.lines_of(_page(mark=("14", 355.0, 372.0, 13.0)))
    assert "14" not in _line_of(lines, "This")


def test_ocr_words_untouched(on):
    lines = P.lines_of(_page(origin="ocr"))
    assert "14" not in _line_of(lines, "This")


def test_switch_is_on_after_the_dev_build():
    # run 91: full DEV build dev121 - only the document the probe named changed
    assert P.BESIDE_LEVEL_BOX is True


def test_word_set_in_its_own_lines_height_stays(on):
    """FIX CI RED 2 (BESIDE_LEVEL_EVEN): a word whose box is exactly its own
    line's height and only partly level with the line beside it (0.55 of
    it) is its own line's: height says which. It used to move and take the
    line beside it, so a stray word standing right after it could not
    follow it (test_t21_p1_sentences, scanned word)."""
    own = [_w("Total", 30.0, 40.0, 96.0, 100.0, 4.0), _w("Alder", 60.0, 70.0, 96.0, 100.0, 4.0)]
    other = [_w("Birch", 71.0, 81.0, 94.8, 98.8, 4.0), _w("Cedar", 300.0, 310.0, 94.2, 98.2, 4.0),
             _w("Elm", 350.0, 356.0, 94.2, 98.2, 4.0)]
    for b in other:
        b["origin"] = "ocr"
    got = [[x["text"] for x in ln] for ln in P._beside_their_words([own, other], 1.3)]
    assert got == [["Total", "Alder"], ["Birch", "Cedar", "Elm"]]
    was = P.BESIDE_LEVEL_EVEN
    P.BESIDE_LEVEL_EVEN = False
    try:
        got = [[x["text"] for x in ln] for ln in P._beside_their_words(
            [[dict(x) for x in own], [dict(x) for x in other]], 1.3)]
    finally:
        P.BESIDE_LEVEL_EVEN = was
    assert "Alder" not in got[0]        # run 90's rule moved it
