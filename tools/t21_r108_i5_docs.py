r"""RUN T21 7B (run 108): the I5 reports of a few named DEV workbooks under the
current checker, one line each, so a checker correction can be measured on
the documents it touches before the full DEV checker runs.

    python tools\t21_r108_i5_docs.py --cache docs\t21_check\cache26 KIND=WORKBOOK=SOURCE ...
"""
import argparse
import contextlib
import io
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "backend"))
sys.stdout.reconfigure(encoding="utf-8")
ap = argparse.ArgumentParser()
ap.add_argument("items", nargs="+")
ap.add_argument("--cache", default="")
a = ap.parse_args()
if a.cache:
    os.environ["T21_PERC_CACHE"] = str(Path(a.cache).resolve())
import fidelity_check as F  # noqa: E402
F.boot()
import fidelity_invariants as FI  # noqa: E402

orig = FI._ex
got = []


def ex(d, k, s, n=6):
    if k == "I5":
        got.append(s)
    return orig(d, k, s, n)


FI._ex = ex
for item in a.items:
    kind, wb, src = item.split("=", 2)
    got.clear()
    with contextlib.redirect_stdout(io.StringIO()):
        F.check_file([Path(src)], Path(wb), kind)
    print(f"{kind:11s} I5 {len(got)}  {Path(wb).name}")
    for s in got:
        print("     ", s[:150])
