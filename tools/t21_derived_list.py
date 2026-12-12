r"""RUN T21 P5: every derived heading in a folder of Organized workbooks, read
from each workbook's Layout check sheet (the engine lists every heading it
adds there), with the size of the table it heads.

    backend\.venv\Scripts\python.exe tools\t21_derived_list.py DIR [--kind regular]"""
import re
import sys
from pathlib import Path

import openpyxl

sys.stdout.reconfigure(encoding="utf-8")
folder = Path(sys.argv[1])
kind = sys.argv[sys.argv.index("--kind") + 1] if "--kind" in sys.argv else "regular"
PAT = re.compile(r"header (row )?added, not printed|panel title widened", re.I)
total = dict(added=0, card=0, widened=0)
for p in sorted(folder.glob(f"*.{kind}.xlsx")):
    wb = openpyxl.load_workbook(p, read_only=True)
    lines = []
    for ws in wb.worksheets:
        if ws.title.lower().startswith("layout"):
            for row in ws.iter_rows(values_only=True):
                for v in row:
                    if isinstance(v, str) and PAT.search(v):
                        lines.append(v)
    wb.close()
    if not lines:
        continue
    print(p.name[:60])
    for s in lines:
        if "records printed over" in s:
            total["card"] += 1
        elif "widened" in s:
            total["widened"] += 1
        else:
            total["added"] += 1
        print("   ", s[:220])
print("TOTAL", total)
