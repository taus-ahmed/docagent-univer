r"""RUN T21 7B (run 107): replay the checker's bounded `page_lines` on one page
and print, for every word with top in [lo, hi], which line it joined or why
it was refused (the bound, or no overlap).

    python tools\t21_r107_lines_dbg.py --cache docs\t21_check\cache26 WORKBOOK SOURCE --page 1 --lines 360,380
"""
import argparse
import os
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "backend"))
sys.stdout.reconfigure(encoding="utf-8")
ap = argparse.ArgumentParser()
ap.add_argument("workbook")
ap.add_argument("source")
ap.add_argument("--page", type=int, default=1)
ap.add_argument("--lines", required=True)
ap.add_argument("--cache", default="")
a = ap.parse_args()
if a.cache:
    os.environ["T21_PERC_CACHE"] = str(Path(a.cache).resolve())
import fidelity_check as F  # noqa: E402
F.boot()
import fidelity_invariants as FI  # noqa: E402

lo, hi = (float(q) for q in a.lines.split(","))
orig = FI.page_lines
done = []


def traced(words, bounded=False):
    if bounded and not done:
        ws = [w for w in words if lo <= w["top"] <= hi]
        if ws:
            done.append(1)
            hs = [w["bottom"] - w["top"] for w in words if w["bottom"] > w["top"]]
            page_h = statistics.median(hs)
            print(f"page median h {page_h:.2f}")
            for w in sorted(ws, key=lambda w: (w["top"], w["x0"])):
                print(f"  {w['text']!r} x{w['x0']:.1f} top {w['top']:.2f} bot {w['bottom']:.2f} "
                      f"h {w['bottom'] - w['top']:.2f} tall {w['bottom'] - w['top'] > 2 * page_h}")
    out = orig(words, bounded)
    if bounded and len(done) == 1:
        done.append(2)
        # run 108: the lines the words above ended in
        for ln in out:
            if ln["bottom"] >= lo and ln["top"] <= hi:
                print(f"  LINE {ln['top']:.2f}-{ln['bottom']:.2f}: "
                      + " ".join(str(w["text"]) for w in ln["words"])[:140])
    return out


FI.page_lines = traced
sys.argv = ["fidelity_check.py", a.source, a.workbook, "--kind", "regular"]
F.main()
