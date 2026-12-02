"""RUN T14 (N1, D1): Regular workbooks of every corpus document (the 140,
lo_check's document list and OCR cache), then two counts per document:

  touching - two horizontally adjacent full cells on one sheet row where the
             left one shows its text against its RIGHT edge (right-aligned,
             or a number / date with no alignment) and the right one shows
             its text against its LEFT edge (left-aligned, or text / general
             with no alignment) with no indent: the two texts meet at the
             cell border and read as one (`180$5,760`).
  columns  - the sheet's used column count (D1).

    backend\\.venv\\Scripts\\python.exe tools\\t14_touching.py OUT.json [--doc NAME] [--xlsx DIR]

No model, no key. OUT.json: {doc: {"touching": [[A1, left, right], ...],
"columns": n}}; a summary line at the end.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import io
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "backend" / "engine", ROOT / "backend", ROOT, ROOT / "tools"):
    sys.path.insert(0, str(p))


def edge(c) -> str | None:
    """'right' / 'left' / None (centred, or nothing against an edge)."""
    v = c.value
    al = c.alignment
    h = (al.horizontal if al is not None else None) or "general"
    ind = float((al.indent if al is not None else 0) or 0)
    num = isinstance(v, (int, float, _dt.date, _dt.datetime)) and not isinstance(v, bool)
    if h == "general":
        h = "right" if num and c.data_type != "s" else "left"
    if h not in ("left", "right") or ind > 0:
        return None
    return h


def touching(ws) -> list:
    merged = set()
    for rng in ws.merged_cells.ranges:
        for r in range(rng.min_row, rng.max_row + 1):
            for k in range(rng.min_col, rng.max_col + 1):
                merged.add((r, k))
    out = []
    for row in ws.iter_rows():
        for a in row:
            if a.value is None or not str(a.value).strip() or (a.row, a.column) in merged:
                continue
            if a.column >= ws.max_column:
                continue
            b = ws._cells.get((a.row, a.column + 1))     # never creates a cell
            if b is None or b.value is None or not str(b.value).strip() or (b.row, b.column) in merged:
                continue
            if edge(a) == "right" and edge(b) == "left":
                out.append([a.coordinate, str(a.value)[:30], str(b.value)[:30]])
    return out


def main():
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--doc", default="")
    ap.add_argument("--xlsx", default="")
    a = ap.parse_args()
    import openpyxl
    import layout_snapshot as LS
    import lo_check as LC
    import structure_engine as S
    from app.services.excel_organized import write_layout
    xdir = Path(a.xlsx) if a.xlsx else Path(tempfile.mkdtemp(prefix="t14touch_"))
    xdir.mkdir(parents=True, exist_ok=True)
    res = {}
    for name, perc, err in LS.perceptions():
        if a.doc and a.doc not in name:
            continue
        if perc is None:
            res[name] = {"error": err}
            continue
        try:
            perc = LC.with_ocr(name, perc)
            lay = S.layout_document(perc)
            if not lay["pages"]:
                res[name] = {"touching": [], "columns": 0}
                continue
            wb = openpyxl.Workbook()
            write_layout(wb.active, lay, filename=name)
            f = xdir / f"{LC.safe(name)}__reg.xlsx"
            wb.save(f)
            ws = openpyxl.load_workbook(f).active
            cols = ws.max_column
            res[name] = {"touching": touching(ws), "columns": cols}
        except Exception as e:                        # one document, never the run
            res[name] = {"error": f"{type(e).__name__}: {e}"[:200]}
    Path(a.out).write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    ok = [r for r in res.values() if "error" not in r]
    print("documents", len(res), "errors", len(res) - len(ok),
          "touching", sum(len(r["touching"]) for r in ok),
          "docs_touching", sum(bool(r["touching"]) for r in ok),
          "columns", sum(r["columns"] for r in ok))


if __name__ == "__main__":
    main()
