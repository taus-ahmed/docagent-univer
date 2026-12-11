"""RUN T21 Phase 4: build Organized and/or As Printed as tools/t20_dev_build.py
does, and record where ONE engine pass that returns a count fires (any
`module.function` whose return value is the number of cells it changed).
`--off` builds with the pass switched off in the worker processes only (the
A/B for the documents it touches).

    backend\\.venv\\Scripts\\python.exe tools\\t21_rule_build.py --rule column_ladder.end_with_neighbours
        --out DIR [--list L.json] [--rend as_printed] [--off] [--report R.json]
"""
from __future__ import annotations

import argparse
import importlib
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
import t20_dev_build as B  # noqa: E402
from t21_pool import FLAG, default_workers, run_pool, worker_loop  # noqa: E402

_wrapped = False
FIRED = [0]


def build(task):
    global _wrapped
    B._boot()
    if not _wrapped:
        mod_name, fn = os.environ["T21_RULE"].rsplit(".", 1)
        mod = importlib.import_module(mod_name)
        real = getattr(mod, fn)

        def rule(*a, **k):
            n = 0 if os.environ.get("T21_RULE_OFF") else real(*a, **k)
            FIRED[0] += int(n or 0)
            return n
        setattr(mod, fn, rule)
        _wrapped = True
    FIRED[0] = 0
    r = B.build_one(task)
    r["fired"] = FIRED[0]
    return r


def main():
    if FLAG in sys.argv:
        return worker_loop(build)
    ap = argparse.ArgumentParser()
    ap.add_argument("--rule", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--list", default="")
    ap.add_argument("--rend", default="regular,as_printed")
    ap.add_argument("--off", action="store_true")
    ap.add_argument("--report", default="")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    os.environ["T21_RULE"] = a.rule                 # inherited by the workers
    if a.off:
        os.environ["T21_RULE_OFF"] = "1"
    todo = json.loads(Path(a.list).read_text(encoding="utf-8")) if a.list else \
        json.loads((ROOT / "docs" / "t20_check" / "split.json").read_text(encoding="utf-8"))["dev"]
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    index, tasks = {}, []
    for rel in todo:
        p = B.resolve(rel)
        k = B.key_of(p)
        index[k] = rel
        for rend in a.rend.split(","):
            tasks.append({"rel": rel, "rend": rend, "xlsx": str(out / f"{k}.{rend}.xlsx"),
                          "key": k, "size": p.stat().st_size})
    (out / "index.json").write_text(json.dumps(index, indent=1), encoding="utf-8")
    tasks.sort(key=lambda t: -t["size"])
    t0, fired, fail = time.time(), {}, 0
    for t, r in run_pool(tasks, Path(__file__), workers=default_workers(), timeout=3600):
        if not r.get("ok"):
            fail += 1
            print(f"{t['key']} {t['rend']}: FAILED {r.get('error')}", flush=True)
        if r.get("fired"):
            fired.setdefault(t["rel"], {})[t["rend"]] = r["fired"]
    print(f"{len(tasks)} builds, {fail} failed, {time.time() - t0:.0f} s; fired in {len(fired)} documents")
    for rel, v in sorted(fired.items()):
        print(f"  {Path(rel).name}: {v}")
    if a.report:
        Path(a.report).write_text(json.dumps(fired, indent=1), encoding="utf-8")
    return int(bool(fail))


if __name__ == "__main__":
    sys.exit(main())
