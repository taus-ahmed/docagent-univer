"""RUN T7 Stage 6: template intelligence - every cell's role, table vs form
regions with a confidence and a plain reason, problems the user can fix;
multi-sheet grids load and analyse per sheet. On all 20 2.0 templates and on
hand-made edge cases."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

from tests.harness import bootstrap as bs  # noqa: E402

bs.bootstrap()

import template_analysis as TA  # noqa: E402
import template_shape as TS  # noqa: E402
import template_sheets as TSH  # noqa: E402
import templates_2_0 as T20  # noqa: E402


def _grid(rows, regions=None):
    cells = {}
    for r, row in enumerate(rows):
        for c, v in enumerate(row):
            if v is not None:
                cells[f"{r},{c}"] = {"value": v}
    g = {"cells": cells, "colWidths": [], "merges": {}, "repeatRows": []}
    if regions:
        g["regions"] = regions
    return g


@pytest.mark.parametrize("t", T20.templates(), ids=lambda t: t["name"][:40])
def test_every_2_0_template_gets_a_role_for_every_slot(t):
    grid = T20.grid_of(t)
    a = TA.analyze(grid)
    shape = TS.compute_shape(grid)
    for f in shape["field_slots"]:
        assert a["cells"][f"{f['row']},{f['col']}"]["role"] == "slot"
    for b in shape["repeat_bands"]:
        if b.get("orientation") != "columns":
            for c in b["columns"]:
                assert a["cells"][f"{b['header_row']},{c['col']}"]["role"] == "table_header"
    assert all(r["reason"] and r["confidence"] in ("high", "medium", "low") for r in a["regions"])
    assert len([r for r in a["regions"] if r["type"] == "table"]) == len(shape["repeat_bands"])


def test_side_by_side_tables_are_two_tables():
    g = _grid([["Earnings", None, None, None, "Taxes", None],
               ["Description", "Hours", "Amount", None, "Tax", "Amount"]] +
              [[None] * 6 for _ in range(5)],
              regions=[{"type": "table", "r1": 1, "c1": 0, "r2": 6, "c2": 2,
                        "orientation": "rows", "name": "earnings"},
                       {"type": "table", "r1": 1, "c1": 4, "r2": 6, "c2": 5,
                        "orientation": "rows", "name": "taxes"}])
    a = TA.analyze(g)
    tables = [r for r in a["regions"] if r["type"] == "table"]
    assert {t["name"] for t in tables} == {"earnings", "taxes"}
    assert all("declared" in t["reason"] for t in tables)


def test_a_matrix_beside_a_form_block():
    """The pay-stub template: a TOTAL GROSS / TAXES / NET PAY grid of values
    (row labels Current and YTD) beside form blocks of label/value pairs."""
    a = TA.analyze(T20.grid_of(T20.by_name("University and County")))
    forms = [r for r in a["regions"] if r["type"] == "form"]
    assert any("grid of" in r["reason"] for r in forms)
    assert any("label/value pair" in r["reason"] for r in forms)


def test_a_lone_label_above_a_table_is_its_title_and_said():
    g = _grid([["Line items", None, None],
               ["Date", "Description", "Amount"]] + [[None] * 3 for _ in range(4)])
    a = TA.analyze(g)
    assert a["cells"]["1,0"]["role"] == "table_header"
    assert a["cells"]["0,0"]["role"] in ("section_title",)
    assert any(p["kind"] in ("lone_label_above_table",) or "title" in p["message"]
               for p in a["problems"]) or a["cells"]["0,0"]["reason"]


def test_a_label_naming_nothing_is_a_problem():
    g = _grid([["Employee:", None, None, "TAX DATA:", "Federal", "State"],
               ["Employee ID:", None, None, "Allowances:", None, None],
               ["Department:", None, None, "Marital Status:", None, None]])
    a = TA.analyze(g)
    assert a["cells"]["0,1"]["role"] == "slot"
    assert any(p.get("cell") == "D3" and p["kind"] == "names_nothing" for p in a["problems"])


# ── multi-sheet templates ────────────────────────────────────────────────────

def test_an_old_template_loads_as_one_sheet_untouched():
    g = T20.grid_of(T20.templates()[0])
    s = TSH.sheets_of(g)
    assert len(s) == 1 and s[0][0] == "Sheet1" and s[0][1] is g
    assert TSH.other_sheets_note(g) is None


def test_a_multi_sheet_grid_is_analysed_per_sheet():
    a = _grid([["Invoice No", None], ["Total", None]])
    b = _grid([["Date", "Item", "Amount"]] + [[None] * 3 for _ in range(3)])
    g = {"sheets": [dict(a, name="Summary"), dict(b, name="Lines"), {"name": "bad"}]}
    s = TSH.sheets_of(g)
    assert [n for n, _g in s] == ["Summary", "Lines"]
    res = TA.analyze(g)
    assert [x["name"] for x in res["sheets"]] == ["Summary", "Lines"]
    assert res["sheets"][1]["regions"][0]["type"] == "table"
    assert "only 'Summary'" in TSH.other_sheets_note(g)
    assert [n for n, _sh in TSH.shapes(g)] == ["Summary", "Lines"]


def test_duplicate_sheet_names_are_made_unique():
    a = _grid([["Total", None]])
    g = {"sheets": [dict(a, name="Data"), dict(a, name="Data")]}
    assert [n for n, _g in TSH.sheets_of(g)] == ["Data", "Data 2"]
