r"""RUN T21 P2: where the words of a pattern are: every cell of every sheet of a
workbook (Layout check too) whose text matches it.

    backend\.venv\Scripts\python.exe tools\t21_text_where.py PATTERN WORKBOOK [WORKBOOK ...]
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import openpyxl

sys.stdout.reconfigure(encoding="utf-8")
rx = re.compile(sys.argv[1], re.I | re.S)
for pat in sys.argv[2:]:
    for f in sorted(Path(pat).parent.glob(Path(pat).name)):
        wb = openpyxl.load_workbook(f)
        for ws in wb.worksheets:
            for row in ws.iter_rows():
                for c in row:
                    if isinstance(c.value, str) and rx.search(c.value):
                        print(f.name[:22], f.name[-15:-5], f"{ws.title[:14]}!{c.coordinate}", repr(c.value)[:230])
