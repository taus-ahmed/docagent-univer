"""RUN T20 P3 (resumed): As Printed of SOURCE with this run's `_join` wrap rule
off (every joined cell wraps, as before) and on; prints every cell whose
indent or wrap differs.

    backend\\.venv\\Scripts\\python.exe tools\\t20_p3b_joinswitch.py SOURCE
"""
from __future__ import annotations

import contextlib
import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def build(src):
    from app.services.excel_organized import structure_result
    with contextlib.redirect_stdout(io.StringIO()):
        wb, _n, _m = structure_result([(src.name, None, str(src))], renderer="as_printed")
    ws = wb.worksheets[0]
    return {c.coordinate: (c.value, float(c.alignment.indent or 0), bool(c.alignment.wrap_text))
            for row in ws.iter_rows() for c in row if c.value is not None}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    src = Path(sys.argv[1])
    from tests.harness import bootstrap as bs
    bs.bootstrap()
    import as_printed as AP
    on = build(src)
    orig = AP._join

    def old(group, sep, box):
        c = orig(group, sep, box)
        c["wrap"] = True
        return c
    AP._join = old
    off = build(src)
    AP._join = orig
    n = 0
    for k in sorted(set(on) | set(off)):
        if on.get(k) != off.get(k):
            n += 1
            if n <= 20:
                print(k, "off", off.get(k), "on", on.get(k))
    print("cells differing", n)


if __name__ == "__main__":
    main()
