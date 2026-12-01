"""RUN T9 stage 5: false flags fixed by class. Synthetic only."""
from __future__ import annotations

import pytest

from tests.harness import bootstrap as bs

bs.bootstrap()


# ── RUN T9 stage 5: false flags ────────────────────────────────────────────

@pytest.mark.parametrize("value,line,want", [
    ("$1,783.32", "Number of Checks8 Total Amount of Checks$1,783.32", True),
    ("1,783.32", "Total Amount of Checks$1,783.32", True),
    ("250.00", "Balance:250.00 carried", True),
    ("$1,783.32", "Total Amount of Checks$11,783.32", False),
    ("1,783.3", "Total$1,783.32", False),
    ("$1,783.32", "nothing here 1 783 32", False)])
def test_a_figure_glued_to_its_label_is_printed(value, line, want):
    import slot_extractor as SX
    assert SX.figure_glued_to_label(value, [{"text": line}]) is want


def _ln(*items):
    return [{"text": t, "x0": x, "x1": x + 6 * len(t)} for x, t in items]


@pytest.mark.parametrize("hours,amts,total", [
    (("157.33", "16.00"), ("3,915.36", "398.18"), "4,313.54"),
    (("80.00", "8.00"), ("2,000.00", "200.00"), "2,200.00"),
    (("40.00", "2.50"), ("1,000.00", "93.75"), "1,093.75")])
def test_row_sum_compares_a_column_only_with_totals_under_it(hours, amts, total):
    import source_inventory as SI
    slots = {"tables": [{"name": "Earnings", "columns": [
        {"key": "Description", "header": "Description"},
        {"key": "Hours", "header": "Hours"}, {"key": "Amount", "header": "Current Amount"}]}]}
    rows = [{"Description": d, "Hours": h, "Amount": a, "_source": f"{d} {h} {a}", "_page": 1}
            for d, h, a in zip(("Regular Base Pay", "Annual Leave"), hours, amts)]
    lines = [_ln((40, "Regular"), (90, "Base"), (120, "Pay"), (300, hours[0]), (420, amts[0])),
             _ln((40, "Annual"), (90, "Leave"), (300, hours[1]), (420, amts[1])),
             _ln((40, "Total"), (80, "Cash"), (110, "Earnings"), (420, total), (520, total))]
    out = SI.row_sum_checks(slots, {"Earnings": rows}, [lines], [1])
    assert out == [], out
    # a WRONG amount total is still reported
    bad = [ln if ln[0]["text"] != "Total" else _ln((40, "Total"), (80, "Cash"),
                                                   (110, "Earnings"), (420, "9,999.99"),
                                                   (520, "9,999.99"))
           for ln in lines]
    out = SI.row_sum_checks(slots, {"Earnings": rows}, [bad], [1])
    assert [m["column"] for m in out] == ["Current Amount"], out


@pytest.mark.parametrize("value,span,want", [
    ("0.00", "Other income  -  -", True),
    ("0", "Federal tax withheld  $ -", True),
    ("0.00", "Fees — —", True),
    ("0.00", "Fees 10.00", False),
    ("5.00", "Fees  -", False)])
def test_a_zero_grounds_on_the_printed_nil_mark(value, span, want):
    import slot_extractor as SX
    ok, _why = SX.verify_span(value, span, 1, [span])
    assert ok is want


@pytest.mark.parametrize("value,span,want", [
    ("-4,107.00", "Box 12a  - 4,107.00", True),
    ("-1600.00", "Other  - 1600.00", True),
    ("-52.00", "14H − 52.00", True),
    ("-4,107.00", "Box 12a 4,107.00", False),
    ("-4,107.00", "Box 12a - 14,107.00", False)])
def test_an_operator_minus_before_a_figure_grounds_a_negative(value, span, want):
    import slot_extractor as SX
    ok, _why = SX.verify_span(value, span, 1, [span])
    assert ok is want
