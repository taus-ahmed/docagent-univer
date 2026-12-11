r"""RUN T21: render one page of a document to a PNG, to look at it.

    python tools\t21_render.py SOURCE.pdf PAGE OUT.png [--dpi 80]
"""
import argparse

import pdfplumber

ap = argparse.ArgumentParser()
ap.add_argument("source")
ap.add_argument("page", type=int)
ap.add_argument("out")
ap.add_argument("--dpi", type=int, default=80)
a = ap.parse_args()
with pdfplumber.open(a.source) as pdf:
    pdf.pages[a.page - 1].to_image(resolution=a.dpi).original.save(a.out)
print("wrote", a.out)
