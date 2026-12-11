"""RUN T21: I20 for the workbooks of a partial build - each workbook of AFTER
against the same name in the first BEFORE folder that has it, per download
(`--ap` and `--org` folders, first hit wins). Lost values are listed.

    backend\\.venv\\Scripts\\python.exe tools\\t21_gain.py AFTER --ap DIR [DIR ...] --org DIR [DIR ...]"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fidelity_check as F  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("after")
    ap.add_argument("--ap", nargs="+", required=True)
    ap.add_argument("--org", nargs="+", required=True)
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    F.boot()
    import openpyxl
    import fidelity_invariants as FI
    lost_any = 0
    for q in sorted(Path(a.after).glob("*.xlsx")):
        dirs = a.ap if ".as_printed." in q.name else a.org
        old = next((Path(d) / q.name for d in dirs if (Path(d) / q.name).exists()), None)
        if old is None:
            print(f"{q.name}: no earlier build")
            continue
        r = FI.no_loss(openpyxl.load_workbook(old), openpyxl.load_workbook(q))
        lost_any += bool(r["lost"])
        print(f"{q.name[:60]:60} lost {r['lost']:4} added {r['added']:4}  (against {old.parent.name})"
              + (f"  {'; '.join(r['examples'][:4])[:200]}" if r["lost"] else ""))
    print(f"{lost_any} workbooks lost a value")
    return int(bool(lost_any))


if __name__ == "__main__":
    sys.exit(main())
