"""RUN T21 Phase 4 (picture pages): try, WITHOUT touching the engine files, a
heading word printed over the GAP between two headings of the line below
(`YTD` over `Hours | Earnings`) as a group heading over both, when no row's
word stands under it. Prints the Organized cells of the rows asked for,
before the column fold, with the rule on (or --off for the engine as is).

    backend\\.venv\\Scripts\\python.exe tools\\t21_group_try.py --index-dir DIR --doc KEY [--rows 1-60] [--off]
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
ap = argparse.ArgumentParser()
ap.add_argument("--index-dir", required=True)
ap.add_argument("--doc", required=True)
ap.add_argument("--rows", default="1-60")
ap.add_argument("--page", type=int, default=0)
ap.add_argument("--off", action="store_true")
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
lo, hi = (int(x) for x in a.rows.split("-"))
ix = json.loads((Path(a.index_dir) / "index.json").read_text(encoding="utf-8"))
rel = next(v for k, v in sorted(ix.items()) if k.startswith(a.doc))
src = Path(rel) if Path(rel).is_absolute() else ROOT / rel

from tests.harness import bootstrap as bs  # noqa: E402
with contextlib.redirect_stdout(io.StringIO()):
    bs.bootstrap()
import structure_engine as S  # noqa: E402
import structure_geometry as G  # noqa: E402
from app.services.excel_organized import structure_result  # noqa: E402

real_span = G.spanning_heads


def gap_heads(page, heads, cols, data_words=()):
    out, ids = real_span(page, heads, cols, data_words)
    if len(heads) < 2 or len(cols) < 3:
        return out, ids
    bsegs = sorted(G.segments(page, heads[-1]), key=lambda sg: min(w["x0"] for w in sg))
    bottom = [(min(w["x0"] for w in sg), max(w["x1"] for w in sg)) for sg in bsegs]
    data = [(w["x0"], w["x1"]) for ws in data_words or () for w in ws]
    found = []
    for h in heads[:-1]:
        for sg in G.segments(page, h):
            if any(w["id"] in ids for w in sg) or len(sg) > 3:
                continue
            a_, b_ = min(w["x0"] for w in sg), max(w["x1"] for w in sg)
            if any(x0 < b_ and a_ < x1 for x0, x1 in bottom):
                continue                       # over a heading: per column
            k = next((i for i in range(len(bottom) - 1)
                      if bottom[i][1] <= a_ and b_ <= bottom[i + 1][0]), None)
            if k is None or any(x0 < b_ and a_ < x1 for x0, x1 in data):
                continue                       # a column of its own: rows under it
            found.append((sg, k))
    print("COLS BEFORE", [(round(c["x0"]), round(c["x1"])) for c in cols])
    for sg, k in found:
        # a column the word alone made (no row's word, no bottom heading
        # in it) is no column: its width goes to its neighbours
        mid = (min(w["x0"] for w in sg) + max(w["x1"] for w in sg)) / 2
        for i, c in enumerate(cols):
            if c["x0"] <= mid <= c["x1"] and not any(
                    c["x0"] <= (x0 + x1) / 2 <= c["x1"] for x0, x1 in data + bottom) \
                    and 0 < i < len(cols) - 1:
                m = (c["x0"] + c["x1"]) / 2
                cols[i - 1]["x1"], cols[i + 1]["x0"] = m, m
                del cols[i]
                break
    print("COLS AFTER", [(round(c["x0"]), round(c["x1"])) for c in cols])
    if found:
        out, ids = real_span(page, heads, cols, data_words)
    for sg, k in found:
        # the two heading WORDS either side of the gap (a segment may run
        # two headings together)
        left = max(bsegs[k], key=lambda w: w["x1"])
        right = min(bsegs[k + 1], key=lambda w: w["x0"])
        cen = [(left["x0"] + left["x1"]) / 2, (right["x0"] + right["x1"]) / 2]
        span = [i for i, c in enumerate(cols) if any(c["x0"] <= x <= c["x1"] for x in cen)]
        if len(span) >= 2:
            out.append({"text": " ".join(w["text"] for w in sg),
                        "word_ids": [w["id"] for w in sg], "cols": [span[0], span[-1]]})
            ids.update(w["id"] for w in sg)
            print("GAP HEAD", " ".join(w["text"] for w in sg), span)
    return out, ids


if not a.off:
    G.spanning_heads = gap_heads
real = S._fold_columns


def show(out, perc=None):
    for pi, page in enumerate(out["pages"]):
        if a.page and pi + 1 != a.page:
            continue
        for c in sorted(page, key=lambda c: (c["row"], c["col"])):
            if lo <= c["row"] + 1 <= hi:
                print(f"p{pi + 1} r{c['row'] + 1} c{c['col'] + 1}+{c.get('colspan', 1)} {c.get('role')}"
                      f" {str(c.get('value'))[:40]!r}")
    return real(out, perc)


S._fold_columns = show
structure_result([(src.name, None, str(src))], renderer="regular")
