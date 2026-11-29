"""RUN T7 Stage 5: what the page geometry alone fills in a template, slot by
slot (no model): `engine/geometry_fill.py` over a PDF's PageModel.

    backend\.venv\Scripts\python.exe tools\geometry_fill_report.py PDF "template name part" [page]
"""
import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "backend" / "engine", ROOT / "backend", ROOT / "tools"):
    sys.path.insert(0, str(p))


def report(pdf, tpl_part, page_no=None):
    import geometry_fill as GF
    import perception as P
    import template_shape as TS
    import templates_2_0 as T
    t = T.by_name(tpl_part)
    sh = TS.compute_shape(T.grid_of(t))
    perc = P.read_document(pdf, ocr=True)
    pages = [p for p in perc["pages"] if page_no is None or p["page"] == page_no]
    out = {"fields": {}, "bands": {}}
    heads_by_row = {}
    for f in sh["field_slots"]:
        if f.get("col_header"):
            heads_by_row.setdefault(f["row"], []).append(f["col_header"])
    for f in sh["field_slots"]:
        got = None
        for p in pages:
            if f.get("col_header"):
                sib = [h for h in heads_by_row[f["row"]] if h != f["col_header"]]
                got = GF.matrix(p, f["row_label"], f["col_header"], sib)
            else:
                got = GF.field(p, f["row_label"])
            if got is not None:
                break
        out["fields"][f["ref"]] = (f["row_label"], f.get("col_header"), got)
    seen = {}
    for b in sh["repeat_bands"]:
        heads = [c.get("header") if isinstance(c, dict) else c for c in b["columns"]]
        k = tuple(heads)
        occ = seen.get(k, 0)
        seen[k] = occ + 1
        rows = None
        for p in pages:
            rows = GF.band(p, heads, occ, title=b["name"].replace("_", " "))
            if rows:
                break
        out["bands"][b["name"]] = rows
    return out


def main():
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
    pdf, part = sys.argv[1], sys.argv[2]
    pg = int(sys.argv[3]) if len(sys.argv) > 3 else None
    r = report(pdf, part, pg)
    for ref, (lab, ch, got) in r["fields"].items():
        v = "(label not found)" if got is None else repr(got["value"])
        print(f"  {ref:5} {lab!s:28} {ch or '':20} = {v}")
    for name, rows in r["bands"].items():
        print(f"  {name}: {'(headings not found)' if rows is None else len(rows)} rows")
        for row in rows or []:
            print("     ", row["values"])


if __name__ == "__main__":
    main()
