r"""RUN T21 P1 (E6): the page picture around the text engine/hidden_text.py calls
hidden, its glyph boxes outlined, to look at: is it printed or not?

    python tools\t21_hidden_crop.py SOURCE.pdf PAGE OUT.png [--dpi 200] [--pad 25]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fidelity_check as F  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("source")
ap.add_argument("page", type=int)
ap.add_argument("out")
ap.add_argument("--dpi", type=int, default=200)
ap.add_argument("--pad", type=float, default=25)
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
F.boot()
import pdfplumber  # noqa: E402

import hidden_text as H  # noqa: E402

with pdfplumber.open(a.source) as pdf:
    pg = pdf.pages[a.page - 1]
    cs = [pg.chars[i] for i in H.hidden_chars(pg)]
    words = pg.filter(lambda o, k={id(c) for c in cs}: id(o) in k).extract_words()
    for w in words[:12]:
        print(w["text"][:60], [round(w[k], 1) for k in ("x0", "top", "x1", "bottom")])
    box = (max(pg.bbox[0], min(c["x0"] for c in cs) - a.pad), max(pg.bbox[1], min(c["top"] for c in cs) - a.pad),
           min(pg.bbox[2], max(c["x1"] for c in cs) + a.pad), min(pg.bbox[3], max(c["bottom"] for c in cs) + a.pad))
    im = pg.crop(box).to_image(resolution=a.dpi)
    im.draw_rects(words, fill=None, stroke="red")
    im.save(a.out)
