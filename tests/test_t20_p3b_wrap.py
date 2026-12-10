"""RUN T20 Phase 3 (resumed): one line stays one line (I14), a two-line label
is one cell with the page's line break (P2 rule 3).

Unit tests of single rules (tiny hand-made inputs are allowed only as tests of
one rule; the property over real documents is the checker's I14 on DEV)."""
from __future__ import annotations

import openpyxl
from openpyxl.styles import Font

from tests.harness import bootstrap as bs

bs.bootstrap()

import as_printed as AP  # noqa: E402
import structure_engine as SE  # noqa: E402
from app.services import excel_fit as F  # noqa: E402


def _w(i, text, top, x0, h=8.0, baseline=None):
    return {"id": i, "text": text, "top": top, "bottom": top + h, "x0": x0,
            "x1": x0 + 5 * len(text), "baseline": top + h if baseline is None else baseline}


def _run(words, value):
    cell = {"value": value, "word_ids": [w["id"] for w in words]}
    SE._mark_printed_lines({"pages": [[cell]]}, {"pages": [{"words": words}]})
    return cell


def test_two_line_label_gets_the_page_line_break():
    c = _run([_w("a", "Annual", 217, 206), _w("b", "Percentage", 226.2, 185),
              _w("c", "Rate", 226.2, 230)], "Annual Percentage Rate")
    assert c["value"] == "Annual\nPercentage Rate"
    assert c["printed_chars"] == len("Percentage Rate")


def test_one_printed_line_with_a_baseline_offset_is_not_split():
    # a smaller word printed beside a larger one: baselines differ, lines overlap
    c = _run([_w("a", "Statement", 100, 10, h=14), _w("b", "period", 104, 80, h=7, baseline=110)],
             "Statement period")
    assert c["value"] == "Statement period" and "printed_chars" not in c


def test_stacked_characters_are_one_run():
    ws = [_w(str(k), ch, 260 + 3.5 * k, 458, h=4) for k, ch in enumerate("Code")]
    c = _run(ws, "Code")
    assert c["value"] == "Code" and "printed_chars" not in c


def test_stacked_items_that_are_not_label_lines_get_no_break():
    c = _run([_w("a", "52,000.00", 100, 10), _w("b", "‐", 110, 10), _w("c", "‐", 120, 10)],
             "52,000.00 ‐ ‐")
    assert "\n" not in c["value"] and c["printed_chars"] == 9
    c = _run([_w("a", "b.", 100, 10), _w("b", "c.", 110, 10)], "b. c.")
    assert "\n" not in c["value"]


def test_words_the_text_does_not_hold_are_left_out():
    words = [_w("a", "01/01/17", 239.6, 246), _w("b", "-", 239.6, 288), _w("c", "01/31/17", 250.6, 249),
             _w("x", "o", 240.2, 458, h=4)]
    c = _run(words, "01/01/17 - 01/31/17")
    assert c["value"] == "01/01/17 -\n01/31/17"


def test_join_wraps_only_over_more_than_one_line():
    seg = {"words": [], "line": 3, "role": "text", "text": "TITLE", "x0": 0, "x1": 50,
           "top": 0, "bottom": 20, "size": 20, "baseline": 18, "page": 1}
    assert AP._join([seg], "\n", box=None)["wrap"] is False
    two = dict(seg, line=4, text="SECOND")
    assert AP._join([seg, two], "\n", box=None)["wrap"] is True


def test_one_line_text_over_the_cap_widens_its_empty_run_not_wrapped():
    text = ("word " * 26).strip()                 # one line, over ONE_LINE_CAP
    ws = openpyxl.Workbook().active
    ws["A1"] = text
    ws["A1"].font = Font(name="Arial", size=11)
    ws["A2"], ws["D2"] = "x", "y"                 # the table is 4 columns wide
    for k in "ABCD":
        ws.column_dimensions[k].width = 20
    need = F.text_need(text, 11, False, ws["A1"].font)
    assert F.ONE_LINE_CAP < need <= 4 * F.ONE_LINE_CAP
    F.finish(ws)
    assert not ws["A1"].alignment.wrap_text and not ws.merged_cells.ranges
    widths = [ws.column_dimensions[k].width for k in "ABCD"]
    assert sum(widths) >= need - 1e-6 and max(widths) <= F.ONE_LINE_CAP


def test_one_line_text_in_a_merge_is_widened_with_a_per_column_cap():
    text = "word " * 26                            # one line, over ONE_LINE_CAP
    ws = openpyxl.Workbook().active
    ws["A1"] = text.strip()
    ws["A1"].font = Font(name="Arial", size=11)
    ws["D1"] = "z"
    for k in "ABC":
        ws.column_dimensions[k].width = 20
    ws.merge_cells("A1:C1")
    need = F.text_need(text.strip(), 11, False, ws["A1"].font)
    assert F.ONE_LINE_CAP < need <= 3 * F.ONE_LINE_CAP
    F.finish(ws)
    assert not ws["A1"].alignment.wrap_text
    widths = [ws.column_dimensions[k].width for k in "ABC"]
    assert sum(widths) >= need - 1e-6 and max(widths) <= F.ONE_LINE_CAP
