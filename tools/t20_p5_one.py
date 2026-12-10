"""RUN T20 P5: build Organized and As Printed of ONE source and print the cells holding a text.

usage: python tools/t20_p5_one.py SOURCE TEXT [TEXT ...]
"""
import contextlib
import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "backend" / "engine"), str(ROOT)]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    from tests.harness import bootstrap as bs
    bs.bootstrap()
    from app.services.excel_organized import structure_result
    src = sys.argv[1]
    for rend in ("regular", "as_printed"):
        with contextlib.redirect_stdout(io.StringIO()):
            wb, _n, _m = structure_result([(Path(src).name, None, src)], renderer=rend)
        n = 0
        for ws in wb.worksheets:
            for row in ws.iter_rows():
                for c in row:
                    if c.value is not None and any(t in str(c.value) for t in sys.argv[2:]) and n < 8:
                        n += 1
                        print(f"{rend} {ws.title[:20]}!{c.coordinate} {str(c.value)[:70]!r} fmt={c.number_format}")


if __name__ == "__main__":
    main()
