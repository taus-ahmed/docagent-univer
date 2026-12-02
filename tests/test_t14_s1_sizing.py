"""RUN T14 S1: the sized page groups capped at SIZED_GROUP_MAX_TOKENS.

Three rules, each on synthetic pages (invented data, no network):
  1. a single page estimated over the budget is split by row ranges BEFORE
     it is sent (asked whole it only fails or times out first);
  2. a later page group starts with the context a reader carries over the
     page break (table heading line, current group line);
  3. a row word the model shifted into the group column goes to the row's
     ONLY empty column when it is printed whole on the row's line and in no
     other cell (found on the real vendor list with the cap on).
"""
from __future__ import annotations

from tests.harness import bootstrap as bs

bs.bootstrap()

import call_sizing as CS  # noqa: E402
import row_groups as RG  # noqa: E402

HEAD = "INVOICE DATE AMOUNT"


def _page(n_rows, start=1000, group="77 ACME SUPPLY"):
    lines = [HEAD, group]
    for i in range(n_rows):
        lines.append(f"{start + i} 01/{(i % 28) + 1:02d}/2026 {100 + i}.00")
    return "\n".join(lines)


def _est(text):
    return CS.estimate_tokens(0, [3], [CS.page_rows(text)])


def _run(pages, budget, carry=None):
    calls = []

    def ask(pg, text=None, carry=None, part=None):
        calls.append({"pages": list(pg), "part": part, "carry": carry,
                      "rows": CS.page_rows(text if text is not None else pages[pg[0]])})
        return {"tables": {}}, None
    out = CS.ask_adaptive(ask, list(range(len(pages))), page_text=lambda k: pages[k],
                          heading_test=lambda s: s.strip() == HEAD,
                          estimate=_est, budget=budget, carry=carry)
    return out, calls


# --- 1. pre-split by estimate ------------------------------------------------

def test_a_page_over_the_budget_is_split_before_it_is_asked():
    page = _page(40)
    budget = _est(page) / 2 + 50          # the page is about twice the budget
    out, calls = _run([page], budget)
    assert all(c["part"] for c in calls), calls          # never asked whole
    assert len(calls) >= 2
    assert sum(c["rows"] for c in calls) == CS.page_rows(page)   # no row lost
    assert all(CS.estimate_tokens(0, [3], [c["rows"]]) <= budget for c in calls)
    assert any("before asking" in s for s in out["strategy"])


def test_a_part_still_over_the_budget_is_split_again():
    page = _page(64)
    budget = _est(page) / 4 + 50          # needs about four parts
    out, calls = _run([page], budget)
    assert len(calls) >= 4 and all(c["part"] for c in calls)
    assert sum(c["rows"] for c in calls) == CS.page_rows(page)
    # a later part carries the heading line of the page
    assert all((c["carry"] or {}).get("heading") == HEAD for c in calls[1:])


def test_a_page_under_the_budget_is_asked_whole_as_before():
    page = _page(10)
    out, calls = _run([page], _est(page) + 100)
    assert [c["part"] for c in calls] == [None]
    out, calls = _run([page], 0)          # no budget: never pre-split
    assert [c["part"] for c in calls] == [None]


# --- 2. a later group carries the heading and group line ---------------------

def test_a_later_group_carries_the_heading_and_group_line():
    pages = [_page(5, 1000, "77 ACME SUPPLY"),
             "\n".join(f"{2000 + i} 02/0{i + 1}/2026 {50 + i}.00" for i in range(5))]
    ctx = CS.carried_context(pages[0].splitlines(), lambda s: s.strip() == HEAD)
    assert ctx["heading"] == HEAD and ctx["group"] == "77 ACME SUPPLY"
    out, calls = _run(pages[1:], 0, carry=ctx)
    assert calls[0]["carry"]["group"] == "77 ACME SUPPLY"
    block = CS.context_block(calls[0]["carry"])
    assert "77 ACME SUPPLY" in block and HEAD in block


def test_the_first_group_carries_nothing():
    out, calls = _run([_page(5)], 0)
    assert calls[0]["carry"] is None
    assert CS.context_block(None) == ""


