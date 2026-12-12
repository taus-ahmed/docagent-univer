"""RUN T21 Phase 3: used columns of the first sheet, BEFORE vs AFTER, for the
workbooks a cell-diff report names.

    backend\\.venv\\Scripts\\python.exe tools\\t21_width_cmp.py BEFORE AFTER REPORT.txt [SUFFIX]"""
import sys
from pathlib import Path

import openpyxl

sys.stdout.reconfigure(encoding="utf-8")
before, after, rep = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
suf = sys.argv[4] if len(sys.argv) > 4 else ""
names = [ln.split(":")[0] for ln in rep.read_text(encoding="utf-8").splitlines()
         if ln.endswith("differ") and not ln.startswith(" ") and suf in ln]


def used(p):
    ws = openpyxl.load_workbook(p, read_only=True).worksheets[0]
    m = 0
    for row in ws.iter_rows():
        for c in row:
            if c.value not in (None, ""):
                m = max(m, c.column)
    return m


tot = {"wider": 0, "same": 0, "narrower": 0}
for n in names:
    if not (before / n).exists():
        continue
    a, b = used(before / n), used(after / n)
    k = "wider" if b > a else "narrower" if b < a else "same"
    tot[k] += 1
    if k != "same":
        print(f"{n}: {a} -> {b}")
print(tot)
