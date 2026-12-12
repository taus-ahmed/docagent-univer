"""RUN T21 7B: per sheet column, how many cells hold a value, which rows hold
values in it, and two samples; then the fullest rows. Merged ranges are shown.

    backend\\.venv\\Scripts\\python.exe tools\\t21_col_use.py <workbook> [sheet index]
"""
import sys
from collections import defaultdict

import openpyxl
from openpyxl.utils import get_column_letter

sys.stdout.reconfigure(encoding="utf-8")
wb = openpyxl.load_workbook(sys.argv[1])
ws = wb.worksheets[int(sys.argv[2]) if len(sys.argv) > 2 else 0]
cols = defaultdict(list)
rows = defaultdict(list)
for row in ws.iter_rows():
    for c in row:
        if c.value is not None and str(c.value).strip():
            cols[c.column].append((c.row, str(c.value)))
            rows[c.row].append(c.column)
print("sheet", ws.title, "max_col", ws.max_column, "max_row", ws.max_row)
for k in sorted(cols):
    v = cols[k]
    print(f"{get_column_letter(k):>3} n={len(v):3d} rows {v[0][0]}-{v[-1][0]} :: "
          + " | ".join(repr(t)[:22] for _, t in v[:3]))
full = sorted(rows.items(), key=lambda kv: -len(kv[1]))[:5]
for r, cs in full:
    print("row", r, len(cs), "cols", ",".join(get_column_letter(c) for c in cs))
spans = [str(m) for m in ws.merged_cells.ranges]
print("merges", len(spans), spans[:12])
