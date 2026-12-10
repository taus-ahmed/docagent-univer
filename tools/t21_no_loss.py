"""RUN T21 I20 NO-LOSS between two built sets: for every workbook name in
both folders, the multiset of shown values must be equal.

    backend\\.venv\\Scripts\\python.exe tools\\t21_no_loss.py BEFORE_DIR AFTER_DIR [--kind as_printed|regular]

Exit 1 when any workbook lost or gained a value.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fidelity_check as F  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("before")
    ap.add_argument("after")
    ap.add_argument("--kind", default="")
    a = ap.parse_args()
    F.boot()
    import openpyxl
    import fidelity_invariants as FI
    pat = f"*.{a.kind}.xlsx" if a.kind else "*.xlsx"
    names = sorted(p.name for p in Path(a.before).glob(pat))
    bad = n = 0
    for name in names:
        q = Path(a.after) / name
        if not q.exists():
            print(f"MISSING in after: {name}")
            bad += 1
            continue
        r = FI.no_loss(openpyxl.load_workbook(Path(a.before) / name), openpyxl.load_workbook(q))
        n += 1
        if r["breaches"]:
            bad += 1
            print(f"I20 {name}: lost {r['lost']} added {r['added']}: {'; '.join(r['examples'])}")
    print(f"I20 no-loss: {n} workbooks compared, {bad} with a difference")
    return int(bool(bad))


if __name__ == "__main__":
    sys.exit(main())
