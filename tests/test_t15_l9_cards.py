"""RUN T15 (L9): card-style lists. A statement that prints each record over
two or more lines (description and amount on one line, date and balance on
the next) gets ONE row per record under a header row in the Organized
layout (structure_engine._fold_card_records). Detected from repeated
vertical structure - the same lines, the same columns, the same kinds of
value, record after record - never from a word such as "transaction"."""
from __future__ import annotations

import datetime
from pathlib import Path

import pytest

from tests.harness import bootstrap as bs

bs.bootstrap()

import structure_engine as S  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "local_docs" / "DocAgent_testdocs"


def _probe(stem):
    hits = sorted(DOCS.rglob(stem + ".pdf")) if DOCS.exists() else []
    if not hits:
        pytest.skip("local corpus not present")
    return hits[0]


def _c(row, col, value, role="text", rid="r4", rk="kv"):
    return dict(row=row, col=col, value=value, text=str(value), role=role, kind=role,
                _rid=rid, _rk=rk, size=10)


def _cards(n=4, start=2):
    cells, bal = [], 100.0
    for i in range(n):
        amt = [-5.0, 20.0, -7.5, 12.25, -1.0][i % 5]
        bal += amt
        r = start + 2 * i
        cells += [_c(r, 0, "Payee %d" % i), _c(r, 1, amt),
                  _c(r + 1, 0, datetime.datetime(2026, 1, 1 + i)), _c(r + 1, 1, bal)]
    return cells


def test_two_line_records_become_one_row_each_with_a_header():
    cells = _cards(4) + [_c(10, 0, "after the list", rid="r9")]
    msgs = S._fold_card_records(cells)
    assert len(msgs) == 1 and "header row added" in msgs[0]
    grid = {(c["row"], c["col"]): c["value"] for c in cells}
    assert [grid[(2, k)] for k in range(4)] == ["Date", "Description", "Amount", "Balance"]
    assert grid[(3, 0)] == datetime.datetime(2026, 1, 1)
    assert grid[(3, 1)] == "Payee 0" and grid[(3, 2)] == -5.0 and grid[(3, 3)] == 95.0
    assert grid[(6, 1)] == "Payee 3"
    # 8 printed rows became header + 4: the row after the list moves up
    assert grid[(7, 0)] == "after the list"
    assert all(c["_rk"] == "table" for c in cells if c["row"] in range(2, 7))


def test_a_second_figure_that_is_not_a_running_balance_is_an_amount():
    cells = _cards(4)
    for c in cells:
        if c["col"] == 1 and isinstance(c["value"], float) and c["row"] % 2 == 1:
            c["value"] = 1.0                      # not the previous + amount
    S._fold_card_records(cells)
    heads = sorted((c["col"], c["value"]) for c in cells if c.get("role") == "header")
    assert [h for _k, h in heads] == ["Date", "Description", "Amount 1", "Amount 2"]


def test_two_repeats_or_one_line_records_or_a_labelled_form_stay():
    two = _cards(2)
    assert S._fold_card_records(two) == []
    one_line = [_c(r, k, v) for r in range(2, 8) for k, v in ((0, "Payee"), (1, 1.0))]
    assert S._fold_card_records(one_line) == []
    form = _cards(4)
    form[0]["role"] = "label"                     # a label/value form is not a card list
    assert S._fold_card_records(form) == []
    table = [dict(c, _rk="table") for c in _cards(4)]
    assert S._fold_card_records(table) == []      # a table is placed by its own rules


def test_records_whose_lines_break_the_pattern_stop_the_run():
    cells = _cards(4)
    cells = [c for c in cells if not (c["row"] == 9 and c["col"] == 1)]   # 4th balance missing
    msgs = S._fold_card_records(cells)
    assert len(msgs) == 1 and msgs[0].startswith("3 records")


def test_probe_neobank_one_row_per_transaction_with_a_header():
    from app.services.excel_organized import structure_result
    wb, _n, _missed = structure_result([("neobank", None, _probe("flowparse_neobank"))],
                                       renderer="regular")
    ws = wb.worksheets[0]
    rows = [[c.value for c in r] for r in ws.iter_rows()]
    head = [i for i, r in enumerate(rows) if r[:4] == ["Date", "Description", "Amount", "Balance"]]
    assert len(head) == 1
    body = rows[head[0] + 1:head[0] + 13]
    assert all(isinstance(r[0], datetime.datetime) and isinstance(r[1], str)
               and isinstance(r[2], (int, float)) and isinstance(r[3], (int, float)) for r in body)
    assert body[0][1].startswith("Card payment") and body[0][2] == -4.6 and body[0][3] == 4308.28
    assert body[-1][3] == 8469.03
    assert ws.max_column == 4
    check = [str(c.value) for r in wb["Layout check"].iter_rows() for c in r if c.value]
    assert any("12 records printed over 2 lines" in t and "header row added" in t for t in check)
