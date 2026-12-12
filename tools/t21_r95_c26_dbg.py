r"""RUN T21 7B (run 95, one-off): the I5 examples and the grouped lines of the
C26 test geometries (tests/test_t21_7b_checker_c26.py)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8")
import openpyxl  # noqa: E402

import tests.test_t21_7b_checker_c26 as T  # noqa: E402

FI = T.FI
for name, pw, sheet, kind in [("note", T._note_pages(), T.NOTE_SHEET, "organized"),
                              ("caption", T._caption_page(), T.CAPTION_SHEET, "as_printed")]:
    print("==", name)
    for i, ws in enumerate(pw, 1):
        for ln in FI.page_lines(ws, bounded=True):
            print(f"   p{i} top {ln['top']:.1f}: {ln['compact']}")
    pages = [{"page": i, "words": ws, "width": 612, "height": 792} for i, ws in enumerate(pw, 1)]
    wb = openpyxl.Workbook()
    sh = wb.active
    sh.title = "Doc"
    for r, vals in enumerate(sheet, 1):
        for k, v in enumerate(vals, 1):
            if v is not None:
                sh.cell(r, k, v)
    print("   I5:", FI.measure(pages, wb, kind=kind)["I5"])
