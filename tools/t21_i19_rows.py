"""RUN T21 Phase 4: for every I19 report ("headings with no rows under them")
of the scans in a checker JSON, print the heading row and the three sheet rows
under it, so each report can be classified (gate honesty).

    backend\\.venv\\Scripts\\python.exe tools\\t21_i19_rows.py CHECK.json ORG_DIR AP_DIR [--all]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))


def row_text(ws, r):
    return " | ".join(f"{c.column_letter}={str(c.value)!r}"[:34] for c in ws[r] if c.value is not None)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("json")
    ap.add_argument("org")
    ap.add_argument("ap")
    ap.add_argument("--all", action="store_true", help="every document, not only the scans")
    a = ap.parse_args()
    from t20_dev_build import key_of, resolve
    scans = {key_of(resolve(r)) for r in json.loads((ROOT / "docs/t21_check/scan_docs.json").read_text(encoding="utf-8"))}
    files = json.loads(Path(a.json).read_text(encoding="utf-8"))["files"]
    n = 0
    for name, res in sorted(files.items()):
        v = (res or {}).get("I19") if isinstance(res, dict) else None
        if not v or not v.get("breaches"):
            continue
        if not a.all and not any(k in name for k in scans):
            continue
        kind = "as_printed" if name.endswith(".as_printed") else "regular"
        stem = name.rsplit(".", 1)[0]
        book = Path(a.ap if kind == "as_printed" else a.org) / f"{stem}.{kind}.xlsx"
        if not book.exists():
            print("MISSING", book)
            continue
        wb = openpyxl.load_workbook(book)
        for ex in v.get("examples") or []:
            m = re.match(r"(.*) row (\d+): headings", str(ex))
            if not m:
                continue
            ws = wb[m.group(1)] if m.group(1) in wb.sheetnames else wb.worksheets[0]
            r = int(m.group(2))
            n += 1
            print(f"## {n} {stem[:40]} {kind} row {r}")
            for k in range(r, r + 4):
                print(f"   {k}: {row_text(ws, k)}"[:200])


if __name__ == "__main__":
    main()
