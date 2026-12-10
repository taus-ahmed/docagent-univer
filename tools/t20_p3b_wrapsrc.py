"""RUN T20 P3 (resumed) debug: where does a cell's wrap come from? Builds one
download of SOURCE and prints the wrap flag of CELL before and after
excel_fit.fit_text (first sheet), and the as_printed cell's own `wrap`.

    backend\\.venv\\Scripts\\python.exe tools\\t20_p3b_wrapsrc.py SOURCE KIND CELL
"""
from __future__ import annotations

import contextlib
import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    src, kind, ref = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
    from tests.harness import bootstrap as bs
    bs.bootstrap()
    from app.services import excel_fit as F
    from app.services.excel_organized import structure_result
    orig = F.fit_text
    log = []

    def spy(ws):
        c = ws[ref]
        before = bool(c.alignment and c.alignment.wrap_text)
        n = orig(ws)
        log.append((ws.title, before, bool(ws[ref].alignment and ws[ref].alignment.wrap_text),
                    str(ws[ref].value)[:40], [str(m) for m in ws.merged_cells.ranges if m.min_row == ws[ref].row]))
        return n
    F.fit_text = spy
    with contextlib.redirect_stdout(io.StringIO()):
        structure_result([(src.name, None, str(src))], renderer=kind)
    for x in log[:6]:
        print(x)


if __name__ == "__main__":
    main()
