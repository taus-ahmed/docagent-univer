"""RUN T21: count text cells holding a ' | ' style separator in built workbooks.

    backend\.venv\Scripts\python.exe tools\t21_count_joins.py docs\t21_check\dev0 [--kind regular]
"""
from __future__ import annotations

import argparse
import re
from collections import Counter
from pathlib import Path

import openpyxl

ap = argparse.ArgumentParser()
ap.add_argument("folder")
ap.add_argument("--kind", default="regular")
a = ap.parse_args()
SEP = re.compile(r"\s[|•·]\s")
per, ex = Counter(), []
for p in sorted(Path(a.folder).glob(f"*.{a.kind}.xlsx")):
    wb = openpyxl.load_workbook(p)
    for ws in wb.worksheets:
        for row in ws.iter_rows():
            for c in row:
                if isinstance(c.value, str) and SEP.search(c.value):
                    per[p.name] += 1
                    if len(ex) < 12:
                        ex.append(f"{p.name[:30]} {ws.title[:12]}!{c.coordinate} {c.value[:70]!r}")
print("cells", sum(per.values()), "docs", len(per))
for n, k in per.most_common(10):
    print(f"  {k:4d} {n}")
for e in ex:
    print(e)
