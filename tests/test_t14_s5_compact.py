"""RUN T14 S5: compact row answers (COMPACT_ROW_ANSWERS, off by default).
A row answered as a list of cell values in column order is expanded back to
the object form right after the call; with the setting off the prompt and
the schema are byte-identical to before. Synthetic, no network."""
from __future__ import annotations

from tests.harness import bootstrap as bs

bs.bootstrap()

import llm_contract as C  # noqa: E402

T = {"name": "Items", "section": "", "start_row": 1, "end_row": 5,
     "columns": ["Date", "Description", "Amount"]}


def heads(t):
    return list(t["columns"])


def test_a_list_row_is_expanded_to_its_columns_in_order():
    parsed = {"tables": {"Items": [{"cells": ["01/02/2026", "Paper", "12.50"],
                                    "source": "01/02/2026 Paper 12.50", "page": 1}]}}
    out = C.expand_compact_rows(parsed, {"tables": [T]}, heads)
    assert out["tables"]["Items"][0]["cells"] == {"Date": "01/02/2026",
                                                 "Description": "Paper", "Amount": "12.50"}
    assert "_compact_count" not in out["tables"]["Items"][0]


def test_a_short_list_keeps_its_count_and_empty_tail():
    parsed = {"tables": {"Items": [{"cells": ["01/02/2026", None], "source": "x", "page": 1}]}}
    r = C.expand_compact_rows(parsed, {"tables": [T]}, heads)["tables"]["Items"][0]
    assert r["cells"] == {"Date": "01/02/2026", "Description": "", "Amount": ""}
    assert r["_compact_count"] == 2


def test_off_by_default_prompt_and_schema_unchanged(monkeypatch):
    import slot_extractor as SE
    monkeypatch.setattr(SE, "table_headers", heads)
    assert C.compact_rows() is False
    sch = C.response_schema({"fields": [], "tables": [T]}, heads)
    cells = sch["properties"]["tables"]["properties"]["Items"]["items"]["properties"]["cells"]
    assert cells["type"] == "OBJECT"
    p = SE.build_prompt({"fields": [], "tables": [T]}, ["01/02/2026 Paper 12.50"], "list")
    assert "columns (use EXACTLY these keys): Date | Description | Amount" in p
    monkeypatch.setattr(C, "setting", lambda k, d=None: True if k == "COMPACT_ROW_ANSWERS" else d)
    sch = C.response_schema({"fields": [], "tables": [T]}, heads)
    cells = sch["properties"]["tables"]["properties"]["Items"]["items"]["properties"]["cells"]
    assert cells == {"type": "ARRAY", "items": {"type": "STRING"}, "minItems": 3, "maxItems": 3}
    p = SE.build_prompt({"fields": [], "tables": [T]}, ["01/02/2026 Paper 12.50"], "list")
    assert "a LIST of 3 strings" in p and '"cells": ["<Date>"' in p
