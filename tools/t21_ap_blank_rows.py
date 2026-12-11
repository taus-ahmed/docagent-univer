"""RUN T21 Phase 4: blank rows inside the As Printed sheets of AFTER against
BEFORE, and against the digital twin's sheet (found in TWIN_DIR by the
scan's name without `.scan`, `scan_`, `photo_`), per workbook.

    backend\\.venv\\Scripts\\python.exe tools\\t21_ap_blank_rows.py AFTER BEFORE TWIN_DIR
"""
import json
import re
import sys
from pathlib import Path

import openpyxl

sys.stdout.reconfigure(encoding="utf-8")
after, before, twin = (Path(a) for a in sys.argv[1:4])


def blanks(p: Path):
    if not p.exists():
        return None
    n = 0
    for ws in openpyxl.load_workbook(p, read_only=True).worksheets:
        if ws.title.lower().startswith("layout"):
            continue
        rows = [any(c not in (None, "") for c in r) for r in ws.iter_rows(values_only=True)]
        if True in rows:
            first, last = rows.index(True), len(rows) - 1 - rows[::-1].index(True)
            n += sum(1 for x in rows[first:last + 1] if not x)
    return n


tidx = json.loads((twin / "index.json").read_text(encoding="utf-8"))
by_stem = {Path(rel).stem: k for k, rel in tidx.items()}
tot = [0, 0, 0, 0]
for q in sorted(after.glob("*.as_printed.xlsx")):
    rel = json.loads((after / "index.json").read_text(encoding="utf-8"))[q.name.split(".")[0]]
    stem = Path(rel).stem
    if not re.search(r"\.scan$|^scan_|^photo_", stem):
        continue
    base = re.sub(r"\.scan$|^scan_|^photo_", "", stem)
    tk = by_stem.get(base)
    a, b = blanks(q), blanks(before / q.name)
    t = blanks(twin / f"{tk}.as_printed.xlsx") if tk else None
    print(f"{stem[:40]:40} before {b!s:>4} after {a!s:>4} twin {t!s:>4}")
    if t is not None and b is not None:
        tot[0] += b; tot[1] += a; tot[2] += t; tot[3] += 1
print(f"with a twin ({tot[3]} workbooks): before {tot[0]}  after {tot[1]}  twin {tot[2]}")
