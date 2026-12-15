"""RUN T22 step 4, family 1 (bold/label pairs): `_bold_label_pair` decides on
where the WEIGHT came from (a font names it, or ink measured it), never on
where the PAGE came from. Synthetic geometry, neutral text."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "backend", ROOT / "backend" / "engine"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import structure_engine as SE  # noqa: E402


def w(text, x0, x1, bold, origin, measured=False):
    d = {"text": text, "x0": x0, "x1": x1, "top": 100, "bottom": 110,
         "baseline": 110, "size": 10.0, "bold": bold, "origin": origin}
    if measured:
        d["bold_measured"] = True
    return d


def seg(origin, measured=False):
    # a bold two-word label, a gap wider than half the type size, a plain value
    return [w("Alpha", 60, 90, True, origin, measured), w("Beta", 93, 120, True, origin, measured),
            w("Gamma", 140, 175, False, origin), w("Delta", 178, 210, False, origin)]


def test_font_named_bold_splits_on_any_page():
    for origin in ("text", "ocr"):
        got = SE._bold_label_pair(seg(origin))
        assert got is not None, origin           # the old code refused origin "ocr"
        assert [r for _ws, r in got] == ["label", "value"]
        assert [x["text"] for x in got[0][0]] == ["Alpha", "Beta"]


def test_ink_measured_bold_is_a_guess_on_any_page():
    for origin in ("text", "ocr"):
        assert SE._bold_label_pair(seg(origin, measured=True)) is None, origin


def test_a_narrow_gap_is_no_pair():
    s = seg("ocr")
    s[2]["x0"], s[2]["x1"] = 122, 150             # 2 pt: a word space
    assert SE._bold_label_pair(s) is None
