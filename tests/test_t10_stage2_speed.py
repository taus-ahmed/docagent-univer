"""RUN T10 stage 2: one process-wide model-call limit, 429 waited out outside
the call slot, the limiter wait time in the timings."""
from __future__ import annotations

import random
import threading
import time
from types import SimpleNamespace

from tests.harness import bootstrap as bs

bs.bootstrap()

from tests.run_q_support import make_pdf  # noqa: E402


class _Resp:
    def __init__(self, ok=True, status=None, retry_after=None):
        self.success = ok
        self.raw_text = "{}" if ok else ""
        self.parsed_json = {} if ok else None
        self.error = "" if ok else "Gemini error: HTTP 429"
        self.error_kind = None if ok else "transient"
        self.attempts = [] if ok else [{"http_status": status, "error_kind": "transient",
                                        "retry_after": retry_after, "cost_estimate": 0.0}]
        self.tokens_used = 0
        self.model_used = "fake"


def _router(monkeypatch):
    from connectors.llm_router import LLMRouter
    import response_cache as RC
    monkeypatch.setattr(RC, "_size", lambda: 0)
    r = LLMRouter.__new__(LLMRouter)
    r.providers = [("gemini", None)]
    r.stats = {"failures": 0}
    return LLMRouter, r


def _fast(monkeypatch):
    from app.config import settings
    monkeypatch.setattr(settings, "LLM_BACKOFF_BASE_S", 0.001, raising=False)
    monkeypatch.setattr(settings, "RATE_LIMIT_MAX_WAIT_S", 0.01, raising=False)


def _unpatched(monkeypatch, LLMRouter):
    from tests.test_t9_stage7_speed import _unpatched as up
    up(monkeypatch, LLMRouter)


def test_a_429_is_asked_again_and_the_answer_is_the_same_request(monkeypatch):
    LLMRouter, r = _router(monkeypatch)
    _unpatched(monkeypatch, LLMRouter)
    _fast(monkeypatch)
    seen = []

    def ext(self, use_vision, text, image_b64, prompt, *a, **k):
        seen.append(prompt)
        return _Resp(False, 429) if len(seen) < 3 else _Resp(True)
    monkeypatch.setattr(LLMRouter, "_extract", ext)
    out = r.extract(prompt="P")
    assert out.success and seen == ["P", "P", "P"]
    # the two refused attempts are kept on the answer (cost 0, said in the log)
    assert len(out.attempts) == 2


def test_a_429_gives_up_after_the_tries_and_other_failures_are_not_retried(monkeypatch):
    from app.config import settings
    LLMRouter, r = _router(monkeypatch)
    _unpatched(monkeypatch, LLMRouter)
    _fast(monkeypatch)
    monkeypatch.setattr(settings, "RATE_LIMIT_TRIES", 5, raising=False)
    n = []
    monkeypatch.setattr(LLMRouter, "_extract",
                        lambda self, *a, **k: n.append(1) or _Resp(False, 429))
    assert not r.extract(prompt="P").success and len(n) == 5
    n.clear()
    monkeypatch.setattr(LLMRouter, "_extract",
                        lambda self, *a, **k: n.append(1) or _Resp(False, 400))
    assert not r.extract(prompt="P").success and len(n) == 1


def test_retry_after_is_honoured(monkeypatch):
    from app.config import settings
    LLMRouter, r = _router(monkeypatch)
    _unpatched(monkeypatch, LLMRouter)
    monkeypatch.setattr(settings, "LLM_BACKOFF_BASE_S", 0.001, raising=False)
    monkeypatch.setattr(settings, "RATE_LIMIT_MAX_WAIT_S", 5.0, raising=False)
    slept = []
    import connectors.llm_router as LR
    real_sleep = time.sleep
    monkeypatch.setattr(LR, "_wait", lambda s, rate=False: slept.append((s, rate)))
    monkeypatch.setattr(time, "sleep", lambda s: real_sleep(0))
    calls = []
    monkeypatch.setattr(LLMRouter, "_extract",
                        lambda self, *a, **k: calls.append(1) or (
                            _Resp(False, 429, retry_after=2.5) if len(calls) == 1 else _Resp()))
    assert r.extract(prompt="P").success
    assert any(rate and s >= 2.5 for s, rate in slept)


