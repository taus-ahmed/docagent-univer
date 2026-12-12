"""RUN T21 7B (run 100): a section line inside a table whose segments find
every column right of their own taken. Before, the last segment was JOINED
into the last cell (two printed facts in one cell). With SECTION_OVERFLOW it
stands in the next column past the table (the ladder's N+1); no other cell
moves and no word is lost. Synthetic geometry only."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "backend", ROOT / "backend" / "engine"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
import structure_engine as S  # noqa: E402

COLS = [{"x0": 0, "x1": 100, "align": "left"},
        {"x0": 110, "x1": 220, "align": "left"},
        {"x0": 230, "x1": 320, "align": "right"}]


def _w(wid, text, x0, x1, top):
    return {"id": wid, "text": text, "x0": float(x0), "x1": float(x1),
            "top": float(top), "bottom": float(top + 10),
            "baseline": float(top + 8), "size": 10.0}


def _ln(lid, ws, date=False, n_amounts=0):
    return {"id": lid, "word_ids": [w["id"] for w in ws],
            "x0": min(w["x0"] for w in ws), "x1": max(w["x1"] for w in ws),
            "top": ws[0]["top"], "bottom": ws[0]["bottom"],
            "baseline": ws[0]["baseline"], "text": " ".join(w["text"] for w in ws),
            "date": date, "n_amounts": n_amounts, "pair": False, "size": 10.0}


def _run(monkeypatch, on, last=("Gamma", 400, 440)):
    monkeypatch.setattr(S, "SECTION_OVERFLOW", on)
    monkeypatch.setattr(S, "SECTION_SLIDE_LEFT", False)
    row = [_w("a1", "REF01", 0, 40, 20), _w("a2", "04/01/2026", 110, 170, 20),
           _w("a3", "100.00", 280, 320, 20)]
    sec = [_w("s1", "Alpha", 0, 30, 40), _w("s2", "Beta", 240, 270, 40),
           _w("s3", last[0], last[1], last[2], 40)]
    row2 = [_w("b1", "REF02", 0, 40, 60), _w("b2", "04/02/2026", 110, 170, 60),
            _w("b3", "200.00", 280, 320, 60)]
    lines = [_ln("l1", row, True, 1), _ln("l2", sec), _ln("l3", row2, True, 1)]
    words = row + sec + row2
    page = {"page": 1, "width": 612.0, "height": 792.0, "words": words,
            "lines": lines, "edges": {"h": [], "v": []},
            "_by_id": {w["id"]: w for w in words}}
    region = {"id": "r1", "kind": "table", "line_ids": ["l1", "l2", "l3"],
              "header_line_ids": [], "group_header_line_ids": [],
              "columns": [dict(c) for c in COLS], "labels": ["Ref", "Date", "Amount"]}
    cells, _n = S._place_table(region, page, lines, row0=0, order={}, body={},
                               prev_tables=[])
    return cells


def _by_text(cells):
    return {(c.get("text") if c.get("text") is not None else c.get("value")): c
            for c in cells}


def _section_cells(cells):
    sec_ids = {"s1", "s2", "s3"}
    return [c for c in cells if set(c.get("word_ids") or []) & sec_ids]


def test_off_joins_the_last_segment(monkeypatch):
    sec = _section_cells(_run(monkeypatch, False))
    assert len(sec) == 2
    assert any(set(c["word_ids"]) == {"s2", "s3"} for c in sec)


def test_on_puts_it_past_the_table_and_moves_nothing(monkeypatch):
    sec = _section_cells(_run(monkeypatch, True))
    cols = {tuple(c["word_ids"]): c["col"] for c in sec}
    assert cols[("s1",)] == 0
    assert cols[("s2",)] == 2
    assert cols[("s3",)] == 3


def test_on_loses_no_word(monkeypatch):
    for on in (False, True):
        cells = _run(monkeypatch, on)
        ids = sorted(i for c in cells for i in c.get("word_ids") or [])
        assert ids == sorted(["a1", "a2", "a3", "s1", "s2", "s3", "b1", "b2", "b3"])


def test_record_rows_unchanged(monkeypatch):
    def recs(cells):
        return sorted((c["row"], c["col"], tuple(c["word_ids"])) for c in cells
                      if not set(c.get("word_ids") or []) & {"s1", "s2", "s3"})
    assert recs(_run(monkeypatch, False)) == recs(_run(monkeypatch, True))


def test_ships_on():
    assert S.SECTION_OVERFLOW is True


@pytest.mark.parametrize("name", ["SECTION_SLIDE_LEFT"])
def test_slide_still_ships_off(name):
    assert getattr(S, name) is False
