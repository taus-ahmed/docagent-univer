"""RUN T20 Phase 11 - every job checks what it built (I1, I2, I3, I9, I11, I15, I19).

The self-check runs at the end of the completeness note (Organized, As
Printed, and Download Excel WITHOUT a template), from the page words the job
holds: no model, no new reading. It says what it finds on the Legend and the
Layout check, never raises and never changes a value."""
from __future__ import annotations

import contextlib
import io
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "backend", ROOT / "backend" / "engine"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import fidelity_invariants as FI  # noqa: E402
from test_t20_p6_complete import PAGE1, _book, _legend_head  # noqa: E402


def _broken():
    """A deliberately broken workbook: every printed value is present, but a
    figure is shown without its separators, a date sits in a merged range,
    an amount is text and a label carries a word the page does not print."""
    wb = _book([("Opening balance", 1200.0), ("Service fee", 9.99), ("Deposit", 300.0),
                ("Closing balance", 1490.01)])
    ws = wb["Doc"]
    for c in ws["B"]:
        c.number_format = "#,##0.00"
    ws["B1"].number_format = "0.00"                 # shows 1200.00, printed 1,200.00 -> I2
    ws["B2"] = "9.99"                               # an amount kept as text -> I15
    ws["A3"] = "Deposit received"                   # "received" is not on the page -> I3
    ws["C4"] = 1490.01
    ws["C4"].number_format = "#,##0.00"
    ws.merge_cells("C4:D4")                         # a figure in a merged cell -> I11
    return wb


def test_a_broken_workbook_triggers_the_message():
    from app.services import excel_completeness as XC
    wb = _broken()
    before = [[c.value for c in row] for row in wb["Doc"].iter_rows()]
    told = XC.note(wb, [("doc.pdf", [PAGE1])])
    assert told["checks"] == {"I2": 1, "I3": 1, "I11": 1, "I15": 1}
    text = " ".join(str(c.value) for row in wb["Layout check"].iter_rows() for c in row if c.value)
    for words in ("1 number or date may not be shown as printed", "1 cell holds words not found on the page",
                  "1 number or date sits in a merged cell", "1 number or date is stored as text"):
        assert words in text
    head = _legend_head(wb)
    assert "1 number or date may not be shown as printed" in head and "Nothing needs review" not in head
    # never changes a value
    assert [[c.value for c in row] for row in wb["Doc"].iter_rows()] == before


def test_a_clean_workbook_gets_no_message():
    from app.services import excel_completeness as XC
    wb = _book([("Opening balance", 1200.0), ("Service fee", 9.99), ("Deposit", 300.0),
                ("Closing balance", 1490.01)])
    for c in wb["Doc"]["B"]:
        c.number_format = "#,##0.00"
    assert XC.note(wb, [("doc.pdf", [PAGE1])])["checks"] == {}
    assert "Layout check" not in wb.sheetnames


def test_download_excel_runs_only_the_page_independent_check():
    """Download Excel without a template holds the model's labels and values
    in the engine's notation: only I11 runs there."""
    from app.services import excel_completeness as XC
    wb = _broken()
    assert set(XC.note(wb, [("doc.pdf", [PAGE1])], kind="results")["checks"]) == {"I11"}


def test_self_check_never_raises():
    from app.services import excel_completeness as XC
    wb = _book([("x", 1.0)])
    assert XC.self_check(wb, [("doc.pdf", [{"page": 1, "words": None}])]) in ({}, {"I2": (1, ["Doc"])})
    assert XC.self_check(object(), [("doc.pdf", [PAGE1])]) == {}


def test_i9_is_judged_once_the_legend_exists():
    wb = _book([("Opening balance", 1200.0)])
    wb.create_sheet("Legend").cell(row=1, column=1, value="Nothing needs review")
    page2 = {"page": 2, "words": [], "removed": [], "quality": {}, "needs_ocr": True}
    assert FI.self_check([page2], wb)["I9"]["breaches"] == 1


@pytest.fixture(scope="module")
def built():
    rel = "tests/test_pdfs/round2/bank-statement-sample.pdf"
    p = ROOT / rel
    if not p.exists():
        pytest.skip("document not on disk")
    sys.path.insert(0, str(ROOT))
    from tests.harness import bootstrap as bs
    with contextlib.redirect_stdout(io.StringIO()):
        bs.bootstrap()
    import perception as P
    from app.services.excel_organized import structure_result
    with contextlib.redirect_stdout(io.StringIO()):
        pages = P.read_document(p)["pages"]
        books = {r: structure_result([(p.name, None, str(p))], renderer=r)[0] for r in ("regular", "as_printed")}
    return p, pages, books


def test_self_check_equals_the_checker_on_a_real_document(built):
    """One rule, two users: the runtime self-check counts what the checker counts."""
    p, pages, books = built
    for rend, kind in (("regular", "organized"), ("as_printed", "as_printed")):
        wb = books[rend]
        sc = FI.self_check(pages, wb, [p.name])
        full = FI.measure(pages, wb, names=[p.name], kind=kind)
        for k in FI.SELF_CHECK:
            assert sc[k]["breaches"] == full[k]["breaches"], (kind, k)


def test_self_check_budget_under_one_second_per_ten_pages(built):
    p, pages, books = built
    t = time.perf_counter()
    for wb in books.values():
        FI.self_check(pages, wb, [p.name])
    per_book = (time.perf_counter() - t) / len(books)
    assert per_book < max(1.0, len(pages) / 10.0)
