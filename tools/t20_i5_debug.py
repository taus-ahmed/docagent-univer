"""RUN T20 P2 debug: the I5 order-test inputs of one sheet row (which line each
cell maps to). Prints at most 20 lines.

    backend\\.venv\\Scripts\\python.exe tools\\t20_i5_debug.py SOURCE WORKBOOK ROW"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fidelity_check as F  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend" / "engine"))
import fidelity_invariants as FI  # noqa: E402

src, wbp, row = sys.argv[1], sys.argv[2], int(sys.argv[3])
sys.stdout.reconfigure(encoding="utf-8")
import openpyxl  # noqa: E402

wb = openpyxl.load_workbook(wbp)
ws = FI.doc_sheets(wb)[0]
lines = []
for p in F.pages_of(Path(src)):
    for ln in FI.page_lines([w for w in p.get("words") or [] if str(w.get("text") or "").strip()]):
        lines.append((p["page"], ln))
for c in ws[row]:
    if c.value is None:
        continue
    t = FI.norm(FI.display(c.value, c.number_format) if not isinstance(c.value, str) else c.value)
    hits = [(pg, round(ln["top"], 1)) for pg, ln in lines if t in ln["compact"]]
    print(c.coordinate, repr(t)[:30], len(hits), hits[:4])
