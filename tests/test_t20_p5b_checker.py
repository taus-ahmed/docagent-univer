"""RUN T20 Phase 5 (attempt 2) - the checker's I2 reading of what a page
prints, refined (stated in the progress file). Hand-made probes test ONE
detector each; they prove nothing about the engine.

  1. printed lines never chain: a date printed whole on its own line is a
     printed token even when a tall item beside it spans several lines;
  2. a figure wrapped in its box (`$87,500.` over `00`) is one printed token;
  3. an OCR confusable sign (`18.041.50`) also prints its comma form.
And the negatives: words of different columns or a word of letters never
join; a plain two-dot token with no cents shape is not rewritten."""
from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "backend" / "engine", ROOT / "backend"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import fidelity_invariants as FI             # noqa: E402


def _w(i, text, x0, x1, top, bottom, origin="text"):
    return {"id": f"w{i}", "text": text, "x0": x0, "x1": x1, "top": top, "bottom": bottom,
            "size": bottom - top, "origin": origin}


def _printed(words):
    wb = openpyxl.Workbook()
    wb.active["A1"] = "x"
    return FI.reading([{"page": 1, "words": words}], wb)["printed"]


def test_a_tall_item_does_not_chain_lines_out_of_a_date():
    words = [_w(0, "Card", 100, 300, 0, 60)]          # one tall item beside three lines
    for k, top in enumerate((5, 25, 45)):
        words += [_w(3 * k + 1, f"1{k + 4}", 10, 20, top, top + 8),
                  _w(3 * k + 2, "Oct", 22, 35, top, top + 8),
                  _w(3 * k + 3, "2026", 37, 55, top, top + 8)]
    pr = _printed(words)
    assert {"14oct2026", "15oct2026", "16oct2026"} <= pr


def test_a_figure_wrapped_in_its_box_is_one_printed_token():
    pr = _printed([_w(1, "$87,500.", 94, 133, 105, 115), _w(2, "00", 122, 133, 118, 128)])
    assert "$87,500.00" in pr


def test_a_wrap_needs_the_word_beneath_and_digits():
    # beside, not beneath: another column
    pr = _printed([_w(1, "$87,500.", 94, 133, 105, 115), _w(2, "00", 200, 211, 118, 128)])
    assert "$87,500.00" not in pr
    # two lines down: not a continuation
    pr = _printed([_w(1, "$87,500.", 94, 133, 105, 115), _w(2, "00", 122, 133, 140, 150)])
    assert "$87,500.00" not in pr
    # letters never join a figure
    pr = _printed([_w(1, "12.", 94, 133, 105, 115), _w(2, "ab", 122, 133, 118, 128)])
    assert "12.ab" not in pr


def test_an_ocr_comma_read_as_a_dot_prints_its_comma_form():
    pr = _printed([_w(1, "$18.041.50", 300, 360, 10, 18, "ocr")])
    assert "$18,041.50" in pr and "$18.041.50" in pr


def test_a_two_dot_token_without_cents_shape_is_not_rewritten():
    pr = _printed([_w(1, "1.2.3", 300, 360, 10, 18, "ocr"), _w(2, "10.500.000", 400, 460, 10, 18)])
    assert not any("," in t for t in pr)


def test_i2_passes_a_date_cell_beside_a_tall_item():
    words = [_w(0, "Card", 100, 300, 0, 60)]
    for k, top in enumerate((5, 25, 45)):
        words += [_w(3 * k + 1, f"1{k + 4}", 10, 20, top, top + 8),
                  _w(3 * k + 2, "Oct", 22, 35, top, top + 8),
                  _w(3 * k + 3, "2026", 37, 55, top, top + 8)]
    wb = openpyxl.Workbook()
    ws = wb.active
    ws["A1"] = dt.datetime(2026, 10, 15)
    ws["A1"].number_format = "dd mmm yyyy"
    R = FI.reading([{"page": 1, "words": words}], wb)
    assert FI.cell_checks(ws, ws["A1"], R, FI.SYSTEM_WORDS) == []


# ---------------------------------------------------------------- engine rules
import as_printed as AP                      # noqa: E402
import organized_layout as OL                # noqa: E402

import pytest                                # noqa: E402


@pytest.mark.parametrize("printed,value", [("$-11,825.72", -11825.72), ("£-4", -4.0),
                                           ("€-0.50", -0.5)])
def test_a_minus_after_the_currency_sign_is_a_negative_shown_as_printed(printed, value):
    v, f = OL.typed(printed, "mdy", None)
    assert v == value                        # was read as positive: a wrong value, silently
    f = AP.printed_format(printed, v, f, "mdy")
    assert FI.display(v, f) == printed


@pytest.mark.parametrize("printed", ["-$5.00", "$5.00", "($5.00)", "$+5.00", "5.00-"])
def test_other_sign_positions_are_unchanged(printed):
    v, f = OL.typed(printed, "mdy", None)
    assert (v < 0) == (printed[0] in "-(" or printed.endswith("-"))
    assert '"$-"' not in (f or "")


@pytest.mark.parametrize("printed", ["Sep 09, 2024", "Sep 9, 2024", "9 Oct 2026", "09 Oct 2026",
                                     "September 05, 2024", "5 October 2026", "October 15, 2024"])
def test_a_month_word_date_keeps_the_day_digits_it_printed(printed):
    v, f = OL.typed(printed, "mdy", None)
    assert hasattr(v, "year")
    assert FI.display(v, AP.printed_format(printed, v, f, "mdy")) == printed
