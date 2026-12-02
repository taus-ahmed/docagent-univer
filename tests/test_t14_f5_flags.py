"""RUN T14 F5: false flags fixed by class - synthetic pages, three per rule.

Each test builds word lines (x/y in points, pages stamped) and calls the pure
function the rule lives in. Invented documents only."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "backend" / "engine", ROOT / "backend"):
    sys.path.insert(0, str(p))

import pytest  # noqa: E402


def W(t, x0, x1, top=0.0, h=8.0, page=1):
    return {"text": t, "x0": float(x0), "x1": float(x1), "top": float(top),
            "bottom": float(top) + h, "page": page}


def line(*ws):
    return list(ws)


# ── a label naming WHEN is a date, not money ────────────────────────────────
@pytest.mark.parametrize("label", ["Your Payment Will Be DebitedOn", "Amount Posted On:",
                                   "Interest Paid Until", "Payment Received Since"])
def test_when_label_is_a_date(label):
    import format_rules as F
    assert F.slot_type(label) == "date"


@pytest.mark.parametrize("label", ["Commission", "Payment Due", "Total Deduction"])
def test_when_rule_leaves_other_labels(label):
    import format_rules as F
    assert F.slot_type(label) != "date"


@pytest.mark.parametrize("label", ["Advice #", "Net Pay Check #", "Payment #"])
def test_hash_label_is_not_money(label):
    import format_rules as F
    assert F.slot_type(label) != "money"
    assert F.check_type("0000", label)[0]


# ── checkbox state grounded by its marker ───────────────────────────────────
def test_state_marker_before_label():
    import slot_extractor as SE
    lines = [line(W("[", 10, 13), W("]", 14, 17), W("VOID", 20, 40), W("[X]", 60, 70),
                  W("CORRECTED", 72, 120), W("(if", 122, 130), W("checked)", 132, 160)),
             line(W("Payer", 10, 40, 20))]
    assert SE._state_marker_before("CORRECTED (if checked)", lines)[0] is True
    assert SE._state_marker_before("VOID", lines)[0] is False
    assert SE._state_marker_before("Payer", lines) is None


def test_state_marker_contradicting_copies_is_no_answer():
    import slot_extractor as SE
    lines = [line(W("[X]", 10, 20), W("VOID", 22, 40)),
             line(W("[ ]", 10, 20, 20), W("VOID", 22, 40, 20))]
    assert SE._state_marker_before("VOID", lines) is None


# ── a form box label run per box ────────────────────────────────────────────
def test_box_below_each_label_run_is_its_own_box():
    import slot_extractor as SE
    lab = line(W("FILER'S", 43, 68), W("name", 70, 89), W("FILER'S", 281, 306),
               W("TIN", 308, 318), W("OMB", 379, 394), W("No.", 396, 407),
               W("1545-2205", 409, 442))
    lines = [lab, line(W("or", 43, 50, 12), W("foreign", 52, 73, 12)),
             line(W("63-400XXXX", 304, 349, 24))]
    rest = ["filer", "tin", "omb", "no"]
    assert SE._box_below(0, "63-400XXXX", rest, lines) == [2]


def test_box_below_one_run_unchanged():
    import slot_extractor as SE
    lines = [line(W("PAYER'S", 40, 70), W("TIN", 72, 85)),
             line(W("12-3456789", 42, 90, 12))]
    assert SE._box_below(0, "12-3456789", ["payer", "tin"], lines) == [1]


def test_box_below_value_under_another_label_is_not_found():
    import slot_extractor as SE
    lines = [line(W("PAYER'S", 40, 70), W("TIN", 72, 85), W("RECIPIENT'S", 200, 250),
                  W("TIN", 252, 265)),
             line(W("98-7654321", 202, 250, 12))]
    assert SE._box_below(0, "98-7654321", ["payer", "tin"], lines) == []


# ── one printed line split in two by the text layer ─────────────────────────
def test_split_line_touching_glyphs_join():
    import slot_extractor as SE
    SE._SPLIT_CACHE.clear()
    lines = [line(W("W-2", 10, 45, 45, 19), W("Tax", 119, 132, 44, 19), W("202", 144, 176, 45, 19)),
             line(W("6", 176, 187, 48, 19)),
             line(W("Statement", 76, 111, 54, 8))]
    assert SE.on_split_line("2026", "W-2 Tax 2026 Statement", lines)
    assert not SE.on_split_line("202", "W-2 Tax 2026 Statement", lines)


def test_split_line_offset_code_and_description():
    import slot_extractor as SE
    SE._SPLIT_CACHE.clear()
    lines = [line(W("Executive", 402, 440, 227, 7), W("Misc", 442, 460, 227, 7)),
             line(W("14C", 341, 355, 231, 7))]
    assert SE.on_split_line("14C", "14C Executive Misc", lines)
    assert SE.on_split_line("Executive Misc", "14C Executive Misc", lines)


def test_split_line_needs_vertical_overlap():
    import slot_extractor as SE
    SE._SPLIT_CACHE.clear()
    lines = [line(W("Executive", 402, 440, 200, 7), W("Misc", 442, 460, 200, 7)),
             line(W("14C", 341, 355, 231, 7))]
    assert not SE.on_split_line("14C", "14C Executive Misc", lines)


# ── a wrapped cell stacked at one left edge ─────────────────────────────────
def test_stacked_at_left_edge():
    import slot_extractor as SE
    lines = [line(W("Direct", 59, 85, 329), W("My", 150, 160, 329), W("2,694.01", 470, 505, 329)),
             line(W("Deposit", 59, 93, 340))]
    assert SE.stacked_at_left_edge("Direct Deposit", lines)


def test_stacked_needs_the_same_left_edge():
    import slot_extractor as SE
    lines = [line(W("Direct", 59, 85, 329)), line(W("Deposit", 90, 120, 340))]
    assert not SE.stacked_at_left_edge("Direct Deposit", lines)


def test_stacked_one_line_is_not_stacked():
    import slot_extractor as SE
    lines = [line(W("Direct", 59, 85, 329), W("Deposit", 88, 120, 329))]
    assert not SE.stacked_at_left_edge("Direct Deposit", lines)


# ── placement: centred nil marks, repeated prints, outer columns ────────────
def _bands(d, printed=()):
    from text_layer import Bands
    b = Bands(d)
    b.printed = list(printed)
    return b


def test_nil_mark_under_both_columns():
    from text_layer import check_placement
    bands = _bands({"Previous": (340, 393), "Current": (442, 491)})
    ln = line(W("Other", 97, 119), W("-", 399, 402), W("-", 499, 502))
    row = {"Previous": "-", "Current": "-"}
    cols = [{"key": k, "header": k} for k in row]
    assert check_placement(row, cols, ln, bands) == []


def test_nil_mark_left_of_its_column_still_fails():
    from text_layer import check_placement
    bands = _bands({"Previous": (340, 393), "Current": (442, 491)})
    ln = line(W("Other", 97, 119), W("-", 360, 363))
    assert [k for k, _w in check_placement({"Current": "-"}, [{"key": "Current", "header": "Current"}],
                                           ln, bands)] == ["Current"]


def test_same_figure_printed_twice_second_cell_takes_second_copy():
    from text_layer import check_placement
    bands = _bands({"A": (100, 140), "B": (200, 240)})
    ln = line(W("0.00", 120, 140), W("0.00", 220, 240))
    row = {"A": "0.00", "B": "0.00"}
    assert check_placement(row, [{"key": k, "header": k} for k in row], ln, bands) == []


def test_outer_columns_open_on_their_outer_side():
    from text_layer import check_placement
    bands = _bands({"Leave Type": (155, 208), "Balance": (386, 425)})
    ln = line(W("Annual", 59, 90), W("Leave", 93, 120), W("127.24", 474, 505))
    row = {"Leave Type": "Annual Leave", "Balance": "127.24"}
    assert check_placement(row, [{"key": k, "header": k} for k in row], ln, bands) == []


def test_outer_column_swapped_value_still_fails():
    from text_layer import check_placement
    bands = _bands({"Leave Type": (155, 208), "Balance": (386, 425)})
    ln = line(W("Annual", 60, 90), W("127.24", 474, 505))
    got = check_placement({"Leave Type": "127.24"}, [{"key": "Leave Type", "header": "Leave Type"}],
                          ln, bands)
    assert [k for k, _w in got] == ["Leave Type"]


# ── column bands know their heading line ────────────────────────────────────
def test_column_bands_records_line_index():
    from text_layer import column_bands
    lines = [line(W("Summary", 10, 60)), line(W("Date", 10, 30, 20), W("Amount", 100, 140, 20))]
    b = column_bands(lines, ["Date", "Amount"])
    assert b.line_index == 1
    assert column_bands(lines[:1], ["Date", "Amount"]) == {}


# ── sums: a band's own total row; a year's total ────────────────────────────
def _rows_sum(rows, total_line_text=None, name="Fixed assets", col="Current"):
    import source_inventory as SI
    slots = {"tables": [{"name": name, "columns": [{"key": "Description", "header": "Description"},
                                                   {"key": col, "header": col}]}]}
    lines = [line(W("Description", 10, 60), W(col, 300, 340))]
    if total_line_text:
        lines.append(line(*[W(t, 10 + 60 * i, 60 + 60 * i, 200) for i, t in enumerate(total_line_text.split())]))
    return SI.row_sum_checks(slots, {name: rows}, [lines])


def test_own_total_row_consistent_is_not_flagged():
    rows = [{"Description": "Property", "Current": "35,476.00"},
            {"Description": "Leasehold", "Current": "100.00"},
            {"Description": "Total fixed assets", "Current": "35,576.00"}]
    assert _rows_sum(rows, "Total fixed assets 35,576.00") == []


def test_own_total_row_by_its_quote():
    rows = [{"Description": "", "Current": "9.59", "_source": "07/01 9.59"},
            {"Description": "", "Current": "4.50", "_source": "07/22 4.50"},
            {"Description": "", "Current": "14.09", "_source": "Total: 31 14.09"}]
    assert _rows_sum(rows, "Total: 31 14.09", name="Interest", col="Current") == []


def test_year_total_is_not_a_period_total():
    rows = [{"Description": "Fee A", "Current": "0.00"}, {"Description": "Fee B", "Current": "0.00"}]
    assert _rows_sum(rows, "Total Fees Charged In 2019 $0.54", name="Fees") == []
    # the same line without the year IS compared
    assert _rows_sum(rows, "Total Fees Charged $0.54", name="Fees") != []


# ── payslip: taxes printed apart from deductions ────────────────────────────
def _payslip(values):
    import payslip_validators as P
    from types import SimpleNamespace
    fields = [{"ref": f"B{i}", "row_label": lab} for i, lab in enumerate(values)]
    ctx = SimpleNamespace(fields=fields, values={f"B{i}": v for i, v in enumerate(values.values())},
                          tables={}, rows={})
    return P._net_pay(ctx, fields[0], fields[1], fields[2], fields[3] if len(fields) > 3 else None)


def test_net_pay_with_taxes_apart():
    r = _payslip({"Total Gross Current": "2,069.65", "Total Deductions Current": "134.25",
                  "Net Pay Current": "1,514.37", "Total Taxes Current": "421.03"})
    assert r[0].status == "pass"


def test_net_pay_wrong_even_with_taxes_fails():
    r = _payslip({"Total Gross Current": "2,069.65", "Total Deductions Current": "134.25",
                  "Net Pay Current": "1,500.00", "Total Taxes Current": "421.03"})
    assert r[0].status == "fail"


def test_net_pay_without_taxes_unchanged():
    r = _payslip({"Total Gross Current": "1,000.00", "Total Deductions Current": "100.00",
                  "Net Pay Current": "900.00"})
    assert r[0].status == "pass"


def test_taxes_role():
    import payslip_validators as P
    assert P.role("TOTAL TAXES Current") == "taxes"
    assert P.role("Total Tax") == "taxes"
    assert P.role("TAXES Total YTD") == ""
