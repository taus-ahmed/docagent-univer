"""RUN T21 Phase 4: print the grid solver's lines and spans for the invented
rows of tests/test_t21_p4_torn_heading.py, rule on and off.

    backend\\.venv\\Scripts\\python.exe tools\\t21_torn_synth.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import tests.test_t21_p4_torn_heading as T  # noqa: E402

GS = T.GS
real = GS._pack_rows
pages = {"page": T._page(),
         "mark": [T.L(0, 29, 67), T.L(0, 217, 238), T.R(0, 266, 272)]
         + [c for r in range(1, 4) for c in (T.L(r, 29, 54), T.R(r, 330, 360))]}
for name, cells in pages.items():
    for off in (False, True):
        GS._pack_rows = (lambda *a, **k: real(*a, **{**k, "torn": None})) if off else real
        lines, spans = T._solve(cells)
        print(name, "OFF" if off else "ON", [round(x, 1) for x in lines])
        for r in sorted({c["row"] for c in cells})[:2]:
            print("  row", r, [(c["x0"], spans[i]) for i, c in enumerate(cells) if c["row"] == r])
GS._pack_rows = real
