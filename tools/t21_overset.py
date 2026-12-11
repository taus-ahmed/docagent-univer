"""RUN T21 Phase 2: every place where two neighbouring words of one printed line
overlap side by side and are set in clearly different type sizes (two texts
placed independently, e.g. a title printed over the end of a small line).

    backend\\.venv\\Scripts\\python.exe tools\\t21_overset.py --cache-dir docs\\t21_check\\cache24
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import fidelity_check as FC  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--index-dir", default=str(ROOT / "docs/t21_check/dev0"))
ap.add_argument("--cache-dir", default=str(FC.CACHE))
a = ap.parse_args()
FC.CACHE = Path(a.cache_dir)
sys.stdout.reconfigure(encoding="utf-8")
FC.boot()
import overset as OV  # noqa: E402
import structure_geometry as G  # noqa: E402

ix = json.loads((Path(a.index_dir) / "index.json").read_text(encoding="utf-8"))
n = 0
for k, rel in sorted(ix.items()):
    for p in FC.pages_of(Path(rel) if Path(rel).is_absolute() else ROOT / rel):
        for ln in p.get("lines") or []:
            ws = G._words_of(p, ln)
            for i, (x, y) in enumerate(zip(ws, ws[1:])):
                if OV.set_over(x, y):
                    n += 1
                    print(k[:40], "p", p["page"], "|", " ".join(w["text"] for w in ws[max(0, i - 3):i + 1]),
                          "||", " ".join(w["text"] for w in ws[i + 1:i + 5]))
print("places:", n)
