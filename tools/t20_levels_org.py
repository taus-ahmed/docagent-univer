"""RUN T20 P1 debug: Organized amount levels of one real document - per
page, every call of structure_engine._amount_levels: the stretches tried
(rows, figures, right-edge levels) and the figures moved.

    backend\\.venv\\Scripts\\python.exe tools\\t20_levels_org.py FILE
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8")
from tests.test_fidelity_invariants import _boot  # noqa: E402

_boot()
import column_fold as CF  # noqa: E402
import perception as P  # noqa: E402
import structure_engine as S  # noqa: E402

real_levels, real_al = CF.amount_levels, S._amount_levels


def levels(ends, tol):
    out = real_levels(ends, tol)
    print(f"    stretch: {len(ends)} figures, tol {tol:.1f}, levels {[round(lv[0]) for lv in out]}")
    return out


def al(cells, page):
    figs = [c for c in cells if isinstance(c.get("value"), (int, float))]
    print(f"  page {page.get('page')}: {len(figs)} figures; rows/cols",
          [(c["row"], c["col"], c.get("_rk")) for c in figs][:14])
    n = real_al(cells, page)
    print(f"  moved {n}")
    return n


CF.amount_levels, S._amount_levels = levels, al
S.layout_document(P.read_document(sys.argv[1]), plans=None)
