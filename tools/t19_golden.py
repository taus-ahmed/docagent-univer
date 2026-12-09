"""RUN T19 phase 0: the golden snapshot's two missing parts.

    backend\\.venv\\Scripts\\python.exe tools\\t19_golden.py probe   [--out docs\\t19_golden\\base] [--docs local_docs\\DocAgent_testdocs]
    backend\\.venv\\Scripts\\python.exe tools\\t19_golden.py batches [--out docs\\t19_golden\\base] [--only same5,mixed3]

`probe`: tools/t18_golden.py for the probe documents the T18 manifest names
(docs/t18_golden/manifest_p6.json), found by file name under --docs. T18 read
them from the owner's folder (DOCAGENT_TESTDOCS, a "2.0 Testing" tree); the
same files sit under local_docs here. Replay only: no model call.

`batches`: multi-document jobs assembled at download time from the STORED
records of the single-document runs (<records>/<set>/<name>.<path>.json;
--records defaults to --out), through the same writers the download routes
call. No model call. Each batch gives <out>/batches/<batch>.<download>.xlsx. A
template batch needs every record to have been read with the batch's one
template, so its documents are the ones of the set that share one grid (a page
and its scan variants).

Phase 0 wrote the batches as the routes built them THEN (`--as-was`: the T18
writers, one sheet per inferred shape, 3-row gaps, Organized per document).
From phase 2 the batches go through the download builder as the routes build
them NOW: <batch>.<download>.xlsx is `sheets=combined` (the default) and
<batch>.<download>.per_document.xlsx the other switch position."""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import t19_ledger  # noqa: E402

t19_ledger.install()                     # this run's ledger and cap, before anything imports the T18 one
from t17_live import ROOT  # noqa: E402

MANIFEST = ROOT / "docs" / "t18_golden" / "manifest_p6.json"
V2 = ROOT / "local_docs" / "blindset_v2"

#: name -> (set, [documents], template document or None)
BATCHES = {
    # five documents of one layout (shape S7), no template
    "same5": ("v2", ["VS7-0", "VS7-1", "VS7-2", "VS7-3", "VS7-4"], None),
    # one page and its two scan variants: the one group of the set whose
    # records were read with ONE grid (VS3-4's); the templated same-layout batch
    "same3": ("v2", ["VS3-4", "VS8-4", "VX10"], "VS3-4"),
    # one wide (13 columns), one narrow (2 columns), one scan; no template
    "mixed3": ("v2", ["VS6-2", "Vother-1", "VX8"], None),
    # a W-2, a 1099, a bank statement and a scan together; no template
    "forms4": ("probe", ["pitt_sample_w2", "irs6744_1099R_ssa1099", "flowparse_bank_us",
                         "scan_carson_bank_6pg"], None),
}


def probe_names():
    m = json.loads(MANIFEST.read_text(encoding="utf-8"))
    return sorted({k.split("/")[1].rsplit(".", 2)[0] for k in m if k.startswith("probe/")})


def find_pdfs(folder):
    return {p.stem: p for p in Path(folder).rglob("*.pdf")}


def probe(a):
    import t17_realdocs as RD
    import t18_golden
    at = find_pdfs(a.docs)
    names = probe_names()
    missing = [n for n in names if n not in at]
    if missing:
        print("not on disk:", missing)
    RD.docs = lambda: {n: at[n] for n in names if n in at}
    sys.argv = ["t18_golden", "--out", a.out, "--only", "probe", "--match", a.match]
    t18_golden.main()


def batches(a):
    from tests.harness import bootstrap as bs
    bs.bootstrap()
    import openpyxl
    import run as B
    from app.services.excel_cells import _add_review_legend
    from app.services.excel_download import build_results_workbook
    from app.services.excel_organized import structure_result
    from app.services.excel_template import write_template_workbook
    out = Path(a.out) / "batches"
    out.mkdir(parents=True, exist_ok=True)
    pdfs = find_pdfs(a.docs)
    only = [x for x in a.only.split(",") if x]
    modes = [("", "combined"), (".per_document", "per_document")] if not a.as_was else [("", None)]

    def write_now(R, grid, x, sheets):
        with contextlib.redirect_stdout(io.StringIO()):
            wb = build_results_workbook(R, grid, None, openpyxl, provenance=True, audit=False, sheets=sheets)
        wb.save(x)
    for name, (group, docs, tdoc) in BATCHES.items():
        if only and name not in only:
            continue
        note = []
        src = Path(a.records or a.out) / group

        def pdf_of(d):
            return V2 / f"{d}.pdf" if group == "v2" else pdfs[d]

        def recs(path):
            R = []
            for d in docs:
                js = src / f"{d}.{path}.json"
                if not js.exists():
                    note.append(f"{d}.{path}.json missing")
                    return None
                for e in json.loads(js.read_text(encoding="utf-8"))["records"]:
                    R.append(B.Rec(pdf_of(d).name, e))
            return R

        base = recs("notemplate")
        paths = [("notemplate", base)]
        if tdoc:
            paths.append(("template", recs("template")))
        for label, R in paths:
            grid = json.loads((V2 / f"{tdoc}.json").read_text(encoding="utf-8"))["template"]["grid"] \
                if label == "template" else None
            for suffix, sheets in modes:
                x = out / f"{name}.{label}{suffix}.xlsx"
                if R is None or (x.exists() and not a.force):
                    continue
                if sheets is not None:
                    write_now(R, grid, x, sheets)
                    continue
                with contextlib.redirect_stdout(io.StringIO()):
                    if label == "template":
                        B.write_template(R, grid, x)
                    else:
                        B.write_notemplate(R, x)
        # Organized and As Printed: one source per document, as the route builds them
        by_doc = {}
        for r in base or []:
            by_doc.setdefault(r.filename, r)
        for rend in ("regular", "as_printed"):
            for suffix, sheets in modes:
                x = out / f"{name}.{rend}{suffix}.xlsx"
                if x.exists() and not a.force:
                    continue
                sources = [(pdf_of(d).name, by_doc.get(pdf_of(d).name), str(pdf_of(d))) for d in docs]
                with contextlib.redirect_stdout(io.StringIO()):
                    wb, n, missed = structure_result(sources, renderer=rend, sheets=sheets or "per_document")
                    if n:
                        _add_review_legend(wb, base or [])
                        wb.save(x)
                if missed:
                    note.append(f"{rend}{suffix}: {len(missed)} not laid out")
        print(name, " | ".join(note) or "ok", flush=True)
    _ = (openpyxl, write_template_workbook)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["probe", "batches"])
    ap.add_argument("--out", default=str(ROOT / "docs" / "t19_golden" / "base"))
    ap.add_argument("--docs", default=str(ROOT / "local_docs" / "DocAgent_testdocs"))
    ap.add_argument("--match", default="")
    ap.add_argument("--only", default="")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--records", default="", help="where the single-document records are (default: --out)")
    ap.add_argument("--as-was", action="store_true", help="batches as the routes built them before phase 2")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    probe(a) if a.what == "probe" else batches(a)


if __name__ == "__main__":
    main()
