"""RUN T20 P3 (resumed) debug: re-run excel_fit.fit_text on one cell of a built
workbook (wrap switched off first) and print need / room / span.

    backend\\.venv\\Scripts\\python.exe tools\\t20_p3b_fitdbg.py WORKBOOK CELL
"""
import sys
from copy import copy
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    from tests.harness import bootstrap as bs
    bs.bootstrap()
    import openpyxl
    from app.services import excel_fit as F
    wb = openpyxl.load_workbook(sys.argv[1])
    ws = wb.worksheets[0]
    c = ws[sys.argv[2]]
    al = copy(c.alignment)
    al.wrap_text = False
    c.alignment = al
    spans = F._spans(ws)
    c0, c1 = spans.get((c.row, c.column), (c.column, c.column))
    f = c.font
    need = F.text_need(str(c.value), f.sz or 11, bool(f.b), f, F._indent(c))
    print("span", c0, c1, "need", round(need, 1), "room", round(F.room(ws, c, c0, c1), 1),
          "cap", F.ONE_LINE_CAP * (c1 - c0 + 1), "font", f.sz, f.b, "align", c.alignment.horizontal)
    print("overflow", [k for k, _ in F.text_overflow(ws)][:10])


if __name__ == "__main__":
    main()
