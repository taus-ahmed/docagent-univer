"""RUN T21 phase 7B, gate honesty on the I5 tail: checker corrections, each by
a stated property, with the TRUE faults kept as tests so the corrected checker
still catches them.

C24: a printed line crossing two side-by-side PANELS (a sheet gutter column
     and a page white gap between them) is two lines for Organized's I5.
C25: a text a grouped line prints more than once, every print at one height,
     is at that height (two small printed lines 3.6 pt apart in one group)."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tests.test_fidelity_invariants import _boot  # noqa: E402

_boot()
import openpyxl  # noqa: E402

import fidelity_invariants as FI  # noqa: E402


def _w(t, x, top, h=9.0):
    return {"text": t, "x0": x, "x1": x + 6 * len(t), "top": top, "bottom": top + h}


def _i5(words, rows, kind="as_printed"):
    pages = [{"page": 1, "words": words, "width": 612, "height": 792}]
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Doc"
    for r, vals in enumerate(rows, 1):
        for k, v in enumerate(vals, 1):
            if v is not None:
                ws.cell(r, k, v)
    return FI.measure(pages, wb, kind=kind)["I5"]["breaches"]


def _switch(name, value, fn):
    old = getattr(FI, name)
    setattr(FI, name, value)
    try:
        return fn()
    finally:
        setattr(FI, name, old)


# C24 ----------------------------------------------------------------------

def _panels():
    """Left panel: four label/figure lines; right panel: three, printed level
    with the left panel's first three; a wide white gap between them."""
    out = []
    for i in range(4):
        out += [_w(f"Left{i}", 40, 100 + 12 * i), _w(f"${i + 1}0", 200, 100 + 12 * i)]
    for i in range(3):
        out += [_w(f"Right{i}", 320, 100 + 12 * i), _w(f"${i + 5}5", 500, 100 + 12 * i)]
    return out


def _sheet(right_start, right):
    """Left panel in A:B rows 1-4, column C empty, right panel in D:E from
    `right_start` (each panel in its own top-to-bottom order)."""
    rows = [[f"Left{i}", f"${i + 1}0", None, None, None] for i in range(4)]
    while len(rows) < right_start - 1 + len(right):
        rows.append([None] * 5)
    for j, (a, b) in enumerate(right):
        rows[right_start - 1 + j][3:5] = [a, b]
    return rows


RIGHT = [(f"Right{i}", f"${i + 5}5") for i in range(3)]


def test_c24_two_panels_each_in_its_own_order_is_no_breach():
    sheet = _sheet(3, RIGHT)                         # the right panel starts 2 rows lower
    assert _i5(_panels(), sheet, "organized") == 0
    # without the correction the level lines were counted against each other
    assert _switch("PANEL_PARTS", False, lambda: _i5(_panels(), sheet, "organized")) >= 1


def test_c24_true_faults_inside_a_panel_and_a_lone_figure_stay_caught():
    # a figure two rows off its label INSIDE the left panel
    sheet = _sheet(3, RIGHT)
    sheet[0][1], sheet[2][1] = sheet[2][1], sheet[0][1]
    assert _i5(_panels(), sheet, "organized") >= 1
    # a lone FIGURE across the gutter (no label of its own there) stays tied to its line
    lone = [w for w in _panels() if not w["text"].startswith("Right")]
    sheet = _sheet(3, [(None, b) for _a, b in RIGHT])
    assert _i5(lone, sheet, "organized") >= 1


def test_c24_no_gutter_on_the_page_no_split():
    # a word printed across the gap within the band: one page block, not two panels
    words = _panels() + [_w("bridging-words-across-the-gap", 180, 136)]
    sheet = _sheet(3, RIGHT)
    assert _i5(words, sheet, "organized") >= 1


# C25 ----------------------------------------------------------------------

def _two_small_lines():
    """Two printed lines 3.6 pt apart, 7 pt tall: one grouped line. The upper
    prints `+Bought` and `0.0` twice (two panels of one form), the lower
    `Taken 3.6 -Taken`."""
    def w(t, x0, x1, top, bottom):
        return {"text": t, "x0": x0, "x1": x1, "top": top, "bottom": bottom}
    # the geometry of a real picture region read by OCR
    return [w("Taken", 80, 103, 451.0, 458.4), w("+Bought", 83, 107, 447.6, 454.6),
            w("3.6", 162, 170, 453.8, 458.4), w("0.0", 162, 169, 447.6, 452.2),
            w("-Taken", 176, 197, 450.7, 458.4), w("+Bought", 178, 201, 447.6, 454.6),
            w("0.0", 264, 272, 453.8, 458.4), w("0.0", 264, 271, 447.6, 452.2)]


def test_c25_the_grouped_line_is_two_lines():
    assert len(FI.page_lines(_two_small_lines(), bounded=True)) == 1


def test_c25_a_label_printed_twice_at_one_height_keeps_its_own_line():
    sheet = [["+Bought", "0", "+Bought", "0"], ["Taken", "3.6", "-Taken", "0"]]
    assert _i5(_two_small_lines(), sheet) == 0
    assert _switch("LEVEL_BOX", False, lambda: _i5(_two_small_lines(), sheet)) >= 1


def test_c25_true_fault_stays_caught():
    # the lower line's label written on the upper line's row
    sheet = [["+Bought", "0", "+Bought", "0", "-Taken"], ["Taken", "3.6", None, "0"]]
    assert _i5(_two_small_lines(), sheet) >= 1


def test_c25_a_print_inside_a_longer_word_has_no_box():
    ln = FI.page_lines([_w("Invoice#", 40, 100), _w("EMAIL", 300, 100), _w("INVOICE", 340, 100)])[0]
    assert FI.level_box(ln, "INVOICE") is None


def test_level_box_refuses_prints_at_two_heights():
    ln = FI.page_lines([_w("Total", 40, 100), _w("Total", 200, 106)], bounded=True)
    assert all(FI.level_box(l, "Total") is None for l in ln if l["compact"].count(FI.norm("Total")) == 2)
