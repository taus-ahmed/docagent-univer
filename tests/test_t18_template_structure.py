"""RUN T18, phase 1: a filled-in workbook becomes a template of its labels and
headings. Invented files only."""
from __future__ import annotations

import datetime as dt
import json
from types import SimpleNamespace

import pytest

from tests.harness import bootstrap as bs

bs.bootstrap()

from app.services.template_import import import_file  # noqa: E402
from app.services.template_parsing import _parse_template  # noqa: E402
from app.services.template_structure import kind, words_only  # noqa: E402
from template_shape import compute_shape, template_warnings  # noqa: E402
from tests.test_t16_template_import import _bytes, _cells, _new, _read, _write  # noqa: E402


def _shape(g):
    return _parse_template(SimpleNamespace(description=json.dumps(g), document_type="other", name="t", columns_json=None))["shape"]


def _typed(g):
    return {c["value"] for c in g["cells"].values() if c.get("value")}


def bank():
    wb, ws = _new([
        ["Lantern Quay Bank"],
        ["Account holder", "Plover Street Joinery LLC"],
        ["Account number", "0042187765"],
        ["Routing number", "071000505"],
        ["Opening balance", 1254],
        ["Closing balance", 4980],
        [],
        ["DATE", "DESCRIPTION", "WITHDRAWALS", "DEPOSITS", "BALANCE"],
        [dt.date(2026, 3, 1), "Card purchase 8812", 54.0, None, 1200.0],
        [dt.date(2026, 3, 4), "Payroll", None, 4000.0, 5200.0],
        [dt.date(2026, 3, 9), "Rent", 220.0, None, 4980.0],
        ["Total", None, "=SUM(C9:C11)", "=SUM(D9:D11)", None],
    ], [8])
    for r in (5, 6):
        ws.cell(r, 2).number_format = "#,##0.00"
    return wb


def neobank():
    rows = [["Pebble Pay"], ["Account", "Wren Halloway"], []]
    bal = 900
    for i, (who, amt) in enumerate((("Corner shop", -12.5), ("Salary", 1500.0), ("Tram ticket", -2.75), ("Bookshop", -30.0))):
        bal += amt
        rows += [[who, amt], [dt.date(2026, 5, 1 + i), bal]]
    return _new(rows)[0]


def payslip():
    return _new([
        ["Employee", "Marlow Finch", None, "Pay date", dt.date(2026, 4, 30)],
        ["Employee no", "E-20771", None, "Tax code", "1257L"],
        [],
        ["Earnings", "Hours", "Amount", None, "Deductions", "Taken"],
        ["Basic", 150, 2400.0, None, "Income tax", 310.0],
        ["Overtime", 8, 192.0, None, "Pension", 96.0],
        ["Bonus", 1, 50.0, None, "Season ticket", 40.0],
        [],
        ["Net pay", 2196.0],
    ], [4])[0]


def accounts():
    return _new([
        ["Profit and loss"],
        ["", "2025", "2024"],
        ["Sales", 91000, 88000],
        ["Cost of sales", -40100, -39000],
        ["Gross profit", "=B3+B4", "=C3+C4"],
        ["Rent", -9000, -8800],
        ["Wages", -21000, -20000],
        ["Net profit", "=B5+B6+B7", "=C5+C6+C7"],
    ])[0]


BOOKS = {
    "bank": (bank, [["DATE", "DESCRIPTION", "WITHDRAWALS", "DEPOSITS", "BALANCE"]],
             {"Account holder", "Account number", "Routing number", "Opening balance", "Closing balance"},
             ["Plover", "0042187765", "071000505", "1254", "4980", "Payroll", "Lantern"]),
    # RUN T19: a column nobody headed says so in plain words
    "neobank": (neobank, [["Description (no heading)", "Amount (no heading)", "Date (no heading)", "Balance (no heading)"]], {"Account"},
                ["Wren", "Corner shop", "Salary", "Pebble"]),
    "payslip": (payslip, [["Earnings", "Hours", "Amount"], ["Deductions", "Taken"]],
                {"Employee", "Pay date", "Employee no", "Tax code", "Net pay"}, ["Marlow", "E-20771", "1257L", "Overtime", "2196"]),
    "accounts": (accounts, [], {"Sales", "Cost of sales", "Rent", "Wages"}, ["91000", "-9000"]),
}


