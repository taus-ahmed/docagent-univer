r"""RUN T21 phase 7 item 1: the IMPORTED grid's typed cells, rows r1..r2
(0-based grid rows), one short line per row, region spans marked.

    backend\.venv\Scripts\python.exe tools\t21_p7_grid_rows.py <file.xlsx> r1 r2
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "backend" / "engine", ROOT / "backend", ROOT, ROOT / "tools"):
    sys.path.insert(0, str(p))


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    import app.services.paths  # noqa: F401
    from app.services.template_import import import_file
    from template_sheets import sheets_of
    path = Path(sys.argv[1])
    r1, r2 = int(sys.argv[2]), int(sys.argv[3])
    got = import_file(path.name, path.read_bytes())
    for name, g in sheets_of(got["grid"]):
        print(f"[{name[:30]}] regions: " + "; ".join(f"r{x['r1']}-{x['r2']} c{x['c1']}-{x['c2']}" for x in g.get("regions") or []))
        rows = {}
        for k, c in g["cells"].items():
            v = str(c.get("value") or "").strip()
            if v:
                r, col = map(int, k.split(","))
                rows.setdefault(r, []).append((col, v))
        for r in range(r1, r2 + 1):
            if r in rows:
                print(f"  g{r} " + " | ".join(f"{chr(65 + c)}:{v[:22]}" for c, v in sorted(rows[r])))


if __name__ == "__main__":
    main()
