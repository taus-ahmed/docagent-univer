r"""RUN T21 phase 7 item 1: per sheet of a workbook, the bold cells (first few)
and the solid-fill colours, to see what styling a plain export carries.

    backend\.venv\Scripts\python.exe tools\t21_p7_bold_cells.py <file.xlsx>
"""
from __future__ import annotations

import sys
from collections import Counter

import openpyxl


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    wb = openpyxl.load_workbook(sys.argv[1])
    for ws in wb.worksheets:
        bold, fills = [], Counter()
        for row in ws.iter_rows():
            for c in row:
                if c.value is None or not str(c.value).strip():
                    continue
                if c.font.b:
                    bold.append(f"{c.coordinate}={str(c.value)[:20]}")
                if c.fill is not None and c.fill.fill_type == "solid":
                    fills[str(getattr(c.fill.fgColor, "rgb", "?"))] += 1
        print(f"[{ws.title}] bold {len(bold)}: {', '.join(bold[:8])}; fills {dict(fills)}")


if __name__ == "__main__":
    main()
