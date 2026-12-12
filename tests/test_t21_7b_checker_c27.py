"""RUN T21 7B (run 98), checker correction C27, a refinement of C24.

C24 splits ONE printed line crossing two side-by-side panels into one line per
panel. It refused the whole split when (a) ANY empty sheet column between the
line's cells failed the gutter test - also an empty column INSIDE one panel
(a marker printed between two headings) - and (b) the gutter was measured
from this one line's last word, so a figure of the same panel ending 2 pt
further right on a line nearby "entered" a 90 pt white gap. C27: a cut that
is no gutter joins its two sides; the gutter is any white strip (one text
height or more) between the left group's last cell and the right group that
no word of the band covers. True faults stay caught (tests below)."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from test_t21_7b_checker import _i5, _switch, _w  # noqa: E402


def _page(bridge=False):
    """left panel: headings `This` (x130) and `Year` (x200), a marker `8`
    between them on its own (taller) line, five label/figure lines whose
    right figures end 6 pt right of `Year`; right panel from x320, its lines
    level with the left panel's."""
    out = [_w("This", 130, 88), _w("Year", 200, 88), _w("8", 170, 87, h=16)]
    for i in range(5):     # the inner figures run on under the marker: no white strip there
        out += [_w(f"Label{i}", 40, 100 + 12 * i), _w(f"{i},10,000.00", 130, 100 + 12 * i),
                _w(f"{i}2.00", 200, 100 + 12 * i)]
    for i in range(6):
        out += [_w(f"Right{i}", 320, 88 + 12 * i), _w(f"${i + 5}5", 420, 88 + 12 * i)]
    if bridge:
        out.append(_w("a-phrase-printed-across-the-gutter", 180, 112))
    return out


def _sheet():
    """right panel rows 1-6 in G:H; left panel headings row 3 (B, D; the
    marker in E), its lines rows 4-8 in A, B, D (C empty)."""
    rows = [[None] * 8 for _ in range(8)]
    for i in range(6):
        rows[i][6:8] = [f"Right{i}", f"${i + 5}5"]
    rows[2][1], rows[2][3], rows[2][4] = "This", "Year", "8"
    for i in range(5):
        rows[3 + i][0:4] = [f"Label{i}", f"{i},10,000.00", None, f"{i}2.00"]
    return rows


def test_c27_a_gap_inside_a_panel_does_not_refuse_the_split():
    assert _i5(_page(), _sheet(), "organized") == 0
    assert _switch("C27_JOIN_CUTS", False, lambda: _i5(_page(), _sheet(), "organized")) >= 1


def test_c27_true_fault_inside_a_panel_stays_caught():
    rows = _sheet()
    rows[3][3], rows[6][3] = rows[6][3], rows[3][3]     # two figures three rows off their labels
    assert _i5(_page(), rows, "organized") >= 1


def test_c27_a_word_across_the_gutter_still_refuses():
    assert _i5(_page(bridge=True), _sheet(), "organized") >= 1


def test_c27_switch_ships_on():
    import fidelity_invariants as FI
    assert FI.C27_JOIN_CUTS is True
