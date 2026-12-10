"""RUN T20 P9: which Organized writer step leaves a TEXT cell right-aligned.

usage: python tools/t20_p9_dbg.py --match NAME --cell B24"""
import argparse
import runpy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "backend" / "engine"), str(ROOT)]


LOG = open(ROOT / "docs" / "t20_check" / "p9_tmp" / "dbg.txt", "w", encoding="utf-8", buffering=1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--match", required=True)
    ap.add_argument("--cell", required=True)
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    from app.services import excel_align, excel_organized as EO, excel_fit

    def show(tag, ws):
        c = ws[a.cell]
        print(tag, ws.title, file=LOG)
        if c.value is not None:
            print(f"[{tag}] {ws.title}!{a.cell} {c.value!r} {c.alignment.horizontal} indent={c.alignment.indent}",
                  file=LOG)

    def wrap(mod, name):
        f = getattr(mod, name)

        def g(ws, *x, **k):
            show(f"before {name}", ws)
            r = f(ws, *x, **k)
            show(f"after {name}", ws)
            return r
        setattr(mod, name, g)

    wrap(excel_align, "normalise")
    wrap(EO, "_separate_touching")
    wrap(EO, "_fit")
    wrap(excel_fit, "finish")
    sys.argv = ["t20_dev_build.py", "--kind", "regular", "--match", a.match,
                "--out", str(ROOT / "docs" / "t20_check" / "p9_tmp"), "--force"]
    runpy.run_path(str(ROOT / "tools" / "t20_dev_build.py"), run_name="__main__")


if __name__ == "__main__":
    main()
