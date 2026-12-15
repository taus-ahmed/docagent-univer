"""RUN T21 phase 1 (run 20): texts of several records are never one cell.
Invented values.

  - As Printed: the names beside the rows of a fee list, all opening in lower
    case, stay on their own rows; a label wrapped over two lines is still one
    cell;
  - the gap between two pieces is measured between THEM, whatever is printed
    level with them in another panel;
  - Organized: a bold label and its value are two cells also when the value is
    printed close to the label;
  - I25 counts a cell that holds the texts of several records."""
from __future__ import annotations

import sys
from pathlib import Path

import openpyxl
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tests.test_fidelity_invariants import _boot  # noqa: E402

_boot()
import as_printed as AP  # noqa: E402
import fidelity_invariants as FI  # noqa: E402
import structure_engine as S  # noqa: E402
from tests.test_t21_p1_forms import _page, _w  # noqa: E402


def _seg(i, line, text, x, y, size=10.0, line_y=None, bold=False):
    ws, at = [], x
    for k, t in enumerate(text.split()):
        w = _w(100 * i + k, t, at, y, size, bold=bold)
        ws.append(w)
        at = w["x1"] + 0.3 * size
    return {"words": ws, "line": line, "box": None, "role": "kv", "region": "r1", "text": text,
            "x0": ws[0]["x0"], "x1": ws[-1]["x1"], "top": ws[0]["top"], "bottom": ws[0]["bottom"],
            "size": size, "baseline": (line_y if line_y is not None else y) + size, "page": 1}


def _texts(segs):
    return [s["text"] for s in AP._wrapped_in_boxes(segs)]


NAMES = ["to Alder Works", "to Birch Works", "to Cedar Works"]


@pytest.mark.parametrize("left,right", [(["01", "02", "03"], None), (None, ["40.00", "125.50", "9.75"])])
def test_names_beside_the_rows_of_a_list_stay_on_their_rows(left, right):
    segs = []
    for k, n in enumerate(NAMES):
        y = 100 + 11 * k
        if left:
            segs.append(_seg(10 + k, k, left[k], 20, y))
        segs.append(_seg(20 + k, k, n, 150, y))
        if right:
            s = _seg(30 + k, k, right[k], 300, y)
            shift = 360 - s["x1"]
            for w in s["words"]:
                w["x0"], w["x1"] = w["x0"] + shift, w["x1"] + shift
            s["x0"], s["x1"] = s["x0"] + shift, 360.0
            segs.append(s)
    got = _texts(segs)
    assert all(n in got for n in NAMES)


def test_numbered_rows_are_two_records_however_many_figures_each_holds():
    segs = [_seg(1, 0, "01", 20, 100), _seg(2, 0, "Title:", 150, 100), _seg(3, 0, "40.00", 200, 100),
            _seg(4, 0, "45.00", 250, 100), _seg(5, 0, "85.00", 300, 100), _seg(6, 0, "7.00", 350, 100),
            _seg(7, 1, "02", 20, 110), _seg(8, 1, "to Any Place", 150, 110)]
    assert "to Any Place" in _texts(segs)


def test_a_wrapped_label_with_one_figure_beside_it_is_still_one_cell():
    segs = [_seg(1, 0, "Total cost over the", 40, 100), _seg(2, 0, "310.00", 300, 100),
            _seg(3, 1, "first year of use", 40, 111)]
    assert "Total cost over the\nfirst year of use" in _texts(segs)


def test_the_same_answer_printed_again_is_a_list():
    segs = [_seg(1, 0, "YES", 300, 100, bold=True), _seg(2, 1, "YES", 300, 110, bold=True),
            _seg(3, 2, "NO", 300, 121, bold=True)] + [_seg(9 + k, 9 + k, "words", 40, 300 + 20 * k) for k in range(4)]
    assert {"YES", "NO"} <= set(_texts(segs)) and not any("\n" in t for t in _texts(segs))


