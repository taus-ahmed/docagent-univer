"""RUN T21 7B (run 81): one printed line whose label/figure pairs step a
point or two up across the page was cut by the median baseline chain into two
lines with INTERLEAVED words, so a label sat on one sheet row and its figure
on the next. `perception._sloped_lines` makes such neighbours one line; side
panels, stacked headings, table rows and OCR words are left alone. The real
geometry (6 pt type, baselines 331.2 .. 327.6) is used."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend" / "engine"))
import perception as P  # noqa: E402

_n = [0]


def _w(text, x0, x1, base, size=6.0, origin=None):
    _n[0] += 1
    w = {"id": f"w{_n[0]}", "text": text, "x0": x0, "x1": x1, "top": base - size,
         "bottom": base, "baseline": base, "size": size, "rotation": 0}
    if origin:
        w["origin"] = origin
    return w


def _sloped(origin=None):
    words = [("$44,629.35", 130.08, 160.16, 330.8),
             ("Amount", 190.40, 211.13, 331.2), ("subject", 212.71, 231.76, 331.2), ("to", 233.34, 238.35, 331.2),
             ("Federal", 239.94, 260.22, 331.2), ("Income", 261.76, 281.53, 331.2), ("Tax", 283.11, 293.06, 331.2),
             ("=", 335.28, 338.78, 329.4), ("$48,736.35", 350.52, 380.60, 329.4),
             ("Amount", 393.00, 413.71, 330.0), ("subject", 415.35, 434.45, 330.0), ("to", 436.02, 441.03, 330.0),
             ("Social", 442.60, 458.93, 330.0), ("Security", 460.49, 482.26, 330.0), ("Tax", 483.81, 493.89, 330.0),
             ("=", 543.24, 546.74, 328.1), ("$48,736.35", 569.64, 599.72, 328.1),
             ("Amount", 614.76, 635.47, 327.6), ("subject", 637.11, 656.21, 327.6), ("to", 657.78, 662.79, 327.6),
             ("Medicare", 664.36, 689.07, 327.6), ("tax", 690.69, 698.60, 327.6)]
    return [_w(t, a, b, y, origin=origin) for t, a, b, y in words]


@pytest.fixture(autouse=True)
def _on():
    was = P.SLOPED_LINES
    P.SLOPED_LINES = True
    yield
    P.SLOPED_LINES = was


def _texts(lines):
    return [[w["text"] for w in ln] for ln in lines]


def test_a_sloped_line_is_one_line_left_to_right():
    lines = P.lines_of(_sloped())
    assert len(lines) == 1
    t = _texts(lines)[0]
    assert t[0] == "$44,629.35" and t[7:9] == ["=", "$48,736.35"] and t[-1] == "tax"


def test_switch_off_keeps_the_old_two_lines():
    P.SLOPED_LINES = False
    assert len(P.lines_of(_sloped())) == 2


def test_ocr_words_are_left_alone():
    assert len(P.lines_of(_sloped("ocr"))) == 2


def test_side_by_side_panels_do_not_interleave():
    left = [_w("Total", 100, 120, 331.2), _w("12.00", 130, 150, 331.2)]
    right = [_w("Balance", 400, 430, 328.0), _w("9.00", 440, 460, 328.0)]
    assert len(P.lines_of(left + right)) == 2


def test_two_line_heading_beside_one_line_headings_stays_apart():
    # 4 pt headings: one-line headings level with the middle of a two-line
    # heading; its first line interleaves with them but has a line right under it
    one = [_w("Description", 29, 55, 223.5, 4.1), _w("Cost", 281, 290, 223.5, 4.1),
           _w("EY", 370, 375, 223.5, 4.1), _w("Value", 600, 612, 223.5, 4.1)]
    top = [_w("Settlement", 415, 435, 221.8, 4.1), _w("Transaction", 707, 728, 221.8, 4.1)]
    under = [_w("Date", 418, 428, 226.6, 4.1), _w("Cost", 710, 720, 226.6, 4.1)]
    lines = P.lines_of(one + top + under)
    assert not any({"Description", "Settlement"} <= set(t) for t in _texts(lines))


def test_table_rows_overlapping_left_to_right_stay_apart():
    a = [_w("Item", 100, 120, 330.0), _w("5.00", 300, 320, 330.0)]
    b = [_w("=", 200, 205, 327.0), _w("6.00", 302, 322, 327.0)]
    assert len(P.lines_of(a + b)) == 2


def test_different_type_sizes_stay_apart():
    big = [_w("ACME", 100, 160, 331.5, 8.0), _w("BANK", 300, 360, 331.5, 8.0)]
    small = [_w("EMP:", 200, 215, 328.8, 6.0), _w("SSN:", 400, 415, 328.8, 6.0)]
    assert len(P.lines_of(big + small)) == 2


def test_a_word_half_a_point_high_does_not_fake_an_interleave():
    # tests/test_t21_p1_sentences.py's geometry with the rule ON: `1,` first
    # joins the panel beside it; it is moved back before lines are compared
    month = _w("May", 60, 72, 100.0, 4)
    day = _w("1,", 73, 77, 99.4, 4)
    year = _w("2031", 78, 90, 100.0, 4)
    left = [_w("Description", 10, 40, 100.0, 4), month, day, year]
    right = [_w("Settlement", 300, 330, 98.2, 4), _w("Symbol", 350, 370, 98.2, 4)]
    t = _texts(P.lines_of(left + right))
    assert ["Description", "May", "1,", "2031"] in t and ["Settlement", "Symbol"] in t
