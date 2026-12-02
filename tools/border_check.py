"""RUN T12 (A9): borders as printed - the page's drawn lines against the
borders of the As Printed sheet, per document.

    backend\\.venv\\Scripts\\python.exe tools\\border_check.py OUT.json [--doc NAME] [--examples N]

Independent of how the layout placed the borders: the sheet is read back
from the written workbook (openpyxl cell borders) and every sheet row and
grid column is given its page position from the cells laid in it (row: the
printed top/bottom of its one-row cells; column: `grid_x`).

  found    a drawn line (`perception.strokes`, at least 6 pt long, on a page
           with laid-out text beside it) with a sheet border on the edge
           nearest it, within ONE cell of its position, over at least half
           the grid columns (rows, for a vertical line) it spans
  missing  a drawn line with no such border
  extra    a bordered cell edge on the sheet with no drawn line within one
           cell of it (counted per cell edge)
  unplaced a drawn line with no laid-out row on its page beside it (a line
           in an empty part of the page or beside left-out text) - listed,
           not counted as missing

Pages read by OCR carry no strokes (a scan's lines are pixels); their
borders come from ruled cells and are not checked here.
"""
from __future__ import annotations

import argparse
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "backend" / "engine", ROOT / "backend", ROOT, ROOT / "tools"):
    sys.path.insert(0, str(p))


def _page_geometry(ldoc, perc):
    """{page: (rows {row: (top, bottom)}, grid_x)} from the laid-out cells
    (grid_x the widest; `check` takes each page's own from `page_grids`)."""
    sheet = (ldoc.get("sheets") or [{}])[0]
    words = {}
    for p in perc.get("pages") or []:
        for w in p.get("words") or []:
            words[(p["page"], w["id"])] = w
    rows, tall = {}, []
    for b in sheet.get("blocks") or []:
        for c in b.get("cells") or []:
            ws = [words.get((c["page"], i)) for i in c.get("word_ids") or []]
            ws = [w for w in ws if w]
            if not ws:
                continue
            if c.get("rowspan", 1) != 1:
                tall.append((c, ws))
                continue
            t, bt = min(w["top"] for w in ws), max(w["bottom"] for w in ws)
            r = rows.setdefault(c["page"], {})
            o = r.get(c["row"], (1e9, -1e9))
            r[c["row"]] = (min(o[0], t), max(o[1], bt))
    for c, ws in tall:
        # a row holding only cells merged down over several rows: the first
        # printed line of such a cell
        r = rows.setdefault(c["page"], {})
        if c["row"] not in r:
            t = min(w["top"] for w in ws)
            r[c["row"]] = (t, t + max(float(w.get("size") or 10) for w in ws))
    return rows, sheet.get("grid_x") or []


#: RUN T13 (A9b): points within which a fully bordered boundary is preferred
#: to a nearer half-bordered one (half a body row)
NEAR_PT = 6.0


def _sheet_edges(ws):
    """{("h", row, col)} for a border under row `row` (0-based: between
    sheet rows row and row+1) over column col; {("v", col, row)} for a
    border on grid line col (left of column col) on row `row`."""
    out = set()
    for row in ws.iter_rows():
        for c in row:
            b = c.border
            if b is None:
                continue
            r, k = c.row - 1, c.column - 1
            if b.bottom is not None and b.bottom.style:
                out.add(("h", r, k))
            if b.top is not None and b.top.style:
                out.add(("h", r - 1, k))
            if b.left is not None and b.left.style:
                out.add(("v", k, r))
            if b.right is not None and b.right.style:
                out.add(("v", k + 1, r))
    return out


