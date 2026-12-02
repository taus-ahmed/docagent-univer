"""RUN T11 stage 1 (from tools/t9_record.py / t10_record.py): the 12 probe
documents through the WHOLE engine with the REAL model (record) or with the
recorded real answers (replay).

    backend\\.venv\\Scripts\\python.exe tools\\t11_record.py record            # extraction
    backend\\.venv\\Scripts\\python.exe tools\\t11_record.py record --plans    # + plan calls
    backend\\.venv\\Scripts\\python.exe tools\\t11_record.py replay [--plans]  # no network

Differences from t9/t10_record:
- the cap counts LIVE calls only: it wraps the cache's live function, so an
  answer served from the cache is never counted or refused;
- spending is kept in local_docs/t11/spend.json and carries over between
  runs (the run cap is 60 live calls or $3.00 in total);
- --plans also asks the per-page structure plans (perception_store.plan_pages,
  what STRUCTURE_PLANS_AT_EXTRACTION does in a job) after extraction and
  stores them with the result (needed by S4);
- a refused or failed probe is recorded, never fatal for the run.

GEMINI_API_KEY must be in this shell's environment (never a .env file:
DOCAGENT_TEST_NO_DOTENV is set; the key is never read, printed or logged).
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
OUT = ROOT / "local_docs" / "t11"
#: RUN T14 S5: T11_CACHE_NAME names another cache folder under local_docs/t11
#: (an empty one = every call live, for a same-day baseline)
CACHE = OUT / os.environ.get("T11_CACHE_NAME", "llm_cache")
#: RUN T14: its own ledger (60 calls over all T14 sessions): T11_SPEND_FILE
SPEND = OUT / os.environ.get("T11_SPEND_FILE", "spend.json")
MAX_CALLS = int(os.environ.get("T11_MAX_CALLS", "60"))
MAX_COST = float(os.environ.get("T11_MAX_COST", "3.00"))
#: S3 threshold trials: their own ledger and limits ($2 in all)
TRIAL_SPEND = OUT / "spend_trials.json"
TRIAL_MAX_CALLS = int(os.environ.get("T11_TRIAL_MAX_CALLS", "80"))
TRIAL_MAX_COST = float(os.environ.get("T11_TRIAL_MAX_COST", "2.00"))

from t9_record import PROBES  # noqa: E402  (the same 12 probes)


def kind_of(section: str) -> str:
    s = str(section or "")
    for pre, k in (("inference", "inference"), ("fields", "fields"),
                   ("retry:page", "page"), ("page", "page"),
                   ("structure plan", "plan")):
        if s.startswith(pre):
            return k
    return "other"


class Ledger:
    """Live calls and their cost, persisted across runs."""

    def __init__(self, path: Path, max_calls=None, max_cost=None):
        self.path = path
        self.max_calls = MAX_CALLS if max_calls is None else max_calls
        self.max_cost = MAX_COST if max_cost is None else max_cost
        d = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        self.calls = int(d.get("calls", 0))
        self.cost = float(d.get("cost", 0.0))
        self.refused = 0
        self.log: list = []
        self.doc = ""
        self.lock = threading.Lock()

    def save(self):
        self.path.write_text(json.dumps({"calls": self.calls, "cost": round(self.cost, 5)}),
                             encoding="utf-8")

    def wrap(self, live):
        """The cache's live function, capped and logged."""
        def capped(router, **kw):
            import llm_contract as C
            from connectors.base import LLMResponse
            sec = str(C.CALL_SECTION.get() or "")
            with self.lock:
                if self.calls >= self.max_calls or self.cost >= self.max_cost:
                    self.refused += 1
                    return LLMResponse(raw_text="", success=False,
                                       error="t11 cap reached", error_kind="cap")
                self.calls += 1
            t = time.perf_counter()
            r = live(router, **kw)
            secs = time.perf_counter() - t
            atts = [a for a in getattr(r, "attempts", None) or [] if isinstance(a, dict)]
            rec = {"doc": self.doc, "section": sec, "kind": kind_of(sec),
                   "seconds": round(secs, 2), "success": bool(getattr(r, "success", False)),
                   "error": (getattr(r, "error", None) or "")[:120],
                   "thinking_budget": kw.get("thinking_budget"),
                   "attempts": len(atts),
                   "prompt_tokens": sum(a.get("prompt_tokens") or 0 for a in atts),
                   "output_tokens": sum(a.get("output_tokens") or 0 for a in atts),
                   "thinking_tokens": sum(a.get("thinking_tokens") or 0 for a in atts),
                   "cost": round(sum(float(a.get("cost_estimate") or 0) for a in atts), 5),
                   "prompt_chars": len(kw.get("prompt") or "") + len(kw.get("text") or "")}
            with self.lock:
                self.cost += rec["cost"]
                self.log.append(rec)
                self.save()
            return r
        return capped


