r"""RUN T21 phase 7 item 1: A/B of `template_structure.HEADS_AGAIN_END` on one
workbook - the imported regions with the rule off and on.

    backend\.venv\Scripts\python.exe tools\t21_p7_ab_heads.py <file.xlsx>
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
    from app.services import template_structure as ts
    from app.services.template_import import import_file
    from template_sheets import sheets_of
    path = Path(sys.argv[1])
    for on in (False, True):
        ts.HEADS_AGAIN_END = on
        got = import_file(path.name, path.read_bytes())
        print("ON" if on else "OFF")
        for name, g in sheets_of(got["grid"]):
            cells = g["cells"]
            for x in g.get("regions") or []:
                head = [str(cells.get(f"{x['r1']},{c}", {}).get("value") or "")[:14]
                        for c in range(x["c1"], x["c2"] + 1)]
                body = [str(cells.get(f"{r},{x['c1']}", {}).get("value") or "")[:14]
                        for r in range(x["r1"] + 1, x["r2"] + 1)]
                print(f"  {name[:12]} g{x['r1']}-{x['r2']}: {' | '.join(head)}  // {' ; '.join(body)[:70]}")


if __name__ == "__main__":
    main()