def test_never_more_calls_in_flight_than_the_limit(monkeypatch):
    from app.config import settings
    LLMRouter, r = _router(monkeypatch)
    _unpatched(monkeypatch, LLMRouter)
    monkeypatch.setattr(settings, "MODEL_CALL_CONCURRENCY", 3, raising=False)
    live, peak, lock = [0], [0], threading.Lock()

    def ext(self, *a, **k):
        with lock:
            live[0] += 1
            peak[0] = max(peak[0], live[0])
        time.sleep(0.02)
        with lock:
            live[0] -= 1
        return _Resp()
    monkeypatch.setattr(LLMRouter, "_extract", ext)
    ts = [threading.Thread(target=r.extract, kwargs={"prompt": f"P{i}"}) for i in range(12)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    assert peak[0] == 3


def test_the_provider_does_not_sleep_on_a_429_while_the_router_owns_it(monkeypatch):
    import llm_contract as C
    from connectors import gemini_client as G
    cli = G.GeminiClient.__new__(G.GeminiClient)
    cli._preferred, cli._good_model = "gemini-x", None
    monkeypatch.setattr(cli, "fallbacks", lambda: [], raising=False)
    monkeypatch.setattr(cli, "_gen_config", lambda *a, **k: {}, raising=False)
    posts = []

    def post(m, body, timeout):
        posts.append(1)
        raise C.LLMCallError(C.TRANSIENT, "HTTP 429", status=429, retry_after=30)
    monkeypatch.setattr(cli, "_post", post, raising=False)
    slept = []
    monkeypatch.setattr(G.time, "sleep", lambda s: slept.append(s))
    tok = C.RATE_LIMIT_BY_ROUTER.set(True)
    try:
        try:
            cli._generate([{"text": "x"}])
        except C.LLMCallError as e:
            assert e.status == 429 and e.attempts[-1]["retry_after"] == 30
    finally:
        C.RATE_LIMIT_BY_ROUTER.reset(tok)
    assert posts == [1] and slept == []


def _run_doc(path, flaky):
    import extractor
    from connectors.llm_router import LLMRouter
    orig = LLMRouter._extract
    rng = random.Random(7)
    refused = [0]

    def ext(self, *a, **k):
        if flaky and rng.random() < 0.30:
            refused[0] += 1
            return _Resp(False, 429)
        return orig(self, *a, **k)
    LLMRouter._extract = ext
    try:
        res = extractor.run_extraction(SimpleNamespace(llm=LLMRouter()), str(path), None)
    finally:
        LLMRouter._extract = orig
    return res, refused[0]


def test_30_percent_429_no_failed_document_no_changed_value(monkeypatch, tmp_path):
    from app.config import settings
    _fast(monkeypatch)
    monkeypatch.setattr(settings, "PRIMARY_LLM", "stub", raising=False)
    monkeypatch.setattr(settings, "LLM_FALLBACKS", "", raising=False)
    import response_cache as RC
    monkeypatch.setattr(RC, "_size", lambda: 0)
    docs = []
    for i in range(4):
        docs.append(make_pdf(tmp_path / f"d{i}.pdf", [[
            (60, 740, "STATEMENT"), (60, 720, f"Account No: 12{i}45"),
            (60, 700, f"Statement Date: 0{i + 1}/15/2024"),
            (60, 680, "Date Description Amount"),
            (60, 660, f"01/0{i + 1} Deposit {100 + i}.00"),
            (60, 640, f"01/1{i} Fee {5 + i}.50"),
            (60, 620, f"Total: {105 + 2 * i}.50")]]))
    total_refused = 0
    for p in docs:
        clean, _ = _run_doc(p, False)
        flaky, refused = _run_doc(p, True)
        total_refused += refused
        assert [r.success for r in flaky] == [r.success for r in clean]
        assert all(r.success for r in flaky)
        for a, b in zip(clean, flaky):
            ea, eb = a.extracted_data or {}, b.extracted_data or {}
            assert ea.get("extracted_fields") == eb.get("extracted_fields")
            assert {k: v for k, v in ea.items() if k.endswith("_rows")} == \
                   {k: v for k, v in eb.items() if k.endswith("_rows")}
    assert total_refused > 0          # the stand-in really refused calls


def test_plan_calls_run_at_once_and_give_the_same_plans(monkeypatch, tmp_path):
    import structure_engine as _S11
    monkeypatch.setattr(_S11, "PLANS_SKIP_VALID_GEOMETRY", False)  # RUN T11 S4: this test is about ASKING
    import perception as P
    import structure_engine as S
    from app.config import settings
    pages = [[(60, 740, f"Page {k} STATEMENT"), (60, 720, "Date Description Amount"),
              (60, 700, f"01/0{k} Deposit {k}00.00"), (60, 680, f"01/1{k} Fee {k}.50")]
             for k in range(1, 6)]
    pdf = make_pdf(tmp_path / "p.pdf", pages)
    threads, lock = set(), threading.Lock()

    def ask_page(page):
        def ask(prompt, line_ids):
            with lock:
                threads.add(threading.current_thread().name)
            time.sleep(0.05)

            class R:
                success, error_kind, raw_text, attempts = False, "invalid_json", "", []
            return None, R()
        return ask

    def plans_with(conc):
        monkeypatch.setattr(settings, "PLAN_CALL_CONCURRENCY", conc, raising=False)
        perc = P.read_document(pdf)
        S.make_plans(perc, ask_page, "sha", "m")
        return {k: (v["plan"], v["source"]) for k, v in perc["plans"].items()}
    threads.clear()
    one = plans_with(1)
    serial_threads = set(threads)
    threads.clear()
    many = plans_with(8)
    assert one == many and len(one) == 5
    assert len(threads) > 1 and len(serial_threads) == 1


def test_the_wait_for_a_slot_and_for_a_rate_limit_are_in_the_timings(monkeypatch):
    import timings as TM
    LLMRouter, r = _router(monkeypatch)
    _unpatched(monkeypatch, LLMRouter)
    _fast(monkeypatch)
    calls = []
    monkeypatch.setattr(LLMRouter, "_extract",
                        lambda self, *a, **k: calls.append(1) or (
                            _Resp(False, 429) if len(calls) == 1 else _Resp()))
    d = TM.begin()
    r.extract(prompt="P")
    assert "model_call_wait" in d and "model_rate_wait" in d
