"""RUN T21 Phase 4: a disputed figure of a scan is read again, never blanked.

Properties only: no document, no expected workbook."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend" / "engine"))
sys.path.insert(0, str(ROOT / "backend"))

import spot_readings as SR  # noqa: E402
import two_readers as T  # noqa: E402


def word(i, text, x1=90.0, top=100.0, conf=90.0):
    return {"id": f"w{i}", "text": text, "x0": x1 - 6 * len(text), "x1": x1, "top": top, "bottom": top + 10,
            "conf": conf, "origin": "ocr"}


def col(*texts):
    return [word(i, t, top=100 + 14 * i) for i, t in enumerate(texts)]


@pytest.mark.parametrize("text, kind", [
    ("07/31/2019", "date"), ("2019-07-31", "date"), ("07/9391/2019", ""), ("45/47/2019", ""),
    ("$1,951.72", "cents"), ("(12.00)", "cents"), ("(12.00", ""), ("1,234", "figure"), (".99", "cents"),
    ("535%", "figure"), ("63-904", "code"), ("MSC01", "code"), ("no digits", ""), ("$04.306.21", ""),
])
def test_shape(text, kind):
    assert SR.shape(text) == kind


def test_most_readings_win_and_the_weight_counts():
    heard = [("18.50", .9, "rapid"), ("18.50", .9, "tesseract"), ("18.50", .8, "rapid"), ("78.90", .3, "tesseract")]
    text, share, n = SR.vote(heard)
    assert (text, n) == ("18.50", 3) and share > 0.8


def test_a_reading_that_is_no_figure_weighs_less():
    text, _s, _n = SR.vote([("07/9391/2019", .9), ("07/31/2019", .8)])
    assert text == "07/31/2019"


def test_a_point_for_the_thousands_comma_is_notation():
    text, _s, n = SR.vote([("$1.951.72", .9), ("$1,951.72", .9), ("$1.951.72", .9)])
    assert (text, n) == ("$1,951.72", 3)
    assert SR._clean("1.234") == "1.234"                # could be a fraction: left
    assert SR._clean("08.18.2021") == "08.18.2021"


def test_one_engine_alone_settles_nothing():
    w = word(1, "66.99")
    rapid = [("66.99", .95, "rapid")] * 6
    assert not SR.settled(*SR.settle(w, [w], rapid)[1:])
    assert SR.settled(*SR.settle(w, [w], rapid + [("66.99", .9, "tesseract")])[1:])


def test_the_columns_currency_sign_read_as_a_digit():
    ws = col("$12.00", "$7.50", "5974.28", "$1,100.00", "$3.10")
    text, share, _n, _e = SR.settle(ws[2], ws, [("5974.28", .9, "rapid")] * 5)
    assert text == "$974.28" and share < SR.SETTLED     # only the column says so: written, still marked


def test_a_figure_of_a_column_without_signs_keeps_its_digit():
    ws = col("12.00", "7.50", "5974.28", "1,100.00", "3.10")
    assert SR.settle(ws[2], ws, [("5974.28", .9, "rapid")] * 5)[0] == "5974.28"


def test_the_crop_stops_at_the_word_beside_it():
    a, b = word(1, "MSC01", x1=80), word(2, "1", x1=90)
    x0, _t, x1, _b = SR._box(a, [a, b], 1.0, 1.0, (500, 500))
    assert x1 <= 84 and x0 < a["x0"]


@pytest.mark.parametrize("first, conf, text, engines, yes", [
    ("30", 95, "39", 1, False), ("30", 95, "39", 2, True), ("30", 60, "39", 1, True),
    ("01777", 96, "0177", 1, False), ("12b", 99, "12h", 2, False), ("MSC01", 99, "MSC011", 2, False),
    ("$1.951.72", 100, "$1,951.72", 1, True), ("5974.28", 71, "$974.28", 0, True),
    ("07/122019", 100, "07/12/2019", 1, True), ("t0", 93, "10", 1, False), ("t0", 93, "10", 2, True),
])
def test_when_a_vote_overrules_the_first_reading(first, conf, text, engines, yes):
    assert SR.overrules(first, conf, text, .8, 5, engines) is yes
    assert not SR.overrules(first, conf, text, .4, 5, engines)


def _look(ws, again, at=lambda w: "", lost=None):
    seen = {"at": at, "spots": lambda x: {}, "inked": lambda x: set(), "again": lambda x, page: again}
    bad, _j = T._judge_words(ws, seen, lost or {})
    T._read_again(bad, ws, ws, seen, lost or {})
    said = {"doubt": [], "gone": set()}
    return T._by_the_vote(bad, {"words": ws}, said), said["doubt"]


def test_a_settled_figure_needs_no_mark_and_says_so():
    w = word(1, "305.73")
    bad, said = _look([w], {"w1": [("305.73", .95, "rapid")] * 4 + [("305.73", .9, "tesseract")]})
    assert bad == [] and said[0]["why"] == "reread" and w["text"] == "305.73" and "read_as" not in w


def test_the_best_supported_reading_is_written_and_still_marked():
    w = word(1, "07/122019")
    bad, said = _look([w], {"w1": [("07/12/2019", .95, "rapid")] * 4 + [("0M22019", .5, "tesseract")]})
    assert w["text"] == "07/12/2019" and w["read_as"] == "07/122019"
    assert said == [] and bad[0]["why"] == "best" and bad[0]["now"] == "07/12/2019"


def test_a_majority_of_the_weight_overrules_and_half_does_not():
    """Run 32: CHANGE measured on the scans' digital twins; a vote replaces a
    first reading only with MORE than half of the weight."""
    assert SR.overrules("98.8", 98, "89.86", .517, 8, 2)
    assert not SR.overrules("98.8", 98, "89.86", .5, 8, 2)


def test_a_vote_that_does_not_overrule_is_named_in_the_note():
    from app.services import excel_organized as EO
    w = word(1, "98.8", conf=98)
    heard = [("89.86", .95, "rapid")] * 2 + [("88.86", .95, "tesseract"), ("89.66", .95, "rapid")]
    bad, said = _look([w], {"w1": heard})
    assert w["text"] == "98.8" and said == [] and bad[0]["voted"] == "89.86"
    note = EO._readings(bad[0])
    assert '"98.8"' in note and f'{bad[0]["k"]} readings say "89.86"' in note


def test_readings_that_do_not_settle_change_nothing():
    w = word(1, "484")
    bad, said = _look([w], {"w1": [("4.84", .5, "rapid"), ("41h", .5, "tesseract"), ("434", .5, "rapid")]})
    assert w["text"] == "484" and said == [] and len(bad) == 1


def test_a_figure_with_a_nought_too_many_is_read_again():
    """`00.0` and `0.00` are one number; what is printed is asked of the spot."""
    assert not T._confirms("00.0", "0.00") and T._confirms("08.00", "08.00") and T._confirms("0.00", "0.00")
    ws = [word(1, "00.0", top=100)] + [word(k, "0.00", top=100 + 14 * k) for k in range(2, 7)]
    heard = {"w1": [("0.00", .95, "rapid")] * 4 + [("0.00", .9, "tesseract")] * 2 + [("00.0", .9, "rapid")]}
    bad, _j = T._judge_words(ws[:1], {"at": lambda w: "0.00", "spots": lambda x: {}}, {})
    T._read_again(bad, ws[:1], ws, {"again": lambda x, page: heard})
    said = {"doubt": [], "gone": set()}
    assert T._by_the_vote(bad, {"words": ws}, said) == [] and ws[0]["text"] == "0.00"


def test_a_separator_against_the_figure_stays():
    w = word(1, "2026·")
    bad, said = _look([w], {"w1": [("2026", .95, "rapid")] * 4 + [("2026", .9, "tesseract")]},
                      at=lambda w: "2026 -")
    assert w["text"] == "2026·" and "read_as" not in w and bad == []


def test_the_colon_of_a_label_that_ends_in_a_figure_stays():
    w = word(1, "21%:")
    label = {**word(2, "VAT"), "x0": w["x0"] - 24, "x1": w["x0"] - 4}
    heard = [("21%", .95, "rapid")] * 4 + [("21%", .9, "tesseract")]
    for ws, want in (([w, label], "21%:"), ([word(1, "21%:")], "21%")):
        bad = [{"id": "w1", "text": "21%:", "vote": ("21%", .9, len(heard), 2)}]
        assert T._by_the_vote(bad, {"words": ws}, {"doubt": [], "gone": set()}) == [] and ws[0]["text"] == want


def test_a_lost_point_is_not_settled_by_readings_without_it():
    w = word(1, "10000")
    heard = {"w1": [("10000", .95, "rapid")] * 5 + [("10000", .9, "tesseract")]}
    bad, said = _look([w], heard, at=lambda w: w["text"], lost={"w1": ""})
    assert said == [] and len(bad) == 1


def test_a_disputed_scan_figure_stays_in_the_file():
    """Owner decision: never blanked - the value, amber, both readings in its note."""
    from openpyxl import Workbook
    from app.services import excel_organized as EO
    ws = Workbook().active
    far, junk = ws.cell(1, 1, 18.5), ws.cell(2, 1, "~=~~")
    written = [(0, {"word_ids": ["w1"], "text": "$18.50", "value": 18.5}, far),
               (0, {"word_ids": ["w2"], "text": "~=~~"}, junk)]
    perc = {"pages": [{"page": 1, "words": [word(1, "$18.50"), word(2, "~=~~")]}]}
    EO.mark_review_cells(written, {"plan_source": {1: "as_printed"}}, None,
                         {1: [{"id": "w1", "text": "$18.50", "other": "$78.90"}]}, perc)
    assert far.value == 18.5 and "$78.90" in far.comment.text and far.fill.fill_type == "solid"
    assert junk.value == "~=~~" and junk.comment is not None
    assert not any("left empty" in c.comment.text for c in (far, junk))


def test_a_reread_figure_has_a_note_and_no_colour():
    from openpyxl import Workbook
    from app.services import excel_organized as EO
    cell = Workbook().active.cell(1, 1, 305.73)
    written = [(0, {"word_ids": ["w1"], "text": "$305.73", "value": 305.73}, cell)]
    EO.mark_review_cells(written, {"plan_source": {1: "as_printed"}}, None,
                         {1: [{"id": "w1", "text": "$305.73", "now": "$305.73", "why": "reread", "k": 6, "other": ""}]},
                         {"pages": [{"page": 1, "words": [word(1, "$305.73")]}]})
    assert cell.value == 305.73 and "NEEDS REVIEW" not in cell.comment.text and cell.fill.fill_type is None
