"""RUN T20 Phase 10: correctness counts for (source, workbook) pairs. Counts only.

For every printed AMOUNT token of the source's pages (text layer, or OCR as a
job reads a scan): in a cell, listed on the Layout check / Legend, or SILENT
(neither). For every text cell: a date shape kept as text, a quantity kept as
text, the words "not checked", two facts joined with " | ". Properties of the
page and the cell only; no document type, no expected value.

    backend\\.venv\\Scripts\\python.exe tools\\coverage_check.py SOURCE WORKBOOK
    backend\\.venv\\Scripts\\python.exe tools\\coverage_check.py --dev docs\\t20_check\\dev_p10 [--kind regular] [--json out.json]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))


def counts(pages, wb) -> dict:
    import fidelity_invariants as FI
    R = FI.reading(pages, wb)
    c = Counter()
    silent = []
    cells = set()                     # numbers in the document's own sheets (not the Layout check)
    for ws in FI.doc_sheets(wb):
        for cell in FI.used_cells(ws):
            v = cell.value
            if FI._num(v):
                cells.add(FI.key(v))
            elif isinstance(v, str):
                for t in re.findall(r"[(\-−]?[" + FI._CUR + r"]?\d[\d,]*(?:\.\d+)?\)?%?", v):
                    av = FI.amount_value(t)
                    if av is not None:
                        cells.update({FI.key(av), FI.key(av * 100)} if t.endswith("%") else {FI.key(av)})
    for pg, tok, v in R["page_amounts"]:
        c["printed"] += 1
        if FI.key(v) in cells or (tok.endswith("%") and FI.key(v * 100) in cells):
            c["in_cell"] += 1
        elif tok in R["lc_text"]:
            c["listed"] += 1
        else:
            c["silent"] += 1
            silent.append(f"p{pg} {tok}")
    C = FI.completeness(pages, wb, R)
    c["unread_unnamed"] = len(C["unread"])
    for ws in FI.doc_sheets(wb):
        for cell in FI.used_cells(ws):
            v = cell.value
            if not isinstance(v, str):
                continue
            s = v.strip()
            if FI.DATE.match(s) or FI.DATE_WORDS.match(s):
                c["text_date"] += 1
            elif FI.is_amount_text(s):
                c["numeric_text"] += 1
            if re.search(r"\bnot checked\b", s, re.I):
                c["not_checked"] += 1
            if " | " in s:
                c["joined"] += 1
            if FI.DASH.match(s):
                c["dash_text"] += 1
    return {"counts": dict(c), "silent": silent[:8]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("source", nargs="?")
    ap.add_argument("workbook", nargs="?")
    ap.add_argument("--dev", default="", help="a DEV build folder (index.json of docs/t20_check/dev)")
    ap.add_argument("--kind", default="", help="regular or as_printed (default both)")
    ap.add_argument("--json", default="")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    import fidelity_check as FC
    FC.boot()
    import openpyxl
    if a.source:
        r = counts(FC.pages_of(Path(a.source)), openpyxl.load_workbook(a.workbook))
        print(json.dumps(r, ensure_ascii=False, indent=1))
        return
    ix = json.loads((ROOT / "docs" / "t20_check" / "dev" / "index.json").read_text(encoding="utf-8"))
    out, tot = {}, {}
    for kind in ([a.kind] if a.kind else ["regular", "as_printed"]):
        t = Counter()
        for k, rel in sorted(ix.items()):
            x = Path(a.dev) / f"{k}.{kind}.xlsx"
            if not x.exists():
                continue
            src = Path(rel) if Path(rel).is_absolute() else ROOT / rel
            try:
                r = counts(FC.pages_of(src), openpyxl.load_workbook(x))
            except Exception as e:                       # one file, never the run
                print(f"{k} {kind}: {type(e).__name__}: {str(e)[:100]}")
                continue
            out[f"{k}.{kind}"] = r
            t.update(r["counts"])
            t["documents"] += 1
        tot[kind] = dict(t)
        print(f"{kind}: " + ", ".join(f"{n} {t[n]}" for n in
              ("documents", "printed", "in_cell", "listed", "silent", "unread_unnamed",
               "text_date", "numeric_text", "not_checked", "joined", "dash_text")))
        worst = sorted(((r["counts"].get("silent", 0), k) for k, r in out.items() if k.endswith(kind)),
                       reverse=True)[:5]
        for n, k in worst:
            if n:
                print(f"  silent {n:4}  {k}  {'; '.join(out[k]['silent'][:4])}")
    if a.json:
        Path(a.json).write_text(json.dumps({"totals": tot, "files": out}, ensure_ascii=False, indent=1),
                                encoding="utf-8")


if __name__ == "__main__":
    main()
