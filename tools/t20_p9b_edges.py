"""RUN T20 Phase 9 (attempt 2): a page's edge clusters as the I4 budget sees them,
and the columns a workbook uses with their first few values. Counts and a few
cells only.

    backend\\.venv\\Scripts\\python.exe tools\\t20_p9b_edges.py SOURCE WORKBOOK
"""
from __future__ import annotations

import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "backend"))
import fidelity_check as F  # noqa: E402
from engine import fidelity_invariants as FI  # noqa: E402


def main(src, wbp):
    sys.stdout.reconfigure(encoding="utf-8")
    F.boot()
    pages = F.pages_of(Path(src))
    for i, p in enumerate(pages[:2]):
        words = [w for w in p.get("words") or [] if str(w.get("text") or "").strip()]
        cw = FI.char_width(words)
        tl, nr = [], []
        for li, ln in enumerate(FI.page_lines(words)):
            for s in FI.segments(ln, cw):
                if FI.is_amount_text(s["text"]):
                    nr.append((round(s["x1"]), li))
                else:
                    tl.append((round(s["x0"]), li))
        print(f"page {i + 1}: cw {cw:.2f}; levels {FI.page_levels(p)[:3]}")
        print("  text left edges:", FI.cluster(tl, cw))
        print("  amount right edges:", FI.cluster(nr, cw))
    import openpyxl
    ws = FI.doc_sheets(openpyxl.load_workbook(wbp))[0]
    bycol = defaultdict(list)
    for c in FI.used_cells(ws):
        bycol[c.column].append(c)
    for col in sorted(bycol):
        cs = bycol[col]
        print(f"col {col}: {len(cs)} cells;", " | ".join(str(c.value)[:18] for c in cs[:5]))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
