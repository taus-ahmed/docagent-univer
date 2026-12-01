"""RUN T11 S2: a page cut into row ranges hands its later parts the
`label: value` lines printed above its table (a page-level value every row
carries). Synthetic page text; no model."""
from __future__ import annotations

from types import SimpleNamespace

from tests.harness import bootstrap as bs

bs.bootstrap()

PAGE = "\n".join(
    ["ACME VENDOR LIST", "CHECK DATE: 06/24/2026", "RUN: 0815",
     "INVOICE P.O. INV DATE CHECK # NET PAID AMOUNT"]
    + [f"INV{k:04d} PO{k} 06/0{1 + k % 9}/2026 {1000 + k} {10 + k}.00" for k in range(30)])


def _run(page):
    import call_sizing as CS
    import llm_contract as C
    carries = []

    def ask(pg, text=None, carry=None, part=None):
        carries.append((part, dict(carry or {})))
        if part is None:                       # the whole page is too big
            return None, SimpleNamespace(error_kind=C.MAX_TOKENS)
        return {"tables": {}}, SimpleNamespace(error_kind=None)
    CS.ask_adaptive(ask, [0], page_text=lambda k: page,
                    heading_test=lambda s: "INVOICE" in s and "CHECK #" in s)
    return carries


def test_a_later_row_part_carries_the_page_top_lines():
    carries = _run(PAGE)
    later = [c for part, c in carries if part and part.endswith("b")]
    assert later, carries
    assert later[0].get("page_lines") == ["CHECK DATE: 06/24/2026", "RUN: 0815"], later[0]
    assert "INVOICE" in later[0].get("heading", "")


def test_the_carried_lines_are_said_in_the_prompt():
    import call_sizing as CS
    block = CS.context_block({"heading": "A B", "page_lines": ["CHECK DATE: 06/24/2026"]})
    assert "CHECK DATE: 06/24/2026" in block and "applying to its rows" in block


def test_pages_halved_across_page_breaks_carry_no_page_top_lines():
    """Each page prints its own top; only parts of ONE page carry it."""
    import call_sizing as CS
    got = CS.carried_context(PAGE.splitlines(), lambda s: "CHECK #" in s)
    assert "page_lines" not in got
