"""RUN T20 Phase 10 - correctness verification: the one rule fixed in this
phase (I2, a negative printed with a typographic minus) and the counting tool
it is measured with. Properties of a printed token; no document asserted."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "backend" / "engine", ROOT / "backend", ROOT / "tools"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import as_printed as AP                      # noqa: E402
import fidelity_invariants as FI             # noqa: E402
import organized_layout as OL                # noqa: E402


@pytest.mark.parametrize("printed", ["−£4.60", "−£24.00", "–1,250.00", "−$29.80", "−0.35"])
def test_a_typographic_minus_is_shown_as_printed(printed):
    v, f = OL.typed(printed, "mdy", None)
    assert isinstance(v, float) and v < 0
    f = AP.printed_format(printed, v, f, "mdy")
    assert FI.display(v, f) == printed


@pytest.mark.parametrize("printed", ["-£4.60", "£4.60", "(12.00)", "+5.00", "1,250.00", "-3.10"])
def test_other_notations_keep_their_format(printed):
    """The rule fires only on the two typographic signs; nothing else changes."""
    v, f = OL.typed(printed, "mdy", None)
    before = f
    f = AP.printed_format(printed, v, f, "mdy")
    if not printed.startswith(("−", "–")):
        assert "−" not in (f or "") and "–" not in (f or "")
    assert FI.display(v, f).replace(" ", "") == printed or before == f


def test_the_value_is_unchanged():
    v, f = OL.typed("−£4.60", "mdy", None)
    assert v == -4.6
    plain = AP.printed_format("-£4.60", v, f, "mdy")        # the format without the rule
    assert AP.printed_format("−£4.60", v, f, "mdy").split(";")[0] == plain


def test_coverage_counts_silent_listed_and_in_cell():
    import openpyxl
    import coverage_check as CC
    page = {"page": 1, "words": [
        {"id": "a", "text": "Fee", "x0": 10, "x1": 30, "top": 10, "bottom": 20},
        {"id": "b", "text": "12.50", "x0": 100, "x1": 130, "top": 10, "bottom": 20},
        {"id": "c", "text": "Tax", "x0": 10, "x1": 30, "top": 30, "bottom": 40},
        {"id": "d", "text": "3.75", "x0": 100, "x1": 130, "top": 30, "bottom": 40},
        {"id": "e", "text": "Due", "x0": 10, "x1": 30, "top": 50, "bottom": 60},
        {"id": "f", "text": "16.25", "x0": 100, "x1": 130, "top": 50, "bottom": 60}]}
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "doc"
    ws["A1"], ws["B1"], ws["A2"] = "Fee", 12.5, "Tax"
    ws["A3"], ws["B3"] = "Due", "not checked"
    lc = wb.create_sheet("Layout check")
    lc["A1"] = "1 value printed on page 1 is not in this file: 3.75"
    c = CC.counts([page], wb)["counts"]
    assert (c["printed"], c["in_cell"], c["listed"], c["silent"]) == (3, 1, 1, 1)
    assert c["not_checked"] == 1
