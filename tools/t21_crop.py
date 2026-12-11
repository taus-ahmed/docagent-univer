r"""RUN T21: a part of a page, drawn large, to look at.

    python tools\t21_crop.py SOURCE.pdf PAGE X0 TOP X1 BOTTOM OUT.png [--dpi 300]
"""
import argparse

import pdfplumber

ap = argparse.ArgumentParser()
ap.add_argument("source")
ap.add_argument("page", type=int)
ap.add_argument("box", type=float, nargs=4)
ap.add_argument("out")
ap.add_argument("--dpi", type=int, default=300)
a = ap.parse_args()
with pdfplumber.open(a.source) as pdf:
    im = pdf.pages[a.page - 1].to_image(resolution=a.dpi).original.convert("RGB")
    k = a.dpi / 72
    im = im.crop([int(v * k) for v in a.box])
    im.save(a.out)
    print("wrote", a.out, im.size, "commonest colours",
          sorted(im.getcolors(1 << 24), reverse=True)[:6])
