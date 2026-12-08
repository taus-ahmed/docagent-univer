"""RUN T17, phase 7: a document's own cost, and the state of each file of a batch."""
from types import SimpleNamespace

from tests.harness import bootstrap as bs

bs.bootstrap()
from app.api.routes import extract as E  # noqa: E402
from app.services import job_worker as W  # noqa: E402


def doc(ed=None, **kw):
    return SimpleNamespace(get_extracted_data=lambda: ed, **kw)


def test_the_cost_is_of_the_model_that_answered(monkeypatch):
    out = {"calls": 2, "unpriced_calls": 0, "usd": 0.0042, "by_model": {"m-b": {}, "m-a": {}}}
    monkeypatch.setattr(W, "doc_cost_of", lambda *a: out)
    assert E._cost_of(doc({})) == {"cost_usd": 0.0042, "cost_models": ["m-a", "m-b"]}
    out["unpriced_calls"] = 1                          # never guessed
    assert E._cost_of(doc({}))["cost_usd"] is None
    out.update(calls=0, unpriced_calls=0)              # an old job
    assert E._cost_of(doc(None))["cost_usd"] is None


class _Rows(list):
    def query(self, *_a):
        return self

    filter = order_by = query

    def all(self):
        return list(self)


def test_each_file_is_named_once_with_its_worst_state(monkeypatch):
    from app.core import review as R
    monkeypatch.setattr(R, "document_state", lambda ed, failed=False: "FAILED" if failed else ed["s"])
    rows = _Rows([doc({"s": "READY"}, s3_key="k1", original_filename="a.pdf", filename="1"),
                  doc({"s": "NEEDS_REVIEW"}, s3_key="k1", original_filename="a.pdf", filename="1"),
                  doc({"s": "READY"}, s3_key="k2", original_filename="b.pdf", filename="2"),
                  doc(None, s3_key=None, original_filename="c.pdf", filename="3")])
    assert E._job_files(rows, 1) == [{"name": "a.pdf", "state": "check"}, {"name": "b.pdf", "state": "done"},
                                     {"name": "c.pdf", "state": "failed"}]
