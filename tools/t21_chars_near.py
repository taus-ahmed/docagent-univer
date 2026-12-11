r"""RUN T21 P1: the glyphs of a page inside a box, in drawing order, with their
place and the hidden-text verdict.

    python tools\t21_chars_near.py SOURCE.pdf PAGE X0 TOP X1 BOTTOM
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fidelity_check as F  # noqa: E402

F.boot()
import pdfplumber  # noqa: E402

import hidden_text as H  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
src, n, x0, top, x1, bottom = sys.argv[1], int(sys.argv[2]), *map(float, sys.argv[3:7])
with pdfplumber.open(src) as pdf:
    pg = pdf.pages[n - 1]
    hid = H.hidden_chars(pg)
    k = 0
    for i, c in enumerate(pg.chars):
        if x0 <= c["x0"] <= x1 and top <= c["top"] <= bottom and k < 40:
            k += 1
            print(i, repr(c["text"]), [round(c[a], 2) for a in ("x0", "x1", "top", "bottom", "size")],
                  [round(v, 2) for v in c["matrix"]], hid.get(i, ""))
