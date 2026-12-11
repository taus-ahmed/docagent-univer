r"""RUN T21 P2: figures that are TEXT because another fact shares their cell: every
cell that opens with a money amount and goes on with letters, or ends with one
after a label, on a row that holds other figures.

    python tools\t21_figure_text.py DIR --kind regular"""
import argparse
import re
import sys
from pathlib import Path

import openpyxl

ap = argparse.ArgumentParser()
ap.add_argument("folder")
ap.add_argument("--kind", default="regular")
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8")
AMT = r"[-–(]?[$€£]?\d[\d,]*\.\d\d\)?"
OPEN = re.compile(rf"^{AMT}\s+\S*[A-Za-z]{{2}}")
CLOSE = re.compile(rf"[A-Za-z]{{2}}\S*\s+{AMT}$")
n = docs = 0
for x in sorted(Path(a.folder).glob(f"*.{a.kind}.xlsx")):
    ws = openpyxl.load_workbook(x, read_only=False).worksheets[0]
    got = []
    for row in ws.iter_rows():
        for c in row:
            v = c.value
            if isinstance(v, str) and len(v) < 80 and (OPEN.search(v.strip()) or CLOSE.search(v.strip())):
                got.append(f"{c.coordinate}={v[:60]!r}")
    if got:
        docs += 1
        n += len(got)
        print(x.name[:34], len(got), "; ".join(got[:5]))
print("cells", n, "documents", docs)
