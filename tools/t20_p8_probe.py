r"""RUN T20 P8: print what the import makes of one filled workbook (cells typed,
kind, data verdict, banner) - a debug aid, counts and the few cells only.

    backend\.venv\Scripts\python.exe tools\t20_p8_probe.py FILE.xlsx [--all]
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "backend" / "engine", ROOT / "backend", ROOT):
    sys.path.insert(0, str(p))


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    import app.services.paths  # noqa: F401
    from app.services.template_import import import_file
    from app.services.template_structure import kind, looks_like_data
    from template_sheets import sheets_of
    f = Path(sys.argv[1])
    got = import_file(f.name, f.read_bytes())
    print("hadData", got.get("hadData"), "emptied", got.get("emptied"), "cellsRead", got.get("cellsRead"))
    for name, g in sheets_of(got["grid"]):
        cells = {k: str(c.get("value") or "").strip() for k, c in g["cells"].items() if str(c.get("value") or "").strip()}
        print(f"sheet {name}: {len(cells)} typed, regions {len(g.get('regions') or [])}, examples {len(g.get('examples') or {})}")
        for k, v in list(cells.items())[: (999 if "--all" in sys.argv else 40)]:
            print(f"  {k:>7} {kind(v):5} {'DATA' if looks_like_data(v) else '    '} {v[:110]!r}")
        for k, v in (g.get("examples") or {}).items():
            print(f"  example {k}: {str(v)[:60]!r}")


if __name__ == "__main__":
    main()
