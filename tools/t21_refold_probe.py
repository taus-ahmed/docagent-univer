r"""RUN T21 7B (run 79): probe - run the column fold once more AFTER the head
and foot line rules (run 77 centred, run 78 flush right), which free columns
the earlier fold could not see. Builds As Printed for the listed documents
with as_printed.REFOLD_AFTER_LINES switched on in this process only.

    python tools\t21_refold_probe.py --out docs\t21_check\r79_refold --match REGEX
"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import t20_dev_build as B  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--match", required=True)
ap.add_argument("--lines", action="store_true",
                help="run 80: also switch the two line rules ON (stacked facts)")
ap.add_argument("--no-refold", action="store_true")
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")

B._boot()
import as_printed as AP  # noqa: E402  (on sys.path after the boot)

AP.REFOLD_AFTER_LINES = not a.no_refold  # the engine's own pass (run 79), switched on here only
if a.lines:
    AP.CENTRED_HEAD = AP.FLUSH_RIGHT_RUNS = True
split = json.loads((ROOT / "docs" / "t20_check" / "split.json").read_text(encoding="utf-8"))
dev = split["dev"] if isinstance(split, dict) else split
out = Path(a.out)
out.mkdir(parents=True, exist_ok=True)
for rel in dev:
    if not re.search(a.match, rel):
        continue
    p = B.resolve(rel)
    x = out / f"{B.key_of(p)}.as_printed.xlsx"
    r = B.build_one({"rel": rel, "rend": "as_printed", "xlsx": str(x)})
    print(x.name, r)
