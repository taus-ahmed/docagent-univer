"""RUN T20 P3 (resumed): Organized workbooks where a cell gained a line break
(dev_p3borg vs dev_p10org) and some line of it has no run of two letters or
digits - the cells the narrowed rule changes back. Prints the file stems.

    backend\\.venv\\Scripts\\python.exe tools\\t20_p3b_affected.py NEW_DIR OLD_DIR
"""
import re
import sys
from pathlib import Path

import openpyxl

RUN = re.compile(r"[^\W_]{2}")


def cells(p):
    wb = openpyxl.load_workbook(p)
    return {(ws.title, c.coordinate): c.value for ws in wb.worksheets
            for row in ws.iter_rows() for c in row if isinstance(c.value, str)}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    new, old = Path(sys.argv[1]), Path(sys.argv[2])
    gained = hit = 0
    for nb in sorted(new.glob("*.regular.xlsx")):
        ob = old / nb.name
        if not ob.exists():
            continue
        o = cells(ob)
        bad = []
        for k, v in cells(nb).items():
            if "\n" in v and "\n" not in str(o.get(k, "")):
                gained += 1
                if not all(RUN.search(t) for t in v.split("\n")):
                    bad.append(f"{k[1]} {v[:30]!r}")
        if bad:
            hit += 1
            print(nb.name.replace(".regular.xlsx", ""), len(bad), bad[:2])
    print("cells gained a break:", gained, "files to rebuild:", hit)


if __name__ == "__main__":
    main()
