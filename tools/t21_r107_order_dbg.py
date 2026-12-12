r"""RUN T21 7B (run 107): why the checker writes an I5 "printed left of" breach
for one sheet row - at the moment it is written, print the row's cells with
the line each was tied to (page, top, x) and the row's MAIN line.

    python tools\t21_r107_order_dbg.py --cache docs\t21_check\cache26 WORKBOOK SOURCE ROW --kind regular
"""
import argparse
import inspect
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "backend"))
sys.stdout.reconfigure(encoding="utf-8")
ap = argparse.ArgumentParser()
ap.add_argument("workbook")
ap.add_argument("source")
ap.add_argument("row", type=int)
ap.add_argument("--cache", default="")
ap.add_argument("--kind", default="regular")
ap.add_argument("--lines", default="", help="lo,hi: print the checker lines with top in [lo, hi]")
a = ap.parse_args()
if a.cache:
    os.environ["T21_PERC_CACHE"] = str(Path(a.cache).resolve())
import fidelity_check as F  # noqa: E402
F.boot()
import fidelity_invariants as FI  # noqa: E402

orig = FI._ex


def ex(d, k, s, n=6):
    if k == "I5" and "printed left of" in s and f" row {a.row}:" in s:
        L = inspect.currentframe().f_back.f_locals
        lines_by_id, ws = L["lines_by_id"], L["ws"]
        print("BREACH", s)
        main = L.get("main")
        if main is not None:
            print(f"  main p{main[0]} top {lines_by_id[main]['top']:.1f}: {lines_by_id[main]['compact'][:70]!r}")
        for k0, lid, x, t in sorted(L["xs"]):
            v = ws.cell(a.row, k0).value
            print(f"  col {k0} x{x:.1f} line p{lid[0]} top {t:.1f}: {str(v)[:40]!r} "
                  f"| line {lines_by_id[lid]['compact'][:50]!r}")
        if a.lines:
            lo, hi = (float(q) for q in a.lines.split(","))
            for pg, ln in L["i5_lines"]:
                if lo <= ln["top"] <= hi:
                    print(f"    line p{pg} top {ln['top']:.1f}: "
                          + " ".join(f"{w['text']}@{w['x0']:.0f}/{w['top']:.1f}" for w in ln["words"])[:220])
    return orig(d, k, s, n)


FI._ex = ex
sys.argv = ["fidelity_check.py", a.source, a.workbook, "--kind", a.kind]  # noqa: E501
F.main()
