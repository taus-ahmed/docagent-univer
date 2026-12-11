r"""RUN T21 P1 (E6): the text each page holds but does not show
(engine/hidden_text.py), per page: how many glyphs, why, and the first words.

    python tools\t21_hidden_list.py SOURCE.pdf [...]
    python tools\t21_hidden_list.py --index-dir docs\t21_check\dev7
"""
from __future__ import annotations

import argparse
import sys
import time
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fidelity_check as F  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("sources", nargs="*")
ap.add_argument("--index-dir")
ap.add_argument("--words", type=int, default=14)
ap.add_argument("--all", action="store_true", help="pages with nothing hidden too")
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
F.boot()
import pdfplumber  # noqa: E402

import hidden_text as H  # noqa: E402

srcs = list(a.sources)
if a.index_dir:
    srcs += sorted({str(s[0]) for _n, s, _w in F.dev_items(index_dir=a.index_dir)})
docs = pages = 0
spent = 0.0
for s in srcs:
    if Path(s).suffix.lower() != ".pdf":
        continue
    hit = False
    with pdfplumber.open(s) as pdf:
        for pg in pdf.pages:
            chars = pg.chars
            t = time.perf_counter()
            hid = H.hidden_chars(pg)
            spent += time.perf_counter() - t
            pages += 1
            if not hid and not a.all:
                continue
            hit = hit or bool(hid)
            gone = set(hid)
            view = pg.filter(lambda o, k={id(chars[i]) for i in gone}: id(o) in k)
            words = [w["text"] for w in view.extract_words()] if hid else []
            print(f"{Path(s).name[:40]:40} p{pg.page_number} {len(hid):5} of {len(chars):5} glyphs "
                  f"{dict(Counter(hid.values()))} {' '.join(words[:a.words])}")
    docs += hit
print(f"{docs} documents with hidden text, {pages} pages, {1000 * spent / max(1, pages):.0f} ms a page")
