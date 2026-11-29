"""RUN T7: As Printed (and Regular) workbooks for local PDFs, no server, no model.

    backend\.venv\Scripts\python.exe tools\as_printed_export.py OUT_DIR PDF [PDF ...]

Writes OUT_DIR/<name>_as_printed.xlsx and OUT_DIR/<name>_regular.xlsx.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "backend" / "engine", ROOT / "backend", ROOT):
    sys.path.insert(0, str(p))


def main():
    import openpyxl
    import as_printed as AP
    import perception as P
    import structure_engine as S
    from app.services.excel_as_printed import write_as_printed, write_layout_check
    from app.services.excel_organized import write_layout
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    for pdf in sys.argv[2:]:
        pdf = Path(pdf)
        perc = P.read_document(pdf, ocr=True)
        ld = AP.build(perc, pdf.stem)
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = pdf.stem[:31]
        n = write_as_printed(ws, ld)
        write_layout_check(wb.create_sheet("Layout check"), [(pdf.name, ld)])
        wb.save(out / f"{pdf.stem}_as_printed.xlsx")
        lay = S.layout_document(perc)
        wb2 = openpyxl.Workbook()
        write_layout(wb2.active, lay, filename=pdf.name)
        wb2.save(out / f"{pdf.stem}_regular.xlsx")
        sh = ld["sheets"][0] if ld["sheets"] else {}
        print(f"{pdf.name}: {n} cells, grid {len(sh.get('col_widths') or [])} columns, "
              f"{len(ld['excluded'])} words left out, {len(ld['flags'])} flags")


if __name__ == "__main__":
    main()
