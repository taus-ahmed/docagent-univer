"""RUN T7b (stage 3): template slots on the scan class with GEOMETRY_SLOT_FILL
off / scans / all, the dev STUB provider (no model call).

    backend\\.venv\\Scripts\\python.exe tools\\geometry_slots_run.py OUT.json [--templates]

Per (template, PDF): every field slot's value and level, every band's rows,
under each mode. `--templates` runs the 20 2.0 templates on their own PDFs
(slots filled / total per mode) instead of the scan class.

THE TRUTH IS A STAND-IN. A scan made from a digital original (scans_made/)
is compared with the same template's slots read from the ORIGINAL's text
layer by geometry (exact words, no OCR); a slot the original's geometry does
not fill has no truth and is not counted. The stub answers by rule from the
page text: this measures the pipeline, never a real model's accuracy.
"""
from __future__ import annotations

import contextlib
import io
import json
import re
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "backend" / "engine", ROOT / "backend", ROOT, ROOT / "tools"):
    sys.path.insert(0, str(p))
DOCS = ROOT / "local_docs" / "DocAgent_testdocs"

#: (template name part, scan PDF, digital original or None). The other scan
#: pages of the corpus (UTEP pay stub, CCSU invoice, 1099-NEC Ellis, the
#: 25-page long scan) have no 2.0 template and are not in this run.
SCANS = [
    ("IRS Form W-2 (group of 4)", "scans_made/scan_irs_w2_2021.pdf", "w2/irs_w2_2021.pdf"),
    ("IRS Form W-2 (group of 4)", "scans_made/photo_irs_w2_2021.pdf", "w2/irs_w2_2021.pdf"),
    ("Carson Bank", "scans_made/scan_carson_bank_6pg.pdf", "bank_statement/carson_bank_6pg.pdf"),
    ("Carson Bank", "scans_made/photo_carson_bank_6pg.pdf", "bank_statement/carson_bank_6pg.pdf"),
    ("University and County Pay Stubs", "payslip/saltlake_paycheck.pdf", None),
]

#: the owner's values for job 186 (RUN T7 prompt), the only truth for the
#: Salt Lake scan page: {row label (col header): value}
SALTLAKE = {("Pay Rate:", None): "$2,032.15", ("Pay Group:", None): "",
            ("Current", "TOTAL GROSS"): "2,069.65", ("Current", "FED TAXABLE GROSS"): "1,937.92",
            ("Current", "TOTAL TAXES"): "421.03", ("Current", "TOTAL DEDUCTIONS"): "134.25",
            ("Current", "NET PAY"): "1,514.37"}


#: originals that are BLANK forms (looked at by hand): every slot's truth is empty
BLANK_ORIGINALS = {"w2/irs_w2_2021.pdf"}


def norm(v) -> str:
    return re.sub(r"[^0-9a-z]", "", str(v or "").casefold())


def run(orch, tpl, pdf, mode):
    import extractor
    import geometry_slots as GS
    import templates_2_0 as T
    from app.config import settings
    settings.GEOMETRY_SLOT_FILL = mode
    GS._CACHE.clear()
    with contextlib.redirect_stdout(io.StringIO()):
        res = extractor.run_extraction(orch, str(pdf), {"layout": T.grid_of(tpl),
                                                        "doc_type": tpl["document_type"],
                                                        "mode": "layout"})
    out = {"fields": {}, "rows": {}, "geometry": {}}
    for r in res:
        ed = r.extracted_data or {}
        conf = (ed.get("validation") or {}).get("confidence_map") or {}
        # a file split into several records: a slot's value is the one any
        # record filled
        for ref, v in (ed.get("extracted_fields") or {}).items():
            if str(v or "").strip() or ref not in out["fields"]:
                out["fields"][ref] = (v, conf.get(ref))
        for k, v in ed.items():
            if k.endswith("_rows") and isinstance(v, list):
                out["rows"].setdefault(k, []).extend(
                    {kk: vv for kk, vv in row.items() if not kk.startswith("_")} for row in v)
        for k, v in ((ed.get("validation") or {}).get("geometry") or {}).items():
            out["geometry"][k] = out["geometry"].get(k, 0) + v
    return out


