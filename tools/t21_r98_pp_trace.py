r"""RUN T21 7B (run 98, one-off): print what C24's `_panel_parts` gets and
returns for every line holding a cell whose text matches --grep.

    python tools\t21_r98_pp_trace.py SOURCE WORKBOOK --grep "Year-to"
"""
import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "backend" / "engine"))
sys.stdout.reconfigure(encoding="utf-8")
ap = argparse.ArgumentParser()
ap.add_argument("source")
ap.add_argument("workbook")
ap.add_argument("--grep", required=True)
a = ap.parse_args()

import fidelity_invariants as FI  # noqa: E402
import fidelity_check as F  # noqa: E402

_pp = FI._panel_parts


def pp(ws, placed, ln, page_lines):
    got = _pp(ws, placed, ln, page_lines)
    if any(re.search(a.grep, str(c.value)) for c, _x in placed):
        print("LINE top", round(ln["top"], 1), [(w["text"], round(w["x0"]), round(w["x1"])) for w in ln["words"]][:14])
        print("  placed", [(c.coordinate, str(c.value)[:16], None if x is None else round(x)) for c, x in placed])
        print("  parts", [[c.coordinate for c in g] for g in got])
    return got


FI._panel_parts = pp
sys.argv = ["fidelity_check.py", a.source, a.workbook]
F.main()
