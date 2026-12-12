r"""RUN T21 7B (run 109): render a crop of one page to a PNG so a report can
be classified by eye (PDF points, as the word boxes print them).

    python tools\t21_r109_crop.py SOURCE --page 1 --box x0,top,x1,bottom --out docs\t21_check\r109_crop.png [--scale 3]
"""
import argparse
import sys

import pdfplumber

sys.stdout.reconfigure(encoding="utf-8")
ap = argparse.ArgumentParser()
ap.add_argument("source")
ap.add_argument("--page", type=int, default=1)
ap.add_argument("--box", required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--scale", type=float, default=3.0)
a = ap.parse_args()
x0, t, x1, b = (float(q) for q in a.box.split(","))
with pdfplumber.open(a.source) as pdf:
    pg = pdf.pages[a.page - 1]
    im = pg.crop((max(0, x0), max(0, t), min(pg.width, x1), min(pg.height, b))).to_image(resolution=72 * a.scale)
    im.save(a.out)
print(a.out)
