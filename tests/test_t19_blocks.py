"""RUN T19 phase 2: many documents, one sheet, each document its own block.

The rule under test (docs/RUN_T19_PROMPT.md, phase 2): every document of a
job is its own BLOCK on ONE sheet, in upload order, starting in column A at
the next free row, using only its own columns and rows, followed by exactly
one empty row (the last block too); nothing is added above it. The block, put
back to row 1, equals the document's own one-document download cell for
cell. `sheets=per_document` gives one sheet per document named from its
file, equal to the one-document download. A register template (one table and
nothing else) stays one continuous table. A sheet that would pass Excel's row
limit continues on `All documents (2)`, said on the Layout check.

The invented fixtures are stored results built from a template's own slots
(tests/test_run_c_export.py); the real documents are the stored records of
the golden batches (docs/t19_golden/base, not in git: those tests skip where
the records are absent).
"""
from __future__ import annotations

import contextlib
import io
import json
import re
import sys
from pathlib import Path

import pytest

from tests.harness import bootstrap as bs

bs.bootstrap()

import openpyxl  # noqa: E402

from tests.test_run_c_export import doc, grid_of, stored  # noqa: E402

sys.path.insert(0, str(bs.REPO_DIR / "tools"))
from golden_diff import block_diff, cell as cell_view  # noqa: E402

GOLDEN = bs.REPO_DIR / "docs" / "t19_golden" / "base"
V2 = bs.REPO_DIR / "local_docs" / "blindset_v2"


def build(docs, grid=None, sheets="combined", **kw):
    from app.services.excel_download import build_results_workbook
    with contextlib.redirect_stdout(io.StringIO()):
        return build_results_workbook(docs, grid, None, openpyxl, provenance=True, audit=False,
                                      sheets=sheets, **kw)


def reload(wb):
    """Saved and read back, as a person opens it."""
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return openpyxl.load_workbook(buf)


def placements(wb):
    ws = wb["Layout check"]
    rows = [[c.value for c in r] for r in ws.iter_rows()]
    k = next(i for i, r in enumerate(rows) if r and r[0] == "Where each document is")
    out, notes = [], []
    for r in rows[k + 2:]:
        if r[0] is None:
            continue
        if r[1] is None:
            notes.append(r[0])
        else:
            out.append({"name": r[0], "sheet": r[1], "first": r[2], "last": r[3]})
    return out, notes


def own_sheet(d, grid=None):
    """The one-document download's results sheet."""
    wb = reload(build([d], grid))
    return next(ws for ws in wb.worksheets if ws.title not in ("Layout check", "Legend", "Categories", "Anomalies", "Charts"))


def used_cols(ws, lo, hi):
    return {c.column for row in ws.iter_rows(min_row=lo, max_row=hi) for c in row
            if c.value not in (None, "") or c.has_style or c.comment}


def row_empty(ws, r):
    """No value and no comment on row `r` (looked up without creating cells:
    `ws[r]` would create them and move `max_row`)."""
    return not any(c.value not in (None, "") or c.comment
                   for (rr, _cc), c in ws._cells.items() if rr == r)


# ── invented fixtures ─────────────────────────────────────────────────────────

CHEQUE = grid_of({(0, 0): "CHEQUE", (1, 0): "Payee", (2, 0): "Date", (3, 0): "Amount",
                  (4, 0): "Item", (4, 1): "Qty", (4, 2): "Unit", (4, 3): "Total", (4, 4): "Note"})

WIDE = grid_of({(0, 0): "LEDGER", **{(1, c): h for c, h in enumerate(
    ["Date", "Ref", "Payee", "Memo", "Debit", "Credit", "Balance", "Cleared", "Note"])}})

NARROW = grid_of({(0, 0): "RECEIPT", (1, 0): "Shop", (2, 0): "Date", (3, 0): "Total"})


