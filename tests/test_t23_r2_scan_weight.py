"""RUN T23 R2: line WEIGHT on a scan.

Two reader faults made thin printed rules read medium/thick on scans
(T22 run 11): (1) a line's thickness was the number of pixel rows its whole
length spans, so a line tilted on the image (perspective, paper not flat)
measured as thick as its slope made it; (2) the page's median line was
anchored to the thinnest rule, so a page of hairlines and ordinary rules made
the ordinary ones 3-4x the anchor. Synthetic images and edges only."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "backend", ROOT / "backend" / "engine"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import pytest
from PIL import Image, ImageDraw

import as_printed as AP
import perception as P
import scan_lines as SL


def test_a_tilted_line_measures_its_ink_not_its_span():
    img = Image.new("L", (1000, 400), 255)
    d = ImageDraw.Draw(img)
    # a 2 px rule drifting 6 rows down over 800 columns (a slight tilt)
    for k in range(800):
        y = 100 + (6 * k) // 800
        d.rectangle([100 + k, y, 100 + k, y + 1], fill=0)
    got = SL.find(img, 1000.0, 400.0)                     # 1 pt per pixel
    assert len(got["h"]) == 1
    # old reader: the 8 rows the tilted line spans -> 8 pt, a "thick" rule
    assert got["hw"][0] == pytest.approx(2.0, abs=0.01)
    assert got["px"] == pytest.approx(1.0)


def _weights(monkeypatch, hw, px):
    monkeypatch.setattr(P, "SCAN_WEIGHT_FLOOR", True)
    edges = {"h": [[10.0, 400.0, 20.0 + 30 * i] for i in range(len(hw))], "v": [],
             "hw": hw, "vw": [], "px": px}
    _rules, st = P.scan_strokes(edges)
    return [h[3] for h in st["h"]]


def test_hairlines_and_ordinary_rules_both_stay_thin(monkeypatch):
    # a page printing 0.2 pt hairlines and 0.7 pt rules, read at 0.3 pt/px:
    # hairlines 1 px, rules 3-4 px (ink spread + an edge on a pixel boundary)
    hw = [0.3] * 5 + [0.9, 1.2, 1.2]
    ws = _weights(monkeypatch, hw, 0.3)
    assert all(AP._weight(w) == "thin" for w in ws)
    # the median anchor (T22 run 11) made the 4 px rules medium
    monkeypatch.setattr(P, "SCAN_WEIGHT_FLOOR", False)
    old = [h[3] for h in P.scan_strokes({"h": [[0, 1, 1]] * 8, "v": [], "hw": hw, "vw": []})[1]["h"]]
    assert any(AP._weight(w) != "thin" for w in old)


def test_a_heavy_rule_still_reads_heavy(monkeypatch):
    # a 2.5 pt rule on the same page: 0.3 pt floor + 2.5 pt + one pixel
    ws = _weights(monkeypatch, [0.3, 0.3, 0.3 + 2.5 + 0.3], 0.3)
    assert AP._weight(ws[2]) == "thick"
    assert AP._weight(ws[0]) == "thin"


def test_the_pixel_is_recovered_from_an_older_reading():
    # a stored reading without "px": widths are whole pixels of 0.34 pt
    edges = {"hw": [0.34, 0.34, 1.02, 1.36], "vw": [0.68]}
    assert P._scan_pixel_pt(edges) == pytest.approx(0.34, abs=0.001)
