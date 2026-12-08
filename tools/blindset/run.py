"""Run the RUN T16 blind set through the engine and build every download.

    backend\\.venv\\Scripts\\python.exe tools\\blindset\\run.py --tag baseline [--split dev|sealed|all]
        [--only S1-0,S2] [--paths template,notemplate,layout] [--mode record|replay] [--final] [--jobs 4]

Output: local_docs/blindset_out/<tag>/<id>.<path>.json|.xlsx. Answers are cached
in local_docs/blindset_cache (one call is never paid twice); live calls are
written to docs/t16_gemini_ledger.csv and stop at the caps (tools/t16_ledger)."""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import shutil
import sys
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT / "backend" / "engine", ROOT / "backend", ROOT, ROOT / "tools"):
    sys.path.insert(0, str(p))
SET = ROOT / "local_docs" / "blindset"
CACHE = ROOT / "local_docs" / "blindset_cache"


class Rec:
    """A DocumentResult stand-in: what the export writers read."""

    def __init__(self, name, ed):
        self.filename = self.original_filename = name
        self._ed, self.perception_json, self.s3_key, self.id, self.status = ed, None, None, 1, "completed"

    def get_extracted_data(self):
        return self._ed


def template_data(grid):
    grid = {**grid, "readTables": 2} if "cells" in grid else grid      # as the T16 editor saves it
    from app.services.template_parsing import _parse_template
    return _parse_template(SimpleNamespace(description=json.dumps(grid), document_type="other",
                                           name="blind", columns_json=None))


def write_template(recs, grid, out):
    import openpyxl
    from app.services.excel_cells import _add_review_legend
    from app.services.excel_slot import _write_excel
    from app.services.template_parsing import _analyse_template_regions
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Results"
    try:                                   # one tab per template sheet (T16 phase 4)
        from app.services.excel_template import write_template_workbook
    except ImportError:
        write_template_workbook = None
    if write_template_workbook:
        write_template_workbook(wb, ws, recs, grid, openpyxl, provenance=True, audit=False)
    else:
        _write_excel(ws, recs, grid, _analyse_template_regions(grid), openpyxl, provenance=True, audit=False)
    _add_review_legend(wb, recs)
    wb.save(out)


def write_notemplate(recs, out):
    import openpyxl
    from app.services.excel_cells import _add_review_legend
    from app.services.excel_legacy import _write_flat_table
    from app.services.excel_slot import _write_inferred_sheets
    wb = openpyxl.Workbook()
    ws = wb.active
    if not _write_inferred_sheets(wb, ws, recs, openpyxl, provenance=True, audit=False):
        _write_flat_table(ws, recs, openpyxl)
    _add_review_legend(wb, recs)
    wb.save(out)