def cheque(i, conf=None):
    from slot_extractor import enumerate_slots
    t = enumerate_slots(CHEQUE)["tables"][0]["name"]
    rows = [{"Item": f"item {i}.{k}", "Qty": str(k + 1), "Unit": "2.50", "Total": f"{2.5 * (k + 1):.2f}",
             "Note": f"n{k}"} for k in range(3)]
    ed, _ = stored(CHEQUE, {"Payee": f"Payee {i}", "Date": "01/15/2024", "Amount": f"{100 + i}.00"},
                   {t: rows}, conf=conf)
    return doc(ed, f"cheque_{i}.pdf")


def inferred(grid, fields, rows, name, sig):
    from slot_extractor import enumerate_slots
    tables = enumerate_slots(grid)["tables"]
    ed, _ = stored(grid, fields, {tables[0]["name"]: rows} if tables and rows else {})
    ed.update({"inferred_grid": grid, "shape_signature": sig,
               "inferred_template": {"title": name.split(".")[0]}})
    return doc(ed, name)


def wide_doc():
    rows = [{"Date": f"01/0{k + 1}/2024", "Ref": f"R{k}", "Payee": f"P{k}", "Memo": "m", "Debit": "1.00",
             "Credit": "", "Balance": f"{10 - k}.00", "Cleared": "Y", "Note": ""} for k in range(4)]
    return inferred(WIDE, {}, rows, "ledger.pdf", "wide")


def narrow_doc():
    return inferred(NARROW, {"Shop": "Corner shop", "Date": "02/02/2024", "Total": "9.99"}, [], "receipt.pdf", "narrow")


# ── the gate (a): one wide, one narrow ──────────────────────────────────────

class TestWideAndNarrow:
    def test_the_fixtures_have_nine_and_two_columns(self):
        assert own_sheet(wide_doc()).max_column == 9
        # two columns of its own; the header strip's file name sits in C1
        # today (a one-document download has it too), so its sheet is 3 wide
        ws = own_sheet(narrow_doc())
        assert ws.max_column == 3 and used_cols(ws, 2, ws.max_row) <= {1, 2}

    def test_block_b_uses_only_its_own_two_columns(self):
        wb = reload(build([wide_doc(), narrow_doc()]))
        assert wb.sheetnames[:2] == ["All documents", "Layout check"]
        ws = wb["All documents"]
        where, _n = placements(wb)
        assert [p["name"] for p in where] == ["ledger.pdf", "receipt.pdf"]
        a, b = where
        assert a["first"] == 1 and b["first"] == a["last"] + 2        # one empty row between
        assert row_empty(ws, a["last"] + 1) and row_empty(ws, b["last"] + 1)
        assert max(used_cols(ws, a["first"], a["last"])) == 9
        # block B: its two columns (the strip label in C on its first row only)
        assert used_cols(ws, b["first"] + 1, b["last"]) <= {1, 2}, used_cols(ws, b["first"] + 1, b["last"])
        assert used_cols(ws, b["first"], b["last"]) <= {1, 2, 3}
        assert ws.max_row == b["last"]                                 # nothing after the gap
        for p, d in zip(where, (wide_doc(), narrow_doc())):
            assert block_diff(own_sheet(d), ws, p["first"]) == []

    def test_download_excel_no_longer_groups_by_shape(self):
        """Two documents of the SAME inferred shape are two blocks, not one
        sheet of stacked rows; different shapes are not two sheets."""
        wb = reload(build([narrow_doc(), narrow_doc(), wide_doc()]))
        where, _n = placements(wb)
        assert [p["sheet"] for p in where] == ["All documents"] * 3
        assert [p["first"] for p in where] == [1, 6, 11]

    def test_per_document_gives_one_sheet_each_equal_to_the_own_download(self):
        wb = reload(build([wide_doc(), narrow_doc()], sheets="per_document"))
        assert wb.sheetnames[:3] == ["ledger", "receipt", "Layout check"]
        for title, d in (("ledger", wide_doc()), ("receipt", narrow_doc())):
            assert block_diff(own_sheet(d), wb[title], 1) == []


# ── the gate (b): five of one layout, 5 columns and 8 rows ───────────────────

