r"""RUN T21 (N2): the text of every native page as the template download and
Download Excel read it (text_layer.read_page: the model's text and the word
list values are checked against), written to a file or compared with one.

    python tools\t21_model_text.py --index-dir docs\t21_check\dev23 --out A.json
    python tools\t21_model_text.py --diff A.json B.json
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fidelity_check as F  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--index-dir")
ap.add_argument("--out")
ap.add_argument("--diff", nargs=2)
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")


def compare(before, after):
    old, new = (json.loads(Path(p).read_text(encoding="utf-8")) for p in (before, after))
    assert set(old) == set(new), "not the same files"
    changed = sorted(f for f in old if old[f] != new[f])
    print(len(old), "files,", len(changed), "read differently")
    for f in changed:
        for n, (p, q) in enumerate(zip(old[f], new[f]), 1):
            for k in ("text", "words"):
                x, y = Counter(p[k].split()), Counter(q[k].split())
                gone, more = x - y, y - x
                if p[k] != q[k]:
                    print("  ", Path(f).name[:38], "p", n, k, "| gone", sum(gone.values()),
                          "new", sum(more.values()), "| gone:", " ".join(gone)[:80],
                          "| new:", " ".join(more)[:80])


def read(index_dir, out_path):
    F.boot()
    import pdfplumber
    import text_layer as TL
    from core.preprocessor import _all_widgets
    out, t, pages = dict(), time.time(), 0
    for f in sorted({str(src[0]) for _k, src, _wbs in F.dev_items(index_dir=index_dir)}):
        if not f.lower().endswith(".pdf"):
            continue
        ws, got = _all_widgets(Path(f)), []
        with pdfplumber.open(f) as pdf:
            for i, pg in enumerate(pdf.pages):
                text, lines, _r = TL.read_page(pg, ws.get(i) or [], stats=dict())
                got.append(dict(text=text, words=" ".join(str(w["text"]) for ln in lines for w in ln)))
                pages += 1
        out[f] = got
    Path(out_path).write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    print(len(out), "files,", pages, "pages,", round(time.time() - t), "s")


if a.diff:
    compare(*a.diff)
else:
    read(a.index_dir, a.out)
