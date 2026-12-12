"""RUN T21 7B (run 103): OUTER_DIGIT_EDGE - `_outer_figures` measures a
figure's right edge at its last DIGIT.

A panel holding two tables one under the other: a summary whose second figure
column ends on the panel's outer edge, and a holdings table whose percent
column is printed further left, `41%` above `13` and `9` with the digits
lined up and the percent sign hanging past them. The sign reached the outer
edge, so `41%` (and the total `79%`) were taken for outer figures and moved to
the summary's last column, one column right of `13`. Invented geometry, at
the sizes of the page where it was found."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend" / "engine"))
import structure_engine as S  # noqa: E402


def _w(i, text, x0, x1, top):
    return {"id": i, "text": text, "x0": x0, "x1": x1, "top": top, "bottom": top + 4.4}


def _panel():
    ws, cells = [], []

    def add(i, text, x0, x1, row, col, value=None):
        ws.append(_w(i, text, x0, x1, 100 + 6 * row))
        c = {"row": row, "col": col, "text": text, "word_ids": [i]}
        if value is not None:
            c["value"] = value
        cells.append(c)

    for k in range(4):                    # the summary: label, two figure columns
        add(f"l{k}", "Label", 417, 445, k, 0)
        add(f"a{k}", "40.00", 523, 535, k, 2, 40.0)
        add(f"b{k}", "395.72", 567, 580, k, 3, 395.72)
    add("hv", "Value", 548, 558, 6, 1)
    add("hp", "Portfolio", 565, 581, 6, 2)
    for k, (pct, val, x0, x1) in enumerate([("41%", 41.0, 571.0, 580.1), ("13", 13.0, 571.0, 576.0),
                                            ("9", 9.0, 574.0, 576.0), ("79%", 79.0, 571.0, 579.8)]):
        r = 7 + k
        add(f"d{k}", "Holding", 417, 450, r, 0)
        add(f"v{k}", "30,178", 544, 558, r, 1, 30178.0)
        add(f"p{k}", pct, x0, x1, r, 2, val)
    return cells, {w["id"]: w for w in ws}


def _col(cells, text):
    return next(c["col"] for c in cells if c.get("text") == text)


def test_percent_stays_with_the_figures_its_digits_line_up_with(monkeypatch):
    monkeypatch.setattr(S, "OUTER_DIGIT_EDGE", True)
    cells, by_word = _panel()
    S._outer_figures(cells, by_word)
    assert _col(cells, "41%") == _col(cells, "13") == _col(cells, "79%") == 2
    assert {c["col"] for c in cells if c.get("text") == "395.72"} == {3}


def test_switch_off_keeps_the_old_move(monkeypatch):
    monkeypatch.setattr(S, "OUTER_DIGIT_EDGE", False)
    cells, by_word = _panel()
    S._outer_figures(cells, by_word)
    assert _col(cells, "41%") == _col(cells, "79%") == 3 and _col(cells, "13") == 2


def test_a_column_of_percents_is_still_one_outer_group(monkeypatch):
    """every figure on the edge ends in a sign: they line up with each other
    and still move together into the panel's last column"""
    monkeypatch.setattr(S, "OUTER_DIGIT_EDGE", True)
    ws, cells = [], []
    for k, (t, col) in enumerate([("41%", 2), ("13%", 2), ("9%", 1)]):
        x0 = 571.0 if len(t) == 3 else 575.5
        ws += [_w(f"l{k}", "Label", 417, 445, 100 + 6 * k), _w(f"p{k}", t, x0, 580.1, 100 + 6 * k)]
        cells += [{"row": k, "col": 0, "text": "Label", "word_ids": [f"l{k}"]},
                  {"row": k, "col": col, "text": t, "value": float(t[:-1]), "word_ids": [f"p{k}"]}]
    moved = S._outer_figures(cells, {w["id"]: w for w in ws})
    assert moved == 1 and _col(cells, "9%") == 2


@pytest.mark.parametrize("text,x0,x1,lo,hi", [
    ("41%", 571.0, 580.1, 575.5, 576.8),     # the sign takes about 4 of its 9 pt
    ("13", 571.0, 576.0, 576.0, 576.0),      # no sign: the printed edge
    ("(1,234)", 500.0, 530.0, 530.0, 530.0),  # only a percent sign hangs
    ("%", 500.0, 505.0, 505.0, 505.0),        # no digit: the printed edge
    ("Total", 500.0, 520.0, 520.0, 520.0),
])
def test_digit_edge(text, x0, x1, lo, hi):
    assert lo <= S._digit_edge(text, x0, x1) <= hi


def test_ships_on():
    assert S.OUTER_DIGIT_EDGE is True
