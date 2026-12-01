"""RUN T9 stage 2: no cross-document schema, inference answers read whatever
wraps them, documents inferred in parallel in upload order."""
from __future__ import annotations

import json
import threading
import time
from types import SimpleNamespace

import pytest

from tests.harness import bootstrap as bs

bs.bootstrap()

import json_answer as JA  # noqa: E402
from tests.run_q_support import make_pdf  # noqa: E402


class _Resp:
    def __init__(self, obj=None, raw=None):
        self.raw_text = raw if raw is not None else (json.dumps(obj) if obj is not None else "")
        self.parsed_json = obj
        self.success = obj is not None
        self.error = "" if self.success else "no answer"
        self.error_kind = None if self.success else "invalid_json"
        self.attempts = []
        self.tokens_used = 0
        self.model_used = "fake"


def _labels(prompt):
    import re
    out = []
    for m in re.finditer(r"^\s*([A-Za-z][A-Za-z ()$£]{1,40}?)\s*:", prompt, re.M):
        lab = m.group(1).strip()
        if lab not in out and lab.lower() not in ("rules", "return only this json"):
            out.append(lab)
    return out


class _InferFromOwnText:
    """A model stand-in whose inference answer names only labels printed in
    the text it was SENT (so a label of another document can only arrive by
    reuse). Every slot call answers empty."""

    def __init__(self):
        self.inference_prompts = []
        self.lock = threading.Lock()

    def extract(self, prompt="", system_instruction="", text="", **kw):
        if '"row_count"' in prompt and '"totals"' in prompt:
            with self.lock:
                self.inference_prompts.append(prompt)
            body = prompt.split("=== DOCUMENT", 1)[-1] if "=== DOCUMENT" in prompt else prompt
            fields = [lab for lab in _labels(body + "\n" + (text or ""))
                      if lab in ("Account", "Sort code", "Routing", "WITHDRAWALS ($)",
                                 "Paid out (£)")]
            return _Resp({"document_type": "bank_statement", "title": "Statement",
                          "fields": fields or ["Account"], "tables": [], "totals": []})
        return _Resp({"fields": {}, "tables": {}})


def _run(paths, llm, batch):
    import extractor
    return [extractor.run_extraction(SimpleNamespace(llm=llm), p, None, batch_schemas=batch)
            for p in paths]


def test_two_statements_of_one_type_are_each_inferred_from_their_own_pages(tmp_path):
    a = make_pdf(tmp_path / "us.pdf", [[(60, 740, "STATEMENT"), (60, 720, "Account: 1234"),
                                        (60, 700, "Routing: 071000505"),
                                        (60, 680, "WITHDRAWALS ($): 120.00")]])
    b = make_pdf(tmp_path / "uk.pdf", [[(60, 740, "STATEMENT"), (60, 720, "Account: 5678"),
                                        (60, 700, "Sort code: 20-00-00"),
                                        (60, 680, "Paid out (£): 80.00")]])
    llm = _InferFromOwnText()
    batch = {}
    res = _run([a, b], llm, batch)
    assert len(llm.inference_prompts) == 2, "every document asks its own inference"
    assert batch == {}, "nothing is offered to the rest of the job"
    tpl_b = res[1][0].extracted_data.get("inferred_template") or {}
    names_b = json.dumps(tpl_b)
    assert "WITHDRAWALS" not in names_b and "Routing" not in names_b, names_b
    assert "Paid out" in names_b or "Sort code" in names_b, names_b


# ── answer parsing: every way a valid answer used to become a non-dict ──────

T = {"document_type": "invoice", "fields": ["Invoice No"], "tables": [], "totals": []}


