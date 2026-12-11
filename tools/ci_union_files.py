"""The files of `ci_split.py --shard 1..N` against every test file in the tree.

    backend\\.venv\\Scripts\\python.exe tools\\ci_union_files.py [--of 4] [--since 6cfe360]

`ci_split.py --check` compares test ids with what pytest collects; this compares
the shard lists with the test_*.py files git knows (tracked, or new and not
ignored), so a file pytest silently does not collect is seen too. It also lists
the files without a measured duration (they get the median weight) with their
shard, and, with --since, the files added after that commit. Exit 1 when a file
is in no shard, in two, or in a shard but not in the tree."""
from __future__ import annotations

import argparse
import json
import statistics
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def lines(*cmd) -> list[str]:
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True)
    if r.returncode:
        raise SystemExit((r.stdout + r.stderr).decode("utf-8", "replace"))
    return [x.strip() for x in r.stdout.decode("utf-8").splitlines() if x.strip()]


def tests_only(files) -> set[str]:
    return {f for f in files if Path(f).name.startswith("test_") and f.endswith(".py")}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--of", type=int, default=4)
    ap.add_argument("--since", default="")
    a = ap.parse_args()
    shards = [lines(sys.executable, "tools/ci_split.py", "--shard", str(k), "--of", str(a.of))
              for k in range(1, a.of + 1)]
    union = [f for s in shards for f in s]
    where = {f: k for k, s in enumerate(shards, 1) for f in s}
    tree = tests_only(lines("git", "ls-files", "--cached", "--others", "--exclude-standard", "tests"))
    known = json.loads((ROOT / "tests" / "ci_durations.json").read_text(encoding="utf-8"))
    lost, ghost = sorted(tree - set(union)), sorted(set(union) - tree)
    untimed = sorted(set(union) - set(known))
    print(f"files per shard: {[len(s) for s in shards]}; sum {len(union)}, distinct {len(where)}")
    print(f"test_*.py files in the tree: {len(tree)}")
    print(f"in the tree, in no shard: {lost}")
    print(f"in a shard, not in the tree: {ghost}")
    print(f"durations table: {len(known)} files; named there but gone: {sorted(set(known) - tree)}")
    if a.since:
        new = sorted(tree - tests_only(lines("git", "ls-tree", "-r", "--name-only", a.since, "tests")))
        print(f"added after {a.since}: {len(new)}; of them in no shard: {[f for f in new if f not in where]}")
    print(f"without a duration: {len(untimed)}, each weighted {statistics.median(known.values()):.2f} s (the median)")
    for f in untimed:
        print(f"  shard {where[f]}  {f}")
    ok = not lost and not ghost and len(union) == len(where)
    print("FILE UNION:", "OK" if ok else "FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
