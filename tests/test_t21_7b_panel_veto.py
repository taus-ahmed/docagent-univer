"""RUN T21 7B (run 96): three vetoes that kept a real white-gap panel band
from being laid out (switches GAP_FIGURE_OWN_LINE, PANEL_COUNTED_IDS,
PANEL_PROSE_TAIL; shipped OFF until a full Organized DEV build). Invented
geometry."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend" / "engine"))
import structure_engine as S  # noqa: E402

N = 18


def _page(marker_drop=3.5, marker_side_text=True):
    """two sides at different pitches; the LEFT side's first line is a
    heading `alpha beta` with a figure marker `8` set between its words,
    the marker's bottom `marker_drop` pt lower (a bigger, lower glyph), so
    the 3 pt bottom grouping makes it a line of its own with no text of its
    side above it"""
    words = []

    def put(x, y, text, size=9.0):
        for t in text.split():
            words.append(dict(id=f"w{len(words)}", text=t, x0=x, x1=x + 5.0 * len(t), top=y,
                              bottom=y + size, size=size))
            x += 5.0 * len(t) + 2.5
    y0 = 90.0
    if marker_side_text:
        put(40, y0, "alpha")
        put(110, y0, "beta")
    put(330, y0 - 6, "harbour title")         # the right side begins as high, on no line of the marker
    words.append(dict(id="mark", text="8", x0=80, x1=86, top=y0 + marker_drop, bottom=y0 + 9 + marker_drop,
                      size=9))
    for k in range(N):
        put(40, 110 + 12 * k, f"garden item {k}")
        put(330, 110 + 15 * k, f"harbour item number {k}")
    return dict(page=1, width=612, height=792, words=words, lines=[], boxes=[], edges=dict(h=[], v=[]))


@pytest.fixture
def switch(monkeypatch):
    def set_(name, val):
        monkeypatch.setattr(S, name, val)
    return set_


def test_a_marker_between_words_of_its_own_line_does_not_refuse_the_gap(switch):
    switch("GAP_FIGURE_OWN_LINE", False)
    assert S._gap_bands(_page()) == []                 # the old veto: "8" looked alone
    switch("GAP_FIGURE_OWN_LINE", True)
    got = S._gap_bands(_page())
    assert len(got) == 1 and "mark" in got[0][0]["word_ids"]


def test_a_figure_truly_alone_on_its_line_still_refuses_the_gap(switch):
    switch("GAP_FIGURE_OWN_LINE", True)
    assert S._gap_bands(_page(marker_side_text=False)) == []


def _cells(ids, counted=None):
    c = {"row": 0, "col": 0, "text": "x", "word_ids": list(ids)}
    if counted:
        c["counted_ids"] = list(counted)
    return c


def test_counted_ids_count_as_placed(switch, monkeypatch):
    """a date range's dash is counted with its end cell: the panel places
    every word, so the band is laid out"""
    words = [dict(id=i, text=t, x0=10.0 * k, x1=10.0 * k + 8, top=10, bottom=19, size=9)
             for k, (i, t) in enumerate([("a", "May"), ("d", "-"), ("b", "June")])]
    page = dict(page=1, words=words, lines=[dict(id="l0", word_ids=["a", "d", "b"], top=10, bottom=19, x0=0,
                                                 x1=28, text="May - June")])
    band = [{"x0": 0, "x1": 28, "top": 10, "bottom": 19, "word_ids": ["a", "d", "b"], "_gap": True}]
    got = {"cells": [_cells(["a"]), _cells(["b"], ["b", "d"])], "excluded": [], "regions": []}
    monkeypatch.setattr(S, "_sub_page", lambda page, ws, tag, **k: dict(page, lines=page["lines"]))
    monkeypatch.setattr(S, "place_page", lambda *a, **k: {k2: (list(v) if isinstance(v, list) else v)
                                                          for k2, v in got.items()})
    monkeypatch.setattr(S.G, "fallback_plan", lambda *a, **k: {"regions": []})
    calls = []
    real = S._place_with_panels

    def spy(*a, **k):
        calls.append(1)
        return real(*a, **k)
    switch("PANEL_COUNTED_IDS", False)
    # with the switch off the dash is missed: no band is laid, the page plan is placed
    out = spy(page, [band], {}, [], None, set(), {}, set(), {"regions": []})
    assert not any(c.get("_panel") for c in out["cells"])
    switch("PANEL_COUNTED_IDS", True)
    out = spy(page, [band], {}, [], None, set(), {}, set(), {"regions": []})
    assert any(c.get("_panel") for c in out["cells"])


def _line(i, top, x0=40.0, h=9.0):
    return dict(id=i, top=top, bottom=top + h, x0=x0, x1=x0 + 200, word_ids=[f"{i}w"])


def test_the_last_line_of_a_left_out_paragraph_is_a_tail():
    lines = [_line("p1", 100), _line("p2", 110), _line("p3", 120)]
    placed = {"excluded": [{"line_id": "p3", "reason": "paragraph (instruction or explanation text)"}]}
    assert S._prose_tails(placed, lines, {"p1w", "p2w"}) == {"p3w"}


def test_a_line_whose_line_above_the_page_keeps_is_no_tail():
    lines = [_line("p1", 100), _line("p2", 110), _line("p3", 120)]
    placed = {"excluded": [{"line_id": "p3", "reason": "paragraph (instruction or explanation text)"}]}
    assert S._prose_tails(placed, lines, {"p1w"}) == set()           # p2 kept by the page
    far = [_line("p2", 90), _line("p3", 120)]
    assert S._prose_tails(placed, far, {"p2w"}) == set()             # not the line directly above
    other = [_line("p2", 110, x0=200), _line("p3", 120)]
    assert S._prose_tails(placed, other, {"p2w"}) == set()           # another left edge


def test_only_paragraph_exclusions_are_tails():
    lines = [_line("p2", 110), _line("p3", 120)]
    placed = {"excluded": [{"line_id": "p3", "reason": "page furniture"}]}
    assert S._prose_tails(placed, lines, {"p2w"}) == set()


def test_switches_ship_on():
    """ON from run 106: full DEV Organized build, no sheet worse"""
    assert S.GAP_FIGURE_OWN_LINE is True and S.PANEL_COUNTED_IDS is True and S.PANEL_PROSE_TAIL is True
