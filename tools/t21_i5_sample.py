"""RUN T21 P1 gate honesty: a seeded sample of I5 breaches per download, each
printed with the sheet row's cells and the page lines those cells were read
from, so a person can classify it TRUE (engine) or CHECKER error.

    backend\\.venv\\Scripts\\python.exe tools\\t21_i5_sample.py --index-dir docs\\t21_check\\dev0
        --out docs\\t21_check\\p1_i5_sample.txt [--n 20] [--per-doc 2] [--seed 21]
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fidelity_check as F  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--index-dir", required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--ap-dir", default="", help="As Printed workbooks from this folder")
ap.add_argument("--n", type=int, default=20)
ap.add_argument("--per-doc", type=int, default=2)
ap.add_argument("--seed", type=int, default=21)
ap.add_argument("--inv", default="I5")
ap.add_argument("--dump-all", default="", help="write every breach string (JSON) here")
a = ap.parse_args()

F.boot()
import fidelity_invariants as FI  # noqa: E402

FI._ex.__defaults__ = (10 ** 6,)            # every breach, not the first six

items = F.dev_items(index_dir=a.index_dir, ap_dir=a.ap_dir)
allb = defaultdict(list)                    # kind -> [(doc, src, wb, breach)]
for name, srcs, wbs in items:
    for r, kind in (("regular", "organized"), ("as_printed", "as_printed")):
        try:
            res, _wb = F.check_file(srcs, wbs[r], kind)
        except Exception as e:              # noqa: BLE001 - one file, never the run
            print(f"{name} {kind}: {type(e).__name__}", file=sys.stderr)
            continue
        for e in res[a.inv]["examples"]:
            allb[kind].append((name, str(srcs[0]), str(wbs[r]), e))
if a.dump_all:
    Path(a.dump_all).write_text(json.dumps(allb, indent=0), encoding="utf-8")

rng = random.Random(a.seed)
out = []


def cell_txt(c):
    v = c.value
    return v if isinstance(v, str) else FI.display(v, c.number_format)


for kind in ("as_printed", "organized"):
    pool = list(allb[kind])
    rng.shuffle(pool)
    per, pick = defaultdict(int), []
    for b in pool:
        if per[b[0]] < a.per_doc:
            per[b[0]] += 1
            pick.append(b)
        if len(pick) >= a.n:
            break
    out.append(f"######## {kind}: {len(allb[kind])} breaches, sample {len(pick)}")
    import openpyxl
    for i, (name, src, wbp, e) in enumerate(pick, 1):
        pages = F.pages_of(Path(src))
        lines = []
        for p in pages:
            for ln in FI.page_lines([w for w in p.get("words") or [] if str(w.get("text") or "").strip()]):
                lines.append((p["page"], ln))
        ws = FI.doc_sheets(openpyxl.load_workbook(wbp))[0]
        out.append(f"--- [{kind[:3]}{i}] {name}: {e}")
        rows = [int(x) for x in re.findall(r"row (\d+)", e)][:2] or             [int(x) for x in re.findall(r"![A-Z]+(\d+)", e)][:1]
        for r in sorted(set(rows)):
            for rr in (r - 1, r, r + 1) if len(set(rows)) == 1 else (r,):
                cs = [c for c in ws[rr] if c.value not in (None, "")] if rr >= 1 else []
                if not cs:
                    continue
                out.append(f"   r{rr}: " + " | ".join(f"{c.column}:{cell_txt(c)[:22]}" for c in cs)[:230])
                for c in cs:
                    t = FI.norm(cell_txt(c))
                    if len(t) < 2:
                        continue
                    hits = [(pg, ln) for pg, ln in lines if t in ln["compact"]]
                    if hits:
                        pg, ln = hits[0]
                        x = [w["x0"] for w in ln["words"] if FI.norm(w["text"]) and FI.norm(w["text"]) in t]
                        out.append(f"      c{c.column} -> p{pg} y{ln['top']:.0f} x{min(x) if x else -1:.0f}"
                                   f" (x{len(hits)}) '{' '.join(w['text'] for w in ln['words'])[:80]}'")
Path(a.out).write_text("\n".join(out), encoding="utf-8")
print(f"wrote {a.out}: {sum(len(v) for v in allb.values())} breaches")
