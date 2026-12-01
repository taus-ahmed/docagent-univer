"""RUN T11 S1: a sized page group that runs out of time is halved at once,
never asked again whole (the real vendor list lost 120 s to one repeat).
Stubbed provider; no network."""
from __future__ import annotations

from tests.harness import bootstrap as bs

bs.bootstrap()


def _client(monkeypatch, posts):
    import llm_contract as C
    from connectors import gemini_client as G
    cli = G.GeminiClient.__new__(G.GeminiClient)
    cli._preferred, cli._good_model = "gemini-x", None
    monkeypatch.setattr(cli, "fallbacks", lambda: [], raising=False)
    monkeypatch.setattr(cli, "_gen_config", lambda *a, **k: {}, raising=False)

    def post(m, body, timeout):
        posts.append(1)
        raise C.LLMCallError(C.TRANSIENT, "TimeoutError", cause="timeout")
    monkeypatch.setattr(cli, "_post", post, raising=False)
    monkeypatch.setattr(G.time, "sleep", lambda s: None)
    return cli


def test_a_timeout_is_not_asked_again_whole_when_the_call_can_be_split(monkeypatch):
    import llm_contract as C
    posts = []
    cli = _client(monkeypatch, posts)
    tok = C.SPLIT_ON_TIMEOUT.set(True)
    try:
        try:
            cli._generate([{"text": "x"}])
            raised = None
        except C.LLMCallError as e:
            raised = e
    finally:
        C.SPLIT_ON_TIMEOUT.reset(tok)
    assert posts == [1]
    assert raised is not None and raised.kind == C.TRANSIENT and raised.cause == "timeout"


def test_any_other_call_still_retries_a_timeout(monkeypatch):
    import llm_contract as C
    posts = []
    cli = _client(monkeypatch, posts)
    try:
        cli._generate([{"text": "x"}])
    except C.LLMCallError:
        pass
    assert len(posts) >= 2


def test_a_timed_out_group_is_halved_and_each_half_asked_once():
    """ask_adaptive: the whole group times out once, then its halves answer -
    three calls, no repeat of the whole."""
    import call_sizing as CS
    import llm_contract as C
    from types import SimpleNamespace
    asked = []

    def ask(pg, text=None, carry=None, part=None):
        asked.append(tuple(pg))
        if len(pg) > 2:
            return None, SimpleNamespace(error_kind=C.TRANSIENT)
        return {"tables": {}}, SimpleNamespace(error_kind=None)
    out = CS.ask_adaptive(ask, [0, 1, 2, 3], page_text=lambda k: "row\nrow")
    assert asked == [(0, 1, 2, 3), (0, 1), (2, 3)]
    assert not out["failed"]


def test_sized_group_calls_set_the_switch():
    import inspect
    import slot_extractor as SE
    src = inspect.getsource(SE.sized_tables)
    assert "C.SPLIT_ON_TIMEOUT.set(True)" in src
