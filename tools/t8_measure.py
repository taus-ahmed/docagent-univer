"""RUN T8: one measurement of every corpus document, both Organized layouts.

    backend\\.venv\\Scripts\\python.exe tools\\t8_measure.py snap OUT.json [--doc NAME]
    backend\\.venv\\Scripts\\python.exe tools\\t8_measure.py diff A.json B.json

Per document (the 140 of `layout_snapshot.documents()`, scan pages read by
the cached local OCR as `lo_check.with_ocr` does):

  as_printed  columns (sheet columns written), merges (merged ranges in the
              written sheet), cells, flags, the Layout check lines, and every
              cell as [row, col, rowspan, colspan, text]
  regular     cells, flags, and every cell as [page, row, col, text]
  seconds     the time each layout took to build

`diff` prints per document what changed and runs the VALUE-IDENTITY CHECK:
the printed words in cells (as a multiset, both layouts) and every number a
cell holds (as a multiset of printed figures) must be identical before and
after; a word may only leave the cells when the after-run lists it as left
out with a reason (paragraph text off, repeated header, separator). Only
position may change.
"""
from __future__ import annotations

import argparse
import collections
import io
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "backend" / "engine", ROOT / "backend", ROOT, ROOT / "tools"):
    sys.path.insert(0, str(p))

_NUM = re.compile(r"^[(+\-−]?[$€£¥₹]?\d[\d,.]*\)?-?%?$")


def _ap(perc, name):
    import openpyxl
    import as_printed as AP
    import layout_doc as LD
    from app.services.excel_as_printed import write_as_printed
    t = time.perf_counter()
    ld = AP.build(perc, name)
    secs = time.perf_counter() - t
    out = {"seconds": round(secs, 3), "flags": list(ld.get("flags") or []),
           "excluded": [[e.get("page"), str(e.get("text")), str(e.get("reason"))]
                        for e in ld.get("excluded") or []]}
    cells = [c for _s, _b, c in LD.cells(ld)]
    out["cells"] = [[c["row"], c["col"], c.get("rowspan", 1), c.get("colspan", 1),
                     str(c.get("text"))] for c in cells]
    if ld.get("sheets"):
        wb = openpyxl.Workbook()
        write_as_printed(wb.active, ld)
        ws = wb.active
        out["columns"] = len(ld["sheets"][0].get("col_widths") or [])
        out["sheet_columns"] = ws.max_column
        out["merges"] = len(ws.merged_cells.ranges)
        widths = ld["sheets"][0].get("col_widths") or []
        out["narrow"] = sum(1 for w in widths if w < 6.0)
    else:
        out["columns"] = out["sheet_columns"] = out["merges"] = out["narrow"] = 0
    return out


def _reg(perc):
    import structure_engine as S
    t = time.perf_counter()
    lay = S.layout_document(perc)
    secs = time.perf_counter() - t
    cells = [[pi, c["row"], c["col"], str(c.get("text") if c.get("text") is not None
                                          else c.get("value"))]
             for pi, page in enumerate(lay["pages"]) for c in page]
    return {"seconds": round(secs, 3), "cells": cells, "flags": list(lay["flags"]),
            "excluded": [[e.get("page"), str(e.get("text")), str(e.get("reason"))]
                         for e in lay["excluded"]]}


def snap(out_path: Path, doc: str = "") -> None:
    import layout_snapshot as LS
    import lo_check as LC
    res = {}
    for name, perc, err in LS.perceptions():
        if doc and doc not in name:
            continue
        if perc is None:
            res[name] = {"error": err}
            continue
        try:
            perc = LC.with_ocr(name, perc)
            import copy
            r = {"as_printed": _ap(copy.deepcopy(perc), name), "regular": _reg(copy.deepcopy(perc))}
        except Exception as e:                      # one document, never the run
            import traceback
            res[name] = {"error": f"{type(e).__name__}: {e}"[:300],
                         "trace": traceback.format_exc()[-1500:]}
            print(name, "ERROR", res[name]["error"], flush=True)
            continue
        res[name] = r
        a = r["as_printed"]
        print(f"{name}: AP {a['columns']} cols {a['merges']} merges {len(a['cells'])} cells "
              f"({a['seconds']}s); REG {len(r['regular']['cells'])} cells "
              f"({r['regular']['seconds']}s)", flush=True)
    out_path.write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")


def _words(cells, k):
    c = collections.Counter()
    for x in cells:
        for t in str(x[k]).split():
            c[t] += 1
    return c


def _nums(cells, k):
    c = collections.Counter()
    for x in cells:
        for t in str(x[k]).split():
            if _NUM.match(t) and any(ch.isdigit() for ch in t):
                c[t] += 1
    return c


def _chars(cells, k):
    c = collections.Counter()
    for x in cells:
        c.update(ch for ch in str(x[k]) if not ch.isspace())
    return c


