"""RUN T21 Phase 4: which cells grid_solver's `torn` rule (a right-aligned
text pushed off its own right line) fires on in ONE document's As Printed
build, and the column count with the rule on and off.

    backend\\.venv\\Scripts\\python.exe tools\\t21_torn_trace.py PDF
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8")
from tests.harness import bootstrap as bs  # noqa: E402

bs.bootstrap()
import as_printed as AP  # noqa: E402
import grid_solver as GS  # noqa: E402
import perception as P  # noqa: E402

real = GS._pack_rows
LOG = []
OFF = [False]


def traced(cells, nat, ncols, pinned=None, shrink=True, text=None, lines=None, torn=None):
    if OFF[0]:
        torn = None
    out = real(cells, nat, ncols, pinned, shrink, text, lines, torn)
    for i in torn or ():
        c = cells[i]
        before = [o["x1"] for o in cells if o["row"] == c["row"] and o is not c and o["x0"] < c["x0"]]
        prev = [o for o in cells if o["row"] == c["row"] and o is not c and o["x0"] < c["x0"]]
        p = max(prev, key=lambda o: o["x1"]) if prev else None
        print("    torn", c["row"], round(c["x0"], 1), round(c["x1"], 1),
              "gap", round(c["x0"] - p["x1"], 1) if p else None,
              "prev", (round(p["x0"], 1), round(p["x1"], 1), p.get("loose", True)) if p else None,
              "loose", c.get("loose", True))
        LOG.append((c["row"], round(c["x0"], 1), round(c["x1"], 1),
                    [round(x, 1) for x in lines] if lines else None))
    return out


GS._pack_rows = traced
pdf = Path(sys.argv[1])
perc = P.read_document(pdf)
for off in (True, False):
    OFF[0] = off
    LOG.clear()
    AP.build(perc, pdf.stem)
    print("rule", "OFF" if off else "ON")
    seen = set()
    for r, x0, x1, ls in LOG:
        if (r, x0) in seen:
            continue
        seen.add((r, x0))
        print("  torn row", r, "x", x0, x1)
        if len(seen) == 1:
            print("  lines", ls)
    print("  fires", len(seen))
