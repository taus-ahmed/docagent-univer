"""RUN T7 Stage 2: the grid solver (AP1/AP2) and the As Printed layout on
synthetic pages that do not come from the corpus, plus the UNM spans."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tests.harness import bootstrap as bs  # noqa: E402

bs.bootstrap()

import as_printed as AP  # noqa: E402
import grid_solver as GS  # noqa: E402
import layout_doc as LD  # noqa: E402
import perception as P  # noqa: E402
from tests import t7_pdf  # noqa: E402

UNM = ROOT / "local_docs" / "DocAgent_testdocs" / "payslip" / "unm_paystub.pdf"


def _boxed(row, x0, x1):
    return {"row": row, "x0": x0 + 2, "x1": x1 - 2, "left": x0, "right": x1, "boxed": True}


# ── the solver alone ─────────────────────────────────────────────────────────

def test_three_double_cells_then_four_cells_give_the_union_grid():
    """The owner's case: a row of 3 cells each covering two grid columns,
    the next row of 4 cells: one grid of the union of their edges, each
    cell merged over the columns it covers."""
    top = [_boxed(0, 0, 120), _boxed(0, 120, 240), _boxed(0, 240, 360)]
    low = [_boxed(1, 0, 90), _boxed(1, 90, 180), _boxed(1, 180, 270), _boxed(1, 270, 360)]
    lines, spans = GS.solve(top + low, tol=5, micro=3)
    assert [round(x) for x in lines] == [0, 90, 120, 180, 240, 270, 360]
    assert spans[:3] == [(0, 2), (2, 2), (4, 2)]
    assert spans[3:] == [(0, 1), (1, 2), (3, 2), (5, 1)]


def test_seven_columns_then_three_then_five_values_spread_by_position():
    xs = [40 + 70 * i for i in range(8)]                    # 7 columns, 40..530
    head = [_boxed(0, xs[i], xs[i + 1]) for i in range(7)]
    three = [{"row": 1, "x0": 45, "x1": 80, "left": 45},          # under column 1
             {"row": 1, "x0": 260, "x1": 300, "left": 260},       # under column 4
             {"row": 1, "x0": 480, "x1": 525, "right": 525, "align": "right"}]  # col 7
    five = [{"row": 2, "x0": xs[i] + 5, "x1": xs[i] + 40, "left": xs[i] + 5}
            for i in (0, 2, 3, 5, 6)]
    lines, spans = GS.solve(head + three + five, tol=7, micro=3)
    assert len(lines) - 1 == 7                               # no new grid line
    assert [s[0] for s in spans[7:10]] == [0, 3, 6]
    assert [s[0] for s in spans[10:]] == [0, 2, 3, 5, 6]


def test_left_text_covers_to_the_next_cell_and_amount_back_to_the_previous():
    cells = [{"row": 0, "x0": 10, "x1": 60, "left": 10},
             {"row": 0, "x0": 300, "x1": 340, "right": 340, "align": "right"},
             {"row": 1, "x0": 10, "x1": 40, "left": 10},
             {"row": 1, "x0": 150, "x1": 200, "left": 150},
             {"row": 1, "x0": 310, "x1": 340, "right": 340, "align": "right"}]
    lines, spans = GS.solve(cells, tol=5, micro=3)
    # RUN T12: the conflict pass now adds the line the row-1 amount needs
    # (310) - before, it gave up at the first conflict and the amount was
    # placed in a column past the grid's last line
    assert [round(x) for x in lines] == [10, 150, 310, 340]
    assert spans[0] == (0, 1) and spans[1] == (1, 2)
    assert spans[2] == (0, 1) and spans[3] == (1, 1) and spans[4] == (2, 1)
    assert all(s + n <= len(lines) - 1 for s, n in spans)


def test_two_cells_in_one_column_get_a_line_at_the_right_ones_edge():
    cells = [{"row": 0, "x0": 10, "x1": 200, "left": 10, "right": 300, "boxed": True},
             {"row": 1, "x0": 10, "x1": 50, "left": 10},
             {"row": 1, "x0": 120, "x1": 160, "left": 120}]
    lines, spans = GS.solve(cells, tol=5, micro=3)
    assert any(abs(x - 120) < 0.1 for x in lines)
    assert spans[1][0] < spans[2][0]
    assert spans[0] == (0, len(lines) - 1)


def test_edges_within_tolerance_are_one_line_and_micro_gaps_merge():
    cells = [{"row": 0, "x0": 100.0, "x1": 140, "left": 100.0},
             {"row": 1, "x0": 103.5, "x1": 140, "left": 103.5},
             {"row": 2, "x0": 200, "x1": 240, "left": 200},
             {"row": 3, "x0": 202.5, "x1": 240, "left": 202.5}]
    lines, _ = GS.solve(cells, tol=5, micro=3)
    assert len([x for x in lines if 95 < x < 110]) == 1
    assert len([x for x in lines if 195 < x < 210]) == 1


# ── the As Printed layout on synthetic pages ─────────────────────────────────

def _layout(tmp_path, pages):
    pdf = t7_pdf.make(tmp_path / "s.pdf", pages)
    perc = P.read_document(pdf)
    return perc, AP.build(perc, "s")


def _cells(ld):
    return [c for _s, _b, c in LD.cells(ld)]


def _by_text(ld, text):
    return next(c for c in _cells(ld) if c["text"] == text)


def test_a_wide_header_box_over_two_narrow_boxes_merges(tmp_path):
    xs, ys = [40, 160, 280], [720, 700, 680]
    lines = t7_pdf.grid_lines(xs, ys, {(0, 160): True})
    _p, ld = _layout(tmp_path, [dict(lines=lines, items=[
        (120, 706, "Leave"), (60, 686, "Annual"), (180, 686, "Sick")])])
    head = _by_text(ld, "Leave")
    assert head["colspan"] == 2 and head["col"] == _by_text(ld, "Annual")["col"]


def test_two_pages_share_one_column_set(tmp_path):
    page = dict(items=[(60, 700, "Date"), (200, 700, "Item"), (400, 700, "Amount"),
                       (60, 684, "01/02/2026"), (200, 684, "Paper"), (400, 684, "12.50")])
    page2 = dict(items=[(60, 700, "01/03/2026"), (200, 700, "Ink"), (400, 700, "3.25")])
    _p, ld = _layout(tmp_path, [page, page2])
    assert _by_text(ld, "Ink")["col"] == _by_text(ld, "Paper")["col"]
    assert _by_text(ld, "Ink")["row"] > _by_text(ld, "Paper")["row"] + 1   # a blank row between


def test_a_wide_gap_is_one_blank_row_never_more(tmp_path):
    _p, ld = _layout(tmp_path, [dict(items=[(60, 700, "Top line"), (60, 400, "Far below")])])
    assert _by_text(ld, "Far below")["row"] - _by_text(ld, "Top line")["row"] == 2


def test_a_filled_dark_bar_keeps_its_fill_and_covers_its_width(tmp_path):
    _p, ld = _layout(tmp_path, [dict(
        fills=[(40, 690, 500, 16, (0.1, 0.2, 0.4))],
        items=[{"x": 45, "y": 694, "text": "SUMMARY", "gray": 1}, (60, 660, "Left"),
               (480, 660, "Right")])])
    bar = _by_text(ld, "SUMMARY")
    assert bar["fill"] == "1A3366" and bar["font_color"] == "FFFFFF"
    fills = ld["sheets"][0]["fills"]
    assert fills and fills[0]["colspan"] >= _by_text(ld, "Right")["col"]


def test_every_word_once_and_nothing_added(tmp_path):
    perc, ld = _layout(tmp_path, [dict(items=[(60, 700, "Account number 7301558842"),
                                             (60, 680, "PO Box 17867"),
                                             (60, 660, "Card payment - Fernwood Coffee")])])
    ids = [w for c in _cells(ld) for w in c["word_ids"]]
    assert sorted(ids) == sorted(w["id"] for w in perc["pages"][0]["words"])
    texts = {c["text"] for c in _cells(ld)}
    assert "PO Box 17867" in texts and "Card payment - Fernwood Coffee" in texts
    assert {"Account number", "7301558842"} <= texts          # AP3


@pytest.mark.skipif(not UNM.exists(), reason="local corpus not present")
def test_unm_leave_type_and_balance_spans():
    perc = P.read_document(UNM)
    ld = AP.build(perc, "unm")
    lt, bal = _by_text(ld, "Leave Type"), _by_text(ld, "Balance")
    assert (lt["col"], lt["colspan"]) == (0, 5)              # A-E
    assert (bal["col"], bal["colspan"]) == (5, 4)            # F-I
    earn = _by_text(ld, "Earnings")
    assert earn["col"] == 0 and earn["colspan"] >= 2
    assert len(ld["sheets"][0]["col_widths"]) == 9


# ── AP4: a wrapped cell is one cell merged down; R8 typing by label ──────────

@pytest.mark.parametrize("first,rest", [("ACH DEBIT SETTLEMENT STORE", "NBR 131"),
                                        ("Consulting services for the", "March project"),
                                        ("Freight and handling charges", "zone B")])
def test_a_description_wrapped_onto_the_next_line_is_one_merged_cell(tmp_path, first, rest):
    items = [(60, 700, "07/01/2031"), (140, 700, first), (420, 700, "21.70"), (500, 700, "308.47"),
             (140, 691, rest),
             (60, 676, "07/02/2031"), (140, 676, "Deposit"), (420, 676, "76.02"),
             (500, 676, "384.49")]
    _p, ld = _layout(tmp_path, [dict(items=items)])
    c = next(c for c in _cells(ld) if str(c["text"]).startswith(first))
    assert c["text"] == f"{first}\n{rest}" and c["rowspan"] == 2 and c.get("wrap")


@pytest.mark.parametrize("label,value", [("Account Number:", "6547"),
                                         ("Invoice No:", "1029"),
                                         ("Check #", "4416")])
def test_a_value_after_an_identifier_label_stays_text(tmp_path, label, value):
    _p, ld = _layout(tmp_path, [dict(items=[(60, 700, label), (200, 700, value)])])
    assert _by_text(ld, value)["value"] == value
