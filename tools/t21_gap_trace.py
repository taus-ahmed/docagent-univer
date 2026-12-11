"""RUN T21 Phase 4: build ONE document (in this process) and print, for every
table where `structure_geometry.gap_heads` fires, the stacked heading's lines
as segments (text, x0-x1) and the group headings found with their two ends.

    backend\\.venv\\Scripts\\python.exe tools\\t21_gap_trace.py DOC_REL OUT_DIR [regular|as_printed]
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
import t20_dev_build as B  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
rel, out = sys.argv[1], Path(sys.argv[2])
rend = sys.argv[3] if len(sys.argv) > 3 else "regular"
out.mkdir(parents=True, exist_ok=True)
B._boot()
import structure_geometry as G  # noqa: E402

real = G.gap_heads


def seg_txt(sg):
    return (f'{" ".join(w["text"] for w in sg)!r} {min(w["x0"] for w in sg):.1f}-{max(w["x1"] for w in sg):.1f}'
            f' y{min(w["top"] for w in sg):.1f}-{max(w["bottom"] for w in sg):.1f}')


LOG: list = []


def emit(*a):
    LOG.append(" ".join(str(x) for x in a))


def traced(page, heads, data_words=(), taken=()):
    print = emit  # noqa: A001 - build_one silences stdout
    found = real(page, heads, data_words, taken)
    if found:
        print(f"--- page {page.get('page', '?')}: {len(heads)} heading lines")
        for i, h in enumerate(heads):
            print(f"  line {i}:", " | ".join(seg_txt(sg) for sg in G.segments(page, h)))
        for sg, (l, r) in found:
            print(f"  GROUP {seg_txt(sg)} over {l['text']!r} .. {r['text']!r}")
    return found


G.gap_heads = traced
p = B.resolve(rel)
k = B.key_of(p)
r = B.build_one({"rel": rel, "rend": rend, "xlsx": str(out / f"{k}.{rend}.xlsx"),
                 "key": k, "size": p.stat().st_size})
print("\n".join(LOG))
print("ok" if r.get("ok") else f"FAILED {r.get('error')}")
