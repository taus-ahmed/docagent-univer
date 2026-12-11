r"""RUN T21: where the time goes when one document is laid out (perception, then
the two layouts), the 14 functions with the most own time.

    python tools\t21_where_slow.py SOURCE.pdf [--pages 2,3] [--step read|as_printed|regular]
"""
from __future__ import annotations

import argparse
import cProfile
import pstats
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fidelity_check as F  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("source")
ap.add_argument("--pages", default="")
ap.add_argument("--step", default="read")
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
F.boot()
import as_printed as AP  # noqa: E402
import perception as P  # noqa: E402
import structure_engine as S  # noqa: E402

pages = [int(x) for x in a.pages.split(",") if x] or None
pr = cProfile.Profile()
t = time.time()
if a.step == "read":
    pr.enable()
perc = P.read_document(a.source, pages=pages, ocr=False)
pr.disable()
print(f"read {time.time() - t:.1f} s; words {[len(p['words']) for p in perc['pages']]}, "
      f"hidden {[len(p.get('hidden') or []) for p in perc['pages']]}", flush=True)
for step, build in (("as_printed", AP.build), ("regular", S.layout_document)):
    if a.step == step:
        t = time.time()
        pr.enable()
        build(perc)
        pr.disable()
        print(f"{step} {time.time() - t:.1f} s", flush=True)
pstats.Stats(pr).sort_stats("tottime").print_stats(14)