@pytest.mark.parametrize("name", BOOKS)
def test_a_filled_in_file_becomes_its_labels_and_headings(name):
    make, tables, fields, gone = BOOKS[name]
    out = import_file(name + ".xlsx", _bytes(make()))
    g, shape = out["grid"], _shape(out["grid"])
    assert out["hadData"] and out["emptied"] > 0
    assert sorted([c["header"] for c in b["columns"]] for b in shape["repeat_bands"]) == sorted(tables)
    assert fields <= {f["row_label"] for f in shape["field_slots"]}
    left = " | ".join(_typed(g))
    assert not [x for x in gone if x in left], left
    assert not any(kind(v) in ("num", "date", "id") and v not in ("2025", "2024") for v in _typed(g))
    assert not template_warnings(g, shape) and not shape["coverage"]["warnings"] and not shape["coverage"]["blocking"]
    # the emptied cells are named, and none of them is a label
    assert out["emptied"] >= len(g["emptied"]) and not set(g["emptied"]) & {k for k, c in g["cells"].items() if c.get("value")}


def test_totals_keep_their_formula_under_the_table():
    g = import_file("a.xlsx", _bytes(bank()))["grid"]
    assert [f for f in g["formulas"].values() if f.startswith("=SUM(C")]


def test_the_number_format_of_an_emptied_cell_stays():
    g = import_file("a.xlsx", _bytes(bank()))["grid"]
    k = next(k for k, v in g["emptied"].items() if str(v) == "1254")
    assert g["cells"][k]["style"]["numberFormat"] == "#,##0.00"


def test_keep_as_typed_keeps_every_cell():
    out = import_file("a.xlsx", _bytes(bank()), keep=True)
    assert {"Plover Street Joinery LLC", "0042187765", "1254"} <= _typed(out["grid"])
    assert out["hadData"] and not out["emptied"] and not out["grid"].get("examples")


def test_a_csv_with_data_above_its_table():
    csv = ("Account holder,Plover Street Joinery LLC\nAccount number,0042187765\n\nDate,Description,Amount\n"
           "2026-03-01,Card purchase,54.00\n2026-03-04,Payroll,4000.00\n2026-03-09,Rent,220.00\n")
    out = import_file("a.csv", csv.encode())
    assert not any("Plover" in v or "0042" in v for v in _typed(out["grid"]))
    assert [[c["header"] for c in b["columns"]] for b in _shape(out["grid"])["repeat_bands"]] == [["Date", "Description", "Amount"]]
    assert "Plover Street Joinery LLC" in _typed(import_file("a.csv", csv.encode(), keep=True)["grid"])


def test_round_trip_one_filled_statement_fills_from_another(tmp_path):
    g = import_file("a.xlsx", _bytes(bank()))["grid"]
    doc = _read(tmp_path, g, {"Account holder": "Juniper Yard", "Account number": "5550001234", "Opening balance": "10.00"},
                {("DATE", "DESCRIPTION", "WITHDRAWALS", "DEPOSITS", "BALANCE"): [
                    ("2026-06-01", "Coffee", "4.00", "0.00", "6.00"), ("2026-06-02", "Refund", "0.00", "9.00", "15.00")]})
    wb, _n = _write([doc], g)
    flat = json.dumps(_cells(wb.worksheets[0]), default=str)
    assert "Juniper Yard" in flat and "Coffee" in flat and "Refund" in flat
    assert not [x for x in ("Plover", "0042187765", "Payroll", "Lantern") if x in flat]


