r"""RUN T21 phase 7 item 1: per workbook, the checker's COUNTED heading rows
(after every filter) next to the import's tables with the texts of each
table's heading row in the imported grid. Short lines only.

    backend\.venv\Scripts\python.exe tools\t21_p7_pair.py <file.xlsx> [...]
    backend\.venv\Scripts\python.exe tools\t21_p7_pair.py --all
"""
from __future__ import annotations

import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "backend" / "engine", ROOT / "backend", ROOT, ROOT / "tools"):
    sys.path.insert(0, str(p))


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    import app.services.paths  # noqa: F401
    import openpyxl
    from app.services.template_import import import_file
    from template_sheets import sheets_of
    from t19_import_check import heading_rows
    args = sys.argv[1:]
    if args == ["--all"]:                       # every workbook of the import set
        args = [str(p) for p in sorted((ROOT / "docs" / "t19_input" / "Tests3").rglob("*.xlsx"))]
    for f in args:
        path = Path(f)
        if not path.exists():
            path = ROOT / "docs" / "t19_input" / "Tests3" / f
        data = path.read_bytes()
        wb = openpyxl.load_workbook(io.BytesIO(data))
        found = []
        at, seen = heading_rows(wb, found)
        print(f"### {path.parent.name}/{path.name}: checker {at} rows, {len(seen)} distinct")
        for sh, r, texts in found:
            print(f"  H {sh[:14]} r{r}: {' | '.join(t[:16] for t in texts[:7])}")
        got = import_file(path.name, data)
        for name, g in sheets_of(got["grid"]):
            cells = g["cells"]
            for x in g.get("regions") or []:
                head = [str(cells.get(f"{x['r1']},{c}", {}).get("value") or "")[:16]
                        for c in range(x["c1"], x["c2"] + 1)]
                print(f"  T {name[:14]} r{x['r1'] + 1}-{x['r2'] + 1} {x.get('orientation')}: "
                      f"{' | '.join(h for h in head if h)[:110]}")


if __name__ == "__main__":
    main()
