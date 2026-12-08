"""RUN T17, phase 4: a template that is one table, over several documents."""
import sys
from pathlib import Path

import openpyxl
import pytest

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "backend" / "engine", ROOT / "backend"):
    sys.path.insert(0, str(p))
from app.core import review as R  # noqa: E402
from app.services.excel_template import write_template_workbook  # noqa: E402
from slot_extractor import _table_map, enumerate_slots  # noqa: E402
from template_shape import one_table  # noqa: E402


def grid(rows, **more):
    return {"cells": {f"{r},{c}": {"value": v} for r, row in enumerate(rows) for c, v in enumerate(row) if v},
            "colWidths": [], "merges": {}, "repeatRows": [], **more}


HEADS = [["Date", "Payee", "Amount"]]


@pytest.mark.parametrize("g, yes", [
    (grid(HEADS), True),
    (grid([["Payments made"], *HEADS]), True),
    (grid([["Account No", ""], [], *HEADS]), False),                            # a fixed field
    (grid([*HEADS, [], [], ["Total", "", ""]]), False),                         # something under the table
    (grid(HEADS, formulas={"30,2": "=SUM(C2:C8)"}), False),
])
def test_which_template_is_one_table(g, yes):
    assert one_table(g) is yes


class Doc:
    def __init__(self, name, ed):
        self.filename = self.original_filename = name
        self._ed = ed

    def get_extracted_data(self):
        return self._ed


def doc(name, g, rows):
    slots = enumerate_slots(g)
    t = _table_map(slots["tables"][0])
    ed = {"template_type": "slot", "extracted_fields": {}, "slot_map": {"fields": [], "tables": [t]}}
    heads = [c.get("key") or c["header"] for c in t["columns"]]
    ed[f"{t['name']}_rows"] = [{**dict(zip(heads, r)), "_confidence": "high", "_page": pg, "_source": " ".join(r)}
                               for pg, *r in rows]
    return Doc(name, ed)


A = [(1, "2025-01-02", "Oak Yard", "10.00"), (2, "2025-01-03", "Elm Mill", "20.00")]
B = [(1, "2025-02-01", "Ash Barn", "1.234,50")]


def sheet(g, docs, **kw):
    wb = openpyxl.Workbook()
    write_template_workbook(wb, wb.active, docs, g, openpyxl, provenance=True, audit=False, **kw)
    return wb.active


def test_several_documents_are_one_continuous_table():
    g = grid([["Payments made"], *HEADS])
    ws = sheet(g, [doc("a.pdf", g, A), doc("b.pdf", g, B)])
    got = [[c.value for c in r] for r in ws.iter_rows(min_row=2, max_row=ws.max_row, max_col=6)]
    assert got[0] == ["Date", "Payee", "Amount", "Source document", "Page", "Line"]
    assert [r[1] for r in got[1:]] == ["Oak Yard", "Elm Mill", "Ash Barn"]
    assert [r[3:] for r in got[1:]] == [["a.pdf", 1, 1], ["a.pdf", 2, 2], ["b.pdf", 1, 1]]
    heads = [c.value for row in ws.iter_rows() for c in row if c.value in ("Date", "Payments made")]
    assert sorted(heads) == ["Date", "Payments made"]               # the template's own rows once


def test_the_second_documents_comments_name_the_second_document():
    g = grid(HEADS)
    ws = sheet(g, [doc("a.pdf", g, A), doc("b.pdf", g, B)])
    assert "b.pdf" in ws.cell(row=4, column=2).comment.text and "a.pdf" in ws.cell(row=2, column=2).comment.text


def test_a_document_with_no_rows_is_said_and_takes_no_row():
    g = grid(HEADS)
    ws = sheet(g, [doc("a.pdf", g, A), doc("empty.pdf", g, []), doc("b.pdf", g, B)])
    assert [ws.cell(row=r, column=4).value for r in (2, 3, 4)] == ["a.pdf", "a.pdf", "b.pdf"]
    assert any("empty.pdf" in str(c.value) and "no rows" in str(c.value) for (c,) in ws.iter_rows(max_col=1))


def test_one_document_and_a_template_with_a_field_are_as_before():
    g = grid(HEADS)
    ws = sheet(g, [doc("a.pdf", g, A)])
    assert "Source document" not in [c.value for c in ws[1]]
    f = grid([["Account No", ""], [], *HEADS])
    ws = sheet(f, [doc("a.pdf", f, A), doc("b.pdf", f, B)])
    assert [c.value for row in ws.iter_rows() for c in row].count("Payee") == 2


def test_the_first_document_without_rows_still_starts_the_table():
    g = grid(HEADS)
    ws = sheet(g, [doc("none.pdf", g, []), doc("b.pdf", g, B)])
    assert ws.cell(row=2, column=4).value == "b.pdf" and ws.cell(row=1, column=4).value == "Source document"


def test_what_the_template_asked_for_is_counted():
    ed = {"template_type": "slot", "extracted_fields": {"B1": "77", "B2": "", "B3": ""},
          "slot_map": {"fields": [{"ref": r, "row_label": n} for r, n in (("B1", "Invoice No"), ("B2", "PO"), ("B3", "Total"))],
                       "tables": []},
          "validation": {"confidence_map": {"B1": "high"}, "flagged_fields": [{"ref": "Total", "value": "", "reason": "x"}]}}
    assert R.template_counts([ed, {}]) == {"asked": 3, "filled": 1, "absent": 1, "flagged": 1, "rows": 0}
    assert R.template_counts([{**ed, "inferred_template": {"a": 1}}]) is None


def test_a_long_list_without_amounts_is_given_room_for_its_whole_answer():
    """Its answer was cut off at the base cap and paid for twice."""
    from slot_extractor import output_cap
    slots = enumerate_slots(grid([["Name", "Street", "Town", "Phone"]]))
    base = output_cap(slots, {})
    assert output_cap(slots, {}, lines=160) >= base + 160 * 130
    assert output_cap(slots, {}, lines=9000) == 65536
    assert output_cap(enumerate_slots(grid([["Name", ""], ["Street", ""]])), {}, lines=160) < base + 1000
