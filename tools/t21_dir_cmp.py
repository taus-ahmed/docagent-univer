"""RUN T21 Phase 3: every workbook of AFTER against the one of the same name in
BEFORE: used columns of the first sheet (before -> after), whether any cell
differs, the separator joins (" | " in a text cell) before/after, and the
no-loss test (multiset of the non-empty cell texts with separators split
off, every sheet except Layout check).

    backend\\.venv\\Scripts\\python.exe tools\\t21_dir_cmp.py BEFORE_DIR AFTER_DIR [SUFFIX]"""
import re
import sys
from collections import Counter
from pathlib import Path

import openpyxl

sys.stdout.reconfigure(encoding="utf-8")
before, after = Path(sys.argv[1]), Path(sys.argv[2])
suf = sys.argv[3] if len(sys.argv) > 3 else ".xlsx"
SEP = re.compile(r"\s+[|·•]\s+")


def read(p):
    wb = openpyxl.load_workbook(p)
    cells, width, joins = [], 0, 0
    for i, ws in enumerate(wb.worksheets):
        if ws.title.lower().startswith(("layout check", "legend")):
            continue
        for row in ws.iter_rows():
            for c in row:
                if c.value in (None, ""):
                    continue
                if i == 0:
                    width = max(width, c.column)
                t = str(c.value)
                if isinstance(c.value, str) and SEP.search(t):
                    joins += 1
                cells.append(t)
    toks = Counter(x for t in cells for x in SEP.split(t) if x.strip())
    return width, cells, joins, toks


tot = Counter()
for p in sorted(after.glob("*" + suf)):
    q = before / p.name
    if not q.exists():
        continue
    wb_, cb, jb, tb = read(q)
    wa, ca, ja, ta = read(p)
    if cb == ca and wb_ == wa:
        tot["same"] += 1
        continue
    lost = tb - ta
    added = ta - tb
    kind = "wider" if wa > wb_ else ("narrower" if wa < wb_ else "width same")
    tot[kind] += 1
    tot["lost_docs"] += bool(lost)
    print(f"{p.name}: cols {wb_}->{wa} joins {jb}->{ja} lost {sum(lost.values())} added {sum(added.values())}")
    for k, v in list(lost.items())[:3]:
        print(f"    lost {v}x {k[:60]!r}")
    for k, v in list(added.items())[:3]:
        print(f"    added {v}x {k[:60]!r}")
print(dict(tot))
