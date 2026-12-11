r"""RUN T21 P2: the pages whose drawn panels are found and then NOT used
(`structure_engine._place_with_panels` falls back to the page's own layout):
per panel the words its own reading leaves out, and how many of them the page's
own layout keeps (the words that would be lost).

    python tools\t21_band_refused.py --index-dir docs\t21_check\dev43 [--doc PREFIX]"""
from __future__ import annotations

import argparse
import contextlib
import copy
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
ap = argparse.ArgumentParser()
ap.add_argument("--index-dir", required=True)
ap.add_argument("--doc", default="")
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
ix = json.loads((Path(a.index_dir) / "index.json").read_text(encoding="utf-8"))
from tests.harness import bootstrap as bs  # noqa: E402
with contextlib.redirect_stdout(io.StringIO()):
    bs.bootstrap()
    import perception as P
    import structure_engine as S
    import structure_geometry as G
real, out = S._place_with_panels, []


def ids_out(pl, lines):
    ids = set()
    for e in pl["excluded"]:
        ids.update(e.get("word_ids") or [])
        ids.update([e["word_id"]] if e.get("word_id") else [])
        ids.update((lines.get(e.get("line_id")) or dict()).get("word_ids") or [])
    return ids


def spy(page, bands, order, prev_tables, prev_fb, known, strip, header_keys, plan):
    whole = S.place_page(page, plan, order, copy.deepcopy(prev_tables))
    kept_out = ids_out(whole, dict((ln["id"], ln) for ln in page["lines"]))
    by = dict((w["id"], w) for w in page["words"])
    got = real(page, bands, order, prev_tables, prev_fb, known, strip, header_keys, plan)
    used = sum(1 for c in got["cells"] if c.get("_panel"))
    say = []
    for bi, band in enumerate(sorted(bands, key=lambda b: min(p["top"] for p in b))):
        for pi, p in enumerate(band):
            sub = S._sub_page(page, [by[i] for i in p["word_ids"] if i in by], "b%dx%d" % (bi, pi),
                              keep_removed=False)
            g = S.place_page(sub, G.fallback_plan(sub, None, known_furniture=set()), order, [])
            x = ids_out(g, dict((ln["id"], ln) for ln in sub["lines"]))
            placed = set(i for c in g["cells"] for i in c.get("word_ids") or [])
            lost = [by[i]["text"] for i in p["word_ids"] if i in by and i not in placed and i not in kept_out]
            say.append("band %d panel %d%s: words %d left out %d lost %d %s" % (
                bi, pi, " gap" if p.get("_gap") else "", len(p["word_ids"]), len(x), len(lost),
                " ".join(lost)[:90]))
    out.append((page["page"], used, say))
    return got


S._place_with_panels = spy
for key, rel in sorted(ix.items()):
    if not key.startswith(a.doc) or not str(rel).lower().endswith(".pdf") or ("boa_" in key and not a.doc):
        continue
    if "scan" in key and not a.doc:
        continue
    src = Path(rel) if Path(rel).is_absolute() else ROOT / rel
    out.clear()
    with contextlib.redirect_stdout(io.StringIO()):
        S.layout_document(P.read_document(src))
    for n, used, say in out:
        if a.doc or not used:
            print(key[:44], "p%d cells from panels %d" % (n, used), flush=True)
            for s in say:
                print("    ", s, flush=True)
