r"""RUN T21 P3: diff the first sheets of two workbooks by row CONTENT (row
numbers ignored), so a row inserted above does not hide what really changed.

    backend\.venv\Scripts\python.exe tools\t21_show_diff.py DIR_A DIR_B name-prefix [name-prefix ...]
    (or two t21_xlsx_show dumps: a.txt b.txt)"""
from __future__ import annotations

import difflib
import sys
from pathlib import Path

import openpyxl

sys.stdout.reconfigure(encoding="utf-8")


def _rows_xlsx(p):
    ws = openpyxl.load_workbook(p, read_only=True, data_only=True).worksheets[0]
    out = []
    for row in ws.iter_rows():
        cells = [f"{c.column_letter}={str(c.value)[:40]}" for c in row
                 if c.value is not None and hasattr(c, "column_letter")]
        if cells:
            out.append(" | ".join(cells).replace("\n", "/"))
    return out


def _diff(a, b):
    for ln in difflib.unified_diff(a, b, lineterm="", n=0):
        if not ln.startswith(("---", "+++", "@@")):
            print("  " + ln[:150])


args = sys.argv[1:]
if len(args) == 2 and args[0].endswith(".txt"):
    import re
    rd = lambda p: [re.sub(r"^\s*\d+: ", "", x) for x in Path(p).read_text(encoding="utf-8").splitlines()]
    _diff(rd(args[0]), rd(args[1]))
else:
    da, db = Path(args[0]), Path(args[1])
    for pre in args[2:]:
        for fa in sorted(da.glob(pre + "*.xlsx")):
            fb = db / fa.name
            print("###", fa.name)
            if fb.exists():
                _diff(_rows_xlsx(fa), _rows_xlsx(fb))
