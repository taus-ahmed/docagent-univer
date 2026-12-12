r"""RUN T21 7B (run 77): character no-loss between two built sets - for every
workbook name in both folders, the multiset of non-space characters of the
first sheet's cells, BEFORE vs AFTER; prints the difference and the used
column count before -> after. A join of pieces keeps every character; a
separator mark the page prints and the join puts back shows as ADDED.

    python tools\t21_char_no_loss.py BEFORE_DIR AFTER_DIR [SUFFIX]
"""
import sys
from collections import Counter
from pathlib import Path

import openpyxl

sys.stdout.reconfigure(encoding="utf-8")
before, after = Path(sys.argv[1]), Path(sys.argv[2])
suffix = sys.argv[3] if len(sys.argv) > 3 else "as_printed"


def chars(p):
    ws = openpyxl.load_workbook(p).worksheets[0]
    cnt, cols = Counter(), set()
    for row in ws.iter_rows():
        for c in row:
            if c.value not in (None, ""):
                cols.add(c.column)
                cnt.update(ch for ch in str(c.value) if not ch.isspace())
    return cnt, len(cols)


for a in sorted(after.glob(f"*.{suffix}.xlsx")):
    b = before / a.name
    if not b.exists():
        continue
    cb, nb = chars(b)
    ca, na = chars(a)
    lost, added = cb - ca, ca - cb
    print(f"{a.name.split('.')[0][:44]:44s} cols {nb}->{na} lost {dict(lost)} added {dict(added)}")