class TestFiveOfOneLayout:
    def test_the_fixture_is_five_by_eight(self):
        ws = own_sheet(cheque(0), CHEQUE)
        assert (ws.max_row, ws.max_column) == (8, 5)

    def test_forty_five_rows_and_each_block_equals_its_own_sheet(self):
        docs = [cheque(i) for i in range(5)]
        wb = reload(build(docs, CHEQUE))
        ws = wb["All documents"]
        where, notes = placements(wb)
        assert notes == []
        assert [(p["first"], p["last"]) for p in where] == [(1, 8), (10, 17), (19, 26), (28, 35), (37, 44)]
        assert where[-1]["last"] + 1 == 45                 # 5 x 8 rows + 5 empty rows
        for p in where:
            assert row_empty(ws, p["last"] + 1)
        assert ws.max_row == 44 and ws.max_column == 5
        for p, d in zip(where, docs):
            assert block_diff(own_sheet(d, CHEQUE), ws, p["first"]) == [], p
        # the blocks hold their own documents, in upload order
        assert [ws.cell(p["first"] + 1, 2).value for p in where] == [f"Payee {i}" for i in range(5)]

    def test_per_document_sheets_are_named_from_the_file(self):
        docs = [cheque(i) for i in range(5)]
        wb = reload(build(docs, CHEQUE, sheets="per_document"))
        assert wb.sheetnames[:5] == [f"cheque_{i}" for i in range(5)]
        for i, d in enumerate(docs):
            assert block_diff(own_sheet(d, CHEQUE), wb[f"cheque_{i}"], 1) == []

    def test_one_document_is_written_as_before(self):
        """RULE A: a job with one document has no block, no gap, no Layout
        check, whatever the switch says."""
        for sheets in ("combined", "per_document"):
            wb = reload(build([cheque(0)], CHEQUE, sheets=sheets))
            assert wb.sheetnames[0] == "Results" and "Layout check" not in wb.sheetnames
            assert wb["Results"].max_row == 8


# ── the gate (f): formulas, merges, colours, comments survive ────────────────

class TestEverythingInsideABlockTravels:
    GRID = {"cells": {"0,0": {"value": "FORM", "style": {"bold": True, "bgColor": "#DDEEFF"}},
                      "1,0": {"value": "Payee"}, "2,0": {"value": "Amount"}, "3,0": {"value": "Fee"},
                      "4,0": {"value": "Due", "style": {"bgColor": "#FFF2CC"}}},
            "colWidths": [], "merges": {"0,0": {"rows": 1, "cols": 2}},
            "formulas": {"4,1": "=B3+B4"}, "rowHeights": {"0": 24}}

    def _docs(self):
        out = []
        for i in range(2):
            ed, _ = stored(self.GRID, {"Payee": f"P{i}", "Amount": f"{100 + i}.00", "Fee": "5.00"},
                           conf={"Fee": "low"})
            out.append(doc(ed, f"form_{i}.pdf"))
        return out

    @staticmethod
    def _refs(ws, formula):
        vals = []
        for col, row in re.findall(r"\$?([A-Z]{1,3})\$?(\d+)", formula):
            vals.append(ws[f"{col}{row}"].value)
        return vals

    def test_block_two_keeps_its_merge_fill_comment_height_and_formula(self):
        docs = self._docs()
        wb = reload(build(docs, self.GRID))
        ws = wb["All documents"]
        where, _n = placements(wb)
        b = where[1]
        f = b["first"]
        assert f"A{f}:B{f}" in {str(m) for m in ws.merged_cells.ranges}
        assert ws.cell(f, 1).fill.fgColor.rgb == "FFDDEEFF" and ws.cell(f, 1).font.b
        assert ws.cell(f + 4, 1).fill.fgColor.rgb == "FFFFF2CC"
        assert ws.row_dimensions[f].height == 24
        fee = ws.cell(f + 3, 2)
        assert fee.value == 5.0 and fee.fill.fgColor.rgb == "FFFFC7CE" and fee.comment is not None
        due = ws.cell(f + 4, 2)
        assert str(due.value).startswith("=")
        own = own_sheet(docs[1], self.GRID)
        assert own["B5"].value == "=B3+B4"
        assert due.value == f"=B{f + 2}+B{f + 3}"
        # the formula gives the same result: it names the cells holding the same values
        assert self._refs(ws, due.value) == self._refs(own, own["B5"].value) == [101.0, 5.0]
        assert block_diff(own, ws, f) == []

    def test_a_format_note_names_the_new_place(self):
        from app.services.excel_blocks import remap_note
        assert remap_note("Results!B7: the template formats this cell as a date", "Results", "All documents", 9) \
            == "All documents!B16: the template formats this cell as a date"
        assert remap_note("Other!B7: x", "Results", "All documents", 9) == "Other!B7: x"


