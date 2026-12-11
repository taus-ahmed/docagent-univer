r"""RUN T21 P1: glyphs of the text layer that leave no ink on the rendered page
(white on white, the colour of their own ground): the page is drawn and each
glyph's box looked at.

    python tools\t21_unseen.py SOURCE.pdf PAGE [--show 25]
    python tools\t21_unseen.py --index-dir docs\t21_check\dev20      (counts, every digital page)
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import fidelity_check as F  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("source", nargs="?")
ap.add_argument("page", type=int, nargs="?", default=1)
ap.add_argument("--show", type=int, default=25)
ap.add_argument("--index-dir", default="")
ap.add_argument("--dpi", type=int, default=200)
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
F.boot()
import numpy as np  # noqa: E402
import pdfplumber  # noqa: E402

import hidden_text as H  # noqa: E402


def unseen(pg):
    """[(index, char, spread)]: every glyph whose box holds one flat colour."""
    im = np.asarray(pg.to_image(resolution=a.dpi).original.convert("RGB")).astype(int)
    k, out = a.dpi / 72, []
    hid = H.hidden_chars(pg)
    for i, c in enumerate(pg.chars):
        if not c["text"].strip() or i in hid:
            continue
        x0, x1 = int(c["x0"] * k), int(c["x1"] * k) + 1
        y0, y1 = int(c["top"] * k), int(c["bottom"] * k) + 1
        box = im[max(0, y0):y1, max(0, x0):x1]
        if box.size == 0:
            continue
        spread = int((box.max(axis=(0, 1)) - box.min(axis=(0, 1))).max())
        if spread < 24:
            out.append((i, c, spread))
    return out


if a.index_dir:
    ix = json.loads((Path(a.index_dir) / "index.json").read_text(encoding="utf-8"))
    for key, rel in sorted(ix.items()):
        src = Path(rel) if Path(rel).is_absolute() else ROOT / rel
        if src.suffix.lower() != ".pdf":
            continue
        with pdfplumber.open(src) as pdf:
            for pg in pdf.pages:
                if not pg.chars:
                    continue
                try:
                    u = unseen(pg)
                except Exception as e:      # noqa: BLE001 - one page, never the list
                    print(key, pg.page_number, type(e).__name__)
                    continue
                if u:
                    n = Counter(str(c.get("non_stroking_color")) for _i, c, _s in u)
                    print(f"{key[:40]:40} p{pg.page_number} {len(u):5} of {len(pg.chars):5} "
                          f"{''.join(c['text'] for _i, c, _s in u)[:50]!r} {dict(n.most_common(2))}")
else:
    with pdfplumber.open(a.source) as pdf:
        pg = pdf.pages[a.page - 1]
        u = unseen(pg)
        print(len(u), "of", len(pg.chars), "glyphs leave no ink")
        for i, c, s in u[:a.show]:
            print(i, repr(c["text"]), [round(c[q], 1) for q in ("x0", "x1", "top", "bottom", "size")],
                  c.get("non_stroking_color"), "spread", s)
