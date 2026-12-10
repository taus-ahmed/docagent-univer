"""RUN T9 (stage 3.9): the page-fidelity check, permanent.

    backend\\.venv\\Scripts\\python.exe tools\\page_fidelity.py OUT.json [--doc NAME] [--limit N]

Per corpus document (tools/layout_snapshot.py documents, perceptions cached)
the As Printed LayoutDoc is built and written to a workbook, then compared
with the page words each cell is made of (`word_ids`):

  pair_relation  a label and the value printed directly right of it (same
                 line) or directly under it (same left edge): on the sheet
                 the value must be right of / under the label, under-pairs
                 must share the start column when both are left-aligned,
                 and a right-pair's sheet gap (characters) must not exceed
                 twice the page gap + 4
  pair_align     the value's sheet alignment differs from the printed one
                 (left under a left edge; identifiers exempt; RUN T13: a
                 value topping a column of 2+ figures on one right edge
                 below it is right-aligned as printed)
  column_split   a table heading and a body cell printed under it whose
                 sheet spans share neither the end (right-aligned) nor the
                 start (left-aligned) column
  separator      a cell that is only a pair mark, or holds one between words
  text_cut       one-line text cut by its neighbour after the fit rules, or
                 a font under 8 pt (`excel_fit.text_cut`)
  fill_mismatch  a cell inside a non-white filled box without a fill, or a
                 fill on a cell in no filled box

The LibreOffice render is the visual step (tools/t9_render.py, LOOK at the
images); `tools/lo_check.py` converts every workbook for `###` and open errors.
"""
from __future__ import annotations

import argparse
import io
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "backend" / "engine", ROOT / "backend", ROOT, ROOT / "tools"):
    sys.path.insert(0, str(p))
# --code DIR: measure the engine of another checkout (a before/after run);
# the documents and caches are still this checkout's
if "--code" in sys.argv:
    _code = Path(sys.argv[sys.argv.index("--code") + 1]).resolve()
    for p in (_code / "backend", _code / "backend" / "engine"):
        sys.path.insert(0, str(p))

CHECKS = ("pair_relation", "pair_align", "column_split", "separator", "text_cut",
          "fill_mismatch")
_MARKS = {"·", "|", "•", "¦", "‖", "∙"}


def _is_value(t: str) -> bool:
    import as_printed as AP
    t = t.strip()
    return bool(t) and (AP.is_figure(t) or bool(re.fullmatch(
        r"\d{1,2}[/.\-]\d{1,2}[/.\-]\d{2,4}|[#A-Z]{0,3}\d[\d\-]{3,}", t)))


