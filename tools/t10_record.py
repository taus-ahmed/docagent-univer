"""RUN T10 stage 3 (from tools/t9_record.py): the 12 probe documents through the WHOLE engine with the
REAL model (record) or with the recorded real answers (replay).

    backend\\.venv\\Scripts\\python.exe tools\\t9_record.py record   # live, capped
    backend\\.venv\\Scripts\\python.exe tools\\t9_record.py replay   # no network

Record: GEMINI_API_KEY must be in this shell's environment (never a .env
file: DOCAGENT_TEST_NO_DOTENV is set; the key is never read, printed or
logged here). Hard caps: MAX_CALLS model calls or MAX_COST USD estimated
(the attempts' own cost_estimate), whichever first; a refused call is a
FAILED call. Each probe runs once, as a one-document no-template job.

Answers go to local_docs/t9/llm_cache (the harness's record/replay cache,
own directory). Results go to local_docs/t9/results/<probe>.json and the
per-call log (seconds, prompt/output/thinking tokens, cost) to
local_docs/t9/calls_<mode>.json.
"""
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
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "backend" / "engine", ROOT / "backend", ROOT, ROOT / "tools"):
    sys.path.insert(0, str(p))

DOCS = ROOT / "local_docs" / "DocAgent_testdocs"
OUT = ROOT / "local_docs" / "t10"
CACHE = OUT / "llm_cache"
MAX_CALLS = int(os.environ.get("T10_MAX_CALLS", "60"))
MAX_COST = float(os.environ.get("T10_MAX_COST", "3.00"))

PROBES = ["bank_statement/carson_bank_6pg", "financial_statements/bancofcal_xyz",
          "invoice/mobile_vendor_list_8pg", "bank_statement/flowparse_bank_us",
          "bank_statement/flowparse_neobank", "bank_statement/mammoth_2pg",
          "payslip/utah_paystub_2", "payslip/unm_paystub",
          "1099/irs6744_1099NEC_1099K_garcia", "1099/irs_1098_joe_angela",
          "w2/pitt_sample_w2", "payslip/saltlake_paycheck"]


class Capped:
    """Wraps the router; refuses calls past either cap; logs every call."""

    def __init__(self, router):
        self.router = router
        self.calls, self.cost, self.refused = 0, 0.0, 0
        self.log: list = []
        self.doc = ""
        self.lock = threading.Lock()

    def _refuse(self, why):
        from connectors.base import LLMResponse
        self.refused += 1
        return LLMResponse(raw_text="", success=False, error=f"t10 cap: {why}",
                           error_kind="cap")

    trial = ""            # call kind asked live past the cache (budget trial)
    orig = None

    def extract(self, **kw):
        import llm_contract as C
        sec = str(C.CALL_SECTION.get() or "")
        kind = kind_of(sec)
        if self.trial and kind == self.trial and self.orig is not None:
            fn = lambda **k: self.orig(self.router, **k)   # noqa: E731
        else:
            fn = self.router.extract
        with self.lock:
            if self.calls >= MAX_CALLS:
                return self._refuse(f"{MAX_CALLS} calls reached")
            if self.cost >= MAX_COST:
                return self._refuse(f"${MAX_COST:.2f} reached")
            self.calls += 1
        t = time.perf_counter()
        r = fn(**kw)
        secs = time.perf_counter() - t
        atts = [a for a in getattr(r, "attempts", None) or [] if isinstance(a, dict)]
        rec = {"doc": self.doc, "seconds": round(secs, 2), "section": sec, "kind": kind,
               "thinking_budget": kw.get("thinking_budget"),
               "live": not all(a.get("latency_ms") == 0 for a in atts) if atts else False,
               "success": bool(getattr(r, "success", False)),
               "attempts": len(atts),
               "prompt_tokens": sum(a.get("prompt_tokens") or 0 for a in atts),
               "output_tokens": sum(a.get("output_tokens") or 0 for a in atts),
               "thinking_tokens": sum(a.get("thinking_tokens") or 0 for a in atts),
               "cost": round(sum(float(a.get("cost_estimate") or 0) for a in atts), 5),
               "prompt_chars": len(kw.get("prompt") or "") + len(kw.get("text") or ""),
               "prompt_head": (kw.get("prompt") or "")[:60].replace("\n", " "),
               "images": len(kw.get("image_b64") or []) if isinstance(
                   kw.get("image_b64"), list) else int(bool(kw.get("image_b64")))}
        with self.lock:
            self.cost += rec["cost"]
            self.log.append(rec)
        return r

    def classify(self, **kw):
        with self.lock:
            if self.calls >= MAX_CALLS or self.cost >= MAX_COST:
                return self._refuse("cap reached")
            self.calls += 1
        return self.router.classify(**kw)

    def __getattr__(self, name):
        return getattr(self.router, name)


