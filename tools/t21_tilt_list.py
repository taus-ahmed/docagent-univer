r"""RUN T21 P1 (E7): text printed at a tilt, per page of the DEV set: the angle
(degrees, tenth), glyphs, separate baselines and the first words.

    python tools\t21_tilt_list.py --index-dir docs\t21_check\dev7
"""
from __future__ import annotations

import argparse
import math
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fidelity_check as F  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--index-dir", required=True)
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
F.boot()
import pdfplumber  # noqa: E402

n = 0
for s in sorted({str(s[0]) for _n, s, _w in F.dev_items(index_dir=a.index_dir)}):
    if Path(s).suffix.lower() != ".pdf":
        continue
    with pdfplumber.open(s) as pdf:
        for pg in pdf.pages:
            by = defaultdict(list)
            for c in pg.chars:
                m = c.get("matrix")
                if m and str(c["text"]).strip():
                    by[round(math.degrees(math.atan2(m[1], m[0])), 1)].append(c)
            total = sum(map(len, by.values()))
            for ang, cs in sorted(by.items(), key=lambda kv: -len(kv[1])):
                if ang % 90 == 0:
                    continue
                t = math.radians(ang)
                bases = {round(-c["matrix"][4] * math.sin(t) + c["matrix"][5] * math.cos(t)) for c in cs}
                n += 1
                print(f"{Path(s).name[:36]:36} p{pg.page_number} {ang:7} deg {len(cs):5} of {total:5} "
                      f"glyphs, {len(bases):3} lines: {''.join(c['text'] for c in cs[:40])!r}")
print(n, "tilted groups")
