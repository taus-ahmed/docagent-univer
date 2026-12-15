"""RUN T22 step 5: a scan's ruled lines reach layout in the DIGITAL schema.

The reader (`scan_lines.find`) measures each ruled line on the page image;
`perception._read_by_ocr` hands them over as `rules` ([x0, x1, y, thickness])
and `strokes` ({"h": [[x0, x1, y, width, colour]], "v": [[y0, y1, x, width,
colour]], "outlines": []}), exactly the keys a text page carries, so the
layout code that draws borders and rules from them (As Printed
`_stroke_borders`, Organized `_rules_to_cells`) runs on both. Synthetic
images and words only; no document."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "backend", ROOT / "backend" / "engine"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import pytest
from PIL import Image, ImageDraw

import perception as P
import scan_lines as SL


def _page_image(px_w=1000, px_h=1000):
    img = Image.new("L", (px_w, px_h), 255)
    d = ImageDraw.Draw(img)
    d.rectangle([100, 300, 899, 300], fill=0)            # a 1 px rule
    d.rectangle([100, 600, 899, 603], fill=0)            # a 4 px rule
    d.rectangle([500, 100, 501, 899], fill=0)            # a 2 px vertical
    return img


def test_the_reader_measures_each_line_thickness():
    got = SL.find(_page_image(), 500.0, 500.0)           # 0.5 pt per pixel
    assert len(got["h"]) == 2 and len(got["v"]) == 1
    assert len(got["hw"]) == len(got["h"]) and len(got["vw"]) == len(got["v"])
    th = sorted(got["hw"])
    assert th[0] == pytest.approx(0.5, abs=0.01)         # 1 px
    assert th[1] == pytest.approx(2.0, abs=0.01)         # 4 px
    assert got["vw"][0] == pytest.approx(1.0, abs=0.01)  # 2 px
    # the edges keep their 3-number form (page_model, side_zone read them)
    assert all(len(e) == 3 for e in got["h"] + got["v"])


def _ocr_entry(monkeypatch, edges):
    def fake_ocr_words(path, n, width, height):
        return [], {"_edges": edges, "trust": 1.0}
    monkeypatch.setattr(P, "ocr_words", fake_ocr_words)
    monkeypatch.setattr(P, "SCAN_STROKES", True)
    entry = {"page": 1, "width": 500.0, "height": 500.0, "words": [], "needs_ocr": True}
    P._read_by_ocr(entry, "unused.pdf")
    return entry


def test_a_scan_page_carries_rules_and_strokes_like_a_text_page(monkeypatch):
    edges = {"h": [[50.0, 450.0, 150.0], [50.0, 450.0, 300.0]], "v": [[50.0, 450.0, 250.0]],
             "hw": [0.5, 2.0], "vw": [1.0], "filled": []}
    entry = _ocr_entry(monkeypatch, edges)
    # the old reader handed over edges and boxes only: no rules, no strokes
    assert entry["rules"] == [[50.0, 450.0, 149.8, 0.5], [50.0, 450.0, 299.0, 2.0]]
    st = entry["strokes"]
    assert st["h"] == [[50.0, 450.0, 150.0, 0.5, None], [50.0, 450.0, 300.0, 2.0, None]]
    assert st["v"] == [[50.0, 450.0, 250.0, 1.0, None]]
    assert st["outlines"] == []
    # the edges (cells, side zones) are unchanged
    assert entry["edges"] == {"h": edges["h"], "v": edges["v"]}


def test_an_unmeasured_line_gets_the_thinnest_printed_rule(monkeypatch):
    # a reading stored before the reader measured thickness
    entry = _ocr_entry(monkeypatch, {"h": [[10.0, 200.0, 40.0]], "v": []})
    assert entry["rules"][0][3] == P.SCAN_RULE_PT
    assert entry["strokes"]["h"][0][3] == P.SCAN_RULE_PT


def test_a_page_with_no_lines_has_empty_rules(monkeypatch):
    entry = _ocr_entry(monkeypatch, {"h": [], "v": []})
    assert entry["rules"] == [] and entry["strokes"] == {"h": [], "v": [], "outlines": []}


def test_the_as_printed_border_code_sees_a_scan_page_as_drawn(monkeypatch):
    import as_printed as AP
    edges = {"h": [[50.0, 450.0, 150.0]], "v": [], "hw": [0.5], "vw": []}
    entry = _ocr_entry(monkeypatch, edges)
    assert AP._drawn(entry)
