"""RUN T15: the probe documents in BOTH layouts through the production export
path (app.services.excel_organized.structure_result, the code behind the
as_printed and regular layout downloads), no server, no model, no key.

    backend\.venv\Scripts\python.exe tools\t15_render.py OUT_DIR [NAME ...]

NAME is a document stem (looked up under local_docs/DocAgent_testdocs) or a
path; with no NAME every T15 probe (PROBES) is rendered. Writes
OUT_DIR/<stem>_as_printed.xlsx and OUT_DIR/<stem>_organized.xlsx and prints one
line per document sheet: max column, columns carrying a value, rows, merges.
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "local_docs" / "DocAgent_testdocs"

#: the 12 probes of docs/RUN_T15_PROMPT.md section 3
PROBES = ["1099/irs6744_1099NEC_1099K_garcia", "1099/irs_1098_joe_angela",
          "1099/irs6744_brokerage_1099DIV_MISC_INT_B", "bank_statement/flowparse_bank_us",
          "bank_statement/flowparse_neobank", "bank_statement/carson_bank_6pg",
          "bank_statement/mammoth_2pg", "credit_card/cfpb_handout",
          "credit_card/flowparse_card_us", "financial_statements/bancofcal_xyz",
          "financial_statements/tcnj_financials", "invoice/mobile_vendor_list_8pg"]

SIDE_SHEETS = ("Layout check", "Not organized", "Legend")
ROW = "%-42s %-10s %6s %6s %5s %6s"


def resolve(name):
    p = Path(name)
    if p.suffix.lower() == ".pdf" and p.exists():
        return p
    stem = p.stem if p.suffix else p.name
    hits = sorted(DOCS.rglob(stem + ".pdf"))
    return hits[0] if hits else None


def sheet_stats(ws):
    """Columns used on a document sheet: the sheet's max column and the
    columns that carry at least one value (merged-only columns do not)."""
    used = set()
    for row in ws.iter_rows():
        for c in row:
            if c.value is not None and str(c.value).strip() != "":
                used.add(c.column)
    return {"max_col": ws.max_column or 0, "value_cols": len(used),
            "rows": ws.max_row or 0, "merges": len(ws.merged_cells.ranges)}


def render(pdf, out, renderers=("as_printed", "regular")):
    from app.services.excel_organized import structure_result
    res = {}
    for r in renderers:
        wb, laid, missed = structure_result([(pdf.name, None, pdf)], renderer=r)
        suffix = "as_printed" if r == "as_printed" else "organized"
        path = out / (pdf.stem + "_" + suffix + ".xlsx")
        wb.save(path)
        stats = {ws.title: sheet_stats(ws) for ws in wb.worksheets if ws.title not in SIDE_SHEETS}
        res[suffix] = {"path": str(path), "laid_out": laid, "missed": [m[2] for m in missed],
                       "sheets": stats}
    return res


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("out")
    ap.add_argument("names", nargs="*")
    ap.add_argument("--layout", choices=["both", "as_printed", "organized"], default="both")
    a = ap.parse_args(argv)
    sys.path.insert(0, str(ROOT))
    from tests.harness.bootstrap import bootstrap
    bootstrap()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    renderers = {"both": ("as_printed", "regular"), "as_printed": ("as_printed",),
                 "organized": ("regular",)}[a.layout]
    names = a.names or [p.split("/")[-1] for p in PROBES]
    print(ROW % ("document", "layout", "maxcol", "valcol", "rows", "merges"))
    for name in names:
        pdf = resolve(name)
        if pdf is None:
            print(name + ": not found under " + str(DOCS))
            continue
        t = time.perf_counter()
        res = render(pdf, out, renderers)
        for suffix, r in res.items():
            for title, s in r["sheets"].items():
                print(ROW % (pdf.stem[:42], suffix, s["max_col"], s["value_cols"],
                             s["rows"], s["merges"]))
            if r["missed"]:
                print("    " + suffix + ": not laid out: " + repr(r["missed"]))
        print("    %.1f s" % (time.perf_counter() - t))
    return 0


if __name__ == "__main__":
    sys.exit(main())
