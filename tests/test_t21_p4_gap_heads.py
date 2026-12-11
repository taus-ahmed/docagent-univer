"""RUN T21 Phase 4: a heading word printed over the GAP between two headings
of a stacked heading's bottom line is a group heading over both, not a
column of its own. A heading printed only on the upper line over a column of
values stays a column."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend" / "engine"))
import structure_geometry as G  # noqa: E402


def w(i, text, x0, x1, top):
    return {"id": i, "text": text, "x0": x0, "x1": x1, "top": top, "bottom": top + 7,
            "size": 7, "origin": "text"}


def page_of(lines):
    words = [x for ln in lines for x in ln]
    return {"words": words,
            "lines": [{"id": f"L{k}", "word_ids": [x["id"] for x in ln], "size": 7}
                      for k, ln in enumerate(lines)]}


def col(x0, x1):
    return {"x0": x0, "x1": x1, "align": "right", "numeric": True}


# `Current` over Hours/Earnings at left, `YTD` over the gap of Hours | Earnings at right
UPPER = [w("u1", "Current", 150, 180, 100), w("u2", "YTD", 232, 246, 100)]
BOTTOM = [w("b0", "Description", 20, 64, 108), w("b1", "Hours", 120, 140, 108),
          w("b2", "Earnings", 160, 192, 108), w("b3", "Hours", 204, 224, 108),
          w("b4", "Earnings", 254, 286, 108)]
ROW = [w("r0", "Regular", 20, 50, 120), w("r1", "80.00", 120, 140, 120),
       w("r2", "1,200.00", 160, 192, 120), w("r3", "800.00", 202, 224, 120),
       w("r4", "12,000.00", 250, 286, 120)]
ROW2 = [w("s0", "Overtime", 20, 54, 130), w("s1", "4.00", 124, 140, 130),
        w("s2", "90.00", 170, 192, 130), w("s3", "40.00", 204, 224, 130),
        w("s4", "900.00", 262, 286, 130)]


def test_gap_heading_is_a_group_over_its_two_neighbours():
    page = page_of([UPPER, BOTTOM, ROW, ROW2])
    heads = page["lines"][:2]
    data = [ROW, ROW2]
    found = G.gap_heads(page, heads, data)
    assert [[x["text"] for x in sg] for sg, _ in found] == [["YTD"]]
    left, right = found[0][1]
    assert (left["text"], right["text"]) == ("Hours", "Earnings")
    assert left["x1"] <= 232 and right["x0"] >= 246


def test_column_made_by_the_gap_word_alone_goes():
    page = page_of([UPPER, BOTTOM, ROW, ROW2])
    heads = page["lines"][:2]
    cols = [col(18, 70), col(110, 145), col(150, 196), col(198, 228),
            col(229, 248), col(249, 290)]
    found = G.gap_heads(page, heads, [ROW, ROW2])
    out = G._drop_word_columns(cols, [sg for sg, _ in found], heads, [ROW, ROW2], page)
    assert len(out) == 5
    assert out[3]["x1"] == out[4]["x0"]        # the width goes to the neighbours
    assert cols[4]["x0"] == 229                # the caller's columns are not changed


def test_top_aligned_heading_with_values_under_it_stays_a_column():
    upper = [w("u1", "Current", 150, 180, 100), w("u2", "Rate", 232, 246, 100)]
    row = ROW + [w("r5", "15.00", 232, 246, 120)]
    page = page_of([upper, BOTTOM, row])
    assert G.gap_heads(page, page["lines"][:2], [row]) == []


def test_word_over_a_heading_is_not_a_gap_heading():
    upper = [w("u1", "Gross", 122, 142, 100)]
    page = page_of([upper, BOTTOM, ROW])
    assert G.gap_heads(page, page["lines"][:2], [ROW]) == []


def test_single_heading_line_has_no_gap_heading():
    page = page_of([BOTTOM, ROW])
    assert G.gap_heads(page, page["lines"][:1], [ROW]) == []


def test_a_drawn_column_is_never_dropped():
    page = page_of([UPPER, BOTTOM, ROW, ROW2])
    heads = page["lines"][:2]
    cols = [col(18, 70), col(110, 145), col(150, 196), col(198, 228),
            dict(col(229, 248), drawn=True), col(249, 290)]
    found = G.gap_heads(page, heads, [ROW, ROW2])
    assert len(G._drop_word_columns(cols, [sg for sg, _ in found], heads, [ROW, ROW2], page)) == 6


def test_a_one_line_heading_between_two_stacked_headings_is_no_group():
    # `Document / Type`, `Bank Name`, `Account / Type`, `Amount`: `Bank Name`
    # stands over the gap of the two `Type`s, but each `Type` is the second
    # line of a heading printed on Bank Name's own line - a heading among
    # headings, never a group over them
    upper = [w("u0", "Document", 20, 58, 100), w("u1", "Bank", 90, 108, 100),
             w("u2", "Name", 110, 132, 100), w("u3", "Account", 160, 192, 100),
             w("u4", "Amount", 240, 270, 100)]
    bottom = [w("b0", "Type", 20, 38, 108), w("b1", "Type", 160, 178, 108)]
    page = page_of([upper, bottom])
    assert G.gap_heads(page, page["lines"][:2], []) == []


def test_a_word_on_the_bottom_line_itself_is_no_group():
    # one printed line `TOTAL GROSS ... TOTAL TAXES` read as two lines because
    # `GROSS` and `TAXES` reach a little lower: the second `TOTAL` stands over
    # the gap of `GROSS | TAXES` but on their own line - it is TAXES' word
    upper = [w("u0", "TOTAL", 20, 44, 100), w("u1", "TOTAL", 150, 174, 100)]
    bottom = [dict(w("b0", "GROSS", 47, 72, 100), bottom=108.5),
              dict(w("b1", "TAXES", 176, 200, 100), bottom=108.4)]
    page = page_of([upper, bottom])
    assert G.gap_heads(page, page["lines"][:2], []) == []


def test_a_gap_with_two_upper_words_side_by_side_holds_no_group():
    # the bottom line lost the headings between `Description` and `Earnings`
    # (a poor reading): two upper words stand side by side over that one gap,
    # each heading a column of its own - neither is a group over the gap
    upper = [w("u0", "EARNINGS", 60, 92, 100), w("u1", "YTD", 150, 160, 100)]
    bottom = [w("b0", "Description", 10, 40, 108), w("b1", "Earnings", 170, 200, 108)]
    page = page_of([upper, bottom])
    assert G.gap_heads(page, page["lines"][:2], []) == []
