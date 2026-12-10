"""RUN T21 P1: texts left out of a download (Layout check sheet) that hold a
choice box - a form's answer, never prose.

    backend\.venv\Scripts\python.exe tools\t21_box_left_out.py DIR [--show 12]
"""
import argparse, re, sys
from collections import Counter
from pathlib import Path
import openpyxl

BOX = re.compile(r"\[\s?[xX✓✔]?\s?\]|[☐☑☒□■▢✓✔✗✘]|\b(?:not selected|selected)\b")
sys.stdout.reconfigure(encoding="utf-8")
ap = argparse.ArgumentParser()
ap.add_argument("dir")
ap.add_argument("--show", type=int, default=12)
a = ap.parse_args()
n, docs, shown = Counter(), Counter(), 0
for p in sorted(Path(a.dir).glob("*.xlsx")):
    kind = p.name.split(".")[-2]
    wb = openpyxl.load_workbook(p, read_only=True)
    for name in wb.sheetnames:
        if not name.lower().startswith("layout check"):
            continue
        for row in wb[name].iter_rows(values_only=True):
            cells = [str(v) for v in row if v is not None]
            t = " | ".join(cells)
            if BOX.search(t):
                n[kind] += 1
                docs[(p.name.rsplit(".", 2)[0], kind)] += 1
                if shown < a.show:
                    shown += 1
                    print(f"{p.name[:44]}: {t[:260]}")
print("rows with a box:", dict(n), "docs:", len(docs))
for k, v in docs.most_common(12):
    print("  ", v, *k)
