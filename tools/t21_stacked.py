r"""RUN T21 P1: letters printed one under another (a word set vertically) on every
DEV document: runs of single letters sharing an x centre, each directly under
the one before. Counts per document and the words they spell.

    python tools\t21_stacked.py --index-dir docs\t21_check\dev6 [--show 4]
"""
from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fidelity_check as F  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--index-dir", required=True)
ap.add_argument("--show", type=int, default=4)
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
F.boot()
import letter_spacing as LS  # noqa: E402

tot = Counter()
for name, srcs, _wbs in F.dev_items(index_dir=a.index_dir):
    got = []
    for p in F.pages_of(Path(srcs[0])):
        for run in LS.stacked_runs([w for w in p.get("words") or [] if str(w.get("text") or "").strip()]):
            got.append((p["page"], "".join(w["text"] for w in run), round(run[0]["x0"]), round(run[0]["top"]),
                        [round((float(b["bottom"]) - float(c["bottom"])) / LS._size(c), 2)
                         for c, b in zip(run, run[1:])]))
    if got:
        tot[name] = len(got)
        print(f"{name[:40]:40} {len(got):3} {got[:a.show]}")
print(sum(tot.values()), "runs in", len(tot), "documents")
