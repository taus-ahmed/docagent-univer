"""RUN T20 P11: which part of t9's text_cut rose - text cut by a neighbour, or fonts under 8 pt.

    backend\\.venv\\Scripts\\python.exe tools\\t20_p11_t9.py NAME.pdf [...]"""
from __future__ import annotations

import contextlib
import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    from tests.harness import bootstrap as bs
    with contextlib.redirect_stdout(io.StringIO()):
        bs.bootstrap()
    import openpyxl
    import as_printed as AP
    import perception as P
    from app.services import excel_fit
    from app.services.excel_as_printed import write_as_printed
    for name in sys.argv[1:]:
        with contextlib.redirect_stdout(io.StringIO()):
            perc = P.read_document(ROOT / "tests" / "test_pdfs" / name)
            ld = AP.build(perc, "x")
            wb = openpyxl.Workbook()
            write_as_printed(wb.active, ld)
        ws = wb.active
        cut = excel_fit.text_cut(ws)
        small = [(x.coordinate, x.font.sz) for row in ws.iter_rows() for x in row
                 if x.value is not None and x.font is not None and (x.font.sz or 11) < 8]
        print(name, "cut", len(cut), cut[:2], "| under 8 pt", len(small), small[:3])


if __name__ == "__main__":
    main()
