"""RUN T15 (L3): dot leaders. A leader run (3+ dots, glued or spaced as
separate words) separates a label from its value: the dots are dropped,
a leading box number (`1a`, `12`, `A-3`, also glued: `1aTotal`) is its own
cell, nothing after the leader leaves the value blank. Same rule in both
layouts (engine/leaders.py, honoured by both segmenters)."""
from __future__ import annotations

from pathlib import Path

import pytest

from tests.harness import bootstrap as bs

bs.bootstrap()

import leaders as L  # noqa: E402
from tests.test_t12_as_printed import build  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "local_docs" / "DocAgent_testdocs"


def _w(i, text, x0, x1, top=100.0):
    return {"id": "w%d" % i, "text": text, "x0": x0, "x1": x1, "top": top,
            "bottom": top + 8, "size": 8.0}


def _perc(lines):
    words, lns = [], []
    k = 0
    for li, ws in enumerate(lines):
        ids = []
        for text, x0, x1 in ws:
            words.append(_w(k, text, x0, x1, 100.0 + 12 * li))
            ids.append("w%d" % k)
            k += 1
        lns.append({"id": "l%d" % li, "word_ids": ids, "text": " ".join(t for t, _a, _b in ws)})
    return {"pages": [{"page": 1, "words": words, "lines": lns}]}


def _texts(perc, li):
    pg = perc["pages"][0]
    by = {w["id"]: w for w in pg["words"]}
    return [by[i] for i in pg["lines"][li]["word_ids"]]


def test_glued_leader_splits_label_and_value_dots_dropped():
    perc = _perc([[("1b", 65, 74), ("Qualified", 82, 114), ("Dividends", 116, 151),
                   ("..............225.00", 152, 348)]])
    out = L.split_leaders(perc)
    ws = _texts(out, 0)
    assert [w["text"] for w in ws] == ["1b", "Qualified", "Dividends", "225.00"]
    assert ws[1].get("cell_start") and ws[3].get("cell_start")    # box | label | value
    assert ws[3]["x1"] == 348 and ws[3]["x0"] > ws[2]["x1"]       # value keeps its right edge
    assert perc["pages"][0]["lines"][0]["text"].endswith("225.00")  # the input is not changed
    assert "..." in perc["pages"][0]["words"][3]["text"]


def test_glued_box_number_is_split_onto_the_page_label_edge():
    perc = _perc([[("1aTotal", 63, 89), ("Dividends", 124, 159), ("....300.00", 165, 348)],
                  [("1b", 65, 74), ("Qualified", 82, 114), ("....225.00", 152, 348)],
                  [("2a", 65, 74), ("Total", 82, 99), ("....350.00", 194, 348)]])
    ws = _texts(L.split_leaders(perc), 0)
    assert [w["text"] for w in ws[:2]] == ["1a", "Total"]
    assert ws[1]["x0"] == 82 and ws[1].get("cell_start")         # labels keep one left edge
    assert ws[0]["x1"] == 74                                      # box numbers one right edge


def test_spaced_leader_and_blank_value():
    perc = _perc([[("Sales", 63, 83), ("etc..", 170, 185), (".", 187, 190), (".", 192, 194),
                   (".", 196, 199), ("5,100.00", 300, 348)],
                  [("11", 65, 74), ("FATCA", 82, 107), ("Requirement", 130, 176),
                   ("..........____", 179, 348)],
                  [("14", 65, 74), ("State", 82, 101), ("..........", 103, 348)]])
    out = L.split_leaders(perc)
    assert [w["text"] for w in _texts(out, 0)] == ["Sales", "etc", "5,100.00"]
    assert _texts(out, 0)[-1].get("cell_start")
    assert [w["text"] for w in _texts(out, 1)] == ["11", "FATCA", "Requirement"]   # value blank
    assert [w["text"] for w in _texts(out, 2)] == ["14", "State"]


def test_a_line_without_a_leader_is_untouched():
    perc = _perc([[("1", 65, 74), ("Wages", 82, 110), ("U.S.", 120, 140), ("1,000.00", 300, 348)]])
    assert L.split_leaders(perc) is perc


def _leader_page():
    items = [("t", 60, 760, 12, "Form 9999 Example Income", "B")]
    rows = [("1a", "Total Ordinary Items", "300.00"), ("1b", "Qualified Items", "225.00"),
            ("2", "Other Distributions", "0.00"), ("3", "Federal Tax Withheld", "48.00")]
    y = 730
    for box, label, val in rows:
        dots = "." * (60 - len(label))
        items.append(("t", 60, y, 8, "%s %s %s%s" % (box, label, dots, val), "R"))
        y -= 14
    return items


def test_both_layouts_give_box_label_value_without_dots(tmp_path):
    import structure_engine as S
    perc, ld, cells = build(tmp_path, _leader_page())
    texts = [str(c["text"]) for c in cells]
    assert not any("..." in t for t in texts), texts
    by = {str(c["text"]): c for c in cells}
    assert by["1a"]["col"] < by["Total Ordinary Items"]["col"] < by["300.00"]["col"]
    assert by["Qualified Items"]["col"] == by["Total Ordinary Items"]["col"]
    lay = S.layout_document(perc)
    org = [c for page in lay["pages"] for c in page]
    otexts = [str(c.get("text")) for c in org]
    assert not any("..." in t for t in otexts), otexts
    ob = {str(c.get("text")): c for c in org}
    assert ob["1b"]["col"] < ob["Qualified Items"]["col"] < ob["225.00"]["col"]
    assert ob["1a"]["col"] == ob["1b"]["col"]
    # the heading printed alone over the numbered lines adds no column
    assert len({c["col"] for c in org}) == 3


def test_probe_brokerage_three_columns_no_leaders_both_layouts():
    hits = sorted(DOCS.rglob("irs6744_brokerage_1099DIV_MISC_INT_B.pdf")) if DOCS.exists() else []
    if not hits:
        pytest.skip("local corpus not present")
    from app.services.excel_organized import structure_result
    sources = [("brokerage", None, hits[0])]
    for renderer in ("as_printed", "regular"):
        wb, _n, _missed = structure_result(sources, renderer=renderer)
        ws = wb.worksheets[0]
        vals = [c.value for row in ws.iter_rows() for c in row if isinstance(c.value, str)]
        assert not any(L.LEADER.search(v) for v in vals), renderer
        assert ws.max_column == 3, (renderer, ws.max_column)
