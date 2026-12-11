r"""RUN T21 P1 (finding of run 15): pages whose text layer holds two DIFFERENT
texts on one place. A page prints one of them; the other is covered or clipped
(an older version of the page left under the new one). Counts the word pairs
that overlap by half of the smaller box or more, per page.

    python tools\t21_overprint.py --index-dir docs\t21_check\dev6 [--min 3]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fidelity_check as F  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--index-dir", required=True)
ap.add_argument("--min", type=int, default=3)
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
F.boot()
docs = set()
for name, srcs, _wbs in F.dev_items(index_dir=a.index_dir):
    for p in F.pages_of(Path(srcs[0])):
        ws = sorted((w for w in p.get("words") or [] if str(w.get("text") or "").strip()
                     and w.get("origin") != "widget"), key=lambda w: w["x0"])
        hits, words = [], set()
        for i, u in enumerate(ws):
            for v in ws[i + 1:]:
                if v["x0"] >= u["x1"]:
                    break
                ox = min(u["x1"], v["x1"]) - v["x0"]
                oy = min(u["bottom"], v["bottom"]) - max(u["top"], v["top"])
                small = min((w["x1"] - w["x0"]) * (w["bottom"] - w["top"]) for w in (u, v))
                if oy > 0 and small > 0 and ox * oy >= 0.5 * small and u["text"] != v["text"]:
                    hits.append(f"{u['text'][:14]}/{v['text'][:14]}")
                    words.update((id(u), id(v)))
        if len(hits) >= a.min:
            docs.add(name)
            print(f"{name[:38]:38} p{p['page']} {'ocr ' if p.get('ocr') else 'text'} "
                  f"{len(words):4} of {len(ws):4} words: {', '.join(hits[:4])}")
print(len(docs), "documents")
