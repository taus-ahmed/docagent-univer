"""RUN T21 phase 1 (run 21): what is one text stays one, what is two stays two.
Invented values.

  - a sentence that opens with a word and a colon and wraps is one text, in
    both downloads; a label with its value is still two cells;
  - a date printed in words is never cut at a column's edge;
  - a column heading does not take the first record's name into its cell;
  - small type beside a larger line is its superscript only next to a large
    word; a word printed half a point high stays with its neighbours."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tests.test_t21_p1_stacked import _seg, _texts  # noqa: E402
from tests.test_t21_p1_forms import _page, _w  # noqa: E402

import as_printed as AP  # noqa: E402
import perception as P  # noqa: E402
import structure_engine as S  # noqa: E402


def _pair(label, value, y, line, gap=3.0, x=20):
    a = _seg(10 * line + 1, line, label, x, y)
    v = _seg(10 * line + 2, line, value, a["x1"] + gap, y)
    return [a, v]


# As Printed ────────────────────────────────────────────────────────────────
def test_a_wrapped_sentence_with_a_colon_is_one_cell():
    segs = _pair("NOTE TO SELLER:", "Please send two copies", 100, 0) + [
        _seg(21, 1, "of this form to the office with the goods", 20, 111),
        _seg(31, 2, "and the bill.", 20, 122)]
    got = _texts(segs)
    assert len(got) == 1 and got[0].startswith("NOTE TO SELLER: Please send two copies")
    assert "of this form" in got[0] and got[0].endswith("and the bill.")


def test_a_label_its_value_and_the_next_text_are_not_a_sentence():
    far = _pair("Ship via:", "Any carrier", 100, 0, gap=40) + [_seg(21, 1, "or by post with the goods now", 20, 111)]
    assert "Any carrier" in _texts(far)                        # the value stands apart
    short = _pair("Ship via:", "Any carrier", 100, 0) + [_seg(21, 1, "or post", 20, 111)]
    assert "Any carrier" in _texts(short)                      # the next line ends before the value
    figure = _pair("Ship via:", "125.50", 100, 0) + [_seg(21, 1, "or by post with the goods now", 20, 111)]
    assert "125.50" in _texts(figure)


def test_a_heading_does_not_take_the_first_name_of_its_column():
    def row(y, line, name, bold):
        return [_seg(10 * line + 1, line, "03/13", 20, y), _seg(10 * line + 2, line, name, 80, y, bold=bold),
                _seg(10 * line + 3, line, "125.50", 300, y)]
    head = [_seg(1, 0, "Security Name", 80, 100, bold=True), _seg(2, 0, "Amount", 300, 100, bold=True)]
    segs = head + row(111, 1, "Alder Transfer", True) + row(122, 2, "Birch Royalty", True)
    got = _texts(segs)
    assert "Security Name" in got and "Alder Transfer" in got


def test_a_title_over_two_lines_is_still_one_cell():
    segs = [_seg(1, 0, "Nonresident", 80, 100, bold=True), _seg(2, 1, "Payments", 80, 111, bold=True),
            _seg(3, 3, "plain words below", 80, 160)]
    assert "Nonresident\nPayments" in _texts(segs)


def test_the_words_of_a_date_are_marked_as_one():
    ws = [_w(1, "Value", 20, 100), _w(2, "May", 60, 100)]
    ws.append(_w(3, "1,", ws[-1]["x1"] + 2, 100))
    ws.append(_w(4, "2031", ws[-1]["x1"] + 2, 100))
    assert AP._inside_dates(ws) == {2, 3}
    ws[-1] = _w(4, "2031", ws[-2]["x1"] + 30, 100)             # another column's year
    assert AP._inside_dates(ws) == set()


# Organized ─────────────────────────────────────────────────────────────────
def _rows(*lines):
    """lines: [(words of piece, role), ...] per printed line."""
    return [({"size": 10.0, "baseline": 110.0 + 11 * i}, list(p)) for i, p in enumerate(lines)]


def _ws(i, text, x, y):
    return _seg(i, 0, text, x, y)["words"]


def test_organized_keeps_the_sentence_whole_and_what_stands_beside_it():
    lab = _ws(1, "NOTE TO SELLER:", 20, 100)
    val = _ws(2, "Please send two copies", lab[-1]["x1"] + 3, 100)
    rows = _rows([(lab, "label"), (val, "value")],
                 [(_ws(3, "of this form to the office with the goods", 20, 111), "text"),
                  (_ws(4, "ORDER", 400, 111), "text")],
                 [(_ws(5, "and the bill.", 20, 122), "text")])
    got = S._sentences_whole(rows)
    said = [[" ".join(w["text"] for w in ws) for ws, _r in pieces] for _ln, pieces in got]
    assert said == [["NOTE TO SELLER: Please send two copies of this form to the office with the goods "
                     "and the bill."], ["ORDER"]]


def test_organized_leaves_a_label_and_its_value_alone():
    lab = _ws(1, "Ship via:", 20, 100)
    val = _ws(2, "Any carrier", lab[-1]["x1"] + 3, 100)
    rows = _rows([(lab, "label"), (val, "value")], [(_ws(3, "Terms net thirty days from now", 20, 111), "text")])
    assert S._sentences_whole(rows) == rows


# lines ─────────────────────────────────────────────────────────────────────
def _at(i, text, x, base, size):
    return dict(_w(i, text, x, base - size, size), baseline=base, size=size)


def test_small_type_far_from_a_large_line_is_not_its_superscript():
    big = [_at(1, "Effective", 20, 120, 10), _at(2, "date", 75, 120, 10), _at(3, "printed", 110, 120, 10)]
    below = [_at(6, "Amount", 420, 119, 4.5)]
    small = [_at(4, "Closing", 380, 111, 4.5), _at(5, "965.08", 420, 111, 4.5)]
    lines = [[w["text"] for w in ln] for ln in P.lines_of(big + below + small)]
    assert ["Closing", "965.08"] in lines and ["Effective", "date", "printed", "Amount"] in lines


def test_a_mark_beside_a_large_word_is_still_its_superscript():
    big = [_at(1, "Rate", 20, 120, 10), _at(2, "each", 60, 120, 10)]
    mark = _at(3, "1", big[0]["x1"] + 1, 114, 5)
    assert [w["text"] for w in P.lines_of(big + [mark])[0]] == ["Rate", "1", "each"]


def test_a_word_printed_half_a_point_high_stays_with_its_neighbours():
    month = _at(2, "May", 60, 100.0, 4)
    day = _at(3, "1,", month["x1"] + 1, 99.4, 4)
    year = _at(4, "2031", day["x1"] + 1, 100.0, 4)
    left = [_at(1, "Description", 10, 100.0, 4), month, day, year]
    right = [_at(5, "Settlement", 300, 98.2, 4), _at(6, "Symbol", 350, 98.2, 4)]
    lines = [[w["text"] for w in ln] for ln in P.lines_of(left + right)]
    assert ["Description", "May", "1,", "2031"] in lines
    assert ["Settlement", "Symbol"] in lines


def test_a_scanned_word_is_not_moved_to_the_line_beside_it():
    def build(origin):
        month = _at(2, "Alder", 60, 100.0, 4)
        stray = _at(3, "Birch", month["x1"] + 1, 98.8, 4)
        out = [_at(1, "Total", 30, 100.0, 4), month, stray, _at(5, "Cedar", 300, 98.2, 4), _at(6, "Elm", 350, 98.2, 4)]
        return [dict(w, origin=origin) for w in out]

    def lines(origin):
        ws = build(origin)
        return [[w["text"] for w in ln] for ln in P._beside_their_words([ws[:2], ws[2:]], 1.3)]
    assert lines("native") == [["Total", "Alder", "Birch"], ["Cedar", "Elm"]]
    assert lines("ocr") == [["Total", "Alder"], ["Birch", "Cedar", "Elm"]]


def test_small_scanned_words_are_not_judged_as_superscripts():
    big = [_at(1, "Alder", 20, 120, 10)]
    far = _at(2, "Birch", 380, 111, 4.5)
    assert not P._set_against([far], big, 10)
    assert P._set_against([dict(far, origin="ocr")], big, 10)


def test_a_heading_level_with_another_tables_figures_is_whole():
    """The figures level with a heading's second line belong to a table far away."""
    segs = [_seg(1, 0, "Percent of", 20, 100), _seg(2, 1, "Holding", 20, 111),
            _seg(3, 1, "125.50", 300, 111), _seg(4, 1, "310.75", 380, 111)]
    assert not AP._heading_over_record(segs[0], segs[1], segs)
    near = segs[:2] + [_seg(3, 1, "125.50", 90, 111), segs[3]]
    assert AP._heading_over_record(near[0], near[1], near)


def test_letters_stacked_in_a_condensed_face_are_one_word():
    """The font names a size of 3.5 for letters that stand 6 points high."""
    import letter_spacing as LS
    ws = [dict(_w(i, t, 20, 100 + 5.2 * i, 6), size=3.5) for i, t in enumerate("CODE")]
    assert len(LS.stacked_runs(ws)) == 1
