"""T20 P11b: cells whose value or indent differs between two As Printed
folders (same file names). Usage: NEW_DIR OLD_DIR"""
import sys
from pathlib import Path

import openpyxl

new, old = Path(sys.argv[1]), Path(sys.argv[2])
tot_ind = tot_val = 0
for f in sorted(new.glob("*.as_printed.xlsx")):
    o = old / f.name
    if not o.exists():
        continue
    a, b = openpyxl.load_workbook(f), openpyxl.load_workbook(o)
    ind = val = 0
    ex = []
    for ws in a.worksheets:
        if ws.title not in b.sheetnames:
            continue
        wo = b[ws.title]
        for row in ws.iter_rows():
            for c in row:
                d = wo.cell(row=c.row, column=c.column)
                if c.value != d.value:
                    val += 1
                    if sum(1 for e in ex if e.startswith("VALUE")) < 2:
                        ex.append(f"VALUE {ws.title}!{c.coordinate} {str(d.value)[:30]!r}"
                                  f" -> {str(c.value)[:30]!r}")
                elif c.value is not None and (c.alignment.indent or 0) != (d.alignment.indent or 0):
                    ind += 1
                    if len(ex) < 3:
                        ex.append(f"{ws.title}!{c.coordinate} {str(c.value)[:25]!r} "
                                  f"{d.alignment.indent or 0}->{c.alignment.indent or 0}")
    tot_ind += ind
    tot_val += val
    if ind or val:
        print(f.name, "indent", ind, "value", val, "; ".join(ex))
print("TOTAL indent changes", tot_ind, "value/position changes", tot_val)
