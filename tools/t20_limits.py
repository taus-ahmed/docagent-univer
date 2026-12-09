"""RUN T20: write a set's checker limits from its first baseline (never loosened afterwards).

    backend\\.venv\\Scripts\\python.exe tools\\t20_limits.py verify|dev

Reads docs/t20_check/baseline_<set>.json, writes docs/t20_check/limits_<set>.json
unless it exists (a limit is set once, from the first run; a later phase may
only LOWER it, by hand, with the reason in docs/T20_PROGRESS.md)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

CHECK = Path(__file__).resolve().parent.parent / "docs" / "t20_check"


def main():
    s = sys.argv[1]
    out = CHECK / f"limits_{s}.json"
    if out.exists():
        print(out.name, "exists: limits are never rewritten from a later run")
        return 1
    tot = json.loads((CHECK / f"baseline_{s}.json").read_text(encoding="utf-8"))["totals"]
    lim = {k: {i: n for i, n in sorted(v.items())} for k, v in tot.items() if v}
    out.write_text(json.dumps(lim, indent=1), encoding="utf-8", newline="\n")
    print("wrote", out.name, {k: sum(v.values()) for k, v in lim.items()})
    return 0


if __name__ == "__main__":
    sys.exit(main())
