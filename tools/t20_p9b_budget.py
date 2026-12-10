"""RUN T20 P9 attempt 2: re-judge the I4 "N columns, page edges allow M"
breaches of a checker JSON with today's page budget (counts only).

    backend\\.venv\\Scripts\\python.exe tools\\t20_p9b_budget.py docs\\t20_check\\p7_dev.json
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import fidelity_check as F  # noqa: E402

F.boot()
import fidelity_invariants as FI  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
d = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
ix = json.loads((F.CHECK / "dev" / "index.json").read_text(encoding="utf-8"))
cache = {}
still = gone = 0
for name, inv in sorted(d["files"].items()):
    for e in (inv.get("I4") or {}).get("examples", []):
        m = re.search(r": (\d+) columns, page edges allow (\d+)", e)
        if not m:
            continue
        key = name.rsplit(".", 1)[0]
        if key not in cache:
            rel = ix[key]
            src = Path(rel) if Path(rel).is_absolute() else F.ROOT / rel
            cache[key] = max(FI.page_levels(p)[2] for p in F.pages_of(src))
        n, old, new = int(m[1]), int(m[2]), cache[key]
        ok = n <= new
        gone += ok
        still += not ok
        print(f"{'ok ' if ok else 'BR '} {name[:44]:44} cols {n:3} budget {old:3} -> {new:3}")
print(f"budget breaches: {still + gone} -> {still}")
