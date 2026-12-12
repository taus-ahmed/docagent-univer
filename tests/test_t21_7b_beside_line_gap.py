"""RUN T21 7B (run 89): a 3.5 pt date printed 2.7 pt after a 4.5 pt table
row's word (`Payments`) was chained by the baseline chain into a 10 pt
callout sentence 130 pt to its left, because `_beside_their_words` reached
only half the MOVED word's size (1.75 pt). Switch BESIDE_LINE_GAP: a word
standing closer to the other line's words than they stand to one another
(at most one of that line's type sizes) is that line's. Real geometry of the
page; side panels, wide label/figure lines and OCR words are left alone."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend" / "engine"))
import perception as P  # noqa: E402

_n = [0]


def _w(text, x0, x1, base, size, origin=None):
    _n[0] += 1
    w = {"id": f"w{_n[0]}", "text": text, "x0": x0, "x1": x1, "top": base - size,
         "bottom": base, "baseline": base, "size": size, "rotation": 0}
    if origin:
        w["origin"] = origin
    return w


def _page(origin=None, date_x=(336.38, 347.24)):
    callout = [("Loan", 72.00, 96.33), ("Account", 98.96, 137.27), ("heading", 139.90, 181.18),
               ("with", 183.81, 204.80)]
    row = [("02/01", 296.54, 308.11), ("Payments", 314.48, 333.66), ("$5,000.00-", 425.40, 447.00),
           ("$4,871.80-", 457.32, 478.92), ("$128.20", 488.75, 504.88), ("$0.00", 518.69, 529.90),
           ("$5,000.00", 544.97, 564.92)]
    ws = [_w(t, a, b, 417.3, 10.0, origin) for t, a, b in callout]
    ws.append(_w("02/01", date_x[0], date_x[1], 418.6, 3.5, origin))
    ws += [_w(t, a, b, 418.8, 4.5, origin) for t, a, b in row]
    # the page's two 4 pt table headings (its body size, so its tolerance)
    head = [("Date", 296.54, 306.00), ("Transaction", 314.54, 337.84), ("Description", 339.00, 361.72),
            ("Amount", 429.36, 445.24), ("Principal", 459.60, 477.18), ("Interest", 488.34, 504.76),
            ("Fees", 519.05, 528.25), ("Balance", 548.39, 564.21)]
    ws += [_w(t, a, b, 413.3, 4.0, origin) for t, a, b in head]
    ws += [_w(t, a, b, 262.3, 4.0, origin) for t, a, b in head[:3] + head[3:4] + head[7:]]
    return ws


@pytest.fixture
def on():
    was = P.BESIDE_LINE_GAP
    P.BESIDE_LINE_GAP = True
    yield
    P.BESIDE_LINE_GAP = was


def _line_of(lines, text, x0):
    return next([w["text"] for w in sorted(ln, key=lambda w: w["x0"])] for ln in lines
                if any(w["text"] == text and abs(w["x0"] - x0) < 0.01 for w in ln))


def test_small_date_joins_the_row_it_stands_in(on):
    lines = P.lines_of(_page())
    assert _line_of(lines, "Loan", 72.0) == ["Loan", "Account", "heading", "with"]
    assert _line_of(lines, "02/01", 336.38) == ["02/01", "Payments", "02/01", "$5,000.00-", "$4,871.80-",
                                                "$128.20", "$0.00", "$5,000.00"]


def test_switch_off_keeps_the_old_chain():
    was = P.BESIDE_LINE_GAP
    P.BESIDE_LINE_GAP = False
    try:
        lines = P.lines_of(_page())
        assert "02/01" in _line_of(lines, "Loan", 72.0)
    finally:
        P.BESIDE_LINE_GAP = was


def test_no_word_lost_or_doubled(on):
    ws = _page()
    lines = P.lines_of([dict(w) for w in ws])
    assert sorted(w["id"] for ln in lines for w in ln) == sorted(w["id"] for w in ws)


def test_farther_than_the_rows_own_spacing_stays(on):
    # 8 pt after `Payments`: more than the row's narrowest gap (6.4 pt)
    lines = P.lines_of(_page(date_x=(341.66, 352.52)))
    assert "02/01" in _line_of(lines, "Loan", 72.0)


def test_reach_is_capped_at_one_type_size(on):
    # a label/figure line whose only gap is wide does not pull a word 20 pt off
    # `x` stands 6 pt after `Total`: inside that line's only gap (80 pt) but
    # wider than its 4.5 pt type, so it stays where the chain put it
    ws = [_w("Label", 72.0, 100.0, 99.5, 10.0), _w("text", 103.0, 120.0, 99.5, 10.0),
          _w("x", 226.0, 229.0, 100.8, 4.0),
          _w("Total", 200.0, 220.0, 101.4, 4.5), _w("9.00", 300.0, 312.0, 101.4, 4.5)]
    lines = P.lines_of(ws)
    assert "x" in _line_of(lines, "Label", 72.0)


def test_ocr_words_untouched(on):
    lines = P.lines_of(_page(origin="ocr"))
    assert "02/01" in _line_of(lines, "Loan", 72.0)
