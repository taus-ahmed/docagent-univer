"""RUN T21 Phase 4: the printed lines of one page as As Printed sees them -
top, bottom, the BODY top/bottom (median of the words), size, the gap to the
line before and the gap in units of size (AP4: over BLANK_ROW_GAP is a blank
row). Read from the checker's page cache.

    backend\\.venv\\Scripts\\python.exe tools\\t21_line_gaps.py SOURCE CACHE_DIR PAGE [FIRST_LINE LAST_LINE]
"""
import os
import statistics
import sys
from pathlib import Path

os.environ["T21_PERC_CACHE"] = sys.argv[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import fidelity_check as F  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
want = int(sys.argv[3])
a, b = (int(sys.argv[4]), int(sys.argv[5])) if len(sys.argv) > 5 else (0, 40)
for p in F.pages_of(Path(sys.argv[1])):
    if p["page"] != want:
        continue
    pw = {w["id"]: w for w in p.get("words") or []}
    lines = sorted(p.get("lines") or [], key=lambda ln: (ln["top"], ln["x0"]))
    print("page", p["page"], "lines", len(lines), "keys", sorted(lines[0])[:14] if lines else None)
    last = None
    for i, ln in enumerate(lines):
        ws = [pw[k] for k in ln.get("word_ids") or [] if k in pw]
        bt = statistics.median(w["top"] for w in ws) if ws else ln["top"]
        bb = statistics.median(w["bottom"] for w in ws) if ws else ln["bottom"]
        size = float(ln.get("size") or 0)
        gap = ln["top"] - last if last is not None else 0
        if a <= i <= b:
            txt = " ".join(str(w["text"]) for w in ws)[:40]
            print(f"{i:3} top {ln['top']:7.1f} bot {ln['bottom']:7.1f} body {bt:7.1f}-{bb:7.1f} size {size:5.1f} "
                  f"gap {gap:6.1f} ({gap / size if size else 0:4.2f}) {txt}")
        last = ln["bottom"]
