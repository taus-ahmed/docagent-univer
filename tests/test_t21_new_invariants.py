"""RUN T21: the new checker invariants, as properties.

I20 NO-LOSS   two builds of one document show the same multiset of values.
I21 ORPHAN    a figure nothing names; a heading with no values under it.
I22 JOINED    a separator the page does not print joins two facts in one cell.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tests.test_fidelity_invariants import _boot  # noqa: E402

_boot()
import openpyxl  # noqa: E402

import fidelity_invariants as FI  # noqa: E402


def _w(t, x, top):
    return {"text": t, "x0": x, "x1": x + 6 * len(t), "top": top, "bottom": top + 9.0}


def _wb(rows, title="Doc"):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = title
    for r, vals in enumerate(rows, 1):
        for k, v in enumerate(vals, 1):
            if v is not None:
                ws.cell(r, k, v)
    return wb


def _m(words, rows, inv):
    pages = [{"page": 1, "words": words, "width": 612, "height": 792}]
    return FI.measure(pages, _wb(rows), kind="organized")[inv]["breaches"]


def test_i20_moved_value_is_no_loss_split_or_dropped_is():
    a = _wb([["Total", 12.5], ["Name", "Ann Lee"]])
    assert FI.no_loss(a, _wb([["Name", "Ann Lee"], [None, None], ["Total", 12.5]]))["breaches"] == 0
    r = FI.no_loss(a, _wb([["Total", 12.5], ["Name", None]]))
    assert r["lost"] == 1 and r["added"] == 0
    r = FI.no_loss(a, _wb([["Total", 12.5], ["Name", "Ann", "Lee"]]))
    assert r["lost"] == 1 and r["added"] == 2


def test_i22_join_of_two_printed_pieces_and_printed_bar_is_fine():
    words = [_w("Main", 40, 100), _w("St", 80, 100), _w("Member", 300, 100), _w("FDIC", 350, 100)]
    assert _m(words, [["Address", "Main St | Member FDIC"]], "I22") == 1
    printed = [_w("A", 40, 100), _w("|", 50, 100), _w("B", 60, 100)]
    assert _m(printed, [["A | B"]], "I22") == 0
    assert _m(words, [["Address", "Main St"], ["Bank", "Member FDIC"]], "I22") == 0


def test_i21_figure_named_by_nothing_and_heading_without_values():
    words = [_w("Total", 40, 100), _w("12.50", 200, 100)]
    assert _m(words, [["Total", 12.5]], "I21") == 0
    assert _m(words, [[None, 12.5]], "I21") == 1
    # a table: headings over figures name them; a heading with nothing under it is an orphan
    table = [["Item", "Qty", "Note"], ["Pens", 2, None], ["Ink", 3, None]]
    assert _m(words, table, "I21") == 1
    full = [["Item", "Qty"], ["Pens", 2], ["Ink", 3]]
    assert _m(words, full, "I21") == 0
    # figures under a heading with no row label are named by the heading
    assert _m(words, [["Qty", "Price"], [2, 5], [3, 6]], "I21") == 0
