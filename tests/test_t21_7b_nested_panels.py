"""RUN T21 7B (run 101): nested gap panels (`NESTED_GAP_PANELS`), shipped OFF;
ON from run 106.

With the switch off, a panel's layout is exactly the plain layout of its
sub-page (the code path before run 101); `_gap_bands` keeps its two-way
pitch test unless `one_way` is asked for."""
import inspect

import structure_engine as S


def test_nested_ships_on():
    """ON from run 106: full DEV Organized build, no sheet worse"""
    assert S.NESTED_GAP_PANELS is True
    assert S.NESTED_GAP_DEPTH == 1


def test_gap_bands_two_way_by_default():
    sig = inspect.signature(S._gap_bands)
    assert sig.parameters["one_way"].default is False


def test_panel_off_is_plain_layout(monkeypatch):
    monkeypatch.setattr(S, "NESTED_GAP_PANELS", False)
    calls = []
    monkeypatch.setattr(S.G, "fallback_plan", lambda sub, prev, known_furniture=None: {"plan": 1})
    monkeypatch.setattr(S, "place_page", lambda sub, plan, order, prev: calls.append(plan) or {"cells": []})
    monkeypatch.setattr(S, "_gap_bands", lambda *a, **k: calls.append("gap") or [])
    S._place_panel({"words": [], "lines": []}, {"_gap": True}, None, 0)
    assert calls == [{"plan": 1}]          # no nested test when the switch is off


def test_panel_nested_only_below_depth(monkeypatch):
    monkeypatch.setattr(S, "NESTED_GAP_PANELS", True)
    seen = []
    monkeypatch.setattr(S.G, "fallback_plan", lambda sub, prev, known_furniture=None: {})
    monkeypatch.setattr(S, "place_page", lambda *a: {"cells": [], "excluded": []})
    monkeypatch.setattr(S, "_gap_bands", lambda sub, one_way=False: seen.append(one_way) or [])
    S._place_panel({"words": [], "lines": []}, {"_gap": True}, None, 0)
    S._place_panel({"words": [], "lines": []}, {"_gap": True}, None, 1)   # at the cap
    S._place_panel({"words": [], "lines": []}, {}, None, 0)               # a drawn panel
    assert seen == [True]
