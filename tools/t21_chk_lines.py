r"""RUN T21 7B: the CHECKER's printed lines (FI.page_lines, bounded) whose
text holds a pattern, each word with x0 / x1 / top / bottom / origin.

    python tools\t21_chk_lines.py SOURCE --find "Taken|Bought" [--cache-dir DIR]
"""
import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fidelity_check as F  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("source")
ap.add_argument("--find", required=True)
ap.add_argument("--cache-dir", default="")
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
F.boot()
if a.cache_dir:
    F.CACHE = Path(a.cache_dir)
import fidelity_invariants as FI  # noqa: E402

for p in F.pages_of(Path(a.source)):
    lines = FI.page_lines([w for w in p.get("words") or [] if str(w.get("text") or "").strip()], bounded=True)
    for ln in lines:
        txt = " ".join(str(w["text"]) for w in ln["words"])
        if re.search(a.find, txt):
            print(f"p{p['page']} top {ln['top']:.1f}:",
                  " ".join(f"{w['text']}[{w['x0']:.0f}-{w['x1']:.0f} {w['top']:.1f}/{w['bottom']:.1f} {w.get('origin', '')[:3]}]"
                           for w in ln["words"])[:400])
