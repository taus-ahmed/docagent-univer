"""RUN T21 Phase 2 (run 28): a form's boxes stand in the columns of their
printed edges on every row, and empty tick boxes take no column. Invented words."""
from __future__ import annotations

from tests.harness import bootstrap as bs

bs.bootstrap()

import box_starts as B  # noqa: E402
import empty_ticks as ET  # noqa: E402
import structure_engine as S  # noqa: E402


def _plans(*rows):
    """rows of (left edge, width) -> what `_form_field_columns` is given"""
    return [[({}, [], [], [], None, w, float(x)) for x, w in row] for row in rows]


def test_two_fields_on_one_edge_are_one_wider_field():
    got = S._form_field_columns(_plans([(36, 2), (330, 2), (450, 2)], [(330, 2), (450, 2)],
                                       [(330, 2), (450, 2), (450, 1)]))
    assert got == {(0, 0): 0, (0, 1): 2, (0, 2): 4, (1, 0): 2, (1, 1): 4,
                   (2, 0): 2, (2, 1): 4, (2, 2): 6}


def test_the_field_after_a_shared_edge_starts_past_both():
    got = S._form_field_columns(_plans([(36, 2), (36, 1), (300, 2)], [(36, 2), (300, 2)]))
    assert got[(0, 2)] == got[(1, 1)] == 3


def test_fields_out_of_the_order_of_their_edges_have_no_shared_columns():
    assert S._form_field_columns(_plans([(300, 2), (36, 2)])) is None


ROWS = [[(0, 40), (1, 90), (2, 330), (3, 380)], [(2, 330), (3, 380), (7, 450), (8, 500)]]


def _right_row(own):
    """A form of two rows, the second printed wholly on the right half."""
    cells, words = [], []
    for r, row in enumerate(ROWS):
        for col, x in row:
            wid = f"w{len(words)}"
            words.append(dict(id=wid, text="x", x0=x, x1=x + 20, top=20.0 * r, bottom=20.0 * r + 8))
            c = dict(row=r, col=col, word_ids=[wid], _rk="form", _rid="r1", role="label", value="x")
            if own:
                c["_fcol"] = True
            cells.append(c)
    page = dict(page=1, width=600, height=800, words=words)
    return [c["col"] for c in S._page_grid(cells, page) if c["row"] == 1]


def test_a_row_of_right_hand_boxes_keeps_the_boxes_columns():
    assert _right_row(True) == [2, 3, 7, 8]


def test_without_columns_of_its_own_it_closes_up_to_the_grid_as_before():
    assert max(_right_row(False)) == 3


def _ticks(second="[ ]"):
    def c(row, col, value, wid, **kw):
        return dict(row=row, col=col, value=value, word_ids=[wid], **kw)
    return [[c(0, 0, "Moss", "a"), c(0, 1, "[ ]", "b"), c(0, 2, "Fern", "c"),
             c(1, 0, "Long title", "d", colspan=3)],
            [c(0, 0, "Moss", "e"), c(0, 1, second, "f"), c(0, 2, 12.0, "g")]]


def test_empty_boxes_take_no_column_and_stay_with_their_label():
    pages = _ticks()
    assert ET.take_out(pages) == 2
    assert pages[0][0]["value"] == "Moss"            # the label's own lines are marked first
    ET.write_back(pages)
    assert not any("_boxes" in c for page in pages for c in page)
    assert [(c["col"], c["value"]) for c in pages[0]] == [(0, "Moss [ ]"), (1, "Fern"), (0, "Long title")]
    assert pages[0][0]["word_ids"] == ["a", "b"] and pages[0][2]["colspan"] == 2
    assert pages[1][1]["col"] == 1 and pages[1][1]["value"] == 12.0


def _starts(*texts):
    ws = [dict(id=t, text=t, x0=30.0 * i, x1=30.0 * i + 25, top=90, bottom=98) for i, t in enumerate(texts)]
    return B.starts(dict(words=ws, boxes=[], lines=[dict(word_ids=list(texts))]))


def test_a_starred_note_after_a_figure_is_a_text_of_its_own():
    assert _starts("24.69", "*MOSSY") == set(["*MOSSY"])
    assert _starts("24.69", "*") == set() and _starts("Moss", "*MOSSY") == set()


def test_a_ticked_box_or_a_value_keeps_the_column():
    for v in ("[X]", "7", 7.0):
        pages = _ticks(v)
        assert ET.take_out(pages) == 1 and pages[1][1]["col"] == 1 and pages[1][1]["value"] == v
        assert pages[0][1]["col"] == 2               # the empty box of the other page went, not the column


def test_a_box_with_no_label_before_it_keeps_the_column():
    pages = _ticks()
    pages[1].pop(0)
    assert ET.take_out(pages) == 1 and pages[1][0]["value"] == "[ ]"
