"""RUN T15 (L10): fused cells and headers.

* As Printed: a fixed-width report separates its fields by ONE space, so a
  field edge is read from the page's own recurring column starts on its
  record lines (engine/column_starts.py) - the invoice number and the P.O.
  printed one space apart are two cells.
* Organized: every data column of a table gets a header. A column with no
  header printed over it gets a short header derived from its values (the
  fill-down group columns: ID, Name), or - when a panel title is printed
  over a label/value pair - the title is widened over the values. Each one
  is listed on the Layout check (structure_engine._derive_headers)."""
from __future__ import annotations

import datetime
from pathlib import Path

import pytest

from tests.harness import bootstrap as bs

bs.bootstrap()

import column_starts as CS  # noqa: E402
import structure_engine as S  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "local_docs" / "DocAgent_testdocs"
CW = 4.2                                     # one character of a 7 pt fixed-width font


def _probe(stem):
    hits = sorted(DOCS.rglob(stem + ".pdf")) if DOCS.exists() else []
    if not hits:
        pytest.skip("local corpus not present")
    return hits[0]


def _page(rows):
    """rows: [[(text, start_char)]] -> a page in a fixed-width font."""
    words, lines = [], []
    for li, row in enumerate(rows):
        ids = []
        for k, (t, at) in enumerate(row):
            wid = "w%d_%d" % (li, k)
            words.append(dict(id=wid, text=t, x0=36 + at * CW, x1=36 + (at + len(t)) * CW,
                              top=50 + 10 * li, bottom=57 + 10 * li, size=7))
            ids.append(wid)
        lines.append(dict(id="l%d" % li, word_ids=ids, text=" ".join(t for t, _a in row)))
    return {"page": 1, "words": words, "lines": lines}


def _record(inv, po, date, amt, typ, sts, descr):
    return [(inv, 0), (po, 21), (date, 30), (amt, 47 - len(amt)), (typ, 48), (sts, 52),
            (descr, 55)]


HEAD = [("INVOICE", 0), ("P.O.", 14), ("DATE", 30), ("AMOUNT", 41), ("TYPE", 47),
        ("STS", 52), ("DESCR", 55)]


def _marked(page):
    ids = CS._page_marks(page)
    by = dict((w["id"], w) for w in page["words"])
    return sorted(by[i]["text"] for i in ids)


def test_fields_one_space_apart_are_cut_at_the_page_columns():
    rows = [HEAD] + [_record("1000%d" % i, "2600322%d" % i, "04/2%d/2026" % i, "1%d.00" % i,
                             "INV", "PD", "SHOES") for i in range(5)]
    rows.append(_record("26003220BenjaminJone", "26003220", "04/24/2026", "150.00",
                        "INV", "PD", "SHOES"))
    marked = _marked(_page(rows))
    # the P.O. right after the 20-character invoice field (one space) starts a cell
    assert "26003220" in marked
    # the status and the description start at the heading's own edges
    assert marked.count("PD") == 6 and marked.count("SHOES") == 6
    # INV starts one character right of TYPE: no heading edge, a text after a figure
    assert marked.count("INV") == 6


def test_word_dates_signs_and_prose_are_not_cut():
    rows = [[("0%d" % i, 0), ("Oct", 3), ("2026", 7), ("Card", 12), ("payment", 17),
             ("%d.60" % i, 30), ("$", 36), ("1%d.00" % i, 38)] for i in range(6)]
    marked = _marked(_page(rows))
    # the date's pieces and a sign's figure stay together; `$` after the
    # amounts (different words before it) starts the balance cell
    assert marked == ["$"] * 6
    # an edge that recurs only after the SAME word is inside one text
    same = [[("Deposit", 0), ("=", 8), ("131", 10), ("%d.00" % i, 30), ("1%d.00" % i, 40)]
            for i in range(6)]
    assert "131" not in _marked(_page(same))
    prose = [[("The", 0), ("bank", 4), ("may", 9), ("change", 13), ("this", 20), ("rate", 25)]
             for _ in range(8)]
    assert _marked(_page(prose)) == []


def test_a_page_with_too_few_record_lines_marks_nothing():
    rows = [HEAD] + [_record("1", "2", "04/24/2026", "1.00", "INV", "PD", "X")] * 3
    assert _marked(_page(rows)) == []


def _cell(row, col, value, role="value", rid="r3", **kw):
    return dict(row=row, col=col, value=value, text=str(value), role=role,
                kind="header" if role == "header" else role, _rid=rid, _rk="table",
                size=7, **kw)