# ── the gate (g): a register template is one table; a fixed form is blocks ──

class TestRegisterAndFixedForm:
    REGISTER = grid_of({(0, 0): "Payee", (0, 1): "Date", (0, 2): "Amount"})

    def _register_docs(self):
        from slot_extractor import enumerate_slots
        t = enumerate_slots(self.REGISTER)["tables"][0]["name"]
        out = []
        for i in range(3):
            ed, _ = stored(self.REGISTER, {}, {t: [{"Payee": f"P{i}", "Date": "01/01/2024", "Amount": f"{i}.00"}]})
            out.append(doc(ed, f"r{i}.pdf"))
        return out

    def test_how_the_code_tells_them_apart(self):
        from app.services.excel_download import is_register
        from template_shape import one_table
        assert one_table(self.REGISTER) and is_register(self.REGISTER)
        assert is_register(WIDE)                 # a title ABOVE its one table is still a register (T17)
        assert not one_table(CHEQUE) and not is_register(CHEQUE)       # fields beside its table
        assert not is_register(NARROW)                                 # a form of fields, no table
        two = grid_of({(0, 0): "A", (0, 1): "B", (5, 0): "C", (5, 1): "D"})
        assert not is_register(two)                                    # two tables
        assert not is_register({"sheets": [{"name": "a", "cells": {}}, {"name": "b", "cells": {}}]})

    @pytest.mark.parametrize("sheets", ["combined", "per_document"])
    def test_a_register_stays_one_continuous_table(self, sheets):
        wb = reload(build(self._register_docs(), self.REGISTER, sheets=sheets))
        assert wb.sheetnames[0] == "Results" and "Layout check" not in wb.sheetnames
        ws = wb["Results"]
        assert [ws.cell(r, 1).value for r in range(1, 5)] == ["Payee", "P0", "P1", "P2"]
        assert ws.cell(1, 4).value == "Source document"
        assert [ws.cell(r, 4).value for r in range(2, 5)] == ["r0.pdf", "r1.pdf", "r2.pdf"]

    def test_a_fixed_form_is_blocks(self):
        wb = reload(build([cheque(0), cheque(1)], CHEQUE))
        assert wb.sheetnames[0] == "All documents"
        assert [p["first"] for p in placements(wb)[0]] == [1, 10]


# ── the gate (h): Excel's row limit ──────────────────────────────────────────

class TestRowLimit:
    def test_a_block_that_would_pass_the_limit_starts_the_next_sheet(self, monkeypatch):
        from app.services import excel_blocks as EB
        monkeypatch.setattr(EB, "EXCEL_MAX_ROWS", 20)
        docs = [cheque(i) for i in range(5)]
        wb = reload(build(docs, CHEQUE))
        assert wb.sheetnames[:3] == ["All documents", "All documents (2)", "All documents (3)"]
        where, notes = placements(wb)
        assert [(p["sheet"], p["first"], p["last"]) for p in where] == [
            ("All documents", 1, 8), ("All documents", 10, 17),
            ("All documents (2)", 1, 8), ("All documents (2)", 10, 17),
            ("All documents (3)", 1, 8)]
        assert len(notes) == 2 and "cheque_2.pdf" in notes[0] and "All documents (2)" in notes[0]
        for p, d in zip(where, docs):
            assert block_diff(own_sheet(d, CHEQUE), wb[p["sheet"]], p["first"]) == []

    def test_the_plan_arithmetic(self):
        from types import SimpleNamespace
        from app.services.excel_blocks import plan
        src = [SimpleNamespace(max_row=8)] * 3
        assert [(p["sheet"], p["first"], p["last"]) for p in plan(src, max_rows=20)] == [
            ("All documents", 1, 8), ("All documents", 10, 17), ("All documents (2)", 1, 8)]
        assert [(p["first"], p["last"]) for p in plan(src)] == [(1, 8), (10, 17), (19, 26)]


