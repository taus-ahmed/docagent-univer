"""RUN T14 S3b: the thinking budgets decided from the live trials
(tools/t14_s3b_changes.py): one page's table rows 512, the fields call at
the model default (every lower budget lost printed rows)."""
from __future__ import annotations

from tests.harness import bootstrap as bs

bs.bootstrap()


def test_page_calls_think_at_512_and_the_fields_call_at_the_model_default():
    from app.config import Settings
    s = Settings()
    assert s.GEMINI_THINKING_BUDGET_PAGE == 512
    assert s.GEMINI_THINKING_BUDGET_FIELDS is None
    assert s.GEMINI_THINKING_BUDGET_INFER is None
    assert s.GEMINI_THINKING_BUDGET_PLAN == 0
