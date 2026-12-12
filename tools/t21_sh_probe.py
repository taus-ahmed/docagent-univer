r"""RUN T21 7B: run the checker on ONE workbook and print the `_same_height`
groups (cell, box) of every I5 line holding a given cell.

    python tools\t21_sh_probe.py SOURCE WORKBOOK --kind as_printed --cell A50 [--cache-dir DIR]
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fidelity_check as F  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("source")
ap.add_argument("workbook")
ap.add_argument("--kind", default="as_printed")
ap.add_argument("--cell", required=True)
ap.add_argument("--cache-dir", default="")
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
F.boot()
if a.cache_dir:
    F.CACHE = Path(a.cache_dir)
import fidelity_invariants as FI  # noqa: E402

orig = FI._same_height


def probe(cells):
    groups = orig(cells)
    if any(c.coordinate == a.cell for c, _b in cells):
        print("IN ", [(c.coordinate, str(c.value)[:12], b and tuple(round(v, 1) for v in b)) for c, b in cells])
        print("OUT", [[c.coordinate for c in g] for g in groups])
    return groups


FI._same_height = probe
res, _wb = F.check_file([Path(a.source)], Path(a.workbook), a.kind or None)
print(F.table(Path(a.workbook).name, res))