def test_sized_tables_hands_each_later_group_the_previous_pages_context(monkeypatch):
    import slot_extractor as SE
    import llm_contract as C
    monkeypatch.setattr(C, "setting", lambda k, d=None: 1 if k == "PAGE_CALL_CONCURRENCY"
                        else (d if k != "SIZED_GROUP_MAX_TOKENS" else 0))
    seen = []

    def ask(prompt, sub, label, **kw):
        seen.append((label, prompt))
        return {"tables": {"Invoices": []}}, None
    band = {"name": "Invoices", "columns": [{"header": h} for h in HEAD.split()]}
    monkeypatch.setattr(SE, "table_headers", lambda t: HEAD.split())
    pages = [_page(5, 1000, "77 ACME SUPPLY"),
             "\n".join(f"{2000 + i} 02/0{i + 1}/2026 {50 + i}.00" for i in range(5))]
    monkeypatch.setattr(SE, "build_prompt", lambda sub, texts, dt: "\n".join(texts))
    SE.sized_tables(ask, [band], pages, [1, 2], [], "list", groups=[[0], [1]])
    later = [p for lab, p in seen if "page 2" in lab]
    first = [p for lab, p in seen if "page 1" in lab]
    assert later and "the rows continue under the group line: 77 ACME SUPPLY" in later[0]
    assert first and "CONTEXT CARRIED" not in first[0]


# --- 3. a shifted row word goes to the row's only empty column ---------------

def _line(text, y):
    out, x = [], 10.0
    for t in text.split():
        out.append({"text": t, "x0": x, "x1": x + 6 * len(t), "top": y,
                    "bottom": y + 8, "page": 1})
        x += 6 * len(t) + 4
    return out


LINES = [_line(t, 12 * i) for i, t in enumerate([
    "Harbor Transit Authority", "VENDOR INVOICE LIST",
    "INVOICE INV DATE CHECK # NET PAID",
    "410022 HARBOR PARTS",
    "71000001 04/24/2026 555001 150.00 150.00",
    "71000002 04/24/2026 555001 90.00 90.00",
    "240.00",
    "410023 QUAY SUPPLY",
    "72000001 04/25/2026 555002 60.00 60.00",
    "72000002 04/25/2026 555002 40.00 40.00",
    "100.00",
    "4 INVOICES 340.00"])]
KEYS = ["Vendor ID", "Vendor Name", "Invoice", "Date", "Amount"]


def _rows(answer):
    rows, where = [], {}
    for i, ln in enumerate(LINES):
        if RG._kind(ln) == "row":
            toks = [w["text"] for w in ln]
            r = {"Vendor ID": "", "Vendor Name": "", "Invoice": toks[0], "Date": toks[1],
                 "Amount": toks[-1]}
            r.update(answer(toks))
            rows.append(r)
            where[id(r)] = i
    return rows, where


def _apply(rows, where):
    g = RG.detect(LINES)
    assert g is not None
    return RG.apply(rows, where, g, None, KEYS, "grounded", "low",
                    split_keys=("Vendor ID", "Vendor Name"))


def test_a_row_word_shifted_into_the_group_column_returns_to_the_only_empty_cell():
    rows, where = _rows(lambda t: {"Vendor ID": t[0], "Invoice": ""} if t[0] == "71000002"
                        else {})
    _s, flags, notes = _apply(rows, where)
    r = rows[1]
    assert (r["Vendor ID"], r["Invoice"]) == ("410022", "71000002")
    assert not [f for f in flags if f[1] == "71000002"]
    assert any("only empty column" in n for n in notes)


def test_with_two_empty_cells_the_shifted_word_stays_flagged():
    rows, where = _rows(lambda t: {"Vendor ID": t[0], "Invoice": "", "Date": ""}
                        if t[0] == "71000002" else {})
    _s, flags, _n = _apply(rows, where)
    r = rows[1]
    assert (r["Vendor ID"], r["Invoice"], r["Date"]) == ("410022", "", "")
    assert [f for f in flags if f[1] == "71000002"]


def test_a_value_the_row_does_not_print_is_not_moved():
    rows, where = _rows(lambda t: {"Vendor ID": "999999", "Invoice": ""}
                        if t[0] == "71000002" else {})
    _s, flags, _n = _apply(rows, where)
    assert rows[1]["Invoice"] == ""
    assert [f for f in flags if f[1] == "999999"]
