"""RUN T7 Stage 5: template slots read from page geometry (engine/
geometry_fill.py) on synthetic pages that do not come from the corpus: a
label and its value, a value under its heading in a totals row, and side-by-
side tables under the same headings told apart by their own titles."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tests.harness import bootstrap as bs  # noqa: E402

bs.bootstrap()

import geometry_fill as GF  # noqa: E402
import perception as P  # noqa: E402
from tests import t7_pdf  # noqa: E402


def _page(tmp_path, **kw):
    return P.read_document(t7_pdf.make(tmp_path / "g.pdf", [kw]))["pages"][0]


def _t(x, y, text, size=9):
    return {"x": x, "y": y, "text": text, "size": size}


@pytest.mark.parametrize("label,value", [("Pay Rate:", "$2,032.15 Monthly"),
                                         ("Policy No:", "PX-55-1234"),
                                         ("Due Date:", "04/15/2031")])
def test_a_label_takes_the_value_after_it_in_its_box(tmp_path, label, value):
    p = _page(tmp_path, items=[_t(60, 700, label), _t(140, 700, value), _t(330, 700, "Other:"),
                               _t(380, 700, "Not mine")],
              strokes=[(50, 690, 270, 24), (320, 690, 200, 24)])
    got = GF.field(p, label)
    assert got["value"] == value


@pytest.mark.parametrize("label", ["Pay Group:", "Department:", "Location:"])
def test_a_printed_label_with_nothing_after_it_is_blank(tmp_path, label):
    p = _page(tmp_path, items=[_t(60, 700, label), _t(330, 700, "Business Unit:"),
                               _t(400, 700, "SLC01")],
              strokes=[(50, 690, 270, 24), (320, 690, 200, 24)])
    assert GF.field(p, label) == {"value": None, "word_ids": []}
    assert GF.field(p, "Not printed at all:") is None


@pytest.mark.parametrize("heads,want", [
    (["TOTAL GROSS", "TOTAL TAXES", "NET PAY"], {"TOTAL TAXES": "421.03"}),
    (["Gross", "Withheld", "Net"], {"Net": "900.00"}),
    (["Amount Due", "Paid", "Balance"], {"Amount Due": "1,250.00"}),
    (["Amount Due", "Paid", "Balance"], {"Paid": "421.03"}),
])
def test_a_matrix_value_is_under_its_heading_on_its_row(tmp_path, heads, want):
    xs = [120, 260, 400]
    vals = {0: ["1,250.00", "421.03", "900.00"]}
    items = [_t(x, 700, h) for x, h in zip(xs, heads)]
    items += [_t(40, 686, "Current")] + [_t(x, 686, v) for x, v in zip(xs, vals[0])]
    p = _page(tmp_path, items=items)
    (h, v), = want.items()
    others = [x for x in heads if x != h]
    assert GF.matrix(p, "Current", h, others)["value"] == v


@pytest.mark.parametrize("titles", [("TAXES", "DEDUCTIONS"), ("BEFORE-TAX", "AFTER-TAX"),
                                    ("EARNED", "WITHHELD")])
def test_side_by_side_tables_are_told_apart_by_their_titles(tmp_path, titles):
    left, right = titles
    items = [_t(80, 740, left), _t(340, 740, right)]
    for x0 in (50, 310):
        items += [_t(x0 + 5, 720, "Description"), _t(x0 + 150, 720, "Current"),
                  _t(x0 + 200, 720, "YTD")]
    items += [_t(55, 706, "Federal Tax"), _t(205, 706, "10.00"), _t(255, 706, "50.00"),
              _t(315, 706, "Health Plan"), _t(465, 706, "7.00"), _t(515, 706, "35.00")]
    lines = [(50, 750, 560, 750), (50, 730, 560, 730), (50, 680, 560, 680),
             (50, 750, 50, 680), (305, 750, 305, 680), (560, 750, 560, 680)]
    p = _page(tmp_path, items=items, lines=lines)
    heads = ["Description", "Current", "YTD"]
    r_right = GF.band(p, heads, 0, title=right)
    r_left = GF.band(p, heads, 0, title=left)
    assert r_left and r_left[0]["values"]["Description"] == "Federal Tax"
    assert r_right and r_right[0]["values"]["Description"] == "Health Plan"
    assert r_right[0]["values"]["Current"] == "7.00"
    assert GF.band(p, heads, 0, title="NOT PRINTED") is None