def kind_of(section: str) -> str:
    s = str(section or "")
    for pre, k in (("inference", "inference"), ("fields", "fields"),
                   ("retry:page", "page"), ("page", "page"),
                   ("structure plan", "plan")):
        if s.startswith(pre):
            return k
    return "other"


def summarise(res):
    out = []
    for r in res or []:
        ed = dict(r.extracted_data or {})
        out.append({"success": bool(r.success), "error": getattr(r, "error", None),
                    "extracted_data": ed})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["record", "replay"])
    ap.add_argument("--doc", default="")
    ap.add_argument("--trial", default="", help="KIND=BUDGET, e.g. inference=0")
    ap.add_argument("--tag", default="")
    a = ap.parse_args()
    os.environ["DOCAGENT_TEST_NO_DOTENV"] = "1"
    from tests.harness import bootstrap as bs
    bs.bootstrap()
    from tests.harness.llm_cache import LLMCache
    from connectors.llm_router import LLMRouter
    import extractor
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
    global CACHE
    trial_kind, trial_budget = "", None
    if a.trial:
        trial_kind, b = a.trial.split("=")
        trial_budget = int(b)
        base = CACHE
        CACHE = OUT / f"llm_cache_trial_{trial_kind}_{trial_budget}"
        if not CACHE.exists():
            shutil.copytree(base, CACHE)
        from app.config import settings as _st
        setattr(_st, f"GEMINI_THINKING_BUDGET_{'INFER' if trial_kind == 'inference' else trial_kind.upper()}",
                trial_budget)
    CACHE.mkdir(parents=True, exist_ok=True)
    fp = ROOT / "tests" / "llm_cache" / "_render_fingerprint.json"
    if fp.exists() and not (CACHE / fp.name).exists():
        shutil.copy(fp, CACHE / fp.name)
    (OUT / "results").mkdir(parents=True, exist_ok=True)
    cache = LLMCache(mode=a.mode, cache_dir=CACHE)
    cache.install()
    llm = Capped(LLMRouter())
    if trial_kind:
        llm.trial = trial_kind
        llm.orig = cache._orig["extract"]
    orch = SimpleNamespace(llm=llm)
    summary = {}
    try:
        for rel in PROBES:
            name = rel.split("/")[-1]
            if a.doc and a.doc not in name:
                continue
            pdf = DOCS / f"{rel}.pdf"
            llm.doc = name
            cache.context = name
            n0 = len(llm.log)
            t = time.perf_counter()
            buf = io.StringIO()
            try:
                with contextlib.redirect_stdout(buf):
                    res = extractor.run_extraction(orch, str(pdf), None)
                err = None
            except BaseException as e:            # one probe, never the run
                res, err = [], f"{type(e).__name__}: {e}"[:300]
            wall = round(time.perf_counter() - t, 2)
            (OUT / "results" / f"{name}.{a.mode}{a.tag}.json").write_text(
                json.dumps({"wall": wall, "error": err, "records": summarise(res)},
                           ensure_ascii=False, default=str), encoding="utf-8")
            (OUT / "results" / f"{name}.{a.mode}{a.tag}.log").write_text(buf.getvalue(),
                                                                   encoding="utf-8")
            mine = llm.log[n0:]
            summary[name] = {"wall": wall, "error": err, "calls": len(mine),
                             "cost": round(sum(c["cost"] for c in mine), 4),
                             "records": len(res)}
            print(name, summary[name], f"total calls {llm.calls} cost {llm.cost:.3f}",
                  flush=True)
    finally:
        cache.uninstall()
        (OUT / f"calls_{a.mode}{a.tag}.json").write_text(json.dumps(
            {"summary": summary, "calls": llm.log, "total_calls": llm.calls,
             "total_cost": round(llm.cost, 4), "refused": llm.refused,
             "cache_stats": cache.stats}, indent=1), encoding="utf-8")
        print("cache", cache.stats, "refused", llm.refused)


if __name__ == "__main__":
    main()
