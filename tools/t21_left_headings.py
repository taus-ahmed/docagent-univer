r"""RUN T21 (E5): the repeated table headings a build left out (Layout check),
per workbook and page, with the words.

    python tools\t21_left_headings.py DIR [--kind as_printed|regular]
"""
import argparse
import re
import sys
from pathlib import Path

import openpyxl

ap = argparse.ArgumentParser()
ap.add_argument("dir")
ap.add_argument("--kind", default="")
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
n = 0
for p in sorted(Path(a.dir).glob(f"*{a.kind}.xlsx")):
    wb = openpyxl.load_workbook(p, read_only=True)
    if "Layout check" not in wb.sheetnames:
        continue
    for row in wb["Layout check"].iter_rows(values_only=True):
        t = [str(v) for v in row if v is not None]
        if any(re.search(r"head(er|ing).*(repeat|again)|(repeat\w*|again).*head(er|ing)", s, re.I) for s in t):
            n += 1
            print(p.name[:46], "|", " | ".join(t)[:200])
print(n, "lines")
