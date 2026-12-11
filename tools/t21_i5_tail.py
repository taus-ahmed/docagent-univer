r"""RUN T21 (Phase 7B): every I5 breach of a checker JSON with the text of its
cell and of its sheet row, per document and download.

    python tools\t21_i5_tail.py REPORT.json ORG_DIR AP_DIR
"""
import json
import re
import sys
from pathlib import Path

import openpyxl

sys.stdout.reconfigure(encoding="utf-8")
files = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))["files"]
dirs = dict(regular=Path(sys.argv[2]), organized=Path(sys.argv[2]), as_printed=Path(sys.argv[3]))
for key in sorted(files):
    got = files[key].get("I5") if isinstance(files[key], dict) else None
    if not got or not got.get("breaches"):
        continue
    stem, kind = key.rsplit(".", 1)
    name = "regular" if kind == "organized" else kind
    wb = openpyxl.load_workbook(dirs[kind] / (stem + "." + name + ".xlsx"))
    print(stem, kind, got["breaches"])
    for ex in got.get("examples") or []:
        m = re.match(r"(.+)!([A-Z]+)(\d+) ", ex)
        if not m:
            print("    ", ex[:150])
            continue
        ws = wb[m.group(1)]
        row = [str(c.value)[:18] for c in ws[int(m.group(3))] if c.value is not None]
        print("    ", m.group(2) + m.group(3), repr(str(ws[m.group(2) + m.group(3)].value)[:32]),
              ex[m.end():][:60], "| row:", " / ".join(row)[:110])
