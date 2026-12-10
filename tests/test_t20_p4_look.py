"""RUN T20 Phase 4 (finding G2): how a page sheet looks. The font is
written in the page's own printed size (half-point steps, always within
25%), bold / italic / colour follow the page's font flags in Organized as
in As Printed, and a line drawn in an annotation's colour is not copied as
a border. Properties, never a document: the real-document test runs the
checker's I6 over the ratchet documents."""
from __future__ import annotations

import sys
from pathlib import Path

import openpyxl
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tests.harness import bootstrap as bs  # noqa: E402

bs.bootstrap()

import as_printed as AP  # noqa: E402
import organized_layout as OL  # noqa: E402


@pytest.mark.parametrize("size,pt", [(7.0, 7.0), (8.47, 8.5), (5.2, 5.0), (15.9, 16.0),
                                     (26.0, 26.0), (0.3, 1.0)])
def test_printed_size_is_kept_within_a_quarter(size, pt):
    assert OL.printed_pt(size) == pt
    assert abs(OL.printed_pt(size) - size) <= 0.25 * size or size < 1


@pytest.mark.parametrize("bad", [None, 0, -3, "x", float("nan")])
def test_no_size_read_means_no_printed_size(bad):
    assert OL.printed_pt(bad) is None


def test_font_follows_pt_else_the_old_relative_size():
    assert OL.font_pt({"pt": 6.5, "size": 11}) == 6.5
    assert OL.font_pt({"size": 9}) == 9          # an old layout: unchanged
    assert OL.font_pt({"size": 5}) == 8          # old rule kept for it (never under 8)
    assert OL.font_pt({}) == 11


def test_a_line_in_the_annotation_colour_is_not_a_border():
    page = {"words": [{"text": "Note", "markup": True, "color": (0.9, 0.1, 0.1)},
                      {"text": "Total", "color": (0, 0, 0)}]}
    inks = AP._markup_inks(page)
    assert AP._is_markup_stroke("E61A1A", inks)          # the callout's box
    assert not AP._is_markup_stroke("000000", inks)      # the page's own rule
    assert not AP._is_markup_stroke("1A33E6", inks)      # a blue line of the page
    assert not AP._is_markup_stroke("E61A1A", [])        # no markup on the page


def test_organized_writer_uses_the_page_flags():
    from app.services import excel_organized as EO
    wb = openpyxl.Workbook()
    ws = wb.active
    cells = [{"row": 0, "col": 0, "value": "Total", "bold": True, "page_bold": False,
              "size": 11, "pt": 7.0, "font_color": "C00000"},
             {"row": 0, "col": 1, "value": 12.5, "size": 11}]
    EO.render_regular(ws, {"sheets": [{"blocks": [{"cells": cells}]}]})
    a, b = ws["A1"], ws["B1"]
    assert (a.font.b, a.font.sz) == (False, 7.0)
    assert a.font.color is not None and a.font.color.rgb.endswith("C00000")
    assert b.font.sz == 11                              # no reading: the old rule


@pytest.fixture(scope="module")
def measured():
    from tests.test_fidelity_invariants import SUBSET, measure_subset
    if not all((ROOT / r).exists() for r in SUBSET):
        pytest.skip("ratchet documents not on disk")
    return measure_subset()


#: RUN T20 P4: what is left on the 4 documents (was 316 before P4): bold on
#: a text the page prints several times in different weights ("Total Energy
#: Charges" bold in one place, plain in another) - the checker matches the
#: first printed occurrence, not the cell's own. Never raise this.
I6_LEFT = 8


def test_no_style_breach_on_real_documents(measured):
    bad = {(doc, kind): row[kind]["I6"] for doc, row in measured.items()
           for kind in ("organized", "as_printed") if row[kind].get("I6")}
    assert sum(bad.values()) <= I6_LEFT, bad
