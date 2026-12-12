r"""RUN T21 7B (run 80): the checker on the workbooks of SEVERAL folders for
the DEV documents they share - per document and invariant, the breach count
in each folder side by side, and the examples of every count that differs.

    python tools\t21_check_subset.py --cache docs\t21_check\cache26 DIR_A DIR_B [--kind as_printed]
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
ap.add_argument("dirs", nargs="+")
ap.add_argument("--cache", default="")
ap.add_argument("--kind", default="as_printed")
a = ap.parse_args()
if a.cache:
    os.environ["T21_PERC_CACHE"] = str(Path(a.cache).resolve())
import fidelity_check as F  # noqa: E402
import t20_dev_build as B  # noqa: E402

split = json.loads((ROOT / "docs" / "t20_check" / "split.json").read_text(encoding="utf-8"))
dev = split["dev"] if isinstance(split, dict) else split
src_of = {}
for rel in dev:
    p = B.resolve(rel)
    src_of[B.key_of(p)] = p
dirs = [Path(d) for d in a.dirs]
names = sorted(set.intersection(*[{x.name for x in d.glob(f"*.{a.kind}.xlsx")} for d in dirs]))
tot = [dict() for _ in dirs]
for n in names:
    key = n[: -len(f".{a.kind}.xlsx")]
    if key not in src_of:
        print("no source:", n)
        continue
    res = [F.check_file([src_of[key]], d / n, a.kind)[0] for d in dirs]
    for k in res[0]:
        counts = [r[k]["breaches"] for r in res]
        for t, c in zip(tot, counts):
            t[k] = t.get(k, 0) + c
        if len(set(counts)) > 1:
            print(f"{key[:40]:40} {k:4} {' -> '.join(map(str, counts))}")
            for r in res:
                print("     ", "; ".join(r[k]["examples"][:3])[:200])
print("TOTAL", {k: [t.get(k, 0) for t in tot] for k in tot[0] if any(t.get(k) for t in tot)})
