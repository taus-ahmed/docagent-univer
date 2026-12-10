"""RUN T21 phase 1, E2: white text (unit tests on tiny pages, no document).

A margin tag is a short white word beside PRINTED words. White words beside
white words are one heading or sentence in white ink: on DEV 51 of 51 "tags"
were the first short words of such a run, each cut into a cell of its own."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tests.test_fidelity_invariants import _boot  # noqa: E402

_boot()
import as_printed as AP  # noqa: E402
import structure_engine as S  # noqa: E402
import structure_geometry as G  # noqa: E402

WHITE, BLACK = [1.0, 1.0, 1.0], [0.0, 0.0, 0.0]


def _page(*words):
    ws, x = [], 40.0
    for k, (t, ink) in enumerate(words):
        ws.append({"id": f"w{k}", "text": t, "x0": x, "x1": x + 5.0 * len(t), "top": 100.0,
                   "bottom": 109.0, "baseline": 107.0, "size": 9.0, "color": ink})
        x += 5.0 * len(t) + 2.5
    return {"page": 1, "width": 612, "height": 792, "words": ws, "boxes": [],
            "lines": [{"id": "l1", "word_ids": [w["id"] for w in ws], "size": 9.0, "x0": 40.0,
                       "x1": x, "top": 100.0, "bottom": 109.0,
                       "text": " ".join(w["text"] for w in ws)}]}


def test_white_words_side_by_side_are_one_run():
    page = _page(("Loan", WHITE), ("Costs", WHITE))
    assert S._hidden_tags(page)[1] == []
    assert len(G.segments(page, page["lines"][0], gut=6.0)) == 1
    assert not AP._unit_break(page, *page["words"])


def test_a_white_tag_beside_printed_words_is_still_cut():
    page = _page(("Ent", WHITE), ("Current", BLACK), ("assets", BLACK))
    (lid, ws), = S._hidden_tags(page)[1]
    assert lid == "l1" and [w["text"] for w in ws] == ["Ent"]
    assert len(G.segments(page, page["lines"][0], gut=6.0)) == 2
    assert AP._unit_break(page, page["words"][0], page["words"][1])


def _cell(row, col, text, x0, rk=None):
    return {"row": row, "col": col, "text": text, "word_ids": [text], "_rk": rk, "_x": x0}


def _grid(cells):
    page = {"width": 612, "words": [{"id": c["text"], "x0": c["_x"], "x1": c["_x"] + 20,
                                     "top": 100.0 + 10 * (c["row"] // 2), "bottom": 108.0 + 10 * (c["row"] // 2)}
                                    for c in cells]}
    return {c["text"]: (c["row"], c["col"]) for c in S._page_grid(cells, page)}


def test_a_level_row_never_lands_on_a_tables_heading():
    """A right-hand row level with a left-hand row joins it only when its
    columns are free of EVERY cell there, the table's headings included."""
    body = [_cell(3, 1, "Fee", 60, "table"), _cell(3, 2, "9.50", 400, "table")]
    got = _grid([_cell(0, 2, "Others", 500), _cell(1, 0, "Tag", 40),
                 _cell(1, 1, "Costs", 70, "table"), _cell(1, 2, "Paid", 400, "table")] + body)
    assert got["Others"][0] != got["Tag"][0] or got["Others"][1] != got["Paid"][1]
    assert got["Paid"][1] == got["9.50"][1]
    # free columns: the two level rows still share one row
    got = _grid([_cell(0, 2, "Right", 500), _cell(1, 0, "Left", 40)] + body)
    assert got["Right"][0] == got["Left"][0]


def _fig(row, col, x1, span=2, align="right"):
    return {"row": row, "col": col, "colspan": span, "rowspan": 1, "align": align, "page": 1,
            "region": "r1", "role": "table", "x0": x1 - 30.0, "x1": x1, "text": "1.00"}


def test_a_piece_pushed_right_never_pulls_a_figure_out_of_its_column():
    """Cells on one right edge share the column MOST of them end in: a tick
    box squeezed one column right by its full row does not move the others."""
    figs = [_fig(r, 5, 296.0) for r in range(4)]
    pushed, filler = _fig(4, 7, 297.0, span=1), _fig(4, 6, 286.0, span=1, align="left")
    answers = [_fig(r, 7, 336.0, span=1, align="left") for r in range(3)]   # row 3 has none
    AP._unify_columns(figs + [pushed, filler] + answers, 10.0)
    assert all((c["col"], c["colspan"]) == (5, 2) for c in figs)


def test_two_cells_on_one_right_edge_still_share_the_rightmost_column():
    a, b = _fig(0, 4, 296.0, span=1), _fig(1, 5, 297.0, span=1)
    AP._unify_columns([a, b], 10.0)
    assert a["col"] == b["col"] == 5
