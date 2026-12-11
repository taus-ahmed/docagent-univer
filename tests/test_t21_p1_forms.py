"""RUN T21 phase 1 (run 15): rows of forms and ruled tables. Unit tests on tiny
pages of one rule each, plus one property over the tracked real PDFs.

  - a word set vertically (one letter under another) is one word on one row;
  - a field several lines high reads from its first line;
  - two drawn boxes with words printed between them are one table, not two
    panels;
  - a lone amount right of a block ends in the block's last column."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tests.test_fidelity_invariants import _boot  # noqa: E402

_boot()
import letter_spacing as LS  # noqa: E402
import structure_engine as S  # noqa: E402
import tall_fields as TF  # noqa: E402


def _w(i, text, x, top, size=10.0, **kw):
    return {"id": f"w{i}", "text": text, "x0": float(x), "x1": x + 0.5 * size * len(text),
            "top": float(top), "bottom": top + size, "baseline": top + size, "size": size,
            "page": 1, "origin": "text", **kw}


def _page(words, lines=None, **kw):
    import perception as P
    groups = lines or [[w] for w in words]
    return {"page": 1, "width": 612, "height": 792, "words": words, "boxes": [], "edges": {"h": [], "v": []},
            "lines": [P.line_record(g, f"p1l{i}", 1) for i, g in enumerate(groups)], **kw}


# -- a word set vertically ----------------------------------------------------

def _stack(step, size=4.0):
    return [_w(i, t, 458, 189 + i * step, size) for i, t in enumerate("Code")]


def test_letters_set_tight_one_under_another_are_one_word_on_the_first_line():
    ws = _stack(3.5)
    new = LS.join_words(ws + [_w(9, "12b", 400, 187, 7.0)])
    assert [w["text"] for w in new] == ["Code", "12b"]
    assert (new[0]["top"], new[0]["bottom"]) == (ws[0]["top"], ws[0]["bottom"])


def test_a_column_of_one_letter_codes_is_never_a_word():
    ws = _stack(4.8)                               # rows of a list: 1.2 of the size
    assert LS.join_words(ws) is ws


def test_letters_with_a_word_printed_against_them_are_not_a_stack():
    ws = _stack(3.5)
    ws.append(_w(8, "x1", ws[1]["x1"] + 0.5, ws[1]["top"], 4.0))
    assert LS.stacked_runs(ws) == []


# -- a field several lines high -------------------------------------------------

def _form():
    block = _w(1, "A NAME 1 STREET A TOWN", 38, 91.6, origin="widget")
    block.update(x1=330.0, bottom=155.6, baseline=153.6)
    amount = _w(2, "2,321.00", 332, 139, origin="widget")
    amount.update(bottom=154.3, baseline=152.3)
    return block, amount


def test_a_block_field_reads_from_its_first_line_and_leaves_the_line_at_its_foot():
    block, amount = _form()
    page = _page([block, amount], [[block, amount]])
    new = TF.raise_page(page)
    assert [ln["word_ids"] for ln in new["lines"]] == [["w1"], ["w2"]]
    assert len({ln["id"] for ln in new["lines"]}) == 2
    top = {ln["word_ids"][0]: ln for ln in new["lines"]}
    assert top["w1"]["bottom"] < top["w2"]["top"]          # no longer level with the amount
    assert sorted(w["text"] for w in new["words"]) == sorted(w["text"] for w in page["words"])


def test_a_one_line_field_and_a_printed_word_are_left_alone():
    _b, amount = _form()
    page = _page([amount, _w(3, "text", 40, 139)])
    assert TF.raise_page(page) is page
    perc = {"pages": [page]}
    assert TF.raise_blocks(perc) is perc


# -- two boxes with words between them are one table -----------------------------

def _boxes(between=()):
    """Two titled drawn boxes on one height; `between` = texts printed in the
    gap, level with their lines."""
    ws, n = [], 0
    for x, word in ((50, "label"), (400, "answer")):
        ws.append(_w(n, "Title", x + 2, 186))
        n += 1
        for k in range(4):
            ws.append(_w(n, word, x + 2, 206 + 20 * k))
            n += 1
    for k, t in enumerate(between):
        ws.append(_w(n, t, 260, 206 + 20 * k))
        n += 1
    edges = {"h": [[x0, x1, y] for x0, x1 in ((50, 180), (400, 560)) for y in (200, 300)], "v": []}
    return _page(ws, edges=edges)


def test_boxes_with_an_empty_gap_stay_panels():
    assert [len(b) for b in S._panel_bands(_boxes())] == [2]


def test_values_printed_between_the_boxes_make_them_one_table():
    assert S._panel_bands(_boxes(["1.00", "2.00", "3.00"])) == []


@pytest.mark.parametrize("rel", [
    "tests/test_pdfs/FORM-W2-2023.pdf",
    "tests/test_pdfs/round2/201403_cfpb_closing-disclosure_cover-H25B.pdf",
    "tests/test_pdfs/round2/201403_cfpb_loan-estimate_fixed-rate-loan-sample-H24B.pdf",
])
def test_no_real_page_has_a_word_in_the_gap_between_two_panels(rel):
    import perception as P
    for page in P.read_document(ROOT / rel)["pages"]:
        for band in S._panel_bands(page):
            inside = {i for p in band for i in p["word_ids"]}
            for p, q in zip(band, band[1:]):
                top, bot = max(p["_box"][2], q["_box"][2]), min(p["_box"][3], q["_box"][3])
                assert not [w["text"] for w in page["words"] if w["id"] not in inside
                            and p["x1"] < (w["x0"] + w["x1"]) / 2 < q["x0"]
                            and top < (w["top"] + w["bottom"]) / 2 < bot]


# -- the grid's last column -------------------------------------------------------

def _cell(row, col, w):
    return {"row": row, "col": col, "word_ids": [w["id"]], "text": w["text"], "_rk": "kv", "_rid": "r1"}


def test_a_lone_amount_right_of_spread_headings_goes_under_the_last_of_them():
    heads = [_w(i, t, x, 100) for i, (t, x) in enumerate(
        (("ITEM", 34), ("QTY", 350), ("PRICE", 409), ("AMOUNT", 530)))]
    amount = _w(9, "5.00", 580, 120)
    label, total = _w(10, "SUM", 352, 140), _w(11, "5.00", 580, 140)
    more = [_w(30 + k, "5.00", 580, 180 + 20 * k) for k in range(2)]
    name = _w(12, "to", 60, 80)
    cells = [_cell(0, 1, name)] + [_cell(1, c, w) for c, w in zip((0, 3, 6, 8), heads)] \
        + [_cell(2, 10, amount), _cell(3, 3, label), _cell(3, 10, total)] \
        + [_cell(5 + k, 10, w) for k, w in enumerate(more)]
    # seven used columns cannot close up into four: the headings stay spread
    cells += [_cell(4, c, _w(20 + c, "n", 40 + 30 * c, 160)) for c in (4, 5)]
    out = {c["word_ids"][0]: c["col"] for c in S._page_grid(cells, _page([
        name, *heads, amount, label, total, _w(24, "n", 160, 160), _w(25, "n", 190, 160), *more]))}
    assert out["w9"] == out["w3"] and out["w11"] == out["w3"]
    assert out["w10"] == out["w1"]
