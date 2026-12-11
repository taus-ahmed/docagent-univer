"""RUN T21 Phase 4: which workbooks of AFTER differ from the same name in
BEFORE, cell by cell (values only, every sheet), with the first few cells.

    backend\\.venv\\Scripts\\python.exe tools\\t21_cell_changes.py BEFORE_DIR AFTER_DIR [MAX_CELLS]"""
from __future__ import annotations

import sys
from pathlib import Path

import openpyxl

sys.stdout.reconfigure(encoding="utf-8")


def cells(path: Path) -> dict:
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    out = {}
    for ws in wb.worksheets:
        for row in ws.iter_rows():
            for c in row:
                if c.value is not None and hasattr(c, "coordinate"):
                    out[(ws.title, c.coordinate)] = c.value
    wb.close()
    return out


def main() -> int:
    before, after = Path(sys.argv[1]), Path(sys.argv[2])
    cap = int(sys.argv[3]) if len(sys.argv) > 3 else 4
    changed = 0
    for a in sorted(after.glob("*.xlsx")):
        b = before / a.name
        if not b.exists():
            print(f"{a.name}: not in BEFORE")
            continue
        x, y = cells(b), cells(a)
        keys = sorted(set(x) | set(y), key=lambda k: (k[0], len(k[1]), k[1]))
        diff = [k for k in keys if x.get(k) != y.get(k)]
        if not diff:
            continue
        changed += 1
        print(f"{a.name}: {len(diff)} cells differ")
        for k in diff[:cap]:
            print(f"    {k[0]}!{k[1]}: {str(x.get(k))[:50]!r} -> {str(y.get(k))[:50]!r}")
    print(f"{changed} workbooks differ")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
