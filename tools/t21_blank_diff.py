"""RUN T21 Phase 4: where the blank rows of a scan's As Printed sheet differ
from its digital twin's. Each row is reduced to its first text (or BLANK),
the two sequences are aligned with difflib, and only the blank rows that one
side has and the other does not are printed, with the row before and after.

    backend\\.venv\\Scripts\\python.exe tools\\t21_blank_diff.py SCAN_XLSX TWIN_XLSX [MAX]
"""
import difflib
import re
import sys
from pathlib import Path

import openpyxl

sys.stdout.reconfigure(encoding="utf-8")


def rows(p: Path):
    out = []
    for ws in openpyxl.load_workbook(p, read_only=True).worksheets:
        if ws.title.lower().startswith("layout"):
            continue
        for r in ws.iter_rows(values_only=True):
            txt = [str(c).strip() for c in r if c not in (None, "")]
            out.append(re.sub(r"\s+", " ", txt[0])[:28].lower() if txt else "BLANK")
    while out and out[0] == "BLANK":
        out.pop(0)
    while out and out[-1] == "BLANK":
        out.pop()
    return out


a, b = rows(Path(sys.argv[1])), rows(Path(sys.argv[2]))
cap = int(sys.argv[3]) if len(sys.argv) > 3 else 30
sm = difflib.SequenceMatcher(a=a, b=b, autojunk=False)
n = 0
extra = missing = 0
for op, i1, i2, j1, j2 in sm.get_opcodes():
    if op == "equal":
        continue
    sa, sb = a[i1:i2], b[j1:j2]
    ea, eb = sa.count("BLANK"), sb.count("BLANK")
    if ea == eb:
        continue
    extra += max(0, ea - eb)
    missing += max(0, eb - ea)
    if n < cap:
        ctx = a[i1 - 1] if i1 else "^"
        print(f"after {ctx!r:32} scan {sa[:4]} | twin {sb[:4]}")
        n += 1
print(f"scan rows {len(a)} blanks {a.count('BLANK')}; twin rows {len(b)} blanks {b.count('BLANK')}; "
      f"scan-only blanks {extra}, twin-only blanks {missing}")