def check(perc, ldoc, ws, n_examples=5) -> dict:
    import as_printed as AP
    import page_model as PM
    from app.services import excel_fit
    out = {k: 0 for k in CHECKS}
    ex = {k: [] for k in CHECKS}
    words = {}
    for p in perc.get("pages") or []:
        for w in p.get("words") or []:
            words[(p["page"], w["id"])] = w
    sheet = (ldoc.get("sheets") or [{}])[0]
    widths = sheet.get("col_widths") or []
    total = sum(widths) or 1.0
    cells = [c for b in sheet.get("blocks") or [] for c in b.get("cells") or []]
    for c in cells:
        ws_ = [words.get((c.get("page"), i)) for i in c.get("word_ids") or []]
        ws_ = [w for w in ws_ if w]
        c["_w"] = ws_
        if ws_:
            c["_x0"] = min(w["x0"] for w in ws_)
            c["_x1"] = max(w["x1"] for w in ws_)
            c["_top"] = min(w["top"] for w in ws_)
            c["_bot"] = max(w["bottom"] for w in ws_)
            c["_size"] = max(float(w.get("size") or 10) for w in ws_)

    def chars(k0, k1):
        return sum(widths[k] for k in range(k0, min(k1, len(widths)))) / total * 120

    by_page = {}
    for c in cells:
        if c.get("_w"):
            by_page.setdefault(c["page"], []).append(c)
    for pg, cs in by_page.items():
        for v in cs:
            if not _is_value(str(v.get("text") or "")) or "\n" in str(v.get("text") or ""):
                continue
            size = v["_size"]
            # right-pair: the nearest text cell left of it on its printed line
            left = [l for l in cs if l is not v and not _is_value(str(l.get("text") or ""))
                    and abs(l["_bot"] - v["_bot"]) <= 0.4 * size and l["_x1"] <= v["_x0"] + 1
                    and v["_x0"] - l["_x1"] <= 3 * size]
            if left:
                lab = max(left, key=lambda l: l["_x1"])
                gap_page = (v["_x0"] - lab["_x1"]) / (0.5 * size)
                if not (lab["row"] <= v["row"] <= lab["row"] + lab.get("rowspan", 1) - 1
                        and v["col"] > lab["col"]):
                    out["pair_relation"] += 1
                    ex["pair_relation"].append(f"{lab['text'][:20]} | {v['text'][:20]}")
                else:
                    gap_sheet = chars(lab["col"] + lab.get("colspan", 1), v["col"])
                    if gap_sheet > 2 * gap_page + 4:
                        out["pair_relation"] += 1
                        ex["pair_relation"].append(f"gap {lab['text'][:20]} | {v['text'][:20]}")
                continue
            # under-pair: a text cell directly above with the same left edge
            above = [l for l in cs if l is not v and not _is_value(str(l.get("text") or ""))
                     and l["_bot"] <= v["_top"] + 1 and v["_top"] - l["_bot"] <= 1.6 * size
                     and abs(l["_x0"] - v["_x0"]) <= 0.25 * size]
            if above:
                lab = max(above, key=lambda l: l["_bot"])
                if not v["row"] > lab["row"] or (
                        (lab.get("align") or "left") == "left"
                        and (v.get("align") or "left") == "left" and v["col"] != lab["col"]):
                    out["pair_relation"] += 1
                    ex["pair_relation"].append(f"under {lab['text'][:20]} / {v['text'][:20]}")
                # RUN T13 (A8b): a value topping a column of figures printed on
                # ONE right edge is right-aligned as printed, whatever left
                # edge it happens to share with the label above (the layout's
                # rule: a column of figures stays right)
                col = [o for o in cs if o is not v and _is_value(str(o.get("text") or ""))
                       and abs(o["_x1"] - v["_x1"]) <= 0.25 * size
                       and 0 < o["_top"] - v["_top"] < 200]
                if (v.get("align") or "left") != "left" and abs(lab["_x1"] - v["_x1"]) > 0.25 * size \
                        and len(col) < 2 \
                        and not re.fullmatch(r"[#A-Z]{0,3}\d[\d\-]{3,}", str(v["text"]).strip()):
                    out["pair_align"] += 1
                    ex["pair_align"].append(f"{lab['text'][:20]} / {v['text'][:20]}")
    # table columns
    regions = {}
    for c in cells:
        if c.get("region") and str(c.get("role") or "").startswith("table") and c.get("_w"):
            regions.setdefault((c["page"], c["region"]), []).append(c)
    for cs in regions.values():
        heads = [c for c in cs if str(c.get("role") or "").startswith("table_header")]

        def _fits(h, b):
            same_end = b["col"] + b.get("colspan", 1) == h["col"] + h.get("colspan", 1)
            # RUN T20 (P11b): a figure may not be merged (I11), so it sits in
            # ONE column; a heading that the sheet spans over that column
            # still stands over it - not a split
            inside = h["col"] <= b["col"] and \
                b["col"] + b.get("colspan", 1) <= h["col"] + h.get("colspan", 1)
            return same_end or b["col"] == h["col"] or inside
        for h in heads:
            for b in cs:
                if b in heads or b["row"] <= h["row"] or b.get("rowspan", 1) > 1:
                    continue
                if str(b.get("text") or "").rstrip().endswith(":"):
                    continue          # a summary line's label, not a value of the column
                if min(b["_x1"], h["_x1"]) - max(b["_x0"], h["_x0"]) <= 0:
                    continue
                if not _fits(h, b):
                    # RUN T20 (P11b): a cell printed across two headings of
                    # one heading row can be in only one of their columns:
                    # it is split only when it fits none of them
                    row_mates = [o for o in heads if o is not h and o["row"] == h["row"]
                                 and min(b["_x1"], o["_x1"]) - max(b["_x0"], o["_x0"]) > 0]
                    if any(_fits(o, b) for o in row_mates):
                        continue
                    out["column_split"] += 1
                    ex["column_split"].append(f"{h['text'][:15]} / {b['text'][:15]}")
    for c in cells:
        t = str(c.get("text") or "").strip()
        if t and (all(ch in _MARKS or ch.isspace() for ch in t)
                  or re.search(r"[A-Za-z0-9]\s[·|•]\s[A-Za-z0-9]", t)):
            out["separator"] += 1
            ex["separator"].append(t[:30])
    # RUN T20 P11: the font floor follows T20 Phase 4 (the page's own printed
    # size, within 25%): a 7.5 pt line printed 7.5 pt is not shrunk. Only a
    # size below any readable print (6 pt) still counts here.
    out["text_cut"] = len(excel_fit.text_cut(ws)) + sum(
        1 for row in ws.iter_rows() for x in row
        if x.value is not None and x.font is not None and (x.font.sz or 11) < 6)
    for c in cells:
        if not c.get("_w"):
            continue
        p = next((pp for pp in perc["pages"] if pp["page"] == c["page"]), None)
        fb = [b for b in PM.boxes_of(p) if b.get("fill")] if p else []
        box = PM.box_at(fb, c["_x0"], c["_top"], c["_x1"], c["_bot"], tol=1.5) if p else None
        if box is None and p:
            # RUN T12: a glyph box hangs 2-3 pt past the square it is printed
            # in (white letters on black code squares): the box holding the
            # cell's whole width and its vertical middle, 70% of its height
            h = max(c["_bot"] - c["_top"], 0.1)
            mid = (c["_top"] + c["_bot"]) / 2
            hits = [b for b in fb if b["x0"] - 1.5 <= c["_x0"] and c["_x1"] <= b["x1"] + 1.5
                    and b["top"] <= mid <= b["bottom"]
                    and min(b["bottom"], c["_bot"]) - max(b["top"], c["_top"]) >= 0.7 * h]
            box = min(hits, key=lambda b: (b["x1"] - b["x0"]) * (b["bottom"] - b["top"])) if hits else None
        filled = box is not None and AP.hex_fill(box["fill"]) is not None
        if filled != bool(c.get("fill")):
            out["fill_mismatch"] += 1
            ex["fill_mismatch"].append(str(c.get("text"))[:20])
    out["total"] = sum(out[k] for k in CHECKS)
    out["examples"] = {k: v[:n_examples] for k, v in ex.items() if v}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--doc", default="")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--code", default="")
    ap.add_argument("--examples", type=int, default=5, help="examples kept per check")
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
            sh = (ld.get("sheets") or [{}])[0]
            r = check(perc, ld, wb.active, a.examples)
            r["columns"] = len(sh.get("col_widths") or [])
            r["merges"] = len(wb.active.merged_cells.ranges)
            res[name] = r
        except Exception as e:                 # one document, never the run
            res[name] = {"error": f"{type(e).__name__}: {e}"[:200]}
        if a.limit and len(res) >= a.limit:
            break
    Path(a.out).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    tot = {k: sum(r.get(k, 0) for r in res.values()) for k in CHECKS + ("total", "columns", "merges")}
    print(len(res), "documents", tot, "errors", sum(1 for r in res.values() if "error" in r))


if __name__ == "__main__":
    main()
