"""Compact dump of a workbook: per sheet, each used row as col:value pairs
(numbers marked #). At most --max lines (default 40).

    backend\\.venv\\Scripts\\python.exe tools\\t20_dump.py WORKBOOK [--sheet N] [--max 40]
"""
import argparse
import sys

import openpyxl

ap = argparse.ArgumentParser()
ap.add_argument("wb")
ap.add_argument("--sheet", type=int, default=0)
ap.add_argument("--max", type=int, default=40)
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
wb = openpyxl.load_workbook(a.wb)
ws = wb.worksheets[a.sheet]
print(f"sheets {wb.sheetnames}; [{ws.title}] {ws.max_row}x{ws.max_column}; merges {len(ws.merged_cells.ranges)}")
n = 0
for row in ws.iter_rows():
    parts = []
    for c in row:
        if c.value is None:
            continue
        v = c.value
        tag = "#" if isinstance(v, (int, float)) else ""
        parts.append(f"{c.column_letter}{tag}:{str(v)[:28]}")
    if parts:
        print(f"{row[0].row:>3} " + " | ".join(parts))
        n += 1
        if n >= a.max:
            break
