"""RUN T21 7B (run 102): PANEL_OWN_FIGURES. `_prose_out` never touches the
text of a sheet row that holds a figure (a transaction description is never
prose). On a page laid out in panels side by side, levelling puts a line of
one panel on the same sheet row as a line of the panel beside it, so a
footnote line half the time shared a row with a figure of the OTHER panel:
one line of the paragraph was left out, the other kept. Now a figure keeps
the text of its own panel's row only (`_panel_key`). Synthetic cells only."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "backend", ROOT / "backend" / "engine"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
import structure_engine as S  # noqa: E402

SENTENCE = "Changes in value of your holdings due to price movements plus any income received."


def _c(row, col, value, key=None):
    c = {"row": row, "col": col, "value": value, "text": str(value), "word_ids": [],
         "size": 10}
    if key is not None:
        c["_panel_key"] = key
        c["_panel"] = True
    return c


def _run(monkeypatch, on, text_key, fig_key):
    monkeypatch.setattr(S, "PANEL_OWN_FIGURES", on)
    cells = [_c(0, 0, "Holdings", text_key), _c(0, 3, "Short-term", fig_key),
             _c(1, 0, SENTENCE, text_key), _c(1, 3, "Bonds", fig_key), _c(1, 4, 9, fig_key),
             _c(2, 0, "Total", text_key), _c(2, 1, 12.5, text_key)]
    out = {"pages": [cells], "excluded": [], "plan_source": {1: "geometry"}}
    S._prose_out(out)
    return [c["value"] for c in out["pages"][0]], out["excluded"]


def test_ships_on():
    assert S.PANEL_OWN_FIGURES is True


def test_figure_of_the_other_panel_does_not_keep_a_sentence(monkeypatch):
    kept, excl = _run(monkeypatch, True, "0x0/", "0x1/")
    assert SENTENCE not in kept
    assert any(SENTENCE[:20] in e["text"] for e in excl)        # listed, never lost silently
    assert 9 in kept and 12.5 in kept and "Bonds" in kept


def test_off_keeps_the_old_row_rule(monkeypatch):
    kept, _e = _run(monkeypatch, False, "0x0/", "0x1/")
    assert SENTENCE in kept


def test_figure_of_its_own_panel_keeps_it(monkeypatch):
    kept, _e = _run(monkeypatch, True, "0x1/", "0x1/")
    assert SENTENCE in kept


def test_page_without_panels_unchanged(monkeypatch):
    on, _e = _run(monkeypatch, True, None, None)
    off, _e2 = _run(monkeypatch, False, None, None)
    assert on == off and SENTENCE in on


def test_nested_keys_are_told_apart(monkeypatch):
    kept, _e = _run(monkeypatch, True, "0x1/0x0/", "0x1/0x1/")
    assert SENTENCE not in kept
