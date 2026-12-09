"""RUN T20 P1 debug: As Printed of one real document built with the phase-1
column rules ON and OFF (monkeypatched to no-ops); prints, per invariant
asked for, the breach count and the first examples of each.

    backend\\.venv\\Scripts\\python.exe tools\\t20_p1_diag.py FILE [--inv I14,I16,I18] [--kind as_printed]"""
from __future__ import annotations

import argparse
import contextlib
import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def build(p, rend, off):
    import openpyxl
    import as_printed as AP
    from app.services.excel_cells import _add_review_legend
    from app.services.excel_organized import structure_result
    saved = (AP._one_column_figures, AP._fold_unsupported_columns)
    if off:
        AP._one_column_figures = lambda *a, **k: None
        AP._fold_unsupported_columns = lambda *a, **k: None
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            wb, _n, _m = structure_result([(p.name, None, str(p))], renderer=rend)
            _add_review_legend(wb, [])
    finally:
        AP._one_column_figures, AP._fold_unsupported_columns = saved
    buf = io.BytesIO()
    wb.save(buf)
    return openpyxl.load_workbook(io.BytesIO(buf.getvalue()))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--inv", default="I4,I11,I14,I16,I18")
    ap.add_argument("--kind", default="as_printed")
    ap.add_argument("--n", type=int, default=6)
    ap.add_argument("--rows", default="", help="print the first sheet's cells of rows LO-HI")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    from tests.test_fidelity_invariants import _boot
    _boot()
    import perception as P
    import fidelity_invariants as FI
    p = Path(a.file)
    with contextlib.redirect_stdout(io.StringIO()):
        pages = P.read_document(p)["pages"]
    rend = "as_printed" if a.kind == "as_printed" else "regular"
    for label, off in (("OFF", True), ("ON", False)):
        wb = build(p, rend, off)
        res = FI.measure(pages, wb, names=[p.name], kind=a.kind)
        print(f"== rules {label}: sheet cols {[ws.max_column for ws in wb.worksheets]}")
        from openpyxl.utils import get_column_letter as _L
        ws0 = wb.worksheets[0]
        print("   widths", [round(ws0.column_dimensions[_L(i)].width or 0, 1) for i in range(1, ws0.max_column + 1)])
        if a.rows:
            lo, hi = (int(x) for x in a.rows.split("-"))
            ws = wb.worksheets[0]
            mr = {m.min_row * 1000 + m.min_col: m.coord for m in ws.merged_cells.ranges}
            for row in ws.iter_rows(min_row=lo, max_row=hi):
                txt = [f"{c.coordinate}{'(' + mr[c.row * 1000 + c.column] + ')' if c.row * 1000 + c.column in mr else ''}="
                       f"{str(c.value)[:18]!r}" for c in row if c.value is not None]
                if txt:
                    print("   ", " | ".join(txt)[:200])
        for k in a.inv.split(","):
            r = res.get(k) or {}
            print(f"  {k} {r.get('breaches')}")
            for e in (r.get("examples") or [])[:a.n]:
                print("     ", str(e)[:160])


if __name__ == "__main__":
    main()
