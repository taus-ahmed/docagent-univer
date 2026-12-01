"""RUN T10 stage 1/2/3: seconds per pipeline stage for one document, with the
offline stub model and a LATENCY MODEL per call type (no key, no network).

    backend\\.venv\\Scripts\\python.exe tools\\t10_stages.py [--doc NAME] [--scale 0.02]
        [--lat inference=23,fields=60,page=60,plan=15,other=30] [--plans] [--out F.json]
        [--lat-from local_docs/t10/calls_record.json]

Every model call sleeps latency(call type) x SCALE inside the real call path
(the process-wide call cap, the page pool, the file pool), so the concurrency
structure of the code decides the wall time. Model wall = the union of the
call intervals; CPU = total - model wall; estimate = CPU + model wall / SCALE.
With --lat-from the per-type latency is the MEAN of the real recorded calls.

Stages: ingest, ocr, inference, extraction (fields + pages + retries + checks),
plans (structure plans incl. page rendering, only with --plans), export (As
Printed + Regular workbooks from the perception). Numbers and stage names only.
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "backend" / "engine", ROOT / "backend", ROOT, ROOT / "tools"):
    sys.path.insert(0, str(p))

DOCS = ROOT / "local_docs" / "DocAgent_testdocs"
PROBES = {"mobile_vendor_list_8pg": "invoice", "carson_bank_6pg": "bank_statement",
          "mammoth_2pg": "bank_statement", "flowparse_bank_us": "bank_statement",
          "pitt_sample_w2": "w2", "bancofcal_xyz": "financial_statements",
          "flowparse_neobank": "bank_statement", "utah_paystub_2": "payslip",
          "unm_paystub": "payslip", "irs6744_1099NEC_1099K_garcia": "1099",
          "irs_1098_joe_angela": "1099", "saltlake_paycheck": "payslip"}


def kind_of(section: str) -> str:
    s = str(section or "")
    for pre, k in (("inference", "inference"), ("fields", "fields"),
                   ("retry:page", "page"), ("page", "page"),
                   ("structure plan", "plan")):
        if s.startswith(pre):
            return k
    return "other"


def union(iv):
    tot, end = 0.0, None
    for a, b in sorted(iv):
        if end is None or a > end:
            tot += b - a
            end = b
        elif b > end:
            tot += b - end
            end = b
    return tot


def lat_from(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    by = {}
    for c in data.get("calls") or []:
        by.setdefault(c.get("kind") or kind_of(c.get("section")), []).append(c["seconds"])
    return {k: sum(v) / len(v) for k, v in by.items() if v}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--doc", default="")
    ap.add_argument("--scale", type=float, default=0.02)
    ap.add_argument("--lat", default="inference=23,fields=60,page=60,plan=15,other=30")
    ap.add_argument("--lat-from", default="")
    ap.add_argument("--plans", action="store_true")
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    os.environ["DOCAGENT_TEST_NO_DOTENV"] = "1"
    from tests.harness import bootstrap as bs
    bs.bootstrap()
    from connectors.llm_router import LLMRouter, settings
    settings.PRIMARY_LLM = "stub"
    settings.LLM_FALLBACKS = ""
    import llm_contract as C
    import timings as TM
    import extractor
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
    lat = {k: float(v) for k, v in (kv.split("=") for kv in a.lat.split(","))}
    if a.lat_from:
        lat.update(lat_from(a.lat_from))
    calls, lock = [], threading.Lock()
    orig = LLMRouter._extract

    def slow(self, *args, **kw):
        sec = str(C.CALL_SECTION.get() or "")
        t = time.perf_counter()
        time.sleep(lat.get(kind_of(sec), lat.get("other", 30)) * a.scale)
        r = orig(self, *args, **kw)
        with lock:
            calls.append((kind_of(sec), t, time.perf_counter()))
        return r
    LLMRouter._extract = slow
    orch = SimpleNamespace(llm=LLMRouter())
    rows = {}
    for name, folder in PROBES.items():
        if a.doc and a.doc not in name:
            continue
        pdf = DOCS / folder / f"{name}.pdf"
        calls.clear()
        t0 = time.perf_counter()
        with contextlib.redirect_stdout(io.StringIO()):
            res = extractor.run_extraction(orch, str(pdf), None)
        t_ext = time.perf_counter() - t0
        tm = dict((res[0].extracted_data or {}).get("timings") or {}) if res else {}
        ext_calls = list(calls)
        plans_s, plan_calls, render_s = 0.0, [], 0.0
        if a.plans:
            from app.services import perception_store as PS
            settings.STRUCTURE_PLANS_AT_EXTRACTION = True
            calls.clear()
            tp = time.perf_counter()
            with contextlib.redirect_stdout(io.StringIO()):
                tr = time.perf_counter()
                PS._page_images(str(pdf))
                render_s = time.perf_counter() - tr
                PS.packed_for(str(pdf), {}, {}, orchestrator=orch)
            plans_s = time.perf_counter() - tp - render_s
            plan_calls = list(calls)
            settings.STRUCTURE_PLANS_AT_EXTRACTION = False
        te = time.perf_counter()
        with contextlib.redirect_stdout(io.StringIO()):
            import openpyxl
            import as_printed as AP
            import perception as P
            perc = P.read_document(pdf, ocr=True)
            AP.build(perc, pdf.stem)
            _ = openpyxl
        export_s = time.perf_counter() - te
        mw = union([(s, e) for _k, s, e in ext_calls])
        pw = union([(s, e) for _k, s, e in plan_calls])
        by_kind = {}
        for k, s, e in ext_calls + plan_calls:
            by_kind.setdefault(k, 0)
            by_kind[k] += 1
        inf_iv = [(s, e) for k, s, e in ext_calls if k == "inference"]
        rest_iv = [(s, e) for k, s, e in ext_calls if k != "inference"]
        row = {
            "pages": None,
            "calls": by_kind,
            "ingest_s": round(tm.get("ingest", 0), 2),
            "ocr_s": round(tm.get("ocr", 0), 2),
            "inference_est_s": round(union(inf_iv) / a.scale, 1),
            "fields_pages_est_s": round(union(rest_iv) / a.scale, 1),
            "cpu_extraction_s": round(t_ext - mw, 2),
            "plans_est_s": round((plans_s - pw) + pw / a.scale, 1) if a.plans else None,
            "render_s": round(render_s, 2) if a.plans else None,
            "export_s": round(export_s, 2),
            "critical_path_est_s": round((t_ext - mw) + mw / a.scale
                                         + ((plans_s - pw) + pw / a.scale if a.plans else 0)
                                         + render_s, 1),
            "call_waves": round(mw / a.scale / max(lat.values()), 2),
        }
        try:
            import pdfplumber
            with pdfplumber.open(str(pdf)) as d:
                row["pages"] = len(d.pages)
        except Exception:
            pass
        rows[name] = row
        print(name, json.dumps(row), flush=True)
    out = {"latency_model_s": lat, "scale": a.scale, "rows": rows,
           "concurrency": {k: getattr(settings, k, None) for k in
                           ("MODEL_CALL_CONCURRENCY", "PAGE_CALL_CONCURRENCY",
                            "INFER_CONCURRENCY", "DOCUMENT_CONCURRENCY",
                            "PAGE_CALL_MIN_PAGES")}}
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(json.dumps(out, indent=1), encoding="utf-8")
    _ = TM


if __name__ == "__main__":
    main()
