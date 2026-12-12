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


# -- As Printed (run 71): typed only after placement ---------------------------

def _receipt():
    sys.path.insert(0, str(ROOT))
    from tests.test_fidelity_invariants import _boot
    _boot()
    from tests.test_t21_p1_forms import _page, _w
    rows = [(("Pump", 40), ("Gallons", 120), ("Price", 260)),
            (("04", 40), ("13.100", 120), ("$1.999", 260)),
            (("Unleaded", 40), ("$26.19", 260)),
            (("Fee", 40), ("$0.35", 260)),
            (("Total", 40), ("$26.54", 260))]
    words, lines, n = [], [], 0
    for r, row in enumerate(rows):
        line = []
        for t, x in row:
            n += 1
            line.append(_w(n, t, x, 100 + 16 * r))
        words += line
        lines.append(line)
    return {"pages": [_page(words, lines)]}


def _cells(doc):
    return {(c["row"], c["col"], c.get("colspan", 1)): c
            for s in doc["sheets"] for b in s["blocks"] for c in b["cells"]}


def test_as_printed_types_three_decimals_in_the_cell_their_text_took():
    import as_printed as AP
    perc = _receipt()
    assert OL.decimal_point_of(perc) == "."
    typed = _cells(AP.build(perc, "r"))
    orig = OL.decimal_point_of
    try:
        OL.decimal_point_of = lambda _p: None          # the build with no point: text everywhere
        text = _cells(AP.build(perc, "r"))
    finally:
        OL.decimal_point_of = orig
    assert {k[:2] for k in typed} == {k[:2] for k in text}   # every cell where it stood as text
    # run 72: a figure is never merged (I11) - a late-typed text loses its overflow span
    assert all(k[2] == 1 for k, c in typed.items() if isinstance(c["value"], (int, float)))
    got = {c["text"]: (c["value"], c.get("number_format")) for c in typed.values()}
    assert got["13.100"] == (13.1, "0.000") and got["$1.999"][0] == 1.999
    assert {c["text"]: c["value"] for c in text.values()}["13.100"] == "13.100"
