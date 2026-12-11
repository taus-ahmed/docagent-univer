"""RUN T21 Phase 4: the cell notes of a built workbook, or counts of them over
a folder (the first words of each note say why the cell is marked).

    backend\\.venv\\Scripts\\python.exe tools\\t21_notes.py WORKBOOK [MAX]
    backend\\.venv\\Scripts\\python.exe tools\\t21_notes.py DIR"""
import collections
import re
import sys
from pathlib import Path

import openpyxl


def notes(f):
    for ws in openpyxl.load_workbook(f).worksheets:
        for row in ws.iter_rows():
            for c in row:
                if c.comment:
                    amber = c.fill is not None and c.fill.fill_type == "solid"
                    yield ws.title, c.coordinate, c.value, amber, " ".join(c.comment.text.split())


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    p = Path(sys.argv[1])
    if p.is_dir():
        for f in sorted(p.glob("*.regular.xlsx")):
            n = collections.Counter(("AMBER " if a else "note ") + re.sub(r'"[^"]*"', "X", t)[:90]
                                    for _s, _c, _v, a, t in notes(f))
            if n:
                print(f.name[:44], sum(n.values()))
                for k, v in n.most_common(4):
                    print("   ", v, k)
        return
    for i, (s, c, v, a, t) in enumerate(notes(p)):
        if i >= int(sys.argv[2] if len(sys.argv) > 2 else 20):
            break
        print(s[:12], c, repr(v)[:40], "AMBER" if a else "note", t[:260])


main()
