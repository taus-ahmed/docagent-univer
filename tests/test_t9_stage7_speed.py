"""RUN T9 stage 7: the response cache, per-call thinking budgets, the fields
call beside the page calls."""
from __future__ import annotations

from types import SimpleNamespace

from tests.harness import bootstrap as bs

bs.bootstrap()

import response_cache as RC  # noqa: E402


class _Resp:
    def __init__(self, ok=True):
        self.success, self.raw_text, self.parsed_json = ok, "{}", {} if ok else None
        self.attempts = [{"cost_estimate": 0.01}]
        self.tokens_used = 10


def _unpatched(monkeypatch, LLMRouter):
    """The accuracy harness may have left its record/replay wrapper on
    LLMRouter.extract (installed by an earlier test in the same process, and
    not always by the cache instance whose originals are still held); these
    tests are about the router itself, so they take the method as the source
    file defines it, from a private copy of the module."""
    if LLMRouter.extract.__module__ == LLMRouter.__module__:
        return
    import importlib.util
    import sys as _sys
    src = _sys.modules[LLMRouter.__module__].__file__
    spec = importlib.util.spec_from_file_location("_t9_router_copy", src)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    monkeypatch.setattr(LLMRouter, "extract", mod.LLMRouter.extract)


def test_a_repeated_request_is_answered_from_the_cache(monkeypatch):
    from connectors.llm_router import LLMRouter
    _unpatched(monkeypatch, LLMRouter)
    RC.ENABLED = True
    RC.clear()
    monkeypatch.setattr(RC, "_size", lambda: 8)
    calls = []
    r = LLMRouter.__new__(LLMRouter)
    r.providers = [("gemini", None)]
    monkeypatch.setattr(LLMRouter, "_extract", lambda self, *a, **k: calls.append(1) or _Resp())
    a = r.extract(prompt="P", image_b64=["img"], temperature=0)
    b = r.extract(prompt="P", image_b64=["img"], temperature=0)
    assert len(calls) == 1 and getattr(b, "cached", False) and b.attempts == []
    r.extract(prompt="P2", image_b64=["img"], temperature=0)
    assert len(calls) == 2
    _ = a


def test_answers_never_cross_firms_and_failures_are_not_kept(monkeypatch):
    from connectors.llm_router import LLMRouter
    _unpatched(monkeypatch, LLMRouter)
    RC.ENABLED = True
    RC.clear()
    monkeypatch.setattr(RC, "_size", lambda: 8)
    calls = []
    r = LLMRouter.__new__(LLMRouter)
    r.providers = [("gemini", None)]
    monkeypatch.setattr(LLMRouter, "_extract", lambda self, *a, **k: calls.append(1) or _Resp())
    tok = RC.SCOPE.set("firm-a")
    r.extract(prompt="P")
    RC.SCOPE.reset(tok)
    tok = RC.SCOPE.set("firm-b")
    r.extract(prompt="P")
    RC.SCOPE.reset(tok)
    assert len(calls) == 2
    monkeypatch.setattr(LLMRouter, "_extract", lambda self, *a, **k: calls.append(1) or _Resp(False))
    r.extract(prompt="F")
    r.extract(prompt="F")
    assert len(calls) == 4


def test_off_under_the_harness_and_at_size_zero(monkeypatch):
    RC.ENABLED = False
    assert RC._size() == 0
    RC.ENABLED = True
    import llm_contract as C
    monkeypatch.setattr(C, "setting", lambda name, default=None: 0
                        if name == "MODEL_RESPONSE_CACHE_SIZE" else default)
    assert RC._size() == 0


def test_thinking_budget_per_call_type(monkeypatch):
    import llm_contract as C
    vals = {"GEMINI_THINKING_BUDGET_PAGE": 0, "GEMINI_THINKING_BUDGET_INFER": 512,
            "GEMINI_THINKING_BUDGET": None}
    monkeypatch.setattr(C, "setting", lambda name, default=None: vals.get(name, default))
    import inspect
    from connectors import gemini_client as G
    assert "GEMINI_THINKING_BUDGET_{kind}" in inspect.getsource(G)
    with C.section("page 3"):
        assert C.CALL_SECTION.get().startswith("page")


def test_fields_call_runs_in_the_page_pool():
    import inspect
    import slot_extractor as SX
    src = inspect.getsource(SX.page_at_a_time)
    assert src.index("ffut = (pool.submit(") < src.index("futs = [pool.submit(")
    _ = SimpleNamespace
