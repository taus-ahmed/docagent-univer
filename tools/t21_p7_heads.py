r"""RUN T21 phase 7: the regions the template import declares for a workbook,
with a record band's `heads` (the names it gives its columns). Short lines.

    backend\.venv\Scripts\python.exe tools\t21_p7_heads.py <file.xlsx> [...]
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
    args = sys.argv[1:]
    root = Path(__file__).resolve().parents[1]
    if args == ["--all"]:                            # every workbook of the import set
        args = [p.relative_to(root).as_posix() for p in sorted((root / "docs" / "t19_input" / "Tests3").rglob("*.xlsx"))]
    elif args[:1] == ["--list"]:                     # --list <file of paths, one per line>
        args = Path(args[1]).read_text(encoding="utf-8").splitlines()
    for f in args:
        path = Path(f)
        if not path.exists():
            path = ROOT / "docs" / "t19_input" / "Tests3" / f
        out = import_file(path.name, path.read_bytes())
        print(f"### {f}")
        for _name, grid in sheets_of(out["grid"]):
            for g in grid.get("regions") or []:
                line = f"  r{g['r1']}-{g['r2']} c{g['c1']}-{g['c2']} rec={g.get('recordRows', '-')} head={g.get('headRows', 1)}"
                if g.get("heads"):
                    line += " | " + " | ".join(f"{k}:{v}" for k, v in g["heads"].items())
                print(line[:240])


if __name__ == "__main__":
    main()
