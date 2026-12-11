r"""RUN T21 P2: a dash printed as its own word right before a figure, on every
DEV page: how far the words on its left and right stand (in text sizes).

    backend\.venv\Scripts\python.exe tools\t21_spaced_signs.py --index-dir docs\t21_check\dev37 --cache-dir docs\t21_check\cache24
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fidelity_check as F  # noqa: E402

DASH = ("-", "–", "—", "−")
FIGURE = re.compile(r"\(?[$€£]?[\d,]*\.?\d+%?\)?")

ap = argparse.ArgumentParser()
ap.add_argument("--index-dir", required=True)
ap.add_argument("--cache-dir", default=str(F.CACHE))
a = ap.parse_args()
F.CACHE = Path(a.cache_dir)
sys.stdout.reconfigure(encoding="utf-8")
F.boot()
for name, srcs, _w in F.dev_items(index_dir=a.index_dir):
    for p in F.pages_of(Path(srcs[0])):
        by = dict((w["id"], w) for w in p.get("words") or [])
        for ln in p.get("lines") or []:
            ws = sorted((by[i] for i in ln["word_ids"] if i in by), key=lambda w: w["x0"])
            for i, w in enumerate(ws[:-1]):
                n = ws[i + 1]
                if w["text"] not in DASH or not FIGURE.fullmatch(n["text"]):
                    continue
                size = float(n.get("size") or 10)
                left = (w["x0"] - ws[i - 1]["x1"]) / size if i else 99
                right = (n["x0"] - w["x1"]) / size
                print(name[:26], "p%d" % p["page"], "ocr" if p.get("ocr") else "", "left %.2f right %.2f" % (left, right),
                      "::", " ".join(x["text"] for x in ws[max(0, i - 4):i + 4]))