def test_the_gap_is_measured_between_the_pieces_not_their_lines():
    # 15 points apart in 10 point type; the second line's own height was
    # pulled up 3 points by a text of the panel beside it
    body = [_seg(9 + k, 9 + k, "words", 40, 300 + 20 * k) for k in range(4)]
    segs = [_seg(1, 0, "Change", 300, 100, bold=True), _seg(2, 1, "Contract", 300, 115, line_y=112, bold=True)]
    assert {"Change", "Contract"} <= set(_texts(segs + body))
    near = [_seg(1, 0, "Change", 300, 100, bold=True), _seg(2, 1, "Contract", 300, 112, bold=True)]
    assert "Change\nContract" in _texts(near + body)            # a title of two lines stays one


def test_two_labels_with_a_colon_are_two_cells():
    segs = [_seg(1, 0, "Begin Date:", 40, 100, bold=True), _seg(2, 1, "End Date:", 40, 110, bold=True)]
    assert _texts(segs + [_seg(9 + k, 9 + k, "words", 40, 300 + 20 * k) for k in range(4)])[:2] \
        == ["Begin Date:", "End Date:"]


def test_a_name_wrapped_beside_a_second_figure_line_is_one_cell():
    # one record on two lines: seven figures above, one under the last of them
    top = [_seg(10 + k, 0, f"{k + 1}0.00", 200 + 40 * k, 100) for k in range(7)]
    segs = [_seg(1, 0, "ALDER WORKS CLASS OF", 20, 100)] + top \
        + [_seg(2, 1, "SHARES", 20, 110), _seg(30, 1, "6.30", 440, 110)]
    assert "ALDER WORKS CLASS OF\nSHARES" in _texts(segs)


@pytest.mark.parametrize("left,joined", [("EMAIL", False), ("03/04/2031", True)])
def test_a_second_column_of_labels_is_not_a_wrapped_record(left, joined):
    segs = [_seg(1, 0, left, 20, 100), _seg(2, 0, "SERVICE", 150, 100), _seg(3, 1, "PHONE", 150, 111)]
    got = [s["text"] for s in AP._wrapped_cells(segs)]
    assert ("SERVICE\nPHONE" in got) is joined


def test_two_names_over_a_street_are_lines_of_an_address():
    body = [_seg(9 + k, 9 + k, "words", 40, 300 + 20 * k, 8.0) for k in range(6)]
    two = [_seg(1, 0, "ALDER DOOR WORKS", 40, 100, 12.0), _seg(2, 1, "OPEN ALL YEAR", 40, 114, 12.0)]
    street = _seg(3, 2, "77 Invented Road", 40, 128, 12.0)
    assert "ALDER DOOR WORKS" in _texts(two + [street] + body)
    two = [_seg(1, 0, "ALDER DOOR WORKS", 40, 100, 12.0), _seg(2, 1, "OPEN ALL YEAR", 40, 114, 12.0)]
    assert "ALDER DOOR WORKS\nOPEN ALL YEAR" in _texts(two + body)


def test_a_figure_under_a_two_line_heading_is_no_street():
    body = [_seg(9 + k, 9 + k, "words", 400, 300 + 20 * k, 8.0) for k in range(6)]
    segs = [_seg(1, 0, "Closing", 40, 100, bold=True), _seg(2, 1, "Worth", 40, 111, bold=True),
            _seg(3, 2, "6,611.00", 40, 122, bold=True)]
    assert "Closing\nWorth" in _texts(segs + body)


def test_lines_that_share_a_word_are_a_list_not_a_title():
    body = [_seg(9 + k, 9 + k, "words", 40, 300 + 20 * k, 8.0) for k in range(6)]
    names = ["Order Number", "Parcel Number", "Start Date"]
    segs = [_seg(k, k, n, 40, 100 + 12 * k, 10.0, bold=True) for k, n in enumerate(names)]
    assert set(names) <= set(_texts(segs + body))


