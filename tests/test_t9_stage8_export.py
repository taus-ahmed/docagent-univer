"""RUN T9 stage 8: export sheets=per_document|combined, both layouts."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from tests.harness import bootstrap as bs

bs.bootstrap()

from tests.test_t9_stage3_as_printed import make_pdf  # noqa: E402


def _sources(tmp_path, names):
    out = []
    for k, n in enumerate(names):
        pdf = make_pdf(tmp_path / f"d{k}.pdf", [("t", 60, 740, 14, f"Statement {k}", "B"),
                                                ("t", 60, 700, 9, "Account:", "R"),
                                                ("t", 140, 700, 9, f"10{k}234", "R"),
                                                ("t", 60, 680, 9, "Balance", "R"),
                                                ("t", 300, 680, 9, f"{k + 1},250.00", "R")])
        out.append((n, None, pdf))
    return out


NAMES = ["bank us.pdf", "neo:bank/2026?.pdf", "a" * 40 + ".pdf"]


@pytest.mark.parametrize("renderer", ["regular", "as_printed"])
def test_per_document_sheets_named_from_the_file(tmp_path, renderer):
    from app.services.excel_organized import structure_result
    wb, n, missed = structure_result(_sources(tmp_path, NAMES), renderer=renderer)
    assert n == 3, missed
    docs = [s for s in wb.sheetnames if s not in ("Layout check", "Not organized")]
    assert docs[0] == "bank us" and docs[1] == "neo_bank_2026_" and len(docs[2]) <= 31
    assert len(set(docs)) == 3 and "Layout check" in wb.sheetnames


@pytest.mark.parametrize("renderer", ["regular", "as_printed"])
def test_combined_puts_every_document_on_one_sheet(tmp_path, renderer):
    from app.services.excel_organized import structure_result
    wb, n, _m = structure_result(_sources(tmp_path, NAMES), renderer=renderer, sheets="combined")
    assert n == 3
    assert wb.sheetnames[0] == "All documents"
    vals = [str(c.value) for row in wb["All documents"].iter_rows() for c in row if c.value]
    for k in range(3):
        assert f"Statement {k}" in vals, vals
    assert "Layout check" in wb.sheetnames
    assert not [s for s in wb.sheetnames if s.startswith("bank us")]


def test_duplicate_file_names_stay_unique():
    import openpyxl
    from app.services.excel_organized import _sheet_title
    wb = openpyxl.Workbook()
    a = _sheet_title(wb, "same.pdf")
    wb.create_sheet(a)
    b = _sheet_title(wb, "same.pdf")
    assert a != b and b.startswith("same")
    _ = SimpleNamespace
