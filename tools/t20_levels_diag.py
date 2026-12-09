"""RUN T20 P1 debug: As Printed of one real document with the amount-level
guard of column_fold ON and OFF; prints the column counts and the cells
whose column differs (at most --max).

    backend\\.venv\\Scripts\\python.exe tools\\t20_levels_diag.py FILE [--max 25]
"""
import argparse
import contextlib
import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--max", type=int, default=25)
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    from tests.test_fidelity_invariants import _boot
    _boot()
    import as_printed as AP
    import column_fold as CF
    import perception as P
    perc = P.read_document(a.file)
    real = CF._interleaved
    out = {}
    for mode in ("on", "off"):
        CF._interleaved = real if mode == "on" else (lambda ra, rb: False)
        with contextlib.redirect_stdout(io.StringIO()):
            ld = AP.build(perc, "x")
        cells = [c for b in ld["sheets"][0]["blocks"] for c in b["cells"]]
        out[mode] = {(c.get("page"), c["row"], str(c.get("text"))): c["col"] for c in cells}
        print(mode, "columns:", 1 + max(out[mode].values(), default=-1), "cells:", len(cells))
    CF._interleaved = real
    n = 0
    for k, col in out["on"].items():
        if out["off"].get(k) != col:
            print(f"  p{k[0]} r{k[1]} {k[2][:30]!r}: off {out['off'].get(k)} -> on {col}")
            n += 1
            if n >= a.max:
                break


main()
