"""Split the backend test suite into N parallel CI shards, by test FILE.

    python tools/ci_split.py --shard 2 --of 4      # the files of shard 2, one per line
    python tools/ci_split.py --check --of 4        # union proof (exit 1 on any difference)
    python tools/ci_split.py --plan --of 4         # each shard's files and expected seconds

Weights come from tests/ci_durations.json ({test file: seconds}, measured;
docs/CI_SPEED_REPORT.md says how). A file the table does not know gets the
median weight, so a new test file still lands in exactly one shard. Files are
assigned longest first to the currently lightest shard (LPT); ties break on
the file name, so the split is the same on every runner.

The file list itself comes from `pytest --collect-only -q` with the project's
own pytest.ini, so the shards always partition exactly what a plain
`pytest` would run - never a hand-kept list.

--check collects every test id once for the whole suite and once per shard
and fails unless the shards' union equals the full collection with no id in
two shards and none missing. CI runs it on every push.

Within a shard the files run in name order, except tests/test_zz_* which run
last (test_zz_isolation_probe must see every module its run imported).
"""
from __future__ import annotations

import argparse
import json
import statistics
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DURATIONS = ROOT / "tests" / "ci_durations.json"


def collect(args: list[str] | None = None, extra: list[str] | None = None) -> list[str]:
    """Test ids pytest collects (same pytest.ini, same marker deselection)."""
    cmd = [sys.executable, "-m", "pytest", "--collect-only", "-q",
           "-p", "no:cacheprovider", *(extra or []), *(args or [])]
    out = subprocess.run(cmd, cwd=ROOT, capture_output=True)
    text = out.stdout.decode("utf-8", "replace")
    ids = [ln.strip() for ln in text.splitlines() if "::" in ln and not ln.startswith(" ")]
    if out.returncode not in (0, 5):        # 5 = nothing collected
        sys.stderr.write(text[-4000:] + out.stderr.decode("utf-8", "replace")[-4000:])
        raise SystemExit(f"collection failed (exit {out.returncode}): {' '.join(cmd)}")
    return ids


def file_of(test_id: str) -> str:
    return test_id.split("::", 1)[0]


def order(files) -> list[str]:
    return sorted(files, key=lambda f: (Path(f).name.startswith("test_zz_"), f))


def plan(n: int, extra=None) -> list[list[str]]:
    files = sorted({file_of(t) for t in collect(extra=extra)})
    known = json.loads(DURATIONS.read_text(encoding="utf-8")) if DURATIONS.exists() else {}
    default = statistics.median(known.values()) if known else 1.0
    weight = {f: float(known.get(f, default)) for f in files}
    shards = [[] for _ in range(n)]
    load = [0.0] * n
    for f in sorted(files, key=lambda f: (-weight[f], f)):
        k = min(range(n), key=lambda i: (load[i], i))
        shards[k].append(f)
        load[k] += weight[f]
    return [order(s) for s in shards], load


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--of", type=int, required=True)
    ap.add_argument("--shard", type=int)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--plan", action="store_true")
    ap.add_argument("-m", dest="marker", default=None,
                    help="marker expression, passed to every collection (e.g. 'not nightly')")
    a = ap.parse_args()
    extra = ["-m", a.marker] if a.marker else None
    shards, load = plan(a.of, extra)
    if a.shard:
        if not 1 <= a.shard <= a.of:
            raise SystemExit(f"--shard must be 1..{a.of}")
        print("\n".join(shards[a.shard - 1]))
        return 0
    if a.plan:
        for i, (s, w) in enumerate(zip(shards, load), 1):
            print(f"shard {i}: {len(s)} files, expected {w / 60:.1f} min")
        return 0
    if a.check:
        full = collect(extra=extra)
        seen: dict[str, int] = {}
        dups = []
        for i, s in enumerate(shards, 1):
            for t in collect(s, extra=extra):
                if t in seen:
                    dups.append((t, seen[t], i))
                seen.setdefault(t, i)
        missing = sorted(set(full) - set(seen))
        extra_ids = sorted(set(seen) - set(full))
        print(f"full collection: {len(full)} ids ({len(set(full))} distinct); "
              f"shard union: {len(seen)} ids; duplicates {len(dups)}; "
              f"missing {len(missing)}; not in full {len(extra_ids)}")
        for t in missing[:50]:
            print("  MISSING", t)
        for t in extra_ids[:50]:
            print("  EXTRA  ", t)
        for t, i, j in dups[:50]:
            print(f"  DUPLICATE {t} (shards {i} and {j})")
        ok = not missing and not extra_ids and not dups and len(full) == len(set(full))
        print("SPLIT CHECK:", "OK" if ok else "FAILED")
        return 0 if ok else 1
    ap.error("one of --shard, --plan, --check")
    return 2


if __name__ == "__main__":
    sys.exit(main())
