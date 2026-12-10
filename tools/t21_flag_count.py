"""RUN T21: how often a Layout check sheet says a given text, per workbook.

    backend\\.venv\\Scripts\\python.exe tools\\t21_flag_count.py FOLDER "two cells at" [--kind regular] [--top 15]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import openpyxl

ap = argparse.ArgumentParser()
ap.add_argument("folder")
ap.add_argument("text")
ap.add_argument("--kind", default="regular")
ap.add_argument("--top", type=int, default=15)
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
hits = {}
for p in sorted(Path(a.folder).glob(f"*.{a.kind}.xlsx")):
    wb = openpyxl.load_workbook(p, read_only=True)
    if "Layout check" not in wb.sheetnames:
        continue
    got = [str(v) for row in wb["Layout check"].iter_rows(values_only=True) for v in row
           if a.text in str(v or "")]
    if got:
        hits[p.name] = got
print(f"{sum(len(v) for v in hits.values())} lines in {len(hits)} workbooks")
for name, got in sorted(hits.items(), key=lambda kv: -len(kv[1]))[: a.top]:
    print(f"{len(got):4d} {name[:50]:50s} {got[0][:110]}")