def summarise(res):
    return [{"success": bool(r.success), "error": getattr(r, "error", None),
             "extracted_data": dict(r.extracted_data or {})} for r in res or []]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["record", "replay"])
    ap.add_argument("--doc", default="")
    ap.add_argument("--plans", action="store_true")
    ap.add_argument("--tag", default="")
    ap.add_argument("--no-skip", action="store_true",
                    help="RUN T14 M2: ask the model plan for EVERY page (S4 skip off), so the "
                    "skip can be judged against the model's plans")
    ap.add_argument("--trial", default="", help="KIND=BUDGET (fields|page|plan): calls of "
                    "that kind asked LIVE with that thinking budget, into a copy of the cache")
    a = ap.parse_args()
    os.environ["DOCAGENT_TEST_NO_DOTENV"] = "1"
    from tests.harness import bootstrap as bs
    bs.bootstrap()
    from tests.harness.llm_cache import LLMCache
    from connectors.llm_router import LLMRouter
    import extractor
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
    global CACHE
    trial_kind = ""
    if a.trial:
        trial_kind, b = a.trial.split("=")
        base = CACHE
        CACHE = OUT / f"llm_cache_trial_{trial_kind}_{int(b)}"
        if not CACHE.exists():
            shutil.copytree(base, CACHE)
        from app.config import settings as _st
        setattr(_st, f"GEMINI_THINKING_BUDGET_{trial_kind.upper()}", int(b))
    CACHE.mkdir(parents=True, exist_ok=True)
    fp = ROOT / "tests" / "llm_cache" / "_render_fingerprint.json"
    if fp.exists() and not (CACHE / fp.name).exists():
        shutil.copy(fp, CACHE / fp.name)
    (OUT / "results").mkdir(parents=True, exist_ok=True)
    cache = LLMCache(mode=a.mode, cache_dir=CACHE)
    cache.install()
    led = Ledger(TRIAL_SPEND, TRIAL_MAX_CALLS, TRIAL_MAX_COST) if trial_kind else Ledger(SPEND)
    live_orig = cache._orig["extract"]
    cache._orig["extract"] = led.wrap(live_orig)
    if trial_kind:
        # calls of the trial kind skip the cache (the budget is not in the key)
        import llm_contract as _C
        disp = cache._dispatch
        capped = cache._orig["extract"]

        def _dispatch(method, orig, router, kwargs):
            if method == "extract" and kind_of(str(_C.CALL_SECTION.get() or "")) == trial_kind:
                return capped(router, **kwargs)
            return disp(method, orig, router, kwargs)
        cache._dispatch = _dispatch
    orch = SimpleNamespace(llm=LLMRouter())
    summary = {}
    try:
        for rel in PROBES:
            name = rel.split("/")[-1]
            if a.doc and a.doc not in name:
                continue
            pdf = DOCS / f"{rel}.pdf"
            led.doc = name
            cache.context = name
            n0, s0 = len(led.log), dict(cache.stats)
            t = time.perf_counter()
            buf = io.StringIO()
            plans, plan_err, plan_wall = None, None, None
            try:
                with contextlib.redirect_stdout(buf):
                    res = extractor.run_extraction(orch, str(pdf), None)
                err = None
            except BaseException as e:            # one probe, never the run
                res, err = [], f"{type(e).__name__}: {e}"[:300]
            wall = round(time.perf_counter() - t, 2)
            if a.plans:
                t2 = time.perf_counter()
                try:
                    with contextlib.redirect_stdout(buf):
                        import perception as P
                        from app.services import perception_store as PS
                        import structure_engine as _SE
                        if a.no_skip:
                            _SE.PLANS_SKIP_VALID_GEOMETRY = False
                        perc = P.read_document(str(pdf))
                        PS.plan_pages(perc, orch, str(pdf))
                        plans = perc.get("plans") or {}
                except BaseException as e:
                    plan_err = f"{type(e).__name__}: {e}"[:300]
                plan_wall = round(time.perf_counter() - t2, 2)
            (OUT / "results" / f"{name}.{a.mode}{a.tag}.json").write_text(
                json.dumps({"wall": wall, "error": err, "records": summarise(res),
                            "plans": plans, "plan_error": plan_err, "plan_wall": plan_wall},
                           ensure_ascii=False, default=str), encoding="utf-8")
            (OUT / "results" / f"{name}.{a.mode}{a.tag}.log").write_text(
                buf.getvalue(), encoding="utf-8")
            mine = led.log[n0:]
            summary[name] = {
                "wall": wall, "plan_wall": plan_wall, "error": err, "plan_error": plan_err,
                "live_calls": len(mine),
                "live_by_kind": {k: sum(1 for c in mine if c["kind"] == k)
                                 for k in sorted({c["kind"] for c in mine})},
                "cache_hits": cache.stats.get("hits", 0) - s0.get("hits", 0),
                "seconds_live": round(sum(c["seconds"] for c in mine), 1),
                "prompt_tokens": sum(c["prompt_tokens"] for c in mine),
                "output_tokens": sum(c["output_tokens"] for c in mine),
                "thinking_tokens": sum(c["thinking_tokens"] for c in mine),
                "cost": round(sum(c["cost"] for c in mine), 4),
                "failed_live": sum(1 for c in mine if not c["success"]),
                "records": len(res),
                "plans": len(plans or {}) if a.plans else None}
            print(name, json.dumps(summary[name]),
                  f"| ledger {led.calls} calls ${led.cost:.3f}", flush=True)
    finally:
        cache._orig["extract"] = live_orig        # uninstall must restore the real one
        cache.uninstall()
        (OUT / f"calls_{a.mode}{a.tag}.json").write_text(json.dumps(
            {"summary": summary, "calls": led.log, "ledger_calls": led.calls,
             "ledger_cost": round(led.cost, 4), "refused": led.refused,
             "cache_stats": cache.stats}, indent=1), encoding="utf-8")
        print("cache", cache.stats, "refused", led.refused,
              f"ledger {led.calls} calls ${led.cost:.3f}")


if __name__ == "__main__":
    main()
