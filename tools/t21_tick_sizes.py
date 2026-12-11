r"""RUN T21 P2: every tick box the page reading draws from a shape, with its size
against the page's text, when it is larger than `--over` text sizes.

    backend\.venv\Scripts\python.exe tools\t21_tick_sizes.py [--over 1.6]
"""
import argparse
import statistics
import sys
from pathlib import Path

R = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / "tools"))
import fidelity_check as F  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--over", type=float, default=1.6)
ap.add_argument("--index-dir", default=str(R / "docs/t21_check/dev37"))
ap.add_argument("--cache-dir", default=str(R / "docs/t21_check/cache24"))
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
F.CACHE = Path(a.cache_dir)
F.boot()
n = 0
for name, srcs, _w in F.dev_items(index_dir=a.index_dir):
    for p in F.pages_of(Path(srcs[0])):
        words = p.get("words") or []
        marks = [w for w in words if str(w["text"]) in ("[ ]", "[X]", "[x]", "[]")]
        if not marks:
            continue
        body = statistics.median(float(w.get("size") or 9) for w in words)
        n += len(marks)
        big = [w for w in marks if max(w["x1"] - w["x0"], w["bottom"] - w["top"]) > a.over * body]
        if big:
            print(name[:34], "p%s" % p["page"], "body %.1f" % body, "marks", len(marks), "big", len(big),
                  "; ".join("%s %.0fx%.0f at %.0f,%.0f %s" % (w["text"], w["x1"] - w["x0"], w["bottom"] - w["top"],
                                                          w["x0"], w["top"], w.get("origin")) for w in big[:6]))
print("marks in all:", n)
