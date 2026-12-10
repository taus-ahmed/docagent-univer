"""RUN T20 Phase 9 (attempt 2): I4 breaches by kind, counts only.

    backend\\.venv\\Scripts\\python.exe tools\\t20_p9b_i4.py docs\\t20_check\\p7_dev.json
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path


def main(path):
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    kinds = Counter()
    per = Counter()
    ex = []
    for name, inv in d["files"].items():
        i4 = inv.get("I4") or {}
        for e in i4.get("examples", []):
            k = "share-no-row" if "share no row" in e else "budget"
            kinds[(name.rsplit(".", 1)[-1], k)] += 1
            ex.append((name, e))
        if i4.get("breaches"):
            per[name] += i4["breaches"]
    for k, n in sorted(kinds.items()):
        print(k, n)
    for name, n in per.most_common(25):
        print(n, name)


if __name__ == "__main__":
    main(sys.argv[1])