def test_round_trip_a_record_of_two_rows(tmp_path):
    g = import_file("a.xlsx", _bytes(neobank()))["grid"]
    (band,) = _shape(g)["repeat_bands"]
    assert band["record_rows"] == 2
    doc = _read(tmp_path, g, {}, {("Description (no heading)", "Amount (no heading)", "Date (no heading)", "Balance (no heading)"): [
        ("Florist", "18.00", "2026-06-01", "82.00"), ("Cinema", "9.50", "2026-06-02", "72.50"), ("Baker", "3.00", "2026-06-03", "69.50")]})
    wb, _n = _write([doc], g)
    col = [c.value for c in wb.worksheets[0]["A"]]
    at = [col.index(x) for x in ("Florist", "Cinema", "Baker")]
    assert at[1] - at[0] == at[2] - at[1] == 2
    assert col[at[0] + 1] == dt.datetime(2026, 6, 1)
    b = [c.value for c in wb.worksheets[0]["B"]]
    assert b[at[2]] == 3 and b[at[2] + 1] == 69.5
    assert "Corner shop" not in col


def test_an_empty_template_is_imported_as_before():
    out = import_file("a.xlsx", _bytes(_new([["Name", None], ["Account number", None], [], ["Date", "Text", "Amount"]], [4])[0]))
    assert not out["hadData"] and "structureOnly" not in out["grid"] and "fill" not in out["grid"]


def test_a_grid_without_the_new_keys_has_the_same_shape():
    g = {"cells": {"0,0": {"value": "Name"}, "0,1": {"value": ""}, "2,0": {"value": "Date"}, "2,1": {"value": "Amount"}, "2,2": {"value": "Text"}},
         "merges": {}, "colWidths": [], "repeatRows": []}
    a = compute_shape(g)
    assert compute_shape({**g, "fill": {}, "structureOnly": False}) == a


def test_a_typed_word_in_a_fill_cell_is_a_word():
    g = import_file("a.xlsx", _bytes(bank()))["grid"]
    k = next(k for k, v in g["emptied"].items() if "Plover" in str(v))
    g["cells"][k] = {**g["cells"].get(k, {"style": {}}), "value": "Typed"}
    r, c = map(int, k.split(","))
    assert not [f for f in _shape(g)["field_slots"] if (f["row"], f["col"]) == (r, c)]


def test_a_sample_documents_own_words_are_not_typed():
    inferred = {"document_type": "bank", "title": "T", "fields": ["Account number", "0042187765", "Name of bank"], "totals": ["Total", "4,980.00"],
                "tables": [{"name": "Plover Street Joinery LLC", "columns": ["2025", "Amount"], "row_count": 2}]}
    new, grid = words_only(inferred, {})
    assert new["fields"] == ["Account number", "Name of bank"] and new["totals"] == ["Total"]
    assert _typed(grid) == {"Account number", "Name of bank", "Total", "Table", "2025", "Amount"}
    clean = {**new}
    assert words_only(clean, grid) == (clean, grid)


@pytest.mark.parametrize("grid", [
    {"cells": {"0,0": {"value": "A"}, "0,1": {"value": "B"}}, "regions": [{"type": "table", "r1": 0, "c1": 0, "r2": 3, "c2": 0}]},
    {"cells": {"0,0": {"value": "A"}, "0,1": {"value": "B"}}, "regions": [{"type": "table", "r1": 0, "c1": 0, "r2": 0, "c2": 1}]},
    {"cells": {"0,0": {"value": "A"}}, "regions": [{"type": "table", "r1": 0, "c1": 0, "r2": 3, "c2": 0, "orientation": "columns"}]},
    {"cells": {"1,1": {"value": "A"}, "1,2": {"value": "B"}, "0,0": {"value": "X"}}, "regions": [{"type": "table", "r1": "x"}]},
    {"cells": {"0,1": {"value": "A"}, "0,2": {"value": "B"}, "0,3": {"value": "C"}, "4,0": {"value": "Z"}}},
    {"cells": {"0,0": {"value": "A"}}, "regions": [{"type": "table", "r1": 5, "c1": 0, "r2": 8, "c2": 2}, {"type": "table", "r1": 6, "c1": 0, "r2": 8, "c2": 2}]},
])
def test_every_warning_is_in_plain_words(grid):
    import re
    shape = compute_shape(grid)
    cov = shape["coverage"]
    said = template_warnings(grid, shape) + cov["warnings"] + cov["blocking"] + cov["skipped"]
    assert not re.search(r"\b(?:regions?|orientation|slots?|spans?|bands?|declared|transposed|engine|model|malformed)\b", " ".join(said), re.I), said
