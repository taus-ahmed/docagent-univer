"""RUN T21: every cell a built DEV set holds that invariant I7 calls junk, read
from the workbooks again (the report keeps a few examples a document), by shape.

    backend\\.venv\\Scripts\\python.exe tools\\t21_i7_classes.py DIR [--kind regular] [--list CLASS]"""
import argparse
import collections
import inspect
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import fidelity_check as F  # noqa: E402


def shape(s):
    if re.search(r"_{3,}", s):
        return "fill-in line"
    if re.fullmatch(r"\W+", s):
        return "marks only"
    if re.fullmatch(r"\(\w{1,3}\)", s):
        return "bracketed letter"
    return "other"


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("dir")
    ap.add_argument("--kind", default="regular")
    ap.add_argument("--list", default="")
    a = ap.parse_args()
    F.boot()
    import fidelity_invariants as FI
    import openpyxl
    if a.list == "source":
        print(inspect.getsource(FI._junk))
        return
    n, docs, seen = collections.Counter(), collections.defaultdict(set), []
    for f in sorted(Path(a.dir).glob(f"*.{a.kind}.xlsx")):
        for ws in openpyxl.load_workbook(f).worksheets:
            if ws.title in ("Layout check", "Legend"):
                continue
            for row in ws.iter_rows():
                for c in row:
                    s = str(c.value or "").strip()
                    if s and isinstance(c.value, str) and FI._junk(s, ()):
                        k = shape(s)
                        n[k] += 1
                        docs[k].add(f.name)
                        seen.append((k, f.name[:38], c.coordinate, s))
    for k, v in n.most_common():
        print(k, v, "cells in", len(docs[k]), "documents")
    for k, f, c, s in seen:
        if a.list and k == a.list:
            print("  ", f, c, repr(s)[:70])


main()
