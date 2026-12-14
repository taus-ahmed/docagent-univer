"""RUN T21 7B: a label that opens with a colon word (`Less: Accum.
Depreciation    $118,800`) is ONE label when its line holds nothing else but
one figure: the colon word does not take the rest of the label as its value.
A label/value pair on a line with more pieces (`Joint Owner: JOE MEMBER ...
Total Deposits for 200`), with a digit in its value, or with text instead of
the figure stays a pair. Shared by As Printed and Organized
(`structure_engine.colon_prefix`)."""
import structure_engine as S


def _w(text, x0, size=9.0):
    return {"text": text, "x0": x0, "x1": x0 + 5.0 * len(text), "top": 306.2,
            "bottom": 315.2, "size": size, "id": f"{text}@{x0}"}


def _seg(*items):
    return [_w(t, x) for t, x in items]


LABEL = _seg(("Less:", 52.8), ("Accum.", 76.8), ("Depreciation", 109.3))
FIGURE = _seg(("$118,800", 521.7))


def _fix(seg, line):
    return S.colon_prefix(S.split_pairs(seg), line, seg)


def test_split_alone_reads_a_pair():
    # what the rule corrects: without its line, the colon word is a label
    assert [r for _, r in S.split_pairs(LABEL)] == ["label", "value"]


def test_colon_word_and_text_before_one_figure_are_one_label():
    got = _fix(LABEL, [LABEL, FIGURE])
    assert len(got) == 1 and got[0][1] == "label"
    assert [w["text"] for w in got[0][0]] == ["Less:", "Accum.", "Depreciation"]


def test_a_bracketed_negative_and_a_detached_sign_count_as_one_figure():
    assert len(_fix(LABEL, [LABEL, _seg(("(1,300)", 500.0))])) == 1
    assert len(_fix(LABEL, [LABEL, _seg(("$", 500.0), ("118,800", 510.0))])) == 1


def test_switch_off_keeps_the_pair():
    saved = S.COLON_PREFIX
    S.COLON_PREFIX = False
    try:
        assert len(_fix(LABEL, [LABEL, FIGURE])) == 2
    finally:
        S.COLON_PREFIX = saved


def test_value_with_a_digit_stays_a_pair():
    seg = _seg(("Account:", 14.4), ("****7743", 47.8))
    assert len(_fix(seg, [seg, FIGURE])) == 2


def test_more_pieces_on_the_line_keep_the_pair():
    seg = _seg(("Owner:", 14.4), ("JOE", 60.0), ("MEMBER", 80.0))
    other = _seg(("Total", 300.0), ("Deposits", 330.0))
    assert len(_fix(seg, [seg, other, FIGURE])) == 2


def test_text_after_the_figure_is_not_this_rule():
    assert len(_fix(LABEL, [FIGURE, LABEL])) == 2


def test_text_instead_of_a_figure_keeps_the_pair():
    assert len(_fix(LABEL, [LABEL, _seg(("Pending", 521.7))])) == 2


def test_a_large_marker_number_is_no_figure_of_the_line():
    # a callout's marker `7` (18 pt) beside a 5.85 pt paragraph that opens
    # with a colon label keeps the paragraph's pair
    small = [dict(w, size=5.85) for w in _seg(("transfers:", 119.0), ("In", 174.1), ("case", 180.0))]
    marker = [dict(_w("7", 496.6), size=18.0)]
    assert len(_fix(small, [small, marker])) == 2


def test_a_lone_colon_label_is_untouched():
    seg = _seg(("Department:", 14.4))
    assert _fix(seg, [seg, FIGURE]) == S.split_pairs(seg)


# FIX CI RED 2: the words after the colon starting at a printed column edge
# ------------------------------------------------------------------------

def _starts(x, n):
    """left x of `n` printed lines starting at `x`, and of the label's line"""
    return [52.8] + [x] * n


def test_text_at_a_column_edge_other_lines_start_at_stays_two_cells():
    # T15 L2's page: `Less:` at the label edge, `Accumulated depreciation`
    # at the items' indent edge (seven item lines start there), one figure
    seg = _seg(("Less:", 60.0), ("Accumulated", 90.0), ("depreciation", 150.0))
    fig = _seg(("(1,300)", 470.0))
    assert len(S.colon_prefix(S.split_pairs(seg), [seg, fig], seg, _starts(90.0, 7))) == 2


def test_label_words_at_a_word_space_still_join():
    # the balance sheets: `Accum.` follows `Less:` at a word space and no
    # other line starts at its x
    assert len(S.colon_prefix(S.split_pairs(LABEL), [LABEL, FIGURE], LABEL,
                              _starts(30.0, 7))) == 1
    # one other line starting there by chance is no column edge
    assert len(S.colon_prefix(S.split_pairs(LABEL), [LABEL, FIGURE], LABEL,
                              _starts(76.8, 1))) == 1


def test_edge_switch_off_is_run_76s_rule():
    saved = S.COLON_PREFIX_EDGE
    S.COLON_PREFIX_EDGE = False
    try:
        seg = _seg(("Less:", 60.0), ("Accumulated", 90.0), ("depreciation", 150.0))
        fig = _seg(("(1,300)", 470.0))
        assert len(S.colon_prefix(S.split_pairs(seg), [seg, fig], seg, _starts(90.0, 7))) == 1
    finally:
        S.COLON_PREFIX_EDGE = saved
