"""RUN T21 Phase 4: the pictures of 100 x 36 pt and more on the pages of a PDF
that have a text layer: box, share of the page, words of the layer on them.

    backend\.venv\Scripts\python.exe tools\t21_picture_areas.py NAME [NAME ...]   (part of a DEV path)"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import fidelity_check as F  # noqa: E402

F.boot()
import pdfplumber  # noqa: E402
import picture_text as T  # noqa: E402

T.LEAST, T.MOST, T.GROUND = 0, 9, 10 ** 6
for rel in json.loads((ROOT / "docs/t20_check/split.json").read_text(encoding="utf-8"))["dev"]:
    rel = rel if isinstance(rel, str) else rel.get("rel") or rel.get("path")
    if not rel.lower().endswith(".pdf") or not any(n in rel for n in sys.argv[1:]):
        continue
    with pdfplumber.open(ROOT / rel) as pdf:
        for i, pg in enumerate(pdf.pages[:10]):
            ws = pg.extract_words()
            for b in T.areas(pg, ws):
                on = [w for w in ws if T._in(w, b)]
                cover = sum((w["x1"] - w["x0"]) * (w["bottom"] - w["top"]) for w in on) / ((b[2] - b[0]) * (b[3] - b[1]))
                print(Path(rel).stem[:30], "p", i + 1, [round(v) for v in b],
                      "share", round((b[2] - b[0]) * (b[3] - b[1]) / float(pg.width * pg.height), 2),
                      "words on it", len(on), "of", len(ws), "ink share", round(cover, 3))
