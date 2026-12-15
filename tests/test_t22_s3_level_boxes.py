"""RUN T22 step 3: an OCR box drawn at the wrong height (twice or half its
neighbour's) but centred on its neighbour is levelled to it at the reader
boundary (perception.level_odd_boxes), so one printed line is one line.
Synthetic geometry only."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "backend", ROOT / "backend" / "engine"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import perception as P  # noqa: E402


def w(text, x0, x1, top, bottom, origin="ocr"):
    return {"text": text, "x0": x0, "x1": x1, "top": top, "bottom": bottom,
            "baseline": bottom, "size": bottom - top, "origin": origin,
            "rotation": 0.0, "page": 1, "id": f"{text}{x0}"}


def page():
    # one printed line: the second word's box took in 4 pt of ink above and
    # below (a rule, the line above), so its baseline is 4 pt low
    return [w("Alpha", 60, 100, 561, 568.5), w("beta", 105, 140, 556, 573),
            w("01/02/2019", 190, 240, 561, 568.5), w("$3.00", 320, 365, 561, 568.5),
            # the next printed line, 11 pt below
            w("Gamma", 60, 110, 579, 586.5), w("7", 230, 240, 579, 586.5),
            w("$9.00", 320, 365, 579, 586.5)]


def texts(lines):
    return [[x["text"] for x in sorted(ln, key=lambda x: x["x0"])] for ln in lines]


def test_the_old_reading_split_the_line():
    ws = page()
    got = texts(P.lines_of(ws, 0.5))
    assert ["Alpha", "01/02/2019", "$3.00"] in got and ["beta"] in got


def test_an_inflated_box_is_levelled_and_the_line_is_one():
    ws = page()
    assert P.level_odd_boxes(ws) == 1
    beta = next(x for x in ws if x["text"] == "beta")
    assert beta["baseline"] == 568.5 and beta["size"] == 7.5 and beta["box_levelled"]
    assert beta["x0"] == 105 and beta["x1"] == 140          # x and text stay
    assert texts(P.lines_of(ws, 0.5))[0] == ["Alpha", "beta", "01/02/2019", "$3.00"]


def test_a_shrunk_box_inside_its_neighbour_is_levelled():
    ws = [w("122", 534, 552, 139, 147), w("W", 557, 564, 139, 147),
          w("Main", 569, 592, 139, 143.5), w("Town", 532, 580, 152, 160),
          w("KS", 585, 596, 152, 160)]
    assert P.level_odd_boxes(ws) == 1
    assert texts(P.lines_of(ws, 0.5))[0] == ["122", "W", "Main"]


def test_a_large_word_on_a_small_words_baseline_is_not_levelled():
    # a 24 pt heading beside an 8 pt caption sharing its BASELINE: the
    # centres are 8 pt apart, so the heading is a real large word
    ws = [w("TOTAL", 60, 160, 100, 124), w("note", 165, 190, 116, 124),
          w("a", 60, 70, 140, 148), w("b", 80, 90, 140, 148), w("c", 100, 110, 140, 148)]
    assert P.level_odd_boxes(ws) == 0
    assert next(x for x in ws if x["text"] == "TOTAL")["size"] == 24


def test_a_far_word_is_not_a_neighbour():
    ws = page()
    ws[1]["x0"], ws[1]["x1"] = 400, 440       # far right, past three heights
    ws[3]["x0"], ws[3]["x1"] = 250, 290
    assert P.level_odd_boxes(ws) == 0


def test_text_layer_words_are_never_touched():
    ws = [dict(x, origin="text") for x in page()]
    assert P.level_odd_boxes(ws) == 0
    assert next(x for x in ws if x["text"] == "beta")["baseline"] == 573


def test_switch_is_a_bool():
    # shipped OFF in run 3 (twin regressions not yet classified); run 4 turns
    # it on and changes this to `is True`
    assert isinstance(P.LEVEL_ODD_BOXES, bool)


def test_an_ordinary_word_is_not_pulled_onto_a_shrunk_neighbour():
    # run 4: a body word of ordinary height beside a SHRUNK box (the reader
    # lost its ascenders) - the shrunk box is the wrong one, so the ordinary
    # word keeps its own box (the old rule copied the shrunk box onto it)
    body = [w(t, 40 + 30 * i, 65 + 30 * i, 400, 406.5) for i, t in enumerate("abcdefgh")]
    ws = body + [w("eror,", 290, 312, 401.5, 406.2), w("the", 315, 327, 400, 406.6)]
    P.level_odd_boxes(ws)
    the = next(x for x in ws if x["text"] == "the")
    assert not the.get("box_levelled") and the["top"] == 400


def test_a_box_over_two_printed_lines_is_left_as_read():
    # run 4: fine print set 8 pt apart, one swollen box 15 pt tall reaching
    # over BOTH lines - which line it belongs to is a guess, so it stays
    upper = [w(t, 40 + 40 * i, 70 + 40 * i, 400, 406.5) for i, t in enumerate("abcd")]
    lower = [w(t, 40 + 40 * i, 70 + 40 * i, 408.5, 415) for i, t in enumerate("efgh")]
    tall = w("made", 200, 225, 400.5, 415.5)
    ws = upper + lower + [tall, w("x", 230, 240, 404, 410.5)]
    P.level_odd_boxes(ws)
    assert not tall.get("box_levelled") and tall["top"] == 400.5


def test_a_second_reading_crops_the_ink_the_reader_drew():
    """Run 5: two_readers re-reads crops of the word boxes. A levelled box
    re-flowed that crop (`112.06` re-read `11206`, `6` re-read `9` on two
    DEV scans): inside `ink_boxes` every levelled word stands on the box the
    reader drew, and leaves with its levelled box for the line builder."""
    ws = page()
    P.level_odd_boxes(ws)
    beta = next(x for x in ws if x["text"] == "beta")
    alpha = next(x for x in ws if x["text"] == "Alpha")
    with P.ink_boxes(ws):
        assert (beta["top"], beta["bottom"], beta["size"]) == (556, 573, 17)
        assert (alpha["top"], alpha["bottom"]) == (561, 568.5)     # not levelled: untouched
    assert (beta["top"], beta["bottom"], beta["baseline"], beta["size"]) == (561, 568.5, 568.5, 7.5)


def test_the_reconcile_stage_reads_inside_the_ink_boxes():
    import inspect
    import two_readers as TR
    src = inspect.getsource(TR.reconcile_perception)
    assert src.index("ink_boxes") < src.index("_second_look_at") < src.index("ink.__exit__") \
        < src.index("_relined(p)")
