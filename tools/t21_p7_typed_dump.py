r"""RUN T21 phase 7 item 1: every TYPED cell of the import of every workbook of
the import set (docs/t19_input/Tests3), one line per cell, to diff the import
before and after a change cell by cell.

    backend\.venv\Scripts\python.exe tools\t21_p7_typed_dump.py <out.txt>
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "backend" / "engine", ROOT / "backend", ROOT, ROOT / "tools"):
    sys.path.insert(0, str(p))


def main():
    import app.services.paths  # noqa: F401
    from app.services.template_import import import_file
    from template_sheets import sheets_of
    base = ROOT / "docs" / "t19_input" / "Tests3"
    lines = []
    for path in sorted(base.rglob("*.xlsx")):
        got = import_file(path.name, path.read_bytes())
        rel = path.relative_to(base).as_posix()
        for name, g in sheets_of(got["grid"]):
            for k, c in sorted(g["cells"].items(), key=lambda kv: tuple(map(int, kv[0].split(",")))):
                v = " ".join(str(c.get("value") or "").split())
                if v:
                    lines.append(f"{rel} [{name}] {k}: {v[:50]}")
            for x in g.get("regions") or []:
                lines.append(f"{rel} [{name}] REGION r{x['r1']}-{x['r2']} c{x['c1']}-{x['c2']}")
    Path(sys.argv[1]).write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(len(lines), "lines")


if __name__ == "__main__":
    main()
