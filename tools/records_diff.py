"""Which keys differ between the engine records (.json) of two golden folders.

    backend\\.venv\\Scripts\\python.exe tools\\records_diff.py OLD NEW [--ignore REGEX]

Beside tools/golden_diff.py, which compares only what the workbooks show. Prints
each differing path with the list positions written as [], how often it differs
and one example. `--ignore`: paths that differ between two runs of the same
code (seconds). Exit 0 only when nothing else differs."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path


def walk(a, b, at=""):
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            yield from walk(a.get(k, "<absent>"), b.get(k, "<absent>"), f"{at}.{k}")
    elif isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        for x, y in zip(a, b):
            yield from walk(x, y, at + "[]")
    elif a != b:
        yield at, a, b


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("old")
    ap.add_argument("new")
    ap.add_argument("--ignore", default="")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    old, new = ({p.relative_to(d).as_posix(): p for p in Path(d).rglob("*.json") if p.name != "calls.json"}
                for d in (a.old, a.new))
    if not old:
        print("no record in", a.old)
        return 2
    found, ignored, files = {}, 0, set(old) ^ set(new)
    for k in sorted(set(old) & set(new)):
        x, y = (json.loads(d[k].read_text(encoding="utf-8")) for d in (old, new))
        for at, p, q in walk(x, y):
            if a.ignore and re.search(a.ignore, at):
                ignored += 1
                continue
            n, eg = found.get(at, (0, f"{k}: {str(p)[:70]!r} -> {str(q)[:70]!r}"))
            found[at] = (n + 1, eg)
    for at, (n, eg) in sorted(found.items()):
        print(f"{n:5}  {at}   {eg}")
    print(f"{len(old)} record files; in one folder only: {sorted(files)}; "
          f"{sum(n for n, _ in found.values())} differences, {ignored} ignored")
    return int(bool(found or files))


if __name__ == "__main__":
    sys.exit(main())
