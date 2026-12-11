"""RUN T21 Phase 2: one printed edge, two sheet columns. For every built
workbook: figures the pages print on ONE right edge (page by page) that stand
in different sheet columns on different pages. With --within: on one page, the
figures of one printed edge that do not END in the column most of them end in
(two figures or more must agree on it).

    backend\\.venv\\Scripts\\python.exe tools\\t21_split_edges.py DIR --kind regular --cache-dir docs\\t21_check\\cache24

The figure's printed place is taken only when its text is printed once in the
whole document, so a place is never guessed."""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import fidelity_check as FC  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("folder")
ap.add_argument("--kind", default="regular")
ap.add_argument("--index-dir", default=str(ROOT / "docs/t21_check/dev0"))
ap.add_argument("--cache-dir", default=str(FC.CACHE))
ap.add_argument("--within", action="store_true", help="inside one page")
a = ap.parse_args()
FC.CACHE = Path(a.cache_dir)
sys.stdout.reconfigure(encoding="utf-8")
FC.boot()
import fidelity_invariants as FI  # noqa: E402
import openpyxl  # noqa: E402

ix = json.loads((Path(a.index_dir) / "index.json").read_text(encoding="utf-8"))
docs = 0
for k, rel in sorted(ix.items()):
    p = Path(a.folder) / (k + "." + a.kind + ".xlsx")
    if not p.exists():
        continue
    pages = FC.pages_of(Path(rel) if Path(rel).is_absolute() else ROOT / rel)
    if len(pages) < 2 and not a.within:
        continue
    seen = defaultdict(list)
    for pg in pages:
        for w in pg.get("words") or []:
            if FI.is_amount_text(str(w["text"])):
                seen[FI.amount_value(str(w["text"]))].append((pg["page"], w["x1"]))
    if a.within:
        out = []
        for ws in FI.doc_sheets(openpyxl.load_workbook(p)):
            end = {(m.min_row, m.min_col): m.max_col for m in ws.merged_cells.ranges}
            spots = defaultdict(list)                    # page -> (edge, row, end column, text)
            for c in FI.used_cells(ws):
                if isinstance(c.value, (int, float)) and len(seen.get(c.value, ())) == 1:
                    page, x1 = seen[c.value][0]
                    spots[page].append((x1, c.row, end.get((c.row, c.column), c.column), c.coordinate))
            for page, ss in spots.items():
                ss.sort()
                run = []
                for s_ in ss + [(1e9, 0, 0, "")]:
                    if run and s_[0] - run[-1][0] > 1.0:
                        cols = Counter(r[2] for r in run)
                        col, n = cols.most_common(1)[0]
                        if len(cols) > 1 and n >= 2:
                            out += [f"p{page} {r[3]} (others {col})" for r in run if r[2] != col]
                        run = []
                    run.append(s_)
        if out:
            docs += 1
            print(k[:44], len(out), "; ".join(out[:5]))
        continue
    at = defaultdict(lambda: defaultdict(Counter))       # page -> rounded edge -> sheet columns
    for ws in FI.doc_sheets(openpyxl.load_workbook(p)):
        for c in FI.used_cells(ws):
            if isinstance(c.value, (int, float)) and len(seen.get(c.value, ())) == 1:
                page, x1 = seen[c.value][0]
                at[page][round(x1 / 3)][c.column] += 1
    main = {pg: {e: n.most_common(1)[0] for e, n in es.items()} for pg, es in at.items()}
    bad = []
    pgs = sorted(main)
    for i, p1 in enumerate(pgs):
        for p2 in pgs[i + 1:i + 2]:
            for e, (c1, n1) in main[p1].items():
                c2, n2 = main[p2].get(e, (c1, 0))
                if c1 != c2 and n1 >= 2 and n2 >= 2:
                    bad.append(f"p{p1} col {c1} ({n1}) / p{p2} col {c2} ({n2})")
    if bad:
        docs += 1
        print(k[:44], "; ".join(bad[:4]))
print("documents:", docs)
