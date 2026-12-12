r"""RUN T21 7B (run 85): for every workbook pair (BEFORE_DIR, AFTER_DIR, same
name) the texts the first sheet LOST (multiset, as `t21_dir_cmp`), and for
each whether the AFTER workbook's Layout check lists it (the paragraph rule
moves a line from the sheet to Layout check; anything lost and NOT listed is
a real loss). Also the texts the first sheet GAINED.

    python tools\t21_lost_listed.py BEFORE_DIR AFTER_DIR [SUFFIX]
"""
import sys
from collections import Counter
from pathlib import Path

import openpyxl

sys.stdout.reconfigure(encoding="utf-8")
before, after = Path(sys.argv[1]), Path(sys.argv[2])
suffix = sys.argv[3] if len(sys.argv) > 3 else ".regular.xlsx"


def texts(path):
    wb = openpyxl.load_workbook(path, read_only=True)
    cells = Counter(str(c.value).strip() for c in wb.worksheets[0].iter_rows() for c in c
                    if c.value is not None and str(c.value).strip())
    listed = " ".join(str(c.value) for ws in wb.worksheets if ws.title == "Layout check"
                      for r in ws.iter_rows() for c in r if c.value is not None)
    return cells, listed


n_docs = n_changed = n_listed = n_unlisted = n_gained = 0
for b in sorted(before.glob(f"*{suffix}")):
    a = after / b.name
    if not a.exists():
        continue
    n_docs += 1
    tb, _lb = texts(b)
    ta, la = texts(a)
    lost, gained = tb - ta, ta - tb
    if not lost and not gained:
        continue
    n_changed += 1
    print(b.name)
    for t, k in sorted(lost.items()):
        ok = t in la
        n_listed += k if ok else 0
        n_unlisted += 0 if ok else k
        print(f"   lost x{k} {'LISTED' if ok else 'NOT LISTED'} {t[:70]!r}")
    for t, k in sorted(gained.items()):
        n_gained += k
        print(f"   gained x{k} {t[:70]!r}")
print(f"docs {n_docs}, changed {n_changed}, lost+listed {n_listed}, "
      f"lost NOT listed {n_unlisted}, gained {n_gained}")
