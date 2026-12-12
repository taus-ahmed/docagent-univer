r"""RUN T21 7B (run 93, one-off): build one DEV document's As Printed and print
what `printed_rows.group_rows` is given (each line's BODY box) and the rows it
returns, for the items whose box lies between --top and --bottom.

    python tools\t21_r93_rows_dbg.py --match irs_1099int_mod3 --top 50 --bottom 130 --out docs\t21_check\r93_dbg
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
ap.add_argument("--match", required=True)
ap.add_argument("--top", type=float, default=0)
ap.add_argument("--bottom", type=float, default=99999)
ap.add_argument("--out", required=True)
ap.add_argument("--set", action="append", default=[])
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
B._boot()
import importlib  # noqa: E402
for s in a.set:
    name, val = s.split("=", 1)
    mod, attr = name.rsplit(".", 1)
    setattr(importlib.import_module(mod), attr, val.strip() == "True")
import printed_rows as PR  # noqa: E402

orig = PR.group_rows


def spy(items):
    rows = orig(items)
    sel = [i for i, it in enumerate(items) if it["bottom"] >= a.top and it["top"] <= a.bottom]
    if sel:
        print("--- group_rows", file=sys.stderr)
        for r in rows:
            r2 = [i for i in r if i in sel]
            if r2:
                print("  ROW", [(i, round(items[i]["top"], 1), round(items[i]["bottom"], 1),
                                 round(items[i].get("x0", 0), 1)) for i in r2], file=sys.stderr)
    return rows


PR.group_rows = spy
split = json.loads((ROOT / "docs" / "t20_check" / "split.json").read_text(encoding="utf-8"))
dev = split["dev"] if isinstance(split, dict) else split
out = Path(a.out)
out.mkdir(parents=True, exist_ok=True)
for rel in dev:
    if re.search(a.match, rel):
        p = B.resolve(rel)
        x = out / f"{B.key_of(p)}.as_printed.xlsx"
        print(x.name, B.build_one({"rel": rel, "rend": "as_printed", "xlsx": str(x)}))
