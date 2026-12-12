r"""RUN T21 phase 7: print rows r1..r2 of a workbook's sheets as `col:text` cells
(<= 40 lines), with b for bold cells, to judge a heading-row candidate.

    backend\.venv\Scripts\python.exe tools\t21_p7_rows.py <file.xlsx> <r1> <r2> [--sheet name-prefix]
"""
from __future__ import annotations

import argparse
import sys

import openpyxl
from openpyxl.utils import get_column_letter


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("r1", type=int)
    ap.add_argument("r2", type=int)
    ap.add_argument("--sheet", default="")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    wb = openpyxl.load_workbook(a.file)
    n = 0
    for ws in wb.worksheets:
        if a.sheet and not ws.title.lower().startswith(a.sheet.lower()):
            continue
        if ws.title.lower() in ("legend", "layout check"):
            continue
        print(f"[{ws.title}]")
        for r in range(a.r1, a.r2 + 1):
            cells = [f"{get_column_letter(c.column)}{'b' if c.font.b else ''}:{str(c.value)[:22]}"
                     for c in ws[r] if c.value is not None and str(c.value).strip()]
            if cells:
                print(f"  r{r} " + " | ".join(cells))
                n += 1
            if n >= 40:
                return


if __name__ == "__main__":
    main()
