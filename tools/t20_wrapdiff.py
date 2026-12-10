"""Cells with wrap on (and their indent) that differ between two workbooks
(first sheet): what a change switched wrap or indent on or off for.

    backend\\.venv\\Scripts\\python.exe tools\\t20_wrapdiff.py OLD.xlsx NEW.xlsx [--max 20]
"""
import argparse

import openpyxl

ap = argparse.ArgumentParser()
ap.add_argument("old")
ap.add_argument("new")
ap.add_argument("--max", type=int, default=20)
a = ap.parse_args()


def cells(path):
    ws = openpyxl.load_workbook(path).worksheets[0]
    out = {}
    for row in ws.iter_rows():
        for c in row:
            if c.value not in (None, ""):
                out[(str(c.value)[:30], c.row)] = (c.column, bool(c.alignment.wrap_text),
                                                  c.alignment.indent or 0)
    return out, [ws.column_dimensions[k].width for k in sorted(ws.column_dimensions)]


o, ow = cells(a.old)
n, nw = cells(a.new)
diff = [(k, o.get(k), n.get(k)) for k in sorted(set(o) | set(n), key=lambda k: k[1]) if o.get(k) != n.get(k)]
print("cells differing (col, wrap, indent):", len(diff))
for d in diff[:a.max]:
    print(" ", d)
print("widths old", [round(w or 0) for w in ow][:20])
print("widths new", [round(w or 0) for w in nw][:20])
