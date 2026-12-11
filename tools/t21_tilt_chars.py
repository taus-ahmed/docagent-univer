r"""RUN T21 P1 (E7): glyphs of a page after tilted blocks are turned straight,
with the gap to the glyph before, from the first place TEXT is drawn.

    python tools\t21_tilt_chars.py SOURCE.pdf PAGE TEXT [--n 30]
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fidelity_check as F  # noqa: E402

F.boot()
import pdfplumber  # noqa: E402

import tilted_text as T  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
with pdfplumber.open(sys.argv[1]) as pdf:
    pg = pdf.pages[int(sys.argv[2]) - 1]
    raw, cs = pg.chars, T.straighten(pg).chars
    at = "".join(str(c["text"])[:1] for c in cs).find(sys.argv[3])
    for k in range(at, at + 26):
        c, r, p = cs[k], raw[k], cs[k - 1]
        print(repr(c["text"]), "gap", round(c["x0"] - p["x1"], 2),
              [round(c[a], 2) for a in ("x0", "x1", "top", "bottom", "size", "adv")],
              "raw", [round(r[a], 2) for a in ("x0", "x1", "top", "bottom", "size", "y0")],
              [round(v, 3) for v in r["matrix"]])
