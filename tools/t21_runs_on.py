r"""RUN T21: every place in the DEV documents where a table column edge no longer
cuts a running text in As Printed (`as_printed._runs_on`): document, page, the
line, with `|` where it used to be cut. One line each, for reading by eye.

    python tools\t21_runs_on.py [--match prefix] [--max 200]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import fidelity_check as F  # noqa: E402

F.boot()
sys.stdout.reconfigure(encoding="utf-8")
import as_printed as AP  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--index-dir", required=True)
ap.add_argument("--match", default="")
ap.add_argument("--max", type=int, default=200)
a = ap.parse_args()
real, hits = AP._runs_on, []


def spy(x, y, starts):
    got = real(x, y, starts)
    if got:
        hits.append((x, y))
    return got


AP._runs_on = spy
total = docs = 0
for name, srcs, _wbs in F.dev_items(index_dir=a.index_dir):
    if a.match and not name.startswith(a.match):
        continue
    hits.clear()
    try:
        AP.build({"pages": F.pages_of(srcs[0])}, "x")
    except Exception as e:  # noqa: BLE001 - one file, never the run
        print(name, type(e).__name__, e)
        continue
    total += len(hits)
    docs += bool(hits)
    for x, y in hits[:12] if total < a.max else []:
        print(f"{name[:40]:40} y{x['top']:.0f} {x['text']} | {y['text']}")
print(total, "places in", docs, "documents")
