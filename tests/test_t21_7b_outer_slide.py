"""RUN T21 7B (run 97): two faults inside a white-gap panel's own layout.

OUTER_REACH: `_outer_figures` moved a panel's edge figures to the panel's
last column even when only a cell printed LEFT of them (a marker set between
two headings) made that column, so the figures left their heading.
SECTION_SLIDE_LEFT: a section line inside a table pushed each printed
segment right to a free column and, out of columns, joined the segment into
the last cell (`Foreign Stock` + a legend figure 130 pt away). Invented
geometry."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend" / "engine"))
import structure_engine as S  # noqa: E402


def _w(i, text, x0, x1, top=100.0):
    return {"id": i, "text": text, "x0": x0, "x1": x1, "top": top, "bottom": top + 4.5}


def _panel(marker=True):
    """a label column, two figure columns under `This Period` / `Year-to-Date`,
    and (optionally) a marker `8` printed between the two headings that the
    panel's layout put in a column of its own (col 4)."""
    ws = [_w("h1", "This Period", 312, 333, 110), _w("h2", "Year-to-Date", 354, 377, 110)]
    cells = [{"row": 0, "col": 1, "text": "This Period", "word_ids": ["h1"]},
             {"row": 0, "col": 2, "text": "Year-to-Date", "word_ids": ["h2"]}]
    for k in range(4):
        y = 120 + 6 * k
        ws += [_w(f"l{k}", "Label", 212, 260, y), _w(f"a{k}", "1.00", 315, 334, y),
               _w(f"b{k}", "2.00", 358, 379, y)]
        cells += [{"row": k + 1, "col": 0, "text": "Label", "word_ids": [f"l{k}"]},
                  {"row": k + 1, "col": 1, "value": 1.0, "word_ids": [f"a{k}"]},
                  {"row": k + 1, "col": 2, "value": 2.0, "word_ids": [f"b{k}"]}]
    if marker:
        ws.append(_w("m", "8", 342, 347, 109.5))
        cells.append({"row": 0, "col": 4, "text": "8", "word_ids": ["m"]})
    return cells, {w["id"]: w for w in ws}


def test_marker_left_of_the_figures_gives_them_no_column(monkeypatch):
    monkeypatch.setattr(S, "OUTER_REACH", True)
    cells, by_word = _panel()
    S._outer_figures(cells, by_word)
    assert {c["col"] for c in cells if c.get("value") == 2.0} == {2}     # under Year-to-Date


def test_switch_off_keeps_the_old_move(monkeypatch):
    monkeypatch.setattr(S, "OUTER_REACH", False)
    cells, by_word = _panel()
    S._outer_figures(cells, by_word)
    assert {c["col"] for c in cells if c.get("value") == 2.0} == {4}


def test_figures_one_column_further_still_join_the_edge_column(monkeypatch):
    """the rule's own purpose: edge figures pushed apart by a line of three
    pieces end in ONE column, the furthest that reaches their edge."""
    monkeypatch.setattr(S, "OUTER_REACH", True)
    cells, by_word = _panel(marker=False)
    cells[-1]["col"] = 3                    # one edge figure pushed a column further
    S._outer_figures(cells, by_word)
    assert {c["col"] for c in cells if c.get("value") == 2.0} == {3}


def _kv_above(cells, by_word):
    """run 98, the real page: a key/value line above the table whose figure,
    printed on the same right edge, the kv layout put one column further
    (label col 2, figure col 3), and the headings marked as headings."""
    for c in cells[:2]:
        c["kind"] = "header"
    by_word["kl"] = _w("kl", "Your Value:", 212, 272, 84)
    by_word["kv"] = _w("kv", "$225.00", 334, 379, 84)
    cells += [{"row": 10, "col": 2, "text": "Your Value:", "word_ids": ["kl"]},
              {"row": 11, "col": 3, "value": 225.0, "word_ids": ["kv"]}]


def test_heading_moves_with_its_figures(monkeypatch):
    monkeypatch.setattr(S, "OUTER_REACH", True)
    cells, by_word = _panel()
    _kv_above(cells, by_word)
    S._outer_figures(cells, by_word)
    col = {c.get("text") or c.get("value"): c["col"] for c in cells if c["row"] in (0, 1, 11)}
    assert col["Year-to-Date"] == col[2.0] == col[225.0] == 3     # heading over its figures
    assert col["This Period"] == col[1.0] == 1                     # the inner column untouched
    assert col["8"] == 4                                           # the marker is not a target


def test_a_heading_not_over_the_figures_stays(monkeypatch):
    monkeypatch.setattr(S, "OUTER_REACH", True)
    cells, by_word = _panel()
    _kv_above(cells, by_word)
    by_word["h2"] = _w("h2", "Year-to-Date", 300, 330, 110)       # printed left of the figures
    S._outer_figures(cells, by_word)
    assert next(c for c in cells if c.get("text") == "Year-to-Date")["col"] == 2


def test_slide_left_frees_the_last_column():
    row = {0: ["Description"], 2: ["Value"], 3: ["Portfolio"], 4: ["Foreign Stock"]}
    ci = S._slide_left(row, 4)
    assert ci == 4 and 4 not in row
    assert row == {0: ["Description"], 1: ["Value"], 2: ["Portfolio"], 3: ["Foreign Stock"]}


def test_slide_left_moves_only_the_run_next_to_the_free_column():
    row = {1: ["a"], 3: ["b"], 4: ["c"]}
    assert S._slide_left(row, 4) == 4
    assert row == {1: ["a"], 2: ["b"], 3: ["c"]}


def test_slide_left_with_no_free_column_keeps_the_old_join():
    row = {0: ["a"], 1: ["b"], 2: ["c"]}
    assert S._slide_left(row, 2) == 2
    assert row == {0: ["a"], 1: ["b"], 2: ["c"]}


def test_slide_left_loses_no_word():
    row = {0: ["a"], 2: ["b", "c"], 3: ["d"]}
    before = sorted(w for v in row.values() for w in v)
    S._slide_left(row, 3)
    assert sorted(w for v in row.values() for w in v) == before


@pytest.mark.parametrize("name", ["OUTER_REACH", "SECTION_SLIDE_LEFT"])
def test_switches_ship_off(name):
    """off until the fidelity heading fault is gone on a full DEV build (run 97)"""
    assert getattr(S, name) is False