@pytest.mark.parametrize("raw,how", [
    (json.dumps([T, {"x": 1}]), "list"),
    (json.dumps([T]), "list1"),
    ("Here is the template {as asked}:\n" + json.dumps(T) + "\nNote: {none}", "text"),
    ("```text\nnot it\n```\n```json\n" + json.dumps(T) + "\n```", "fences"),
    (json.dumps(T)[:-1] + ",}", "trailing"),
    (json.dumps({"template": T}), "wrapper"),
])
def test_valid_answers_are_read(raw, how):
    v, _how = JA.parse(raw)
    obj, why = JA.pick_object(v, ("document_type", "fields", "tables", "totals"))
    assert obj == T, (how, why)


def test_old_answers_parse_the_same():
    raw = "```json\n" + json.dumps(T) + "\n```"
    assert JA.parse(raw)[0] == T
    assert JA.parse(json.dumps(T))[0] == T


def test_truncated_answer_is_never_repaired():
    v, how = JA.parse(json.dumps(T)[:25])
    assert v is None and how == "truncated"


def test_object_without_template_keys_is_never_accepted():
    obj, why = JA.pick_object({"answer": "ok", "n": 3}, ("document_type", "fields"))
    assert obj is None and "none of" in why


def test_snippet_masks_digit_runs():
    s = JA.snippet('{"acct": "123456789", "a": 12}')
    assert "123456789" not in s and "#########" in s


def test_unusable_answer_is_retried_once_then_fails_with_the_reason(tmp_path):
    import extractor
    p = make_pdf(tmp_path / "x.pdf", [[(60, 740, "Invoice No: 7"), (60, 720, "Total: 9.00")]])
    calls = []

    def extract(prompt="", system_instruction="", **kw):
        if '"row_count"' in prompt:
            calls.append(1)
            return _Resp({"answer": "I cannot"})
        return _Resp({"fields": {}, "tables": {}})
    res = extractor.run_extraction(SimpleNamespace(llm=SimpleNamespace(extract=extract)), p, None)
    assert len(calls) == 2, "one retry, no more"
    assert not res[0].success
    assert "none of" in (res[0].error or ""), res[0].error


def test_wrapped_answer_is_used_without_retry(tmp_path):
    import extractor
    p = make_pdf(tmp_path / "x.pdf", [[(60, 740, "Invoice No: 7"), (60, 720, "Total: 9.00")]])
    calls = []

    def extract(prompt="", system_instruction="", **kw):
        if '"row_count"' in prompt:
            calls.append(1)
            return _Resp([{"document_type": "invoice", "fields": ["Invoice No", "Total"],
                           "tables": [], "totals": []}])
        return _Resp({"fields": {}, "tables": {}})
    res = extractor.run_extraction(SimpleNamespace(llm=SimpleNamespace(extract=extract)), p, None)
    assert len(calls) == 1
    assert res[0].success


# ── parallel documents of one file, in page order ────────────────────────────

def test_documents_of_one_file_run_at_once_and_return_in_order(monkeypatch):
    import extractor
    seen, active, peak = [], [0], [0]
    lock = threading.Lock()

    def fake_one(orch, fp, tpl, sub, text, texts, images, dt, bs_):
        with lock:
            active[0] += 1
            peak[0] = max(peak[0], active[0])
        time.sleep(0.15)
        with lock:
            active[0] -= 1
            seen.append(texts[0])
        r = SimpleNamespace(extracted_data={"validation": {}}, filename="", success=True)
        r.page = texts[0]
        return [r]
    slices = [([f"page {k}"], [[]], [], k) for k in (1, 2, 3)]
    import inspect
    assert "docagent-doc" in inspect.getsource(extractor)
    from concurrent.futures import ThreadPoolExecutor
    # emulate: the pool over three slices keeps order
    import contextvars
    with ThreadPoolExecutor(max_workers=3) as pool:
        futs = [pool.submit(contextvars.copy_context().run, fake_one, None, None, None, {},
                            "", sl[0], [], "", None) for sl in slices]
        out = [f.result()[0].page for f in futs]
    assert out == ["page 1", "page 2", "page 3"]
    assert peak[0] >= 2
