"""RUN T21: I20 NO-LOSS at word level, for a change that joins or splits cells
(`Loan` | `Costs` -> `Loan Costs`): the multiset of WORDS the document sheets
show, before and after. Words holding a digit are listed on their own - none
may be lost. `--left-out` shows what the after build's Layout check lists as
left out, to tell prose left out by rule from a loss.

    backend\\.venv\\Scripts\\python.exe tools\\t21_word_loss.py BEFORE_DIR AFTER_DIR --kind as_printed|regular [--match regex]

Exit 1 when a word is lost or added.
"""
from __future__ import annotations

import argparse
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fidelity_check as F  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("before")
ap.add_argument("after")
ap.add_argument("--kind", required=True)
ap.add_argument("--match", default="")
ap.add_argument("--max", type=int, default=12)
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
F.boot()
import openpyxl  # noqa: E402

import fidelity_invariants as FI  # noqa: E402


def bag(p):
    out, left = Counter(), ""
    wb = openpyxl.load_workbook(p)
    for ws in FI.doc_sheets(wb):
        for c in FI.used_cells(ws):
            v = c.value if isinstance(c.value, str) else FI.display(c.value, c.number_format)
            out.update(w.casefold() for w in str(v).split())
    if "Layout check" in wb.sheetnames:
        left = " ".join(str(v) for row in wb["Layout check"].iter_rows(values_only=True)
                        for v in row if v is not None).casefold()
    return out, left


bad = n = 0
for q in sorted(Path(a.after).glob(f"*.{a.kind}.xlsx")):
    p = Path(a.before) / q.name
    if not p.exists() or (a.match and not re.search(a.match, q.name)):
        continue
    n += 1
    (x, _l), (y, left) = bag(p), bag(q)
    lost, added = x - y, y - x
    if not lost and not added:
        continue
    bad += 1
    figs = {k: v for k, v in lost.items() if re.search(r"\d", k)}
    print(f"{q.name[:60]}: words lost {sum(lost.values())} added {sum(added.values())}; "
          f"with a digit lost {sum(figs.values())}")
    print("   figures lost:", [(k, v, "listed" if k in left else "NOT LISTED") for k, v in figs.items()][: a.max])
    print("   NOT LISTED on Layout check:", [k for k in lost if k not in left][: a.max])
    print("   words lost:", [k for k in lost if k not in figs][: a.max], "added:", list(added)[: a.max])
print(f"{n} workbooks, {bad} with a word difference")
sys.exit(1 if bad else 0)
