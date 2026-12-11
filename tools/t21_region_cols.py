"""RUN T21 Phase 4: build ONE document (in this process) and print, for every
table region whose labels match REGEX, its heading lines' segments, its
columns (x0-x1, heading_span, align) and its labels.

    backend\\.venv\\Scripts\\python.exe tools\\t21_region_cols.py DOC_REL OUT_DIR REGEX [regular|as_printed]
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
import t20_dev_build as B  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
rel, out, pat = sys.argv[1], Path(sys.argv[2]), re.compile(sys.argv[3])
rend = sys.argv[4] if len(sys.argv) > 4 else "regular"
out.mkdir(parents=True, exist_ok=True)
B._boot()
import structure_geometry as G  # noqa: E402

real = G._table_region
LOG: list = []


def traced(rid, page, all_lines, head_ids, data_lines, feats, prev=None):
    r = real(rid, page, all_lines, head_ids, data_lines, feats, prev)
    if any(pat.search(x or "") for x in r.get("labels") or []):
        by = {ln["id"]: ln for ln in page["lines"]}
        LOG.append(f"--- page {page.get('page')} region {rid}, {len(head_ids)} heading lines")
        for h in head_ids:
            LOG.append("  head: " + " | ".join(
                f'{" ".join(w["text"] for w in sg)} {min(w["x0"] for w in sg):.0f}-{max(w["x1"] for w in sg):.0f}'
                for sg in G.segments(page, by[h])))
        for c, lab in zip(r["columns"], r["labels"]):
            hs = c.get("heading_span")
            LOG.append(f'  col {c["x0"]:.0f}-{c["x1"]:.0f} span {hs} {c.get("align")}: {lab!r}')
    return r


G._table_region = traced
p = B.resolve(rel)
k = B.key_of(p)
r = B.build_one({"rel": rel, "rend": rend, "xlsx": str(out / f"{k}.{rend}.xlsx"),
                 "key": k, "size": p.stat().st_size})
print("\n".join(LOG) or "no region matched")
print("ok" if r.get("ok") else f"FAILED {r.get('error')}")
