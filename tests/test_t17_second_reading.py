"""RUN T17, phase 3: what a second reading of a scanned page confirms."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend" / "engine"))
import two_readers as T  # noqa: E402


@pytest.mark.parametrize("first, other, same", [
    ("1,250.00", "1,250.00", True),
    ("1,250.00", "$1,250.00", True),
    ("98.00", "98.00 300", True),            # the neighbour's word caught too
    ("355.31", "355,31", True),              # a comma for the point
    ("103.99QR", "103.99", False),           # a pen tick glued to the figure
    ("S600", "$600", False),                 # the currency sign read as a letter
    ("1.006.50", "1,006.50", False),         # no figure is printed so
    ("4812.00", "(4812.00)", False),         # the other sees a negative
    ("1956718", "£1956718", False),          # a digit the other took for a sign
    ("return", "return", True),
    ("retum", "return", False),
    ("XCompany", "[X] Company", False),      # a ticked box
])
def test_what_confirms_a_word(first, other, same):
    assert T._confirms(first, other) is same


def word(i, text, x0=50, x1=90, top=100, conf=99.0):
    return {"id": f"w{i}", "text": text, "x0": x0, "x1": x1, "top": top, "bottom": top + 10, "conf": conf,
            "origin": "ocr"}


def judge(ws, at, spots=None, inked=(), lost=None):
    return T._judge_words(ws, {"at": lambda w: at.get(w["text"], ""), "spots": lambda x: {
        w["id"]: (spots or at).get(w["text"], "") for w in x}, "inked": lambda x: set(inked)}, lost or {})


def test_a_figure_with_ink_glued_to_it_is_written_as_the_other_reader_writes_it():
    w = word(1, "103.99QR")
    assert judge([w], {"103.99QR": "103.99"}) == ([], set())
    assert w["text"] == "103.99" and w["read_as"] == "103.99QR"


def test_both_readers_lose_the_same_faint_point():
    ws = [word(i, t, x1=90, top=100 + 14 * i) for i, t in enumerate(["134.00", "8.50", "10000", "70.46", "110.88"])]
    got = T._lost_points(ws, set())
    assert [(w["text"], o) for w, o in got] == [("10000", "")]
    # the model reads 100.00 there: both readings are said
    assert T._lost_points(ws, {100.0})[0][1] == "100.00"
    bad, _ = judge(ws, {w["text"]: w["text"] for w in ws}, lost={w["id"]: o for w, o in got})
    assert [b["text"] for b in bad] == ["10000"]


def test_a_column_of_whole_numbers_has_lost_nothing():
    ws = [word(i, t, x1=90, top=100 + 14 * i) for i, t in enumerate(["134.00", "8.50", "7.25", "1200", "1300", "1400"])]
    assert T._lost_points(ws, set()) == []


def test_a_word_under_a_stamp_is_doubtful_though_both_readers_agree():
    ws = [word(1, "18823"), word(2, "Lili"), word(3, "Northway")]
    same = {w["text"]: w["text"] for w in ws}
    bad, _ = judge(ws, same, inked=("w1", "w2", "w3"))
    assert [(b["text"], b.get("why")) for b in bad] == [("18823", "ink"), ("Lili", "ink")]


def test_a_garbled_word_is_flagged_on_a_page_both_readers_read_differently():
    good = ["Department", "Location", "Insurance", "Dental", "Health", "Optional"]
    garbled = ["Deputmen", "Locatian", "Icsurance", "Dentel", "Healch", "Opuonal"]
    ws = [word(i, t, conf=100.0) for i, t in enumerate(garbled)]
    bad, _ = judge(ws, dict(zip(garbled, good)))
    assert len(bad) == 6
    # a clean page with one word read otherwise by one reader, once: no flag
    ws = [word(i, t, conf=100.0) for i, t in enumerate(good * 5 + ["Dentist"])]
    assert judge(ws, {**{g: g for g in good}, "Dentist": "Dentisl"}, {"Dentist": ""}) == ([], set())


def test_ink_is_colour_over_dark_print():
    np = pytest.importorskip("numpy")
    from PIL import Image
    a = np.full((60, 300, 3), 255, "uint8")
    a[20:40:3, 10:60] = 0                              # plain print
    a[20:40:3, 110:160] = 0                            # print with a red stroke over it
    a[10:50, 120:128] = (225, 150, 150)
    a[20:40:3, 210:260] = (200, 60, 60)                # a word printed in red
    ws = [{"id": k, "text": t, "x0": x, "x1": x + 50, "top": 20, "bottom": 40}
          for k, t, x in (("a", "12.50", 10), ("b", "34.10", 110), ("c", "41.20", 210))]
    assert T._inked(Image.fromarray(a), ws, 1.0, 1.0) == {"b"}
    ws[2]["text"] = "RECEIVE"                          # the letters of a coloured stamp
    assert T._inked(Image.fromarray(a), ws, 1.0, 1.0) == {"b", "c"}


def test_colour_that_is_no_ink_over_the_print():
    """RUN T21 P4: the tint of the paper, the fringe of a screen's letters and
    print in its own colour are not a stamp."""
    np = pytest.importorskip("numpy")
    from PIL import Image
    w = [{"id": "a", "text": "26.54", "x0": 10, "x1": 110, "top": 10, "bottom": 50}]
    base = np.full((60, 120, 3), 255, "uint8")

    def seen(a):
        return T._inked(Image.fromarray(a), w, 1.0, 1.0)
    tinted = base.copy()
    tinted[:] = (240, 220, 190)
    fringe, own, ink = base.copy(), base.copy(), base.copy()
    for x in range(14, 106, 16):
        for a in (tinted, fringe, ink):
            a[14:46, x:x + 3] = 0
        fringe[14:46, x - 3:x] = (255, 190, 120)
        fringe[14:46, x + 3:x + 6] = (120, 190, 255)
        own[14:46, x:x + 3] = (60, 20, 100)
        own[14:46, x - 3:x], own[14:46, x + 3:x + 6] = (150, 110, 190), (150, 110, 190)
    ink[26:32, 5:115] = (220, 60, 60)
    assert seen(tinted) == seen(fringe) == seen(own) == set()
    assert seen(ink) == {"a"}


def test_every_doubt_is_said_in_a_cell_or_on_the_layout_check():
    from openpyxl import Workbook
    from app.services.excel_organized import mark_review_cells
    ws = Workbook().active
    one, two = ws.cell(row=1, column=1, value="Mode 4l"), ws.cell(row=2, column=1, value=12.5)
    lay = {"plan_source": {1: "rules"}, "flags": []}
    written = [(0, {"word_ids": ["w1", "w2"], "text": "Mode 4l", "value": "Mode 4l"}, one),
               (0, {"word_ids": ["w3"], "text": "12.5", "value": 12.5}, two)]
    doubt = {1: [{"id": "w1", "text": "Mode", "other": "Made"}, {"id": "w2", "text": "4l", "other": "41"},
                 {"id": "w9", "text": "77", "other": ""}]}
    out = mark_review_cells(written, lay, None, doubt)
    assert out["layout"] == 1 and "Made" in one.comment.text and "41" in one.comment.text
    assert two.comment is None
    assert len(lay["flags"]) == 1 and '"77"' in lay["flags"][0]


def test_a_second_reading_that_fails_leaves_every_figure_in_doubt(monkeypatch):
    from app.services import excel_organized as X

    def broken(*a):
        raise OSError("no tool")
    monkeypatch.setattr(T, "reconcile_perception", broken)
    perc = {"pages": [{"page": 1, "words": [word(1, "12.50"), word(2, "Total")]}]}
    assert [d["text"] for d in X._second_reading(perc, "a.pdf", {})[1]] == ["12.50"]


def test_money_read_with_a_point_for_its_comma_is_doubtful():
    import two_readers as TR
    def words(*ts):
        return [{"id": i, "text": t, "x0": 400, "x1": 440, "top": 20 * i, "bottom": 20 * i + 9} for i, t in enumerate(ts)]
    ws = words("$2,310", "1,050", "$1,360", "60", "820", "405", "1.475", "$4.31875")
    assert [(w["text"], o) for w, o in TR._lost_points(ws, set())] == [("1.475", "1,475"), ("$4.31875", "4,318.75")]
    assert TR._lost_points(ws, {1.475, 4.31875}) == []                     # the model reads it so too
    assert TR._lost_points(words("1,112.40", "2,399.10", "3.00", "$1.475", "1.311", "1.402", "2.000"), set()) == []   # prices
    assert [o for _w, o in TR._lost_points(words("$2.417.36", "12.40", "99.10", "3.00", "$4.31875"), set())] == ["4,318.75"]
    assert TR._clean_figure("$4.318.75", ("$4.31875",)) == ""
    assert TR._clean_figure("$4.318.75", ("$4.31875", "$4,318.75")) == "$4,318.75"
