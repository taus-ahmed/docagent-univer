"""Compare two sets of downloads cell by cell (RUN T18, rule A).

    backend\\.venv\\Scripts\\python.exe tools\\golden_diff.py OLD_FOLDER NEW_FOLDER [--max 40] [--match regex] [--md file]
    backend\\.venv\\Scripts\\python.exe tools\\golden_diff.py --manifest FOLDER docs\\t18_golden\\manifest.json
    backend\\.venv\\Scripts\\python.exe tools\\golden_diff.py --against docs\\t18_golden\\manifest_p6.json FOLDER
    backend\\.venv\\Scripts\\python.exe tools\\golden_diff.py OWN.xlsx STACKED.xlsx --block "All documents" 20
    backend\\.venv\\Scripts\\python.exe tools\\golden_diff.py OLD NEW --stats   (RUN T20: columns, merges, merged numbers per sheet)

`--block` (RUN T19 phase 2): a document's own workbook (its first sheet) against
its block on a stacked sheet, the block put back to row 1: cells, merges, heights.

`--against`: the workbooks of FOLDER are hashed and compared with a manifest
(RUN T19: the T18 baseline folder itself is not always at hand, its hashes are).
A workbook the manifest names that the folder lacks, or whose hash differs, is a
difference; exit 0 only when every named workbook is there and equal.

Every .xlsx of either folder: sheets and their order and state, and per cell the
value and its type, number format, fill, font, border, alignment, comment, link;
merged cells, column widths, row heights, frozen panes, conditional formats,
drop-downs, pictures and charts. A file in one folder only is a difference.
Exit 0 only when nothing differs."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

import openpyxl


def rgb(c):
    return None if c is None else (c.type, c.value, c.tint)


def side(s):
    return None if s is None or s.style is None else (s.style, rgb(s.color))


def cell(c):
    """What one cell shows: {aspect: value}, the empty aspects left out."""
    v, f, o = c.value, c.fill, c.font
    d = {"value": None if v is None else [type(v).__name__, str(v) if not hasattr(v, "text") else f"{v.ref}:{v.text}"],
         "comment": c.comment.text if c.comment else None, "link": c.hyperlink.target or c.hyperlink.location if c.hyperlink else None}
    if c.has_style:
        d["format"] = c.number_format if c.number_format != "General" else None
        d["fill"] = str((f.fill_type, rgb(f.fgColor), rgb(f.bgColor))) if f.fill_type else None
        d["font"] = str((o.name, o.sz, o.b, o.i, o.u, o.strike, rgb(o.color)))
        b = c.border
        bs = [side(x) for x in (b.left, b.right, b.top, b.bottom)]
        d["border"] = str(bs) if any(bs) else None
        a = c.alignment
        d["align"] = str((a.horizontal, a.vertical, a.wrap_text, a.indent, a.text_rotation))
    return {k: x for k, x in d.items() if x is not None}


def sheet(ws):
    out = {"cells": {}}
    for row in ws.iter_rows():
        for c in row:
            d = cell(c)
            if d:
                out["cells"][c.coordinate] = d
    out["layout"] = {
        "state": ws.sheet_state, "merged": sorted(str(m) for m in ws.merged_cells.ranges), "frozen": ws.freeze_panes,
        "widths": {k: (x.width, x.hidden) for k, x in sorted(ws.column_dimensions.items())},
        "heights": {k: (x.height, x.hidden) for k, x in sorted(ws.row_dimensions.items()) if x.height or x.hidden},
        "conditional": sorted(f"{r.sqref} {[x.type + str(x.formula) for x in r.rules]}" for r in ws.conditional_formatting),
        "dropdowns": sorted(f"{d.sqref} {d.formula1}" for d in ws.data_validations.dataValidation),
        "pictures": len(ws._images), "charts": len(ws._charts), "filter": ws.auto_filter.ref}
    return out


def load(path):
    wb = openpyxl.load_workbook(path)
    return {"order": wb.sheetnames, "names": sorted(wb.defined_names), "sheets": {ws.title: sheet(ws) for ws in wb.worksheets}}


def digest(book):
    """One hash for all a workbook shows (the file's own bytes hold the time it was saved)."""
    return hashlib.sha256(json.dumps(book, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")).hexdigest()


def diff(a, b):
    """[(aspect, sheet, where, old, new)]"""
    out = []
    for k in ("order", "names"):
        if a[k] != b[k]:
            out.append(("sheets", "", k, a[k], b[k]))
    for s in sorted(set(a["sheets"]) & set(b["sheets"])):
        x, y = a["sheets"][s], b["sheets"][s]
        for k in x["layout"]:
            if x["layout"][k] != y["layout"][k]:
                out.append(("layout", s, k, x["layout"][k], y["layout"][k]))
        for ref in sorted(set(x["cells"]) | set(y["cells"]), key=lambda r: (int(re.sub(r"\D", "", r)), r)):
            p, q = x["cells"].get(ref, {}), y["cells"].get(ref, {})
            out += [(k, s, ref, p.get(k), q.get(k)) for k in sorted(set(p) | set(q)) if p.get(k) != q.get(k)]
    return out


def block_diff(own, stacked, first):
    """RUN T19 phase 2: a document's OWN sheet against its BLOCK on a stacked
    sheet whose row 1 is at `first` (1-based): every cell aspect, the merges
    and the row heights, the block put back to row 1. [(aspect, where, old, new)]."""
    off = first - 1
    a = sheet(own)
    b = {"cells": {}}
    from openpyxl.utils import get_column_letter
    for row in stacked.iter_rows(min_row=first, max_row=first + max(1, own.max_row) - 1):
        for c in row:
            d = cell(c)
            if d:
                b["cells"][f"{get_column_letter(c.column)}{c.row - off}"] = d
    out = []

    def unshift(v):
        """A block formula's own-sheet references put back to the own sheet's rows."""
        if isinstance(v, list) and v and v[0] == "str" and str(v[1]).startswith("="):
            return [v[0], re.sub(r"(?<![A-Za-z!'])(\$?[A-Z]{1,3}\$?)(\d+)",
                                 lambda m: m[1] + str(int(m[2]) - off), v[1])]
        return v
    for ref in sorted(set(a["cells"]) | set(b["cells"]), key=lambda r: (int(re.sub(r"\D", "", r)), r)):
        p, q = a["cells"].get(ref, {}), b["cells"].get(ref, {})
        q = {k: (unshift(x) if k == "value" else x) for k, x in q.items()}
        out += [(k, ref, p.get(k), q.get(k)) for k in sorted(set(p) | set(q)) if p.get(k) != q.get(k)]
    merged_b = sorted(str(m) for m in stacked.merged_cells.ranges if first <= m.min_row <= first + own.max_row - 1)
    want = sorted(re.sub(r"(\$?[A-Z]+)(\d+)", lambda m: m[1] + str(int(m[2]) + off), s) for s in a["layout"]["merged"])
    if want != merged_b:
        out.append(("merged", "", want, merged_b))
    heights_b = {k - off: (x.height, x.hidden) for k, x in stacked.row_dimensions.items()
                 if first <= k <= first + own.max_row - 1 and (x.height or x.hidden)}
    if a["layout"]["heights"] != heights_b:
        out.append(("heights", "", a["layout"]["heights"], heights_b))
    return out


def sheet_stats(ws):
    """RUN T20: used columns, merged ranges and merged ranges whose first cell
    holds a number or a date (I11)."""
    import datetime as _dt
    cols = {c.column for row in ws.iter_rows() for c in row if c.value not in (None, "")}
    mn = 0
    for m in ws.merged_cells.ranges:
        v = ws.cell(m.min_row, m.min_col).value
        if isinstance(v, (int, float, _dt.date, _dt.datetime)) and not isinstance(v, bool):
            mn += 1
    return {"sheet": ws.title, "columns": len(cols), "merged": len(ws.merged_cells.ranges), "merged_numbers": mn}


def stats(path):
    """[sheet_stats] for every sheet of one workbook."""
    return [sheet_stats(ws) for ws in openpyxl.load_workbook(path).worksheets]


def files(folder):
    return {p.relative_to(folder).as_posix(): p for p in sorted(Path(folder).rglob("*.xlsx")) if not p.name.startswith("~$")}


def against(a) -> int:
    """FOLDER (a.old) against a manifest of hashes: missing, changed, extra."""
    want = json.loads(Path(a.against).read_text(encoding="utf-8"))
    want = {k: v for k, v in want.items() if re.search(a.match, k)}
    have = {k: p for k, p in files(a.old).items() if re.search(a.match, k)}
    missing = sorted(set(want) - set(have))
    extra = sorted(set(have) - set(want))
    changed = sorted(k for k in set(want) & set(have) if digest(load(have[k])) != want[k])
    L = [f"{k}: named in the manifest, not in {a.old}" for k in missing]
    L += [f"{k}: differs from the manifest" for k in changed]
    L += [f"{k}: not in the manifest" for k in extra]
    L.append(f"{len(want)} workbooks in the manifest, {len(have)} in the folder: "
             f"{len(missing)} missing, {len(changed)} changed, {len(extra)} extra")
    print("\n".join(L))
    if a.md:
        Path(a.md).write_text("\n".join(L) + "\n", encoding="utf-8")
    return int(bool(missing or changed))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("old")
    ap.add_argument("new", nargs="?", default="")
    ap.add_argument("--manifest", action="store_true", help="write the hash of every workbook of OLD to NEW (a json file)")
    ap.add_argument("--against", default="", help="a manifest: OLD is the folder to check against it (NEW is ignored)")
    ap.add_argument("--max", type=int, default=40, help="lines shown for each file (0 = all)")
    ap.add_argument("--match", default="")
    ap.add_argument("--md", default="")
    ap.add_argument("--stats", action="store_true",
                    help="RUN T20: per sheet, columns used, merged ranges and merged numbers, old -> new")
    ap.add_argument("--block", nargs=2, metavar=("SHEET", "FIRST_ROW"), default=None,
                    help="OLD is a document's own workbook, NEW the stacked one: compare OLD's first sheet "
                         "with the block of NEW's SHEET starting at FIRST_ROW")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    if a.against:
        return against(a)
    if a.block:
        own = openpyxl.load_workbook(a.old).worksheets[0]
        stacked = openpyxl.load_workbook(a.new)[a.block[0]]
        d = block_diff(own, stacked, int(a.block[1]))
        for asp, ref, p, q in d[:a.max] if a.max else d:
            print(f"    {ref} {asp}: {str(p)[:110]!r} -> {str(q)[:110]!r}")
        print(f"{len(d)} differences between {a.old} and the block of {a.new}!{a.block[0]} at row {a.block[1]}")
        return int(bool(d))
    A = {k: p for k, p in files(a.old).items() if re.search(a.match, k)}
    if not A:
        print("no workbook in", a.old)          # nothing compared is not "no difference"
        return 2
    if a.manifest:
        Path(a.new).parent.mkdir(parents=True, exist_ok=True)
        Path(a.new).write_text(json.dumps({k: digest(load(p)) for k, p in A.items()}, indent=0), encoding="utf-8", newline="\n")
        print(len(A), "workbooks")
        return 0
    B = {k: p for k, p in files(a.new).items() if re.search(a.match, k)}
    tot, bad, n_cells, L = Counter(), 0, 0, []
    for k in sorted(set(A) | set(B)):
        if k not in A or k not in B:
            tot["file"] += 1
            bad += 1
            L.append(f"{k}: only in {'OLD' if k in A else 'NEW'}")
            continue
        x, y = load(A[k]), load(B[k])
        n_cells += sum(len(s["cells"]) for s in x["sheets"].values())
        d = diff(x, y)
        if a.stats:
            sa, sb = stats(A[k]), stats(B[k])
            L.append(f"{k}: " + "; ".join(
                f"{s['sheet']} cols {s['columns']}->{t['columns'] if t else '-'} merged {s['merged']}->"
                f"{t['merged'] if t else '-'} merged numbers {s['merged_numbers']}->{t['merged_numbers'] if t else '-'}"
                for s, t in zip(sa, sb + [None] * (len(sa) - len(sb)))))
        if d:
            bad += 1
            tot.update(r[0] for r in d)
            L.append(f"{k}: {len(d)} differences")
            L += [f"    {s}!{ref} {asp}: {str(p)[:110]!r} -> {str(q)[:110]!r}" for asp, s, ref, p, q in (d[:a.max] if a.max else d)]
            if a.max and len(d) > a.max:
                L.append(f"    ... and {len(d) - a.max} more")
    L.append(f"{len(set(A) | set(B))} workbooks, {n_cells} cells compared: {sum(tot.values())} differences in {bad} workbooks {dict(tot) or ''}")
    print("\n".join(L))
    if a.md:
        Path(a.md).write_text("\n".join(L) + "\n", encoding="utf-8")
    return int(bad > 0)


if __name__ == "__main__":
    sys.exit(main())
