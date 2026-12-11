"""RUN T21 P1 (E7): a block printed at a small tilt is read straight.

A statement drawn turned by a few degrees on an upright page came out with
labels and figures of different lines run together. Synthetic page, invented
values: the tilted block must read exactly like the same block set straight,
and text that is not such a block must not be touched.
"""
from __future__ import annotations

import math

import pytest

from tests.harness import bootstrap as bs
from tests.test_t12_as_printed import make_pdf

ROWS = [("Previous Balance", "482.40"), ("Payment Received", "350.15"), ("Purchases", "1,258.60"),
        ("Fees Charged", "12.25"), ("Interest Charged", "2.15"), ("New Balance", "1,405.25")]


@pytest.fixture(autouse=True)
def _boot():
    bs.bootstrap()


def _block(angle, rows=ROWS):
    """The rows 14 pt apart, labels at 0 and figures at 260, turned by `angle`
    about (200, 500)."""
    t = math.radians(angle)
    c, s = math.cos(t), math.sin(t)
    out = []
    for i, pair in enumerate(rows):
        for dx, text in zip((0, 260), pair):
            x, y = dx, -14 * i
            out.append(("raw", f"BT /FR 9 Tf {c:.6f} {s:.6f} {-s:.6f} {c:.6f} "
                               f"{200 + x * c - y * s:.3f} {500 + x * s + y * c:.3f} Tm ({text}) Tj ET"))
    return out


def _lines(tmp_path, items):
    import perception as P
    page = P.read_document(make_pdf(tmp_path / "p.pdf", items), ocr=False)["pages"][0]
    by = {w["id"]: w["text"] for w in page["words"]}
    return page, [" ".join(by[i] for i in ln["word_ids"]) for ln in page["lines"]]


@pytest.mark.parametrize("angle", [-8, -4, -1, 1, 4, 8])
def test_a_tilted_block_reads_like_the_straight_one(tmp_path, angle):
    side = ("t", 40, 470, 26, "Your bill", "B")
    page, lines = _lines(tmp_path, [side] + _block(angle))
    for label, figure in ROWS:
        assert f"{label} {figure}" in lines, lines
    assert "Your bill" in lines
    sizes = {w["size"] for w in page["words"] if w.get("turned")}
    assert max(sizes) - min(sizes) < 0.1


def test_both_downloads_put_each_figure_on_its_labels_row(tmp_path):
    import as_printed as AP
    import perception as P
    import structure_engine as S
    perc = P.read_document(make_pdf(tmp_path / "p.pdf", [("t", 40, 760, 12, "Statement", "B")] + _block(-4)),
                           ocr=False)
    printed = [c for b in AP.build(perc)["sheets"][0]["blocks"] for c in b["cells"]]
    for cells in (printed, S.layout_document(perc)["pages"][0]):
        row = {str(c.get("text") or c.get("value")): c["row"] for c in cells}
        for label, figure in ROWS:
            assert row[label] == row[figure]


@pytest.mark.parametrize("angle,rows", [(0, ROWS), (4, ROWS[:2]), (45, ROWS), (90, ROWS)])
def test_anything_else_is_the_same_page_object(tmp_path, angle, rows):
    """Straight text, a slanted line or two (a stamp), a diagonal, a quarter
    turn: not a tilted block, so nothing about the page can change."""
    import pdfplumber

    import tilted_text
    pdf = make_pdf(tmp_path / "p.pdf", [("t", 40, 760, 12, "Statement", "B")] + _block(angle, rows))
    with pdfplumber.open(str(pdf)) as d:
        assert tilted_text.straighten(d.pages[0]) is d.pages[0]
