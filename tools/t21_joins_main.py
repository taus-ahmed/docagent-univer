"""RUN T21 Phase 3: every text cell on the CONTENT sheets (not Legend, not Layout
check) that holds a ' | ' / ' · ' / ' • ' separator, with the separator kind and
whether a piece ends in a label colon. Counts per kind, then the cells.

    backend\\.venv\\Scripts\\python.exe tools\\t21_joins_main.py DIR [--kind regular] [--out file]"""
from __future__ import annotations

import argparse
import re
from collections import Counter
from pathlib import Path

import openpyxl

SEP = re.compile(r"\s+([|·•])\s+")
SKIP = {"Legend", "Layout check"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dir")
    ap.add_argument("--kind", default="regular")
    ap.add_argument("--out")
    a = ap.parse_args()
    rows, kinds = [], Counter()
    for f in sorted(Path(a.dir).glob(f"*.{a.kind}.xlsx")):
        wb = openpyxl.load_workbook(f, read_only=True)
        for ws in wb.worksheets:
            if ws.title in SKIP:
                continue
            for row in ws.iter_rows():
                for c in row:
                    v = c.value
                    if not isinstance(v, str):
                        continue
                    m = SEP.findall(v)
                    if not m:
                        continue
                    k = "".join(sorted(set(m)))
                    kinds[k] += 1
                    rows.append((f.name.split("_")[0][:28], f"{ws.title[:12]}!{c.coordinate}", k, v[:90]))
        wb.close()
    lines = [f"cells {len(rows)} kinds {dict(kinds)}"]
    per = Counter(r[0] for r in rows)
    lines += [f"{n:4d} {d}" for d, n in per.most_common()]
    lines += [f"{d} {ref} [{k}] {v!r}" for d, ref, k, v in rows]
    text = "\n".join(lines)
    if a.out:
        Path(a.out).write_text(text, encoding="utf-8")
    print("\n".join(lines[:40]))


if __name__ == "__main__":
    main()
