"""RUN T21 Phase 7 item 5: a figure with exactly three decimals (`13.100`
gallons, `$1.999` a gallon) is a number on a document whose other figures fix
"." as the decimal point, and stays text as printed where nothing settles it
(`1.234` is a thousand in some countries). Properties, no document values."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "backend", ROOT / "backend" / "engine"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import organized_layout as OL  # noqa: E402


def _typed_with(point, text):
    token = OL.DECIMAL_POINT.set(point)
    try:
        return OL.typed(text)
    finally:
        OL.DECIMAL_POINT.reset(token)


def test_three_decimals_stay_text_without_evidence():
    for point in (None, ","):
        for t in ("13.100", "$1.999", "6.736"):
            v, f = _typed_with(point, t)
            assert v == t and f is None, (point, t, v, f)


def test_three_decimals_are_numbers_when_the_document_fixes_the_point():
    assert _typed_with(".", "13.100") == (13.1, "0.000")
    assert _typed_with(".", "$1.999") == (1.999, '"$"0.000')
    v, f = _typed_with(".", "(2.969)")
    assert v == -2.969 and f == "0.000_);(0.000)"


def test_other_figures_unchanged_by_the_point():
    for t in ("1,234.56", "12.50", "0.125", "43.2185", "Total", "0025"):
        assert _typed_with(".", t) == _typed_with(None, t), t


def test_decimal_point_of_votes_by_unambiguous_figures():
    def perc(*texts):
        return {"pages": [{"words": [{"text": t} for t in texts]}]}
    assert OL.decimal_point_of(perc("1,234.56", "13.100", "Total")) == "."
    assert OL.decimal_point_of(perc("13.100", "6.736")) is None
    assert OL.decimal_point_of(perc("1.234,56", "12,5")) == ","
    assert OL.decimal_point_of(perc("1,234.56", "1.234,56")) is None
    assert OL.decimal_point_of(None) is None
