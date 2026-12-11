"""RUN T21 phase 1 (run 19). Invented values.

  - words printed sideways are one text on the line they stand beside;
  - a drawn table that holds text only is a table (Organized);
  - a title printed over two boxes is never torn into their titles;
  - labels set on one left edge in a panel are left-aligned."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tests.test_fidelity_invariants import _boot  # noqa: E402

_boot()
import as_printed as AP  # noqa: E402
import drawn_table as DT  # noqa: E402
import letter_spacing as LS  # noqa: E402
import structure_engine as S  # noqa: E402
import structure_geometry as G  # noqa: E402
from tests.test_t21_p1_forms import _page, _w  # noqa: E402


# -- sideways words --------------------------------------------------------------

def _side(i, text, top, bottom, turn=90, x=40.0):
    return dict(_w(i, text, x, top), x1=x + 10, bottom=float(bottom), baseline=float(bottom),
                rotation=float(turn))


def _beside():
    return [_w(1, "First", 80, 100), _w(2, "Second", 80, 130), _w(3, "Third", 80, 160)]


def test_words_read_from_the_bottom_up_are_one_text_on_the_first_line_beside_them():
    ws = _beside() + [_side(8, "Vendor", 147, 180), _side(9, "name", 120, 145)]
    page = LS.join_page(_page(ws, boxes=[dict(x0=36, x1=54, top=95, bottom=185)]))
    assert [ln["text"] for ln in page["lines"]] == ["First", "Vendor name Second", "Third"]


def test_a_sideways_mark_in_no_drawn_cell_keeps_a_line_of_its_own():
    ws = _beside() + [_side(8, "Vendor", 147, 180), _side(9, "name", 120, 145)]
    page = LS.join_page(_page(ws))
    assert sorted(ln["text"] for ln in page["lines"]) == ["First", "Second", "Third", "Vendor name"]


def test_words_read_from_the_top_down_keep_their_order():
    ws = [_side(8, "Vendor", 120, 145, 270), _side(9, "name", 147, 170, 270)]
    assert [[w["text"] for w in r] for r in LS.turned_runs(ws)] == [["Vendor", "name"]]


def test_sideways_words_far_apart_or_in_another_band_are_not_one_text():
    assert LS.turned_runs([_side(8, "Vendor", 180, 210), _side(9, "name", 120, 145)]) == []
    assert LS.turned_runs([_side(8, "Vendor", 147, 180), _side(9, "name", 120, 145, x=60.0)]) == []


# -- a drawn table of text -------------------------------------------------------

EDGES = [30, 130, 330, 430]


def _text_table(bold=True, last="by post"):
    rows = [("Who", "What", "Why"), ("Mail room", "Parcels", last), ("Front desk", "Visitors", "at the door")]
    words, lines, boxes, n = [], [], [], 0
    for r, texts in enumerate(rows):
        top, line = 100 + 20 * r, []
        for k, t in enumerate(texts):
            boxes.append(dict(x0=EDGES[k], x1=EDGES[k + 1], top=top, bottom=top + 20))
            x = EDGES[k] + 6
            for piece in t.split():
                n += 1
                line.append(_w(n, piece, x, top + 5, 8.0, bold=bold and r == 0))
                x = line[-1]["x1"] + 2
        words += line
        lines.append(line)
    return _page(words, lines, boxes=boxes)


def test_a_drawn_table_holding_text_only_is_a_table_with_its_drawn_columns():
    page = _text_table()
    tables = [r for r in G.fallback_plan(page)["regions"] if r["kind"] == "table"]
    assert len(tables) == 1 and tables[0]["labels"] == ["Who", "What", "Why"]
    assert len(tables[0]["line_ids"]) == 3


def test_a_grid_whose_first_row_looks_like_the_others_is_not_one():
    page = _text_table(bold=False)
    assert DT.text_tables(page, page["lines"]) == []


def test_a_table_with_an_amount_is_left_to_the_figure_rules():
    page = _text_table(last="$1,250.00")
    assert DT.text_tables(page, page["lines"]) == []


def test_a_shaded_paragraph_inside_a_shaded_cell_is_not_a_cell_of_its_own():
    page = _text_table()
    want = [(b["x0"], b["x1"]) for b in DT.drawn_row(page, page["lines"][1])]
    page["boxes"] += [dict(x0=b["x0"] + 5, x1=b["x1"] - 5, top=b["top"], bottom=b["bottom"])
                      for b in list(page["boxes"])]
    assert [(b["x0"], b["x1"]) for b in DT.drawn_row(page, page["lines"][1])] == want


# -- a title over two boxes ------------------------------------------------------

def test_a_title_reaching_past_a_box_is_not_taken_word_by_word():
    ws = [_w(1, "SUPPLY", 200, 80), _w(2, "ORDER", 234, 80), _w(3, "Notes", 40, 80)]
    assert S._whole_runs([ws[0], ws[2]], ws) == [ws[2]]
    assert S._whole_runs(ws, ws) == ws


# -- labels on one left edge -----------------------------------------------------

def _panel(xs):
    box = dict(x0=30.0, x1=300.0, top=90.0, bottom=200.0)
    out = []
    for i, (x0, x1, t) in enumerate(xs):
        out.append(dict(text=t, x0=float(x0), x1=float(x1), top=100.0 + 15 * i, bottom=110.0 + 15 * i,
                        size=10.0, box=box, line=i, page=1, role="kv"))
        out.append(dict(text="Label", x0=36.0, x1=60.0, top=100.0 + 15 * i, bottom=110.0 + 15 * i,
                        size=10.0, box=box, line=i, page=1, role="kv"))
    AP._alignments(out)
    return [c["align"] for c in out[::2]]


def test_texts_starting_on_one_edge_and_ending_raggedly_are_left_aligned():
    assert _panel([(230, 275, "Customer"), (230, 284, "Quotation"), (230, 262, "Terms")]) == ["left"] * 3


def test_texts_ending_on_one_edge_stay_right_aligned():
    assert "left" not in _panel([(240, 290, "Customer"), (230, 290, "Quotation"), (255, 290, "Terms")])
