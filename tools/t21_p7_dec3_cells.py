r"""RUN T21 phase 7 (run 71): every cell holding a three-decimal figure (as text
or as a number shown `0.000`) in the given workbooks, with its place, value
type and format - to check the three-decimal rule cell by cell.

    backend\.venv\Scripts\python.exe tools\t21_p7_dec3_cells.py <file.xlsx> [...]
"""
from __future__ import annotations

import re
import sys

import openpyxl

DEC3 = re.compile(r"^\(?-?[$€£]?\d{1,3}(,\d{3})*\.\d{3}\)?$")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    for path in sys.argv[1:]:
        wb = openpyxl.load_workbook(path)
        out = []
        for ws in wb.worksheets:
            if ws.title.lower() in ("legend", "layout check"):
                continue
            for row in ws.iter_rows():
                for c in row:
                    v = c.value
                    if isinstance(v, str) and DEC3.match(v.strip()) or \
                            isinstance(v, (int, float)) and "0.000" in (c.number_format or ""):
                        out.append(f"{c.coordinate}={v!r} [{c.number_format}]")
        print(path.replace("\\", "/").split("/")[-1], len(out), "; ".join(out[:8]))


if __name__ == "__main__":
    main()
