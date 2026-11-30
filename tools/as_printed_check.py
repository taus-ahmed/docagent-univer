"""RUN T7: the As Printed fidelity checks (a-d) on every corpus document.

    backend\\.venv\\Scripts\\python.exe tools\\as_printed_check.py [--doc NAME] [--json OUT]

  a. words   - every kept page word is in exactly one cell, every cell is
               made of page words only (in reading order), and every word
               not in a cell is listed as left out with a reason
  b. order   - on one printed line, a word further right is in a column
               further right; a line lower on the page is on a lower row
  c. overlap - no two cells (merges included) cover one sheet position
  d. open    - the workbook saves and opens with openpyxl, merges intact
               (LibreOffice conversion: tools/as_printed_render.py)
"""
from __future__ import annotations

import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "backend" / "engine", ROOT / "backend", ROOT, ROOT / "tools"):
    sys.path.insert(0, str(p))


def check(perc, ld) -> dict:
    import layout_doc as LD
    res = {"cells": 0, "words": 0, "missing": [], "twice": [], "foreign": [],
           "text_mismatch": [], "order": [], "overlap": [], "grid": 0}
    cells = [c for _s, _b, c in LD.cells(ld)]
    res["cells"] = len(cells)
    if ld.get("sheets"):
        res["grid"] = len(ld["sheets"][0].get("col_widths") or [])
    words = {}
    for p in perc.get("pages") or []:
        for w in p.get("words") or []:
            words[w["id"]] = w
    excluded_texts = {}
    for e in ld.get("excluded") or []:
        excluded_texts.setdefault((e.get("page"), e.get("text")), 0)
        excluded_texts[(e.get("page"), e.get("text"))] += 1
    seen = {}
    for c in cells:
        for wid in c.get("word_ids") or []:
            if wid not in words:
                res["foreign"].append(wid)
            seen[wid] = seen.get(wid, 0) + 1
        toks = " ".join(words[w]["text"] for w in c.get("word_ids") or [] if w in words).split()
        if toks != str(c.get("text", "")).split():
            res["text_mismatch"].append((c.get("text"), " ".join(toks)))
    res["twice"] = [w for w, n in seen.items() if n > 1]
    for wid, w in words.items():
        if wid in seen:
            continue
        k = (w.get("page"), w["text"])
        if excluded_texts.get(k):
            excluded_texts[k] -= 1
            continue
        if not any(p.get("needs_ocr") for p in perc["pages"] if p["page"] == w.get("page")):
            res["missing"].append((w.get("page"), w["text"]))
    res["words"] = len(seen)
    # b. order
    cell_of = {}
    for c in cells:
        for wid in c.get("word_ids") or []:
            cell_of[wid] = c
    for p in perc.get("pages") or []:
        lines = sorted(p.get("lines") or [], key=lambda ln: ln["baseline"])
        for ln in lines:
            cs = [cell_of[w] for w in ln["word_ids"] if w in cell_of]
            for a, b in zip(cs, cs[1:]):
                if a is not b and b["col"] <= a["col"] and b["row"] == a["row"]:
                    res["order"].append((p["page"], a["text"][:30], b["text"][:30], "column"))
        for a, b in zip(lines, lines[1:]):
            ca = [cell_of[w] for w in a["word_ids"] if w in cell_of]
            cb = [cell_of[w] for w in b["word_ids"] if w in cell_of]
            if not ca or not cb:
                continue
            if b["baseline"] - a["baseline"] > 0.5 * (a.get("size") or 10):
                for x in ca:
                    for y in cb:
                        if x is y:
                            continue
                        same_col = x["col"] < y["col"] + y.get("colspan", 1) and \
                            y["col"] < x["col"] + x.get("colspan", 1)
                        if same_col and y["row"] + y.get("rowspan", 1) - 1 < x["row"]:
                            res["order"].append((p["page"], x["text"][:30], y["text"][:30], "row"))
    # c. overlap
    res["overlap"] = [(cells[i]["text"][:30], cells[j]["text"][:30], pos)
                      for i, j, pos in LD.overlaps(cells)]
    return res


def open_check(ld, path) -> str:
    import openpyxl
    from app.services.excel_as_printed import write_as_printed
    wb = openpyxl.Workbook()
    write_as_printed(wb.active, ld)
    wb.save(path)
    wb2 = openpyxl.load_workbook(path)
    n = len(wb2.active.merged_cells.ranges)
    from app.services.excel_as_printed import needs_merge
    want = sum(1 for _s, _b, c in __import__("layout_doc").cells(ld) if needs_merge(c))
    return "ok" if n == want else f"merges {n} != {want}"


def main():
    import argparse
    import tempfile
    import as_printed as AP
    import layout_snapshot as LS
    ap = argparse.ArgumentParser()
    ap.add_argument("--doc", default="")
    ap.add_argument("--json", default="")
    a = ap.parse_args()
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
    out, bad = {}, 0
    tmp = Path(tempfile.mkdtemp())
    for name, perc, err in LS.perceptions():
        if a.doc and a.doc not in name:
            continue
        if perc is None:
            out[name] = {"error": err}
            continue
        ld = AP.build(perc, name)
        r = check(perc, ld)
        r["open"] = open_check(ld, tmp / "x.xlsx") if ld.get("sheets") else "no sheet"
        r["flags"] = ld.get("flags")
        out[name] = r
        fails = {k: len(r[k]) for k in ("missing", "twice", "foreign", "text_mismatch",
                                         "order", "overlap") if r[k]}
        if fails or r["open"] not in ("ok", "no sheet"):
            bad += 1
        print(f"{name}: {r['cells']} cells, grid {r['grid']}, {r['words']} words placed"
              + (f" FAIL {fails} open={r['open']}" if fails or r['open'] not in ('ok', 'no sheet')
                 else ""))
    print(f"TOTAL {len(out)} documents, {bad} failing a check; "
          f"grids over 60 columns: {[n for n, r in out.items() if r.get('grid', 0) > 60]}")
    if a.json:
        Path(a.json).write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")


if __name__ == "__main__":
    main()
