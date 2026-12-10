"""RUN T21 P1: show sheet rows of a built workbook and, for each cell, the
checker's I5 (bounded) lines that hold its text, with the x where it begins.

    backend\\.venv\\Scripts\\python.exe tools\\t21_row_show.py --index-dir docs\\t21_check\\dev0
        --doc <name prefix> --kind organized|as_printed --rows 16,17
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fidelity_check as F  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--index-dir", required=True)
ap.add_argument("--doc", required=True)
ap.add_argument("--kind", default="organized")
ap.add_argument("--rows", required=True)
ap.add_argument("--bounded", type=int, default=1)
ap.add_argument("--org-dir", default="", help="Organized workbooks from this folder")
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
F.boot()
import openpyxl  # noqa: E402
import fidelity_invariants as FI  # noqa: E402

key = "regular" if a.kind == "organized" else "as_printed"
for name, srcs, wbs in F.dev_items(index_dir=a.index_dir, org_dir=a.org_dir):
    if not name.startswith(a.doc):
        continue
    lines = []
    for p in F.pages_of(Path(srcs[0])):
        ws_ = [w for w in p.get("words") or [] if str(w.get("text") or "").strip()]
        lines += [(p["page"], ln) for ln in FI.page_lines(ws_, bounded=bool(a.bounded))]
    ws = FI.doc_sheets(openpyxl.load_workbook(wbs[key]))[0]
    for r in [int(v) for v in a.rows.split(",")]:
        cs = [c for c in ws[r] if c.value not in (None, "")]
        print(f"r{r}: " + " | ".join(f"{c.column}:{str(c.value)[:20]}" for c in cs)[:220])
        for c in cs:
            t = FI.norm(c.value if isinstance(c.value, str) else FI.display(c.value, c.number_format))
            hits = [(pg, ln) for pg, ln in lines if t and t in ln["compact"]]
            for pg, ln in hits[:3]:
                x = FI.text_x(ln, t)
                print(f"   c{c.column} p{pg} y{ln['top']:.0f}-{ln['bottom']:.0f} x{x if x is None else round(x)}"
                      f" (of {len(hits)}) '{' '.join(str(w['text']) for w in ln['words'])[:90]}'")
    break
