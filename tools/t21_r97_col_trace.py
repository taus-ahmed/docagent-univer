r"""RUN T21 7B (run 97, one-off): every `column_of` / `anchored_column` call
for words whose text matches --words, with the table's columns, while the
matching DEV document builds (switches set in this process only).

    python tools\t21_r97_col_trace.py --match fidelity_brokerage --words "^(Foreign|Stock|2)$" --set ...
"""
import argparse
import importlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import t20_dev_build as B  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--match", required=True)
ap.add_argument("--words", required=True)
ap.add_argument("--xmin", type=float, default=0)
ap.add_argument("--set", action="append", default=[])
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
add_legend, structure_result, _ign = B._boot()
import structure_geometry as G  # noqa: E402
for s in a.set:
    name, val = s.split("=", 1)
    mod, attr = name.rsplit(".", 1)
    setattr(importlib.import_module(mod), attr, val.strip() == "True")
_co, _ac = G.column_of, G.anchored_column
seen = set()


def co(word, cols):
    r = _co(word, cols)
    if re.search(a.words, str(word.get("text"))) and word["x0"] >= a.xmin:
        key = (word["id"], tuple((round(c["x0"]), round(c["x1"])) for c in cols), r)
        if key not in seen:
            seen.add(key)
            print("column_of", word["text"], round(word["x0"]), round(word["x1"]), round(word["top"], 1), "->", r,
                  [(round(c["x0"]), round(c["x1"]), c.get("align")) for c in cols])
    return r


def ac(word, ci, cols, taken):
    r = _ac(word, ci, cols, taken)
    if r != ci and re.search(a.words, str(word.get("text"))):
        print("anchored", word["text"], ci, "->", r, sorted(taken))
    return r


G.column_of, G.anchored_column = co, ac
split = json.loads((ROOT / "docs" / "t20_check" / "split.json").read_text(encoding="utf-8"))
dev = split["dev"] if isinstance(split, dict) else split
for rel in dev:
    p = B.resolve(rel)
    if re.search(a.match, B.key_of(p)):
        structure_result([(p.name, None, str(p))], renderer="regular")
        print(p.name)