def _rejoined(tok, other_nums, other_cells, k) -> bool:
    """A figure the other run holds as a different split of the SAME printed
    characters (a glued `26.290.54` read as `26.29` and `0.54`; a sign that
    stood apart): its characters appear, in order, in one cell there."""
    t = tok.strip("()$-+")
    return any(t and t in str(x[k]).replace(" ", "") for x in other_cells)


def _left_out(excl):
    c = collections.Counter()
    for _p, text, _r in excl:
        for t in str(text).split():
            c[t] += 1
    return c


def diff(a_path: Path, b_path: Path, verbose: bool = False) -> int:
    a = json.loads(a_path.read_text(encoding="utf-8"))
    b = json.loads(b_path.read_text(encoding="utf-8"))
    bad, changed, tot = [], 0, collections.Counter()
    more_cols, more_merges = [], []
    for name in sorted(set(a) | set(b)):
        da, db = a.get(name) or {}, b.get(name) or {}
        if "error" in da or "error" in db:
            if da.get("error") != db.get("error"):
                print(f"{name}: error {da.get('error')} -> {db.get('error')}")
                bad.append((name, "error"))
            continue
        lines = []
        for lay, k in (("as_printed", 4), ("regular", 3)):
            ca, cb = da[lay]["cells"], db[lay]["cells"]
            if sorted(map(tuple, ca)) != sorted(map(tuple, cb)):
                lines.append(f"{lay} cells {len(ca)} -> {len(cb)}")
            wa, wb = _words(ca, k), _words(cb, k)
            na, nb = _nums(ca, k), _nums(cb, k)
            lost = wa - wb
            # a word may leave the cells only when listed as left out
            listed = _left_out(db[lay]["excluded"]) - _left_out(da[lay]["excluded"])
            # printed CHARACTERS (spaces aside): a word the text layer glued
            # and the page shows as two (`Hireof` -> `Hire of`) is the same
            # printed text; anything else that changed is a failure
            xa, xb = _chars(ca, k), _chars(cb, k)
            xl = _chars([[t] for t in listed.elements()], 0)
            unexplained = (xa - xb) - xl
            gained = xb - xa
            nlost = (na - nb) - listed
            nlost = collections.Counter({t: n for t, n in nlost.items()
                                         if not _rejoined(t, nb, cb, k)})
            ngained = collections.Counter({t: n for t, n in (nb - na).items()
                                           if not _rejoined(t, na, ca, k)})
            if unexplained or gained or nlost or ngained:
                bad.append((name, lay))
                lines.append(f"  VALUE-IDENTITY FAIL {lay}: chars lost {dict(list(unexplained.items())[:8])}"
                             f" chars gained {dict(list(gained.items())[:8])}"
                             f" nums lost {dict(list(nlost.items())[:6])}"
                             f" nums gained {dict(list(ngained.items())[:6])}")
            elif lost:
                lines.append(f"  {lay}: {sum(lost.values())} word(s) now left out with a reason")
        pa, pb = da["as_printed"], db["as_printed"]
        for k in ("columns", "merges", "narrow"):
            tot[k + "_a"] += pa.get(k, 0)
            tot[k + "_b"] += pb.get(k, 0)
        if pb.get("columns", 0) > pa.get("columns", 0):
            more_cols.append(name)
        if pb.get("merges", 0) > pa.get("merges", 0):
            more_merges.append(name)
        if (pa.get("columns"), pa.get("merges")) != (pb.get("columns"), pb.get("merges")):
            lines.append(f"as_printed columns {pa.get('columns')} -> {pb.get('columns')}, "
                         f"merges {pa.get('merges')} -> {pb.get('merges')}, "
                         f"narrow {pa.get('narrow')} -> {pb.get('narrow')}")
        for lay in ("as_printed", "regular"):
            fa, fb = len(da[lay]["flags"]), len(db[lay]["flags"])
            if fa != fb:
                lines.append(f"{lay} flags {fa} -> {fb}")
        if lines:
            changed += 1
            print(f"{name}:")
            for ln in lines:
                print("   ", ln)
    print(f"\n{changed} document(s) changed of {len(set(a) | set(b))}")
    print(f"As Printed columns {tot['columns_a']} -> {tot['columns_b']}; merges "
          f"{tot['merges_a']} -> {tot['merges_b']}; narrow columns {tot['narrow_a']} -> "
          f"{tot['narrow_b']}")
    print(f"documents with MORE columns: {more_cols}")
    print(f"documents with MORE merges: {more_merges}")
    print(f"VALUE-IDENTITY failures: {bad}")
    return 1 if bad else 0


def main(argv=None) -> int:
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
    from tests.harness.bootstrap import bootstrap
    bootstrap()
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("snap")
    s.add_argument("out")
    s.add_argument("--doc", default="")
    d = sub.add_parser("diff")
    d.add_argument("a")
    d.add_argument("b")
    x = ap.parse_args(argv)
    if x.cmd == "snap":
        snap(Path(x.out), x.doc)
        return 0
    return diff(Path(x.a), Path(x.b))


if __name__ == "__main__":
    sys.exit(main())
