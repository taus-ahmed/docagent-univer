r"""RUN T21 7B (run 86): every example of ONE invariant for one DEV document
in two workbooks, and the examples only one of them has.

    python tools\t21_inv_examples_two.py --cache docs\t21_check\cache26 --kind regular INV DOCKEY WB_A WB_B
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
ap.add_argument("inv")
ap.add_argument("doc")
ap.add_argument("a")
ap.add_argument("b")
ap.add_argument("--cache", default="")
ap.add_argument("--kind", default="regular")
a = ap.parse_args()
if a.cache:
    os.environ["T21_PERC_CACHE"] = str(Path(a.cache).resolve())
import fidelity_check as F  # noqa: E402
import t20_dev_build as B  # noqa: E402

split = json.loads((ROOT / "docs" / "t20_check" / "split.json").read_text(encoding="utf-8"))
dev = split["dev"] if isinstance(split, dict) else split
src = next(B.resolve(r) for r in dev if B.key_of(B.resolve(r)).startswith(a.doc))
ex = []
for wb in (a.a, a.b):
    r = F.check_file([src], Path(wb), a.kind)[0][a.inv]
    ex.append(r.get("all_examples") or r["examples"])
    print(wb, r["breaches"], "breaches,", len(ex[-1]), "examples")
if a.a == a.b:  # run 87: one workbook given twice -> print its examples
    for e in ex[0][:20]:
        print(" ", e)
print("only in A:", [e for e in ex[0] if e not in ex[1]])
print("only in B:", [e for e in ex[1] if e not in ex[0]])
