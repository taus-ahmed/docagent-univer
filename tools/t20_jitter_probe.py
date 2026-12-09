"""RUN T20 P1 debug: the As Printed grid of one real document, as read and
with every word shifted sideways by a fraction of a character (the jitter
property test). Prints both grids and where they differ.

    backend\\.venv\\Scripts\\python.exe tools\\t20_jitter_probe.py FILE [--frac 0.1]"""
from __future__ import annotations

import argparse
import contextlib
import copy
import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--frac", type=float, default=0.1)
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    from tests.test_fidelity_invariants import _boot
    _boot()
    import as_printed as AP
    import perception as P
    from tests.test_t20_p1_columns import _jitter
    with contextlib.redirect_stdout(io.StringIO()):
        perc = P.read_document(Path(a.file))
        la = AP.build(copy.deepcopy(perc), "a")
        lb = AP.build(_jitter(perc, a.frac), "b")
    ga, gb = la["sheets"][0]["grid_x"], lb["sheets"][0]["grid_x"]
    print(len(ga) - 1, "cols:", ga)
    print(len(gb) - 1, "cols:", gb)
    ca = {(c["row"], c["text"]): (c["col"], c.get("colspan", 1)) for b in la["sheets"][0]["blocks"] for c in b["cells"]}
    cb = {(c["row"], c["text"]): (c["col"], c.get("colspan", 1)) for b in lb["sheets"][0]["blocks"] for c in b["cells"]}
    diff = [(k, ca[k], cb.get(k)) for k in ca if cb.get(k) != ca[k]]
    print(len(diff), "cells placed differently; first:")
    for d in diff[:12]:
        print(" ", d)


if __name__ == "__main__":
    main()
