"""RUN T20 phase 0: the golden snapshot (RULE A / RULE B baseline).

    backend\\.venv\\Scripts\\python.exe tools\\t20_golden.py snapshot
    backend\\.venv\\Scripts\\python.exe tools\\t20_golden.py stats  [FOLDER]

`snapshot`: the T19 outputs ARE this code's outputs (T19 P4 rebuilt every
golden document and found 0 differences; no engine file changed after P4), so
they are copied, not rebuilt: docs/t19_golden/base/{v2,probe} and the batches
as the routes build them now (docs/t19_golden/p4check/batches) go to
docs/t20_golden/base; the manifest of hashes is docs/t20_golden/manifest.json.

`stats`: per download kind, the sheet column counts, merged ranges and merged
numbers (tools/golden_diff.py `stats`)."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
T19 = ROOT / "docs" / "t19_golden"
OUT = ROOT / "docs" / "t20_golden"
PY = sys.executable


def snapshot():
    base = OUT / "base"
    for src, dst in ((T19 / "base" / "v2", base / "v2"), (T19 / "base" / "probe", base / "probe"),
                     (T19 / "p4check" / "batches", base / "batches")):
        if dst.exists():
            shutil.rmtree(dst)
        shutil.copytree(src, dst)
    r = subprocess.run([PY, str(ROOT / "tools" / "golden_diff.py"), str(base), str(OUT / "manifest.json"), "--manifest"],
                       capture_output=True)
    print(r.stdout.decode("utf-8").strip())
    r = subprocess.run([PY, str(ROOT / "tools" / "golden_diff.py"), str(base), str(base), "--md", str(OUT / "selfdiff.md")],
                       capture_output=True)
    print(r.stdout.decode("utf-8").strip().splitlines()[-1], "exit", r.returncode)


def stats(folder):
    sys.path.insert(0, str(ROOT / "tools"))
    import golden_diff as G
    agg = defaultdict(lambda: [0, 0, 0, 0])
    for k, p in G.files(folder).items():
        kind = k.rsplit("/", 1)[-1].split(".", 1)[1].replace(".xlsx", "")
        if "--per-file" in sys.argv:
            print(k, [(s["sheet"][:20], s["columns"], s["merged"], s["merged_numbers"]) for s in G.stats(p)
                      if s["sheet"] not in ("Layout check", "Legend")])
            continue
        for s in G.stats(p):
            a = agg[kind]
            a[0] += 1
            a[1] += s["columns"]
            a[2] += s["merged"]
            a[3] += s["merged_numbers"]
    print("download | sheets | columns | merged ranges | merged numbers")
    for k, (n, c, m, mn) in sorted(agg.items()):
        print(f"{k} | {n} | {c} | {m} | {mn}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1] == "snapshot":
        snapshot()
    else:
        stats(sys.argv[2] if len(sys.argv) > 2 else str(OUT / "base"))
