r"""RUN T21 7B: rows of As Printed sheets where a short text ending in ':'
is followed in the NEXT cell by text with no digit, and the row then carries
a figure further right (`Less: | Accum. Depreciation | ... | 118800`). Such a
row may be one label cut at its colon. Prints counts and the first cases.

    python tools\t21_colon_label_split.py DIR [--show 30]
"""
import argparse
import re
import sys
from pathlib import Path

import openpyxl

sys.stdout.reconfigure(encoding="utf-8")
ap = argparse.ArgumentParser()
ap.add_argument("dir")
ap.add_argument("--show", type=int, default=30)
ap.add_argument("--kind", default="as_printed", choices=["as_printed", "regular"])
ap.add_argument("--three", action="store_true",
                help="only rows of exactly three cells (colon word, text, one figure)")
a = ap.parse_args()

FIG = re.compile(r"^[\s$(+-]*[\d,]*\d(\.\d+)?\)?%?$")
n = docs = 0
shown = 0
for p in sorted(Path(a.dir).glob(f"*.{a.kind}.xlsx")):
    ws = openpyxl.load_workbook(p).worksheets[0]
    hit = 0
    for row in ws.iter_rows():
        cells = [c for c in row if c.value not in (None, "")]
        if a.three and len(cells) != 3:
            continue
        for i in range(len(cells) - 2):
            t0, t1 = str(cells[i].value), str(cells[i + 1].value)
            if not t0.rstrip().endswith(":") or len(t0) > 16:
                continue
            if any(ch.isdigit() for ch in t1) or not t1.strip():
                continue
            if isinstance(cells[i + 1].value, (int, float)):
                continue
            rest = cells[i + 2:]
            if any(isinstance(c.value, (int, float)) or FIG.match(str(c.value)) for c in rest):
                hit += 1
                n += 1
                if shown < a.show:
                    shown += 1
                    vals = " | ".join(f"{c.coordinate}={str(c.value)[:22]}" for c in cells[i:i + 4])
                    print(f"{p.name.split('.')[0][:34]:34s} {vals}")
                break
    docs += bool(hit)
print("rows", n, "documents", docs)