def truth_from_original(tpl, pdf):
    """{ref: value} the original's text layer prints for each field slot,
    read by geometry (exact words)."""
    import geometry_slots as GS
    import perception as P
    import template_shape as TS
    import templates_2_0 as T
    sh = TS.compute_shape(T.grid_of(tpl))
    slots = {"fields": sh["field_slots"], "tables": sh["repeat_bands"]}
    perc = P.read_document(pdf)
    pages = {p["page"]: p for p in perc["pages"]}
    got = GS.read_fields(slots, pages)
    out = {ref: g["value"] for ref, g in got.items() if g.get("value")}
    # the original's Regular layout pairs each label with the cell right of
    # it - preferred where exactly one cell prints the label (the field
    # reader runs on past a value without a colon to the box's end, and a
    # boxed form prints the value UNDER its label)
    import structure_engine as S
    lay = S.layout_document(perc)
    cells = [c for page in lay["pages"] for c in page]
    at = {(id(page), c["row"], c["col"]): c for page in lay["pages"] for c in page}
    for f in sh["field_slots"]:
        if f.get("col_header"):
            continue
        want = norm(f["row_label"])
        hits = [(pg, c) for pg in lay["pages"] for c in pg if norm(c.get("text")) == want]
        if len(hits) != 1:
            continue
        pg, c = hits[0]
        nxt = at.get((id(pg), c["row"], c["col"] + 1))
        if nxt is not None and nxt.get("role") == "value" and str(nxt.get("text")).strip():
            out[f["ref"]] = nxt["text"]
    _ = cells
    return out


def main():
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
    from tests.harness import bootstrap as bs
    bs.bootstrap()
    from connectors.llm_router import LLMRouter, settings
    import templates_2_0 as T
    import template_shape as TS
    settings.PRIMARY_LLM = "stub"
    settings.LLM_FALLBACKS = ""
    orch = SimpleNamespace(llm=LLMRouter())
    outp = Path(sys.argv[1])
    res = {}
    if "--templates" in sys.argv:
        import templates_stub_run as TSR
        for tpl, pdf in TSR.pairs():
            if pdf is None:
                continue
            row = {}
            for mode in ("off", "scans", "all"):
                try:
                    r = run(orch, tpl, pdf, mode)
                except Exception as e:                 # one template, never the run
                    row[mode] = {"error": f"{type(e).__name__}: {e}"[:120]}
                    continue
                total = len(TS.compute_shape(T.grid_of(tpl))["field_slots"])
                row[mode] = {"filled": sum(1 for v, _c in r["fields"].values()
                                           if str(v or "").strip()),
                             "total": total, "rows": sum(len(v) for v in r["rows"].values()),
                             "geometry": r["geometry"]}
            res[tpl["name"]] = {"pdf": pdf.relative_to(DOCS).as_posix(), **row}
            print(tpl["name"][:50], {m: (row[m].get("filled"), row[m].get("total"))
                                     for m in row}, flush=True)
        outp.write_text(json.dumps(res, indent=1, default=str), encoding="utf-8")
        return
    for part, scan, orig in SCANS:
        tpl = T.by_name(part)
        sh = TS.compute_shape(T.grid_of(tpl))
        lab = {f["ref"]: (f["row_label"], f.get("col_header")) for f in sh["field_slots"]}
        if orig in BLANK_ORIGINALS:
            # read by hand: the original prints no value in any box, so the
            # right answer for every slot is empty
            truth = {f["ref"]: "" for f in sh["field_slots"]}
        elif orig:
            truth = truth_from_original(tpl, DOCS / orig)
        else:
            truth = {ref: v for ref, k in lab.items() for kk, v in SALTLAKE.items()
                     if (str(k[0]).strip(), k[1] or None) == kk}
        entry = {"template": tpl["name"], "truth_slots": len(truth), "modes": {}}
        for mode in ("off", "scans", "all"):
            try:
                r = run(orch, tpl, DOCS / scan, mode)
            except Exception as e:                     # one document, never the run
                entry["modes"][mode] = {"error": f"{type(e).__name__}: {e}"[:160]}
                continue
            right, wrong, empty = [], [], []
            for ref, want in truth.items():
                v, c = r["fields"].get(ref, ("", None))
                if norm(v) == norm(want):
                    right.append(ref)
                elif not str(v or "").strip():
                    empty.append(ref)
                else:
                    wrong.append((ref, v, want, c))
            entry["modes"][mode] = {"right": len(right), "wrong": wrong, "empty": empty,
                                    "filled": sum(1 for v, _c in r["fields"].values()
                                                  if str(v or "").strip()),
                                    "total": len(sh["field_slots"]),
                                    "rows": {k: len(v) for k, v in r["rows"].items()},
                                    "geometry": r["geometry"],
                                    "fields": r["fields"]}
        res[scan] = entry
        print(scan, {m: (e.get("right"), len(e.get("wrong") or []), e.get("filled"))
                     for m, e in entry["modes"].items()}, "truth", len(truth), flush=True)
        outp.write_text(json.dumps(res, indent=1, default=str), encoding="utf-8")


if __name__ == "__main__":
    main()
