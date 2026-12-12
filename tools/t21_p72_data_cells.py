r"""RUN T21 run 72 (Rule A): the template path reads `template_structure.data_cells`
(via `without_data` in template_parsing) on every saved template, and that runs
`Structure`. Compare data_cells with TURNED_AGAIN on and off over every template
grid on disk the golden and the harness use (blindset_v2 templates, gold
templates, hand-drawn grids). Equal everywhere = the template download and
Download Excel cannot change by run 72's import rule.

    backend\.venv\Scripts\python.exe tools\t21_p72_data_cells.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "backend" / "engine", ROOT / "backend", ROOT, ROOT / "tools"):
    sys.path.insert(0, str(p))


def grids():
    v2 = ROOT / "local_docs" / "blindset_v2"
    if (v2 / "manifest.json").exists():
        for m in json.loads((v2 / "manifest.json").read_text(encoding="utf-8")):
            t = json.loads((v2 / f"{m['id']}.json").read_text(encoding="utf-8"))
            yield f"v2/{m['id']}", t["template"]["grid"]
    for folder in (ROOT / "tests" / "gold" / "templates", ROOT / "tests" / "gold" / "hand_drawn"):
        for f in sorted(folder.rglob("*.json")):
            d = json.loads(f.read_text(encoding="utf-8"))
            g = d.get("grid", d) if isinstance(d, dict) else None
            if isinstance(g, dict) and isinstance(g.get("description"), str) and g["description"].startswith("{"):
                g = json.loads(g["description"])
            if isinstance(g, dict):
                yield f"{folder.name}/{f.name}", g


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    import app.services.paths  # noqa: F401
    import app.services.template_structure as TS
    from template_sheets import flatten
    n = filled = diff = 0
    for name, g in grids():
        if isinstance(g.get("sheets"), list):
            g = flatten(g)
        if "cells" not in g:
            continue
        n += 1
        TS.TURNED_AGAIN = True
        on = TS.data_cells(g)
        TS.TURNED_AGAIN = False
        off = TS.data_cells(g)
        TS.TURNED_AGAIN = True
        filled += bool(on or off)
        if on != off:
            diff += 1
            print("DIFFERS", name, sorted(set(on) ^ set(off))[:8])
    print(f"templates {n}, with data cells {filled}, differing {diff}")


main()