# ── Organized and As Printed: the same blocks ────────────────────────────────

class TestOrganizedBlocks:
    @pytest.mark.parametrize("renderer", ["regular", "as_printed"])
    def test_combined_is_blocks_with_one_empty_row_and_no_title_row(self, tmp_path, renderer):
        from app.services.excel_organized import structure_result
        from tests.test_t9_stage8_export import NAMES, _sources
        with contextlib.redirect_stdout(io.StringIO()):
            wb, n, _m = structure_result(_sources(tmp_path, NAMES), renderer=renderer, sheets="combined")
            own, _n2, _m2 = structure_result(_sources(tmp_path, NAMES), renderer=renderer, sheets="per_document")
        assert n == 3
        wb, own = reload(wb), reload(own)
        ws = wb["All documents"]
        where, notes = placements(wb)
        assert notes == [] and [p["name"] for p in where] == NAMES
        singles = [s for s in own.worksheets if s.title not in ("Layout check", "Not organized")]
        for p, s in zip(where, singles):
            assert block_diff(s, ws, p["first"]) == [], p
            assert row_empty(ws, p["last"] + 1)
        assert where[1]["first"] == where[0]["last"] + 2
        assert ws.cell(1, 1).value != "bank us"            # no title row above a block
        # per-document: the Layout check lists the sheets too
        where2, _ = placements(own)
        assert [(p["sheet"], p["first"]) for p in where2] == [(s.title, 1) for s in singles]

    def test_one_document_is_written_as_before(self, tmp_path):
        from app.services.excel_organized import structure_result
        from tests.test_t9_stage8_export import _sources
        with contextlib.redirect_stdout(io.StringIO()):
            wb, n, _m = structure_result(_sources(tmp_path, ["only.pdf"]), sheets="combined")
        assert n == 1 and wb.sheetnames[0] == "only"
        assert not any(c.value == "Where each document is" for row in wb["Layout check"].iter_rows() for c in row)


# ── the sheet-name rule ───────────────────────────────────────────────────────

def test_sheet_names_from_files():
    from app.services.excel_blocks import overflow_title, sheet_name
    wb = openpyxl.Workbook()
    assert sheet_name(wb, "neo:bank/2026?.pdf") == "neo_bank_2026_"
    assert len(sheet_name(wb, "a" * 40 + ".pdf")) == 31
    wb.create_sheet("same")
    assert sheet_name(wb, "same.pdf") == "same 2"
    assert sheet_name(wb, "same.pdf", used=["same 2"]) == "same 3"
    assert overflow_title("All documents", 1) == "All documents (2)"
    assert len(overflow_title("x" * 31, 9)) == 31


def test_a_ruled_merge_keeps_the_borders_of_its_covered_cells():
    """Phase 4: As Printed draws a ruled box over a merged range; the right
    edge of the box sits on a COVERED cell. Merging on the stacked sheet
    redraws the edges from the first cell, so the block lost that edge (found
    on two blind-set documents, combined As Printed)."""
    from openpyxl.styles import Border, Side
    from app.services.excel_blocks import copy_block
    thin, double = Side(style="thin", color="222222"), Side(style="double", color="222222")
    src = openpyxl.Workbook().active
    src["A1"] = "Total"
    src["C2"] = 125.5
    src.merge_cells("C2:D2")
    src["C2"].border = Border(left=thin, right=thin, bottom=double)
    src = reload(src.parent).active
    src["D2"].border = Border(right=thin, bottom=double)   # the covered cell's own edge
    wb = reload(src.parent)                  # one workbook, as `stack` copies
    src = wb.active
    dst = wb.create_sheet("All documents")
    dst["A1"] = "another block"
    copy_block(src, dst, 5)
    wb = reload(wb)
    src, dst = wb.worksheets
    assert block_diff(src, dst, 5) == []
    assert dst["D6"].border.right.style == "thin"
    assert dst["C6"].border.right.style == "thin"


