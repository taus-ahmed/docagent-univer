"""RUN T20 debug: As Printed layout cells (col, colspan, align, x0, x1) of one
real document whose text matches a pattern, with the rules of phase 1 ON or
OFF, and the grid lines.

    backend\\.venv\\Scripts\\python.exe tools\\t20_ap_cells.py FILE PATTERN [--off]"""
from __future__ import annotations

import argparse
import contextlib
import copy
import io
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("pattern")
    ap.add_argument("--off", action="store_true")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    from tests.test_fidelity_invariants import _boot
    _boot()
    import as_printed as AP
    import perception as P
    if a.off:
        AP._one_column_figures = lambda *x, **k: None
        AP._fold_unsupported_columns = lambda *x, **k: None
    with contextlib.redirect_stdout(io.StringIO()):
        perc = P.read_document(Path(a.file))
        ld = AP.build(copy.deepcopy(perc), "a")
    for sh in ld["sheets"]:
        print("grid_x", sh.get("grid_x"))
        print("page_grids", {k: v for k, v in (sh.get("page_grids") or {}).items()})
        rx = re.compile(a.pattern)
        for b in sh["blocks"]:
            for c in b["cells"]:
                if rx.search(str(c.get("text"))):
                    print(f"  p{c['page']} r{c['row']} col {c['col']}+{c.get('colspan', 1)} "
                          f"{c.get('align')} x {c.get('x0')}-{c.get('x1')} {str(c.get('text'))[:30]!r}")


if __name__ == "__main__":
    main()
