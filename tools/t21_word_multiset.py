"""RUN T21: are the printed WORDS of two workbooks the same multiset (every
sheet, every cell split on white space)? A cell join or split keeps it; a
lost or invented value does not. Prints the words lost and added.

    backend\\.venv\\Scripts\\python.exe tools\\t21_word_multiset.py BEFORE.xlsx AFTER.xlsx [SHEET_SKIP_PREFIX]"""
import collections
import sys

import openpyxl

sys.stdout.reconfigure(encoding="utf-8")
skip = sys.argv[3] if len(sys.argv) > 3 else "Layout check"


def words(path):
    out = collections.Counter()
    for ws in openpyxl.load_workbook(path).worksheets:
        if ws.title.startswith(skip) or ws.title == "Legend":
            continue
        for row in ws.iter_rows():
            for c in row:
                if c.value is not None:
                    out.update(str(c.value).split())
    return out


a, b = words(sys.argv[1]), words(sys.argv[2])
lost, added = a - b, b - a
print(f"words before {sum(a.values())} after {sum(b.values())}; "
      f"lost {sum(lost.values())} {dict(lost.most_common(10))}; "
      f"added {sum(added.values())} {dict(added.most_common(10))}")
sys.exit(1 if lost or added else 0)