# ── real documents from disk: the golden batches ─────────────────────────────

class Rec:
    """A DocumentResult stand-in: what the export writers read."""

    def __init__(self, name, ed):
        self.filename = self.original_filename = name
        self._ed, self.perception_json, self.s3_key, self.id, self.status = ed, None, None, 1, "completed"

    def get_extracted_data(self):
        return self._ed


def _records(group, name, path):
    p = GOLDEN / group / f"{name}.{path}.json"
    if not p.exists():
        pytest.skip(f"{p.name} is not on disk")
    return [Rec(f"{name}.pdf", e) for e in json.loads(p.read_text(encoding="utf-8"))["records"]]


def _check_blocks(docs, grid=None):
    wb = reload(build(docs, grid))
    ws = wb["All documents"]
    where, notes = placements(wb)
    assert notes == [] and [p["name"] for p in where] == [d.filename for d in docs]
    for i, (p, d) in enumerate(zip(where, docs)):
        if i:
            assert p["first"] == where[i - 1]["last"] + 2
        assert row_empty(ws, p["last"] + 1)
        assert block_diff(own_sheet(d, grid), ws, p["first"]) == [], p["name"]
    per = reload(build(docs, grid, sheets="per_document"))
    for p, d, title in zip(placements(per)[0], docs, per.sheetnames):
        assert block_diff(own_sheet(d, grid), per[title], 1) == [], p["name"]
    return ws, where


@pytest.mark.skipif(not GOLDEN.exists(), reason="the golden records are not on disk")
class TestRealDocuments:
    def test_five_of_one_family_no_template(self):
        docs = [r for n in ("VS7-0", "VS7-1", "VS7-2", "VS7-3", "VS7-4") for r in _records("v2", n, "notemplate")]
        _check_blocks(docs)

    def test_three_with_one_template(self):
        tdoc = json.loads((V2 / "VS3-4.json").read_text(encoding="utf-8"))["template"]["grid"] \
            if (V2 / "VS3-4.json").exists() else pytest.skip("VS3-4.json is not on disk")
        docs = [r for n in ("VS3-4", "VS8-4", "VX10") for r in _records("v2", n, "template")]
        _ws, where = _check_blocks(docs, tdoc)
        assert [(p["first"], p["last"]) for p in where] == [(1, 7), (9, 15), (17, 23)]

    def test_one_wide_one_narrow_one_scan(self):
        docs = [r for n in ("VS6-2", "Vother-1", "VX8") for r in _records("v2", n, "notemplate")]
        ws, where = _check_blocks(docs)
        wide = max(used_cols(ws, where[0]["first"], where[0]["last"]))
        narrow = max(used_cols(ws, where[1]["first"], where[1]["last"]))
        assert narrow < wide and used_cols(ws, where[1]["first"], where[1]["last"]) <= set(range(1, narrow + 1))

    def test_a_w2_a_1099_a_bank_statement_and_a_scan(self):
        docs = [r for n in ("pitt_sample_w2", "irs6744_1099R_ssa1099", "flowparse_bank_us", "scan_carson_bank_6pg")
                for r in _records("probe", n, "notemplate")]
        _check_blocks(docs)


def test_the_block_differ_sees_a_difference():
    wb = openpyxl.Workbook()
    a = wb.active
    a["A1"], a["B2"] = "x", 1
    b = wb.create_sheet("s")
    b["A5"], b["B6"] = "x", 2
    assert block_diff(a, b, 5) == [("value", "B2", ["int", "1"], ["int", "2"])]
    b["B6"] = 1
    assert block_diff(a, b, 5) == []
    _ = (Path, cell_view)
