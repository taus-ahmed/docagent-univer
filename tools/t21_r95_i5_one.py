r"""RUN T21 7B (run 95): the checker's I5 examples for ONE DEV document in one
built folder.

    python tools\t21_r95_i5_one.py --cache docs\t21_check\cache26 DIR NAME_PART --kind regular
"""
import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.stdout.reconfigure(encoding="utf-8")
ap = argparse.ArgumentParser()
ap.add_argument("dir")
ap.add_argument("part")
ap.add_argument("--cache", default="")
ap.add_argument("--kind", default="as_printed")
ap.add_argument("--inv", default="I5")
a = ap.parse_args()
if a.cache:
    os.environ["T21_PERC_CACHE"] = str(Path(a.cache).resolve())
import fidelity_check as F  # noqa: E402
import t20_dev_build as B  # noqa: E402

split = json.loads((ROOT / "docs" / "t20_check" / "split.json").read_text(encoding="utf-8"))
dev = split["dev"] if isinstance(split, dict) else split
for rel in dev:
    p = B.resolve(rel)
    key = B.key_of(p)
    if a.part not in key:
        continue
    wb = Path(a.dir) / f"{key}.{a.kind}.xlsx"
    if not wb.exists():
        continue
    r = F.check_file([p], wb, a.kind)[0]
    print(key, a.inv, r[a.inv]["breaches"])
    for e in r[a.inv]["examples"]:
        print("   ", e[:220])
