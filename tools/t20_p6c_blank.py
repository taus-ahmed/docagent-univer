"""RUN T20 P6 attempt 3: the cells left empty by the scan-noise rule in each
workbook of a folder (count per file, the first few with their readings).

    backend\\.venv\\Scripts\\python.exe tools\\t20_p6c_blank.py DIR [--show 3]"""
from __future__ import annotations

import sys
from pathlib import Path

from openpyxl import load_workbook


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    d = Path(sys.argv[1])
    show = int(sys.argv[3]) if len(sys.argv) > 3 else 3
    total = 0
    for f in sorted(d.glob("*.xlsx")):
        wb = load_workbook(f)
        hits = []
        for ws in wb.worksheets:
            for row in ws.iter_rows():
                for c in row:
                    if c.value is None and c.comment is not None and "left empty" in c.comment.text:
                        hits.append(f"{ws.title[:12]}!{c.coordinate}: {c.comment.text[39:140]!r}")
        if hits:
            total += len(hits)
            print(len(hits), f.name)
            for h in hits[:show]:
                print("   ", h)
    print("total", total)


if __name__ == "__main__":
    main()