def check(perc, ldoc, ws, n_examples=5) -> dict:
    rows_by_page, gx = _page_geometry(ldoc, perc)
    edges = _sheet_edges(ws)
    res = {"strokes": 0, "found": 0, "missing": 0, "extra": 0, "unplaced": 0,
           "examples": {"missing": [], "extra": [], "unplaced": []}}
    if len(gx) < 2:
        return res
    ncol = len(gx) - 1

    def col_range(x0, x1):
        ks = [k for k in range(ncol) if min(x1, gx[k + 1]) - max(x0, gx[k]) > 0.25 * (gx[k + 1] - gx[k])]
        if not ks:
            m = (x0 + x1) / 2
            ks = [min(range(ncol), key=lambda k: abs((gx[k] + gx[k + 1]) / 2 - m))]
        return ks

    def nearest_line(x):
        return min(range(len(gx)), key=lambda i: abs(gx[i] - x))
    claimed = set()
    # RUN T13 (A9b): a file of several documents has one grid per document;
    # a page's columns are its own document's grid (the sheet's grid_x is
    # the widest one only, and other pages' lines were read against it)
    page_grids = ((ldoc.get("sheets") or [{}])[0].get("page_grids") or {})
    widest = gx
    for p in perc.get("pages") or []:
        gx = page_grids.get(str(p["page"])) or widest
        ncol = len(gx) - 1
        if ncol < 1:
            continue
        st = p.get("strokes") or {}
        rows = rows_by_page.get(p["page"]) or {}
        rs = sorted(rows)
        for e in st.get("h") or []:
            x0, x1, y = float(e[0]), float(e[1]), float(e[2])
            if x1 - x0 < 6:
                continue
            res["strokes"] += 1
            if not rs:
                res["unplaced"] += 1
                res["examples"]["unplaced"].append(f"p{p['page']} h y={y:.0f}")
                continue
            # the sheet row boundaries within one cell of y: between rows
            # a and a+1 when y lies from row a's top to row a+1's bottom
            # (rows of this page; a blank sheet row between counts too)
            cand = set()
            for i, r in enumerate(rs):
                t, b = rows[r]
                nxt = rs[i + 1] if i + 1 < len(rs) else None
                lo = t
                hi = rows[nxt][1] if nxt is not None else b + (b - t) + 2
                if lo - 2 <= y <= hi + 2:
                    for rr in range(r - 1, (nxt if nxt is not None else r + 1)):
                        cand.add(rr)
            if not cand:
                # above the page's first row: that row's top edge; below the
                # last: its bottom edge
                r0 = rs[0]
                cand.add(r0 - 1 if y < rows[r0][0] else rs[-1])
            ks = col_range(x0, x1)
            def _dist(rr):
                # page distance from y to the boundary under sheet row rr;
                # blank sheet rows between two printed rows share the gap
                # evenly (boundary j of n at (j + 0.5) / n of the way)
                above = [r for r in rs if r <= rr]
                below = [r for r in rs if r > rr]
                if not above or not below:
                    yb = rows[max(above)][1] if above else rows[min(below)][0]
                    return abs(yb - y)
                a, b = max(above), min(below)
                n = b - a
                g = rows[b][0] - rows[a][1]
                step = min(3.0, max(g, 0.0) / (2 * n))
                if rr == a:                    # just under row a
                    yb = rows[a][1] + step
                elif rr == b - 1:              # just over row b
                    yb = rows[b][0] - step
                else:
                    yb = rows[a][1] + g * ((rr - a) + 0.5) / n
                return abs(yb - y)
            # the nearest boundary that carries a border over at least half
            # the stroke's columns (an end column more or less is the same line)
            # RUN T13 (A9b): full coverage wins only among the boundaries
            # within NEAR_PT of the nearest half-covered one - it used to win
            # at any distance, so a line 0.6 pt from its boundary went to one
            # 30 pt away that a neighbouring box's line had covered whole
            # (two boxes stacked, a line under one and over the next)
            def _frac(rr):
                return sum(1 for k in ks if ("h", rr, k) in edges) / len(ks)
            half = [rr for rr in cand if _frac(rr) >= 0.5]
            dmin = min((_dist(rr) for rr in half), default=None)
            best = max(cand, key=lambda rr: (
                _frac(rr) >= 0.5 and (dmin is None or _dist(rr) <= dmin + NEAR_PT),
                _frac(rr) >= 0.85, _frac(rr) >= 0.5, -_dist(rr)))
            hit = [k for k in ks if ("h", best, k) in edges]
            if len(hit) * 2 >= len(ks):
                res["found"] += 1
                claimed.update(("h", best, k) for k in ks)
                # a stroke drawn wider than its cells claims its neighbours
                claimed.update(("h", best, k) for k in range(max(0, ks[0] - 1), min(ncol, ks[-1] + 2)))
            else:
                res["missing"] += 1
                res["examples"]["missing"].append(f"p{p['page']} h y={y:.0f} x={x0:.0f}-{x1:.0f}")
        for e in st.get("v") or []:
            y0, y1, x = float(e[0]), float(e[1]), float(e[2])
            if y1 - y0 < 6:
                continue
            res["strokes"] += 1
            hit_rows = [r for r in rs if y0 - 0.5 <= (rows[r][0] + rows[r][1]) / 2 <= y1 + 0.5]
            if not hit_rows:
                res["unplaced"] += 1
                res["examples"]["unplaced"].append(f"p{p['page']} v x={x:.0f}")
                continue
            k = nearest_line(x)
            cands = [kk for kk in (k - 1, k, k + 1) if 0 <= kk <= ncol]
            def _vfrac(kk):
                return sum(1 for r in hit_rows if ("v", kk, r) in edges) / len(hit_rows)
            best = max(cands, key=lambda kk: (_vfrac(kk) >= 0.85, _vfrac(kk) >= 0.5,
                                              -abs(gx[kk] - x)))
            got = [r for r in hit_rows if ("v", best, r) in edges]
            if len(got) * 2 >= len(hit_rows):
                res["found"] += 1
                lo, hi = min(hit_rows), max(hit_rows)
                claimed.update(("v", best, r) for r in range(lo - 1, hi + 2))
            else:
                res["missing"] += 1
                res["examples"]["missing"].append(f"p{p['page']} v x={x:.0f} y={y0:.0f}-{y1:.0f}")
    extra = sorted(e for e in edges if e not in claimed)
    res["extra"] = len(extra)
    res["examples"]["extra"] = [f"{e[0]} {e[1]},{e[2]}" for e in extra[:n_examples]]
    for k in ("missing", "unplaced"):
        res["examples"][k] = res["examples"][k][:n_examples]
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--doc", default="")
    ap.add_argument("--examples", type=int, default=5)
    a = ap.parse_args()
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
    import openpyxl
    import as_printed as AP
    import layout_snapshot as LS
    from app.services.excel_as_printed import write_as_printed
    res = {}
    for name, perc, err in LS.perceptions():
        if a.doc and a.doc not in name:
            continue
        if err:
            res[name] = {"error": err}
            continue
        try:
            ld = AP.build(perc, "x")
            wb = openpyxl.Workbook()
            write_as_printed(wb.active, ld)
            res[name] = check(perc, ld, wb.active, a.examples)
        except Exception as e:                 # one document, never the run
            res[name] = {"error": f"{type(e).__name__}: {e}"[:200]}
    Path(a.out).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    keys = ("strokes", "found", "missing", "extra", "unplaced")
    tot = {k: sum(r.get(k, 0) for r in res.values()) for k in keys}
    print(len(res), "documents", tot, "errors", sum(1 for r in res.values() if "error" in r))


if __name__ == "__main__":
    main()