def test_a_pitch_right_on_the_limit_does_not_cut_a_sentence():
    segs = [_seg(1, 0, "This page shows the use", 40, 100), _seg(2, 1, "of each month and the", 40, 113.2, line_y=112.9),
            _seg(3, 2, "year before it", 40, 126.2)]
    assert _texts(segs) == ["This page shows the use\nof each month and the\nyear before it"]


# -- a bold label close to its value ---------------------------------------------

def _line(bold_n, gap, texts=("Made", "On", "Jan", "2,", "2031"), **kw):
    ws, at = [], 40.0
    for k, t in enumerate(texts):
        w = _w(k, t, at, 100, bold=k < bold_n, **kw)
        ws.append(w)
        at = w["x1"] + (gap if k == bold_n - 1 else 3.0)
    return [(" ".join(w["text"] for w in ws_), role) for ws_, role in S.split_pairs(ws)]


def test_a_bold_label_and_its_value_are_two_cells():
    assert _line(2, 8.0) == [("Made On", "label"), ("Jan 2, 2031", "value")]


def test_a_box_letter_stays_with_its_label():
    assert _line(1, 8.0, ("b", "Employer", "number")) == [("b Employer number", "text")]


def test_no_cut_without_the_gap_or_the_weight_and_a_scan_takes_the_digital_branch():
    whole = [("Made On Jan 2, 2031", "text")]
    assert _line(2, 3.0) == whole
    assert _line(0, 8.0) == whole
    assert _line(5, 3.0) == whole
    # T22 step 4: the OCR exit of the bold/label pair was deleted; a scan
    # whose reader states the weight is cut exactly like the digital line.
    assert _line(2, 8.0, origin="ocr") == _line(2, 8.0)


# -- I25 -----------------------------------------------------------------------------

def _i25(rows, merge=None):
    words, lines, i = [], [], 0
    for k, (no, name, fig) in enumerate((("01", NAMES[0], "40.00"), ("02", NAMES[1], "125.50"),
                                         ("03", NAMES[2], "9.75"))):
        ln = []
        for t, x in ((no, 20), (name, 150), (fig, 300)):
            for w in _seg(i, k, t, x, 100 + 12 * k)["words"]:
                ln.append(w)
            i += 1
        words += ln
        lines.append(ln)
    wb = openpyxl.Workbook()
    for r, row in enumerate(rows, 1):
        for c, v in enumerate(row, 1):
            cell = wb.active.cell(r, c, v)
            if isinstance(v, float):
                cell.number_format = "0.00"
    if merge:
        wb.active.merge_cells(merge)
    return FI.measure([_page(words, lines)], wb, kind="as_printed")["I25"]["breaches"]


def test_i25_one_cell_with_the_names_of_three_rows():
    assert _i25([["01", "\n".join(NAMES), 40.0], ["02", None, 125.5], ["03", None, 9.75]], "B1:B3") == 1
    assert _i25([["01", NAMES[0], 40.0], ["02", NAMES[1], 125.5], ["03", NAMES[2], 9.75]]) == 0


def test_i25_a_wrapped_text_is_no_breach():
    page = _page([], [_seg(1, 0, "Total cost over the", 40, 100)["words"] + _seg(2, 0, "310.00", 300, 100)["words"],
                      _seg(3, 1, "first year of use", 40, 111)["words"]])
    page["words"] = _seg(1, 0, "Total cost over the", 40, 100)["words"] + _seg(2, 0, "310.00", 300, 100)["words"] \
        + _seg(3, 1, "first year of use", 40, 111)["words"]
    wb = openpyxl.Workbook()
    wb.active["A1"], wb.active["B1"] = "Total cost over the\nfirst year of use", 310.0
    assert FI.measure([page], wb, kind="as_printed")["I25"]["breaches"] == 0
