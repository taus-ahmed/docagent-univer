r"""RUN T21 (Phase 7B): I5 breaches per document and download in two checker
JSONs, side by side, to tell cases that are new from cases already listed.

    python tools\t21_7b_i5_diff.py OLD.json NEW.json [INVARIANT, default I5]
"""
import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
INV = sys.argv[3] if len(sys.argv) > 3 else "I5"


def counts(path):
    files = json.loads(Path(path).read_text(encoding="utf-8"))["files"]
    out = {}
    for key, v in files.items():
        got = v.get(INV) if isinstance(v, dict) else None
        if got and got.get("breaches"):
            out[key] = got["breaches"]
    return out


old, new = counts(sys.argv[1]), counts(sys.argv[2])
tot = {"old": 0, "new": 0}
for key in sorted(set(old) | set(new)):
    a, b = old.get(key, 0), new.get(key, 0)
    tot["old"] += a
    tot["new"] += b
    mark = "NEW" if not a else ("gone" if not b else ("" if a == b else "changed"))
    print(f"{a:3d} -> {b:3d}  {mark:7s} {key}")
print(f"total {tot['old']} -> {tot['new']}")