def test_group_columns_get_derived_headers_listed():
    # RUN T21 P5 (owner decision, reverses T15 L10): a table that prints a
    # header row never gets a made-up heading; its group columns stay bare
    cells = [_cell(0, 2, "INVOICE", "header"), _cell(0, 3, "DATE", "header")]
    for r in (1, 2, 3):
        cells += [_cell(r, 0, "3000%d" % r, "group"), _cell(r, 1, "ANDERSON DULANEY", "group"),
                  _cell(r, 2, "INV%d" % r), _cell(r, 3, datetime.datetime(2026, 6, r))]
    n = len(cells)
    msgs = S._derive_headers(cells)
    grid = dict(((c["row"], c["col"]), c) for c in cells)
    assert (0, 0) not in grid and (0, 1) not in grid and len(cells) == n
    assert not any(c.get("_derived_header") for c in cells) and msgs == []


def test_the_t15_naming_is_still_reachable_behind_its_switch(monkeypatch):
    monkeypatch.setattr(S, "DERIVE_INTO_PRINTED_HEADER", True)
    cells = [_cell(0, 2, "INVOICE", "header"), _cell(0, 3, "DATE", "header")]
    for r in (1, 2, 3):
        cells += [_cell(r, 0, "3000%d" % r, "group"), _cell(r, 1, "ANDERSON DULANEY", "group"),
                  _cell(r, 2, "INV%d" % r), _cell(r, 3, datetime.datetime(2026, 6, r))]
    msgs = S._derive_headers(cells)
    grid = dict(((c["row"], c["col"]), c) for c in cells)
    assert grid[(0, 0)]["value"] == "ID" and grid[(0, 1)]["value"] == "Name"
    assert len(msgs) == 1 and "A1 ID" in msgs[0] and "B1 Name" in msgs[0]


def test_a_panel_title_over_labels_is_widened_over_their_values():
    cells = [_cell(0, 0, "Account Summary", "header"), _cell(0, 1, "", "header"),
             _cell(0, 2, "Payment Information", "header")]
    for r, (lab, amt) in enumerate([("Previous Balance", 482.42), ("Purchases", 1258.56),
                                    ("Fees", 0.0)], start=1):
        cells += [_cell(r, 0, lab), _cell(r, 1, amt), _cell(r, 2, "New Balance"),
                  _cell(r, 3, 1392.71)]
    msgs = S._derive_headers(cells)
    grid = dict(((c["row"], c["col"]), c) for c in cells)
    assert grid[(0, 0)]["colspan"] == 2 and (0, 1) not in grid
    assert grid[(0, 2)]["colspan"] == 2 and (0, 3) not in grid
    assert len(msgs) == 1 and "panel title widened" in msgs[0]


def test_columns_with_headers_or_no_header_row_stay():
    headed = [_cell(0, 0, "Date", "header"), _cell(0, 1, "Amount", "header"),
              _cell(1, 0, datetime.datetime(2026, 1, 1)), _cell(1, 1, 5.0)]
    assert S._derive_headers(headed) == [] and len(headed) == 4
    continued = [_cell(0, 0, "x"), _cell(0, 1, 5.0), _cell(1, 0, "y"), _cell(1, 1, 6.0)]
    assert S._derive_headers(continued) == [] and len(continued) == 4
    taken = [_cell(0, 1, "Amount", "header"), _cell(0, 0, "Statement", role="text", rid="r1"),
             _cell(1, 0, "x"), _cell(1, 1, 5.0)]
    taken[1]["_rk"] = "kv"
    assert S._derive_headers(taken) == []


def test_probe_vendor_list_headers_and_po_column():
    from app.services.excel_organized import structure_result
    pdf = _probe("mobile_vendor_list_8pg")
    wb, _n, _m = structure_result([("v", None, pdf)], renderer="regular")
    ws = wb.worksheets[0]
    head = [r for r in ws.iter_rows(values_only=True) if r[2] == "INVOICE"]
    # RUN T21 P5: the printed header row is not completed with made-up names
    assert len(head) == 1 and head[0][:2] == (None, None)
    check = [str(c.value) for r in wb["Layout check"].iter_rows() for c in r if c.value]
    assert not any("header added, not printed" in t for t in check)
    wb, _n, _m = structure_result([("v", None, pdf)], renderer="as_printed")
    ws = wb.worksheets[0]
    po_cols, glued = set(), 0
    for row in ws.iter_rows():
        vals = [(c.column, c.value) for c in row if c.value not in (None, "")]
        if vals and isinstance(vals[0][1], str) and vals[0][1].startswith("2600322") \
                and len(vals[0][1]) > 8:
            glued += 1
            assert " " not in vals[0][1]              # the invoice cell holds the invoice only
            po_cols.add(vals[1][0])
    assert glued >= 15 and len(po_cols) == 1      # every P.O. in one column


def test_probe_cfpb_panel_titles_cover_their_values():
    from app.services.excel_organized import structure_result
    wb, _n, _m = structure_result([("c", None, _probe("cfpb_handout"))], renderer="regular")
    ws = wb.worksheets[0]
    merged = [str(m) for m in ws.merged_cells.ranges]
    title = next(c for r in ws.iter_rows() for c in r if c.value == "Account Summary")
    assert "%s:%s" % (title.coordinate, ws.cell(title.row, title.column + 1).coordinate) in merged