def write_layout(recs, pdf, renderer, out):
    import perception as P
    from app.services.excel_cells import _add_review_legend
    from app.services.excel_organized import structure_result
    wb, n, missed = structure_result([(pdf.name, recs[0] if recs else None, str(pdf))], renderer=renderer)
    if not n:
        return missed
    _add_review_legend(wb, recs)
    wb.save(out)
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", required=True)
    ap.add_argument("--split", default="all")
    ap.add_argument("--only", default="")
    ap.add_argument("--paths", default="template,notemplate,layout")
    ap.add_argument("--mode", default="record")
    ap.add_argument("--final", action="store_true")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--set", default="blindset", help="folder under local_docs (blindset | blindset_v2)")
    ap.add_argument("--cache", default="blindset_cache")
    ap.add_argument("--plans", choices=["always", "if-rules-fail"], help="Organized laid out from the model's page plans")
    a = ap.parse_args()
    from tests.harness import bootstrap as bs
    bs.bootstrap()
    from connectors.llm_router import LLMRouter
    from tests.harness.llm_cache import LLMCache
    from t17_ledger import Ledger
    import extractor
    SET, CACHE = ROOT / "local_docs" / a.set, ROOT / "local_docs" / a.cache
    CACHE.mkdir(parents=True, exist_ok=True)
    fp = ROOT / "tests" / "llm_cache" / "_render_fingerprint.json"
    if fp.exists() and not (CACHE / fp.name).exists():
        shutil.copy(fp, CACHE / fp.name)
    cache = LLMCache(mode=a.mode, cache_dir=CACHE)
    cache.install()
    led = Ledger("blindset", final=a.final)
    orig = cache._orig["extract"]
    cache._orig["extract"] = led.wrap(orig)
    out = ROOT / "local_docs" / "blindset_out" / a.tag
    out.mkdir(parents=True, exist_ok=True)
    man = json.loads((SET / "manifest.json").read_text(encoding="utf-8"))
    only = [x for x in a.only.split(",") if x]
    paths = a.paths.split(",")
    orch = SimpleNamespace(llm=LLMRouter())
    from structure_engine import stored_plans as _stored
    try:
        for m in man:
            if a.split != "all" and m["split"] != a.split:
                continue
            if only and not any(m["id"] == o or m["shape"] == o for o in only):
                continue
            t = json.loads((SET / f"{m['id']}.json").read_text(encoding="utf-8"))
            pdf = SET / f"{m['id']}.pdf"
            scan = m["variant"] != "native"
            eds, line = {}, [m["id"]]
            for path in [p for p in ("template", "notemplate") if p in paths]:
                if path == "notemplate" and scan and m["shape"] != "S8":
                    continue                              # the scan variants: template path only
                dst = out / f"{m['id']}.{path}.json"
                if dst.exists() and not a.force:
                    eds[path] = json.loads(dst.read_text(encoding="utf-8"))["records"]
                    continue
                led.purpose = f"blindset {m['id']} {path}"
                c0, t0, buf, err, recs = led.spent, time.perf_counter(), io.StringIO(), None, []
                try:
                    with contextlib.redirect_stdout(buf):
                        grid = t["template"]["grid"]
                        if path == "template":
                            td = template_data(grid)
                            if td is None:
                                raise ValueError("this engine cannot load the template (several sheets)")
                            if td.get("sheets"):
                                from template_run import run_sheets
                                res = run_sheets(orch, str(pdf), td)
                            else:
                                res = extractor.run_extraction(orch, str(pdf), td)
                        else:
                            res = extractor.run_extraction(orch, str(pdf), None)
                    recs = [dict(r.extracted_data or {}) for r in res if r.success]
                    err = "; ".join(str(r.error) for r in res if not r.success) or None
                except BaseException as e:
                    if isinstance(e, KeyboardInterrupt):
                        raise
                    err = f"{type(e).__name__}: {e}"[:300]
                    buf.write(traceback.format_exc())
                secs = round(time.perf_counter() - t0, 2)
                recs = json.loads(json.dumps(recs, default=str))
                eds[path] = recs
                dst.write_text(json.dumps({"seconds": secs, "cost": round(led.spent - c0, 6), "error": err,
                                           "pages": m["pages"], "records": recs}, ensure_ascii=False), encoding="utf-8")
                (out / f"{m['id']}.{path}.log").write_text(buf.getvalue(), encoding="utf-8")
                line.append(f"{path} {secs}s ${led.spent - c0:.4f}" + (f" ERR {err[:60]}" if err else ""))
                if recs:
                    try:
                        with contextlib.redirect_stdout(io.StringIO()):
                            R = [Rec(pdf.name, e) for e in recs]
                            x = out / f"{m['id']}.{path}.xlsx"
                            write_template(R, grid, x) if path == "template" else write_notemplate(R, x)
                    except Exception as e:
                        line.append(f"{path} WRITER {type(e).__name__}: {e}"[:120])
            if "layout" in paths:
                ed = eds.get("notemplate") or eds.get("template") or []
                R = [Rec(pdf.name, e) for e in ed]
                if a.plans:             # phase 7, candidate B: what STRUCTURE_PLANS_AT_EXTRACTION stores
                    import structure_engine as SE
                    SE.PLANS_SKIP_VALID_GEOMETRY = a.plans != "always"
                    from app.services.perception_store import plan_pages
                    SE.stored_plans = lambda perc, f=pdf: (plan_pages(perc, orch, str(f)), _stored(perc))[1]
                    led.purpose = f"blindset {m['id']} plan"
                for rend in ("regular",) if a.plans else ("regular", "as_printed"):
                    x = out / f"{m['id']}.{rend}.xlsx"
                    if x.exists() and not a.force:
                        continue
                    t0 = time.perf_counter()
                    try:
                        with contextlib.redirect_stdout(io.StringIO()):
                            miss = write_layout(R, pdf, rend, x)
                        if miss:
                            line.append(f"{rend} not laid out")
                    except Exception as e:
                        line.append(f"{rend} {type(e).__name__}: {e}"[:120])
                    line.append(f"{rend} {time.perf_counter() - t0:.1f}s")
                    (out / f"{m['id']}.{rend}.time").write_text(str(round(time.perf_counter() - t0, 2)))
            if len(line) > 1:
                print(" | ".join(line) if m["split"] == "dev" else f"{m['id']} done" + ("" if len(line) else ""),
                      f"[ledger ${led.spent:.3f}]", flush=True)
    finally:
        cache._orig["extract"] = orig
        cache.uninstall()
        print("cache", cache.stats, "live", led.calls, "refused", led.refused, f"spent ${led.spent:.4f}")


if __name__ == "__main__":
    main()
