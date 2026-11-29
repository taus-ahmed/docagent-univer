"""RUN T6 Stage A step 1: a group line heads its group on every page.

A plan that leaves a group line (an identifier then a name, no date, no
amount) in a table's body wrote it as a junk row under a column heading, and
every record below kept the previous group's key. Synthetic layouts, none a
vendor list: a German member register (3 pages, 4 columns) and an English
parts ledger (2 pages, 5 columns, the page heading reprinted), each through
the geometry fallback and through stubbed model plans that list the group
lines on no page, or only on the first page.
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tests.harness import bootstrap as bs  # noqa: E402

bs.bootstrap()

import perception as P        # noqa: E402
import structure_engine as S  # noqa: E402
import structure_geometry as G  # noqa: E402
from tests import t1_pdf      # noqa: E402


def _t(x, y, text, size):
    return {"x": x, "y": y, "text": text, "size": size}


def _r(x_right, y, text, size):
    return {"x": x_right - 0.556 * size * len(text), "y": y, "text": text, "size": size}


def _grouped(heads, groups, per_page, size, record):
    """pages of a grouped table; `record(gi, r, y)` -> items of one record.
    Returns (pages, [(record key, (group id, group name))] in print order)."""
    pages, items, y, n_on_page = [], list(heads(740)), 740, 0
    truth = []
    for gi, (gid, name, nrec) in enumerate(groups):
        if n_on_page >= per_page:
            pages.append(items)
            items, y, n_on_page = list(heads(740)), 740, 0
        y -= 2.2 * size
        items += [_t(44, y, gid, size), _t(44 + 0.62 * size * (len(gid) + 2), y, name, size)]
        for r in range(nrec):
            y -= 1.6 * size
            its, key = record(gi, r, y)
            items += its
            truth.append((key, (gid, name)))
        n_on_page += 1
    pages.append(items)
    return pages, truth


def _german():
    size = 9

    def heads(y):
        return [_t(40, y, "Beleg", size), _t(130, y, "Datum", size),
                _t(220, y, "Text", size), _r(470, y, "Betrag", size)]

    def record(gi, r, y):
        key = f"B{gi}{r}7"
        return [_t(40, y, key, size), _t(130, y, f"1{r}.0{gi % 9 + 1}.2025", size),
                _t(220, y, f"Beitrag Monat {r}", size),
                _r(470, y, f"{10 * gi + r + 1},50", size)], key

    groups = [(f"{4100 + i}", n, 2 + i % 2) for i, n in enumerate(
        ["MUELLER KARL", "SCHMIDT ANNA", "WEBER HANS", "FISCHER EVA", "WAGNER OTTO",
         "BECKER LENA", "HOFFMANN PAUL", "KOCH MARIA", "RICHTER JAN"])]
    return _grouped(heads, groups, 3, size, record)


def _english():
    size = 7

    def heads(y):
        return [_t(40, y, "Part", size), _t(110, y, "Received", size),
                _t(180, y, "Bin", size), _r(380, y, "Qty", size), _r(470, y, "Cost", size)]

    def record(gi, r, y):
        key = f"P-{gi}{r}1"
        return [_t(40, y, key, size), _t(110, y, f"0{r + 1}/1{gi % 9}/2024", size),
                _t(180, y, f"R{r}", size), _r(380, y, f"{r + 2}", size),
                _r(470, y, f"{gi + 1}{r}.25", size)], key

    groups = [(f"SUP{70 + i}", n, 3) for i, n in enumerate(
        ["NORTHWIND TOOLS", "HARBOR STEEL", "GREENLEAF PLASTICS", "ORION FASTENERS",
         "SUMMIT BEARINGS", "ATLAS VALVES"])]
    return _grouped(heads, groups, 3, size, record)


def _stub(doc, keep_groups_on=()):
    """Model plans = the fallback's regions, with the group lines left in the
    table body on every page not in `keep_groups_on` (the staging shape)."""
    plans, prev = {}, None
    for page in doc["pages"]:
        fb = G.fallback_plan(page, prev)
        prev = fb
        p = copy.deepcopy(fb)
        p["source"] = "model"
        for r in p["regions"]:
            if page["page"] not in keep_groups_on:
                r["group_header_line_ids"] = []
        p["contradictions"] = [{"region": r["id"], "x": c["x0"], "why": "stub"}
                               for r in p["regions"] if r.get("kind") == "table"
                               for c in (r.get("columns") or [])[1:]]
        plans[page["page"]] = p
    return plans


def _check(lay, truth, keys):
    rows = {}
    for i, pg in enumerate(lay["pages"]):
        for c in pg:
            rows.setdefault((i, c["row"]), {})[c["col"]] = c
    got = []
    for _k, v in sorted(rows.items()):
        key = next((str(c["text"]) for c in v.values() if str(c["text"]) in keys), None)
        if key is None:
            continue
        g = tuple(str(v[c]["text"]) for c in (0, 1) if c in v and v[c].get("role") == "group")
        got.append((key, g))
    assert got == truth, [(a, b) for a, b in zip(got, truth) if a != b][:5]
    gids = {gid for _k, (gid, _n) in truth}
    for v in rows.values():
        for c in v.values():
            # no group line written as a row of the table body
            if c.get("role") != "group":
                assert str(c["text"]).split(" ")[0] not in gids, v


def _run(tmp_path, make, plans_of, monkeypatch=None):
    pages, truth = make()
    if monkeypatch is not None:
        # the model path itself: since Stage B the geometry overrules a plan
        # that leaves group lines in the body without naming why (tested
        # below), so this forces the plan to be used and tests A1 on it
        monkeypatch.setattr(S, "_plan_not_usable", lambda *a, **k: "")
    doc = P.read_document(t1_pdf.make(tmp_path / "g.pdf", pages))
    keys = {k for k, _g in truth}
    plans = plans_of(doc)
    lay = S.layout_document(doc, plans=plans)
    if plans:
        assert set(lay["plan_source"].values()) == {"model"}, lay["flags"]
    _check(lay, truth, keys)
    return lay


def test_german_register_fallback(tmp_path):
    lay = _run(tmp_path, _german, lambda d: None)
    assert len(lay["pages"]) == 3


def test_german_register_plan_lists_no_group_lines(tmp_path, monkeypatch):
    _run(tmp_path, _german, lambda d: _stub(d), monkeypatch)


def test_german_register_plan_lists_group_lines_on_page_one_only(tmp_path, monkeypatch):
    _run(tmp_path, _german, lambda d: _stub(d, keep_groups_on=(1,)), monkeypatch)


def test_english_ledger_fallback(tmp_path):
    _run(tmp_path, _english, lambda d: None)


def test_english_ledger_plan_lists_no_group_lines(tmp_path, monkeypatch):
    _run(tmp_path, _english, lambda d: _stub(d), monkeypatch)


def test_english_ledger_plan_lists_group_lines_on_page_one_only(tmp_path, monkeypatch):
    _run(tmp_path, _english, lambda d: _stub(d, keep_groups_on=(1,)), monkeypatch)


def test_ungrouped_table_takes_no_group_lines(tmp_path):
    """A table with no group lines at all keeps every record as a record."""
    size = 9
    items = [_t(40, 740, "Code", size), _t(130, 740, "Name", size), _r(470, 740, "Amount", size)]
    y = 740
    for i in range(5):
        y -= 14
        items += [_t(40, y, f"K{i}", size), _t(130, y, f"Item {i}", size),
                  _r(470, y, f"{i + 1}.00", size)]
    lay = S.layout_document(P.read_document(t1_pdf.make(tmp_path / "u.pdf", [items])))
    assert not any(c.get("role") == "group" for pg in lay["pages"] for c in pg)


def test_a_plan_that_drops_group_lines_into_the_body_is_overruled(tmp_path):
    """Stage B: such a plan departs from the geometry without naming why;
    the page is laid out from the geometry and the Layout check says so."""
    pages, truth = _german()
    doc = P.read_document(t1_pdf.make(tmp_path / "g.pdf", pages))
    lay = S.layout_document(doc, plans=_stub(doc))
    assert S.REASON_PLAN_DISAGREES in set(lay["plan_source"].values())
    assert any("model plan was not used" in f for f in lay["flags"])
    _check(lay, truth, {k for k, _g in truth})
