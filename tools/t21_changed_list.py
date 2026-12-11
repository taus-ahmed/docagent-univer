r"""RUN T21: the documents whose workbook of one download differs between two
build folders (cell texts, places, merges), written as a JSON list of source
paths for `t20_dev_build.py --list`.

    python tools\t21_changed_list.py BEFORE AFTER --kind regular --out LIST.json
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import openpyxl

ap = argparse.ArgumentParser()
ap.add_argument("before")
ap.add_argument("after")
ap.add_argument("--kind", default="regular")
ap.add_argument("--out", required=True)
a = ap.parse_args()


def sig(p):
    ws = openpyxl.load_workbook(p).worksheets[0]
    return ([(c.coordinate, str(c.value)) for row in ws.iter_rows() for c in row if c.value is not None],
            sorted(str(m) for m in ws.merged_cells.ranges))


ix = json.loads((Path(a.after) / "index.json").read_text(encoding="utf-8"))
out = []
for p in sorted(Path(a.after).glob(f"*.{a.kind}.xlsx")):
    q = Path(a.before) / p.name
    if not q.exists() or sig(p) != sig(q):
        key = p.name[:-len(f".{a.kind}.xlsx")]
        out.append(ix[key])
        print(key)
Path(a.out).write_text(json.dumps(out, indent=0), encoding="utf-8")
print(len(out), "documents")
