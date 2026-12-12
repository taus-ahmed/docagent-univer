"""RUN T21 P7B (run 82): one-height rows of a REPEATED record are one row.

A name in large type and `<label>: <id> | <label>: <id>` in small type,
printed at one height, are built as two lines; when the page repeats that
arrangement record after record they are one row (structure_engine.
_one_height_records). A single such pair (a letterhead, a callout) is left
as it is: runs 56-58 merged single pairs and moved rows that were right."""
from __future__ import annotations

from tests.harness import bootstrap as bs

bs.bootstrap()

import structure_engine as S  # noqa: E402


def _w(t, x0, top, bottom):
    return dict(id=f"{t}{x0}{top}", text=t, x0=x0, x1=x0 + 6 * len(t), top=top, bottom=bottom,
                baseline=bottom, size=bottom - top)


def _record(y, name, ref):
    big = [([_w(name, 50, y, y + 14)], "text")]
    small = [([_w("Ref:", 400, y + 4, y + 12)], "label"), ([_w(ref, 430, y + 4, y + 12)], "value")]
    body = [([_w("Wages", 50, y + 30, y + 38)], "label"), ([_w("1,200.00", 200, y + 30, y + 38)], "value")]
    return [({"id": f"s{y}"}, small), ({"id": f"b{y}"}, big), ({"id": f"w{y}"}, body)]


def _texts(row):
    return [" ".join(w["text"] for w in ws) for ws, _r in row[1]]


def test_a_repeated_record_is_one_row_per_record_left_to_right():
    rows = _record(80, "Ann", "QX-9") + _record(220, "Bo", "QX-7") + _record(360, "Cy", "QX-2")
    got = S._one_height_records(rows)
    assert len(got) == 6
    assert _texts(got[0]) == ["Ann", "Ref:", "QX-9"]
    assert _texts(got[2]) == ["Bo", "Ref:", "QX-7"]
    assert _texts(got[1]) == ["Wages", "1,200.00"]


def test_a_single_pair_is_left_as_it_is():
    # a letterhead's large name beside a small `Ref:` line: printed once
    rows = _record(80, "Ann", "QX-9")
    assert S._one_height_records(rows) == rows


def test_no_character_is_lost_or_added():
    rows = _record(80, "Ann", "QX-9") + _record(220, "Bo", "QX-7")
    before = sorted(w["id"] for _l, ps in rows for ws, _r in ps for w in ws)
    after = sorted(w["id"] for _l, ps in S._one_height_records(rows) for ws, _r in ps for w in ws)
    assert before == after


def test_a_right_line_on_an_edge_of_other_content_keeps_its_row():
    # run 58: another line (not of the pairs) starts where the small line
    # starts - a column the page supports - so the pairs stay apart
    rows = _record(80, "Ann", "QX-9") + _record(220, "Bo", "QX-7")
    rows.append(({"id": "d"}, [([_w("Date:", 402, 500, 508)], "label"),
                               ([_w("May", 440, 500, 508)], "value")]))
    assert len(S._one_height_records(rows)) == len(rows)


def _legend(y, n, head):
    num = [([_w(n, 393, y + 2, y + 16)], "text")]
    hd = [([_w(head, 416, y, y + 10)], "text")]
    body1 = [([_w("General details about", 416, y + 11, y + 21)], "text")]
    body2 = [([_w("Rate and term shown", 416, y + 22, y + 32)], "text")]
    return [({"id": f"h{y}"}, hd), ({"id": f"n{y}"}, num), ({"id": f"b1{y}"}, body1),
            ({"id": f"b2{y}"}, body2)]


def test_a_legend_heading_keeps_its_number_although_its_body_shares_its_edge():
    # run 83: a numbered legend; each heading's explanation lines start on
    # the heading's edge straight under it - the record's body, not a column
    rows = _legend(100, "1", "Payoff") + _legend(200, "2", "Escrow") + _legend(300, "3", "Fees")
    got = S._one_height_records(rows)
    assert len(got) == 9
    assert _texts(got[0]) == ["1", "Payoff"]
    assert _texts(got[3]) == ["2", "Escrow"]


def test_a_line_on_the_edge_after_a_gap_still_counts():
    rows = _legend(100, "1", "Payoff") + _legend(200, "2", "Escrow")
    rows.append(({"id": "d"}, [([_w("Date:", 418, 500, 510)], "label"),
                               ([_w("May", 450, 500, 510)], "value")]))
    assert len(S._one_height_records(rows)) == len(rows)


def test_one_type_size_stays_apart():
    # two lines in one type at one height were cut by a gutter or a panel
    # edge, not by type size
    def rec(y):
        a = [([_w("Ann", 50, y, y + 10)], "text")]
        b = [([_w("Ref:", 400, y, y + 10)], "label")]
        return [({"id": f"a{y}"}, a), ({"id": f"b{y}"}, b)]
    rows = rec(80) + rec(200)
    assert len(S._one_height_records(rows)) == 4


def test_a_line_under_another_stays_a_row_of_its_own():
    def rec(y):
        top = [([_w("Ann", 50, y, y + 14)], "text")]
        under = [([_w("Ref:", 400, y + 13, y + 21)], "label")]
        return [({"id": f"t{y}"}, top), ({"id": f"u{y}"}, under)]
    rows = rec(80) + rec(200)
    assert len(S._one_height_records(rows)) == 4


def test_a_sentence_is_never_pulled_into_a_row():
    def rec(y):
        data = [([_w("Period:", 50, y, y + 14)], "label")]
        words = "see the statement in its new organized format.".split()
        sent = [([_w(t, 300 + 40 * k, y + 3, y + 11) for k, t in enumerate(words)], "text")]
        return [({"id": f"d{y}"}, data), ({"id": f"s{y}"}, sent)]
    rows = rec(80) + rec(200)
    assert len(S._one_height_records(rows)) == 4


def test_records_in_regions_of_their_own_repeat_across_the_page():
    # each record is often a region of its own: the repetition is the
    # PAGE's (its built lines), so one pair in this region is merged
    rows = _record(80, "Ann", "QX-9")
    words = [w for _l, ps in _record(80, "Ann", "QX-9") + _record(220, "Bo", "QX-7")
             for p, _r in ps for w in p]
    page = {"words": words,
            "lines": [{"word_ids": [w["id"]]} for w in words]}
    pp = S._one_height_edge_pairs(page)
    assert len(pp) == 2
    got = S._one_height_records(rows, pp)
    assert _texts(got[0]) == ["Ann", "Ref:", "QX-9"]
    # a page that prints the arrangement once merges nothing
    one = {"words": words[:4], "lines": [{"word_ids": [w["id"]]} for w in words[:4]]}
    assert S._one_height_records(rows, S._one_height_edge_pairs(one)) == rows


def test_switch_is_on_after_the_dev_build():
    # run 84: full DEV build + golden replay measured; only the repeated-record
    # documents changed, nothing lost (T21_PROGRESS run 84)
    assert S.ONE_HEIGHT_RECORDS is True
