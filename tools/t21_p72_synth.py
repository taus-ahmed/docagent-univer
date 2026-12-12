r"""RUN T21 run 72: print the imported grid of the synthetic statement of
tests/test_t21_p7_import_r72.py (typed cells and regions).

    backend\.venv\Scripts\python.exe tools\t21_p72_synth.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "backend" / "engine", ROOT / "backend", ROOT, ROOT / "tools"):
    sys.path.insert(0, str(p))


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    from tests.test_t21_p7_import_r72 import ROWS, _grid, _texts
    g = _grid(ROWS)
    print([(x["r1"], x["r2"], x["c1"], x["c2"], x["orientation"]) for x in g.get("regions") or []])
    rows = {}
    for (r, c), v in sorted(_texts(g).items()):
        rows.setdefault(r, []).append(f"{chr(65 + c)}:{v[:22]}")
    for r, cs in rows.items():
        print(f"  g{r} " + " | ".join(cs))


main()
