"""RUN T20 Phase 11: the HELD-OUT documents, opened once.

    backend\\.venv\\Scripts\\python.exe tools\\t20_heldout.py

Phase 0 recorded the held-out side by count and sha256 only. This finds the
files on disk whose hash is in that list (the same collection rule,
tools/t20_split.py) and writes docs/t20_check/heldout_list.json: the paths,
for tools/t20_dev_build.py --list. Prints the count found against the count
recorded; never the names."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))


def main():
    import t20_split as S
    split = json.loads(S.OUT.read_text(encoding="utf-8"))
    want = set(split["held_out_sha256"])
    rel = lambda p: p.relative_to(ROOT).as_posix() if ROOT in p.parents else p.as_posix()  # noqa: E731
    found = sorted(rel(p) for p, h in S.collect() if h in want)
    out = ROOT / "docs" / "t20_check" / "heldout_list.json"
    out.write_text(json.dumps(found, indent=1), encoding="utf-8")
    # the same list with absolute paths: a build run from a copy of the
    # baseline code (another folder) resolves nothing against this repo
    absolute = [p if Path(p).is_absolute() else (ROOT / p).as_posix() for p in found]
    out.with_name("heldout_list_abs.json").write_text(json.dumps(absolute, indent=1), encoding="utf-8")
    print(f"held out recorded {split['held_out_count']}, found on disk {len(found)}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
