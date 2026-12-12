r"""RUN T21 7B (run 82): probe - build the matching DEV documents with one or
more engine switches set in THIS process only (the engine files are not
changed), for either download or both.

    python tools\t21_switch_probe.py --out docs\t21_check\r82_oh --match REGEX ^
        --set structure_engine.ONE_HEIGHT_RECORDS=True [--kind regular|as_printed]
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
ap.add_argument("--out", required=True)
ap.add_argument("--match", required=True)
ap.add_argument("--set", action="append", default=[], help="module.NAME=True|False")
ap.add_argument("--kind", choices=["regular", "as_printed", ""], default="")
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")

B._boot()
for s in a.set:
    name, val = s.split("=", 1)
    mod, attr = name.rsplit(".", 1)
    m = importlib.import_module(mod)
    assert hasattr(m, attr), f"no switch {name}"
    setattr(m, attr, val.strip() == "True")
    print(f"{name} = {getattr(m, attr)}")
split = json.loads((ROOT / "docs" / "t20_check" / "split.json").read_text(encoding="utf-8"))
dev = split["dev"] if isinstance(split, dict) else split
out = Path(a.out)
out.mkdir(parents=True, exist_ok=True)
kinds = [a.kind] if a.kind else ["regular", "as_printed"]
for rel in dev:
    if not re.search(a.match, rel):
        continue
    p = B.resolve(rel)
    for k in kinds:
        x = out / f"{B.key_of(p)}.{k}.xlsx"
        r = B.build_one({"rel": rel, "rend": k, "xlsx": str(x)})
        print(x.name, r, flush=True)
