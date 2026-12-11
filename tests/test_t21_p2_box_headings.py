"""RUN T21 Phase 2 (run 27): a form's box headings, and a closing line of label
and figure pairs under a narrower table. Invented words only."""
from __future__ import annotations

from tests.harness import bootstrap as bs

bs.bootstrap()

import box_starts as B  # noqa: E402
import structure_geometry as G  # noqa: E402


def _line(texts, x=10.0, size=8, gap=2.0, y=100.0, **kw):
    ws = []
    for k, t in enumerate(texts):
        w = len(t) * 4.0
        ws.append(dict(id=f"w{k}", text=t, x0=x, x1=x + w, top=y - size, bottom=y, baseline=y, size=size, **kw))
        x += w + gap
    return ws


def _page(ws, boxes):
    ln = {"id": "l0", "word_ids": [w["id"] for w in ws], "text": " ".join(w["text"] for w in ws),
          "x0": ws[0]["x0"], "x1": ws[-1]["x1"], "top": 92, "bottom": 100, "baseline": 100, "size": 8}
    return {"page": 1, "width": 600, "height": 800, "words": ws, "lines": [ln],
            "boxes": [dict(x0=a, x1=b, top=90, bottom=90 + h) for a, b, h in boxes]}


WORDS = "12 Moss gathered on wooden fences 13 Moss gathered on stone garden walls".split()


def _two_boxes(h=24, **kw):
    ws = _line(WORDS, **kw)
    cut = ws[6]["x0"] - 1.0
    return _page(ws, [(ws[0]["x0"] - 2, cut, h), (cut, ws[-1]["x1"] + 2, h)])


def test_the_headings_of_two_form_boxes_are_no_sentence():
    page = _two_boxes()
    assert not G.features(page, page["lines"][0], 8.0)["prose"]


def test_the_same_words_in_a_tall_panel_are_running_text():
    page = _two_boxes(h=200)
    assert G.features(page, page["lines"][0], 8.0)["prose"]


def test_the_second_box_starts_its_own_cell():
    page = _two_boxes()
    assert B.starts(page) == {"w6"}
    got = B.split_boxes({"pages": [page]})["pages"][0]
    assert [len(s) for s in G.segments(got, got["lines"][0], 8.0)] == [6, 7]


def test_a_rule_drawn_through_a_sentence_does_not_cut_it():
    ws = _line("Moss gathered on fences".split())
    cut = ws[2]["x0"] - 1.0
    page = _page(ws, [(ws[0]["x0"] - 2, cut, 24), (cut, ws[-1]["x1"] + 2, 24)])
    assert B.starts(page) == set()


def test_one_box_and_a_scan_are_left_alone():
    ws = _line(WORDS)
    perc = {"pages": [_page(ws, [(8, 500, 24)])]}
    assert B.split_boxes(perc) is perc
    assert B.starts(_two_boxes(origin="ocr")) == set()


def _ruled(rule_at=100.0, until=100.0, extra=None):
    """Two ruled columns; the second one's heading is centred, its amounts
    are at the right edge and stand two sheet columns further on."""
    words, cells = [], []

    def put(row, col, text, value, x0, x1):
        wid, y = f"w{len(words)}", 10.0 + 12 * row
        words.append(dict(id=wid, text=text, x0=x0, x1=x1, top=y - 4, bottom=y + 4))
        cells.append(dict(page=1, row=row, col=col, value=value, text=text, word_ids=[wid], x0=x0, x1=x1))
    put(0, 0, "Elm", "Elm", 10, 40)
    put(0, 1, "Sum", "Sum", 140, 160)
    for r, v in ((1, 41.5), (2, 7.25)):
        put(r, 0, "Oak", "Oak", 10, 40)
        put(r, 3, str(v), v, 180, 198)
    edges = [(0, until, rule_at)] + ([extra] if extra else [])
    return cells, {1: {"words": words, "edges": {"v": edges, "h": []}}}


def _is_num(c):
    return isinstance(c["value"], float)


def test_a_centred_heading_stands_over_the_amounts_of_its_ruled_column():
    import ruled_heading as RH
    cells, pages = _ruled()
    assert RH.stand(cells, pages, _is_num, span=False) == 1
    assert cells[1]["col"] == 3 and [c["col"] for c in cells if _is_num(c)] == [3, 3]
    cells, pages = _ruled()
    RH.stand(cells, pages, _is_num, span=True)
    assert (cells[1]["col"], cells[1]["colspan"]) == (1, 3)


def test_without_the_rules_the_heading_stays():
    import ruled_heading as RH
    for kw in ({"rule_at": 5.0}, {"until": 12.0}, {"extra": (0, 100, 170.0)}):
        cells, pages = _ruled(**kw)
        assert RH.stand(cells, pages, _is_num, span=False) == 0, kw
        assert cells[1]["col"] == 1


TWO = [{"x0": 10, "x1": 100}, {"x0": 100, "x1": 300}]


def test_more_pairs_than_columns_is_no_record():
    ws = _line("Gross to date: $58.00 Tax to date: $22.00".split())
    assert G.crowded_pairs(ws, TWO)
    assert not G.crowded_pairs(ws, TWO + [{"x0": 300, "x1": 400}, {"x0": 400, "x1": 500}])


def test_one_pair_or_a_record_with_a_colon_stays_in_the_table():
    assert not G.crowded_pairs(_line("Net pay: $58.00".split()), TWO)
    assert not G.crowded_pairs(_line("Ref: 41 sent to: Elm $22.00".split()), TWO)
