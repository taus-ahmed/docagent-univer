r"""RUN T21 7B (run 97, one-off): the first sheet's rows holding a cell that
matches REGEX, with the rows above and below, in each workbook given.

    python tools\t21_r97_rowdump.py REGEX BOOK [BOOK ...]
"""
import re
import sys

import openpyxl
from openpyxl.utils import get_column_letter

sys.stdout.reconfigure(encoding="utf-8")
pat = re.compile(sys.argv[1])
for path in sys.argv[2:]:
    ws = openpyxl.load_workbook(path, read_only=True).worksheets[0]
    print(path.replace("\\", "/").split("/")[-2])
    rows = list(ws.iter_rows(values_only=True))
    for r, row in enumerate(rows, 1):
        if any(v is not None and pat.search(str(v)) for v in row):
            for rr in (r - 1, r, r + 1):
                if 1 <= rr <= len(rows):
                    cells = [f"{get_column_letter(c)}={str(v)[:28]!r}"
                             for c, v in enumerate(rows[rr - 1], 1) if v is not None]
                    print(f"  {rr}: {' '.join(cells)}")
