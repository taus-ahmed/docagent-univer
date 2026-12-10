"""RUN T20 P9: log the As Printed fold's `apart` guard answers for one document
(which column pairs a guard keeps apart), building As Printed into p9_tmp.

usage: python tools/t20_p9_folddbg.py --match NAME"""
import argparse
import runpy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "backend" / "engine"), str(ROOT)]
LOG = open(ROOT / "docs" / "t20_check" / "p9_tmp" / "fold.txt", "w", encoding="utf-8", buffering=1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--match", required=True)
    a = ap.parse_args()
    import column_fold as CF
    f = CF.fold_columns

    def g(cells, ncols, on_merge=None, **k):
        apart = k.get("apart")
        if apart is not None:
            def logged(ca, cb):
                r = apart(ca, cb)
                print(f"apart={r} A[{len(ca)}] x0={sorted({round(c['x0']) for c in ca})[:6]} "
                      f"{[str(c.get('text'))[:18] for c in ca[:3]]} | B[{len(cb)}] "
                      f"x0={sorted({round(c['x0']) for c in cb})[:6]} {[str(c.get('text'))[:18] for c in cb[:3]]}",
                      file=LOG)
                return r
            k["apart"] = logged
        rk = k.get("row_key") or (lambda c: c["row"])
        r0 = {rk(c) for c in cells if c["col"] == 0}
        r1 = {rk(c) for c in cells if c["col"] == 1}
        print(f"cols 0/1 shared rows {sorted(r0 & r1)}; "
              + "; ".join(f"col{c['col']} r{rk(c)} {str(c.get('text'))[:20]!r} x0={round(c.get('x0', -1))}"
                          for c in cells if c["col"] in (0, 1) and rk(c) in (r0 & r1)), file=LOG)
        n = f(cells, ncols, on_merge, **k)
        print(f"fold_columns -> {n}", file=LOG)
        return n
    CF.fold_columns = g
    sys.argv = ["t20_dev_build.py", "--kind", "as_printed", "--match", a.match,
                "--out", str(ROOT / "docs" / "t20_check" / "p9_tmp"), "--force"]
    runpy.run_path(str(ROOT / "tools" / "t20_dev_build.py"), run_name="__main__")


if __name__ == "__main__":
    main()
