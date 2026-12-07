"""RUN T16, phase 3: a real value from the wrong field is flagged; a right one never is.
Synthetic lines; invented labels."""
from types import SimpleNamespace

import openpyxl
import pytest

from tests.harness import bootstrap as bs

bs.bootstrap()

import label_check as L  # noqa: E402
from app.core import review as R  # noqa: E402


def lines(*rows):
    """Each row: [(x, text)], 14 pt apart; words 5 pt per character."""
    out = []
    for n, row in enumerate(rows):
        ws = []
        for x, text in row:
            for t in text.split():
                ws.append({"text": t, "x0": x, "x1": x + 5 * len(t), "top": 14.0 * n, "bottom": 14.0 * n + 10, "page": 1})
                x += 5 * len(t) + 3
        out.append(ws)
    return out


PAGE = lines([(0, "Order ref"), (90, "QX-4410")], [(0, "Delivery ref"), (90, "ZZ-9007")],
             [(200, "Subtotal"), (300, "$1,200.00")], [(200, "Sales tax"), (300, "$96.00")], [(200, "Total"), (300, "$1,296.00")],
             [], [(0, "Ship date:"), (90, "03/14/2027")], [(0, "Due date:"), (90, "04/13/2027")])


@pytest.mark.parametrize("label,value,others,found", [
    ("Total", "$1,200.00", ["Sales tax"], "Subtotal"),            # the page prints Total with another figure
    ("Total", "1,296.00", [], None),
    ("Order ref", "ZZ-9007", ["Delivery ref"], None),             # a shared word: left alone
    ("Purchase code", "ZZ-9007", ["Delivery ref"], "Delivery ref"),   # another label of this template
    ("Purchase code", "ZZ-9007", [], None),                       # nothing says it is another's
    ("Due date", "03/14/2027", [], "Ship date:"), ("Due date", "04/13/2027", ["Ship date"], None),
    ("Grand total", "$1,296.00", ["Subtotal"], None), ("Total", "$999.00", [], None), ("Total", "", [], None)])
def test_the_words_beside_a_value(label, value, others, found):
    assert L.wrong_label(label, value, PAGE, others) == found


def test_a_label_printed_above_its_value_is_its_label():
    p = lines([(0, "Invoice no"), (120, "Order no")], [(0, "5521"), (120, "8890")])
    assert L.wrong_label("Invoice no", "5521", p, ["Order no"]) is None
    assert L.wrong_label("Order no", "8890", p, ["Invoice no"]) is None


def test_the_flag_says_both_labels_and_moves_no_level():
    ctx = SimpleNamespace(lines=PAGE, fields=[{"ref": "B1", "row_label": "Total"}], values={"B1": "$1,200.00"},
                          value_pages={"B1": 1})
    (res,) = L.label_adjacency(ctx)
    assert res.status == "unreadable" and "next to 'Subtotal', template asks for 'Total'" in res.reason
    assert R.reason_text(res.reason)[0].startswith("Perhaps another field's value (value found next to 'Subtotal'")
    assert L.label_adjacency(SimpleNamespace(**{**vars(ctx), "lines": []})) == []       # the engine named the labels


def test_completeness_is_said_in_plain_words():
    ed = {"slot_map": {"fields": [{"ref": "B1"}, {"ref": "B2"}, {"ref": "B3"}], "tables": [{"name": "t"}]},
          "extracted_fields": {"B1": "x", "B2": "y"}, "t_rows": [{"_confidence": "high"}],
          "validation": {"confidence_map": {"B1": "high", "B2": "low"}, "dropped_row_count": 2}}
    c = L.completeness(ed)
    assert (c["asked"], c["filled"], c["absent"], c["flagged"], c["left_out"]) == (3, 2, 1, 1, 2)
    assert c["text"] == ("The template asks for 3 values: 2 filled in, 1 left empty because the document does not show it, "
                         "1 to check. Table rows: 1 written. 2 rows were left out: 2 repeated.")


def test_a_figure_under_the_wrong_column_flags_the_figures_not_the_words():
    row = {"A": "x", "B": "1", "_confidence": "low", "_review_required": True, "_review_reasons": ["placement_failed"],
           "_misplaced": {"columns": ["B"], "level": "high"}}
    assert R.row_cell_review(row, "A", "low") == ("high", False, [])
    assert R.row_cell_review({**row, "C": "0.00"}, "C", "low")[0] == "low"
    assert R.row_cell_review(row, "B", "low") == ("low", True, ["placement_failed"])
    row["_review_reasons"].append("balance_mismatch")
    assert R.row_cell_review(row, "A", "low")[0] == "low"


def test_a_doubt_about_the_document_is_one_note_not_coloured_cells():
    st = R.value_status("03/04/2027", "high", review_required=True, reasons=["date_ambiguous"])
    word, fill, text = R.export_mark(st)
    assert fill is None and text.startswith("NOTE") and not st["resolved"]
    low = R.value_status("9", "low", review_required=True, reasons=["date_ambiguous"])
    assert R.export_mark(low)[1]
    assert R.export_mark(R.value_status("9", "high", review_required=True, reasons=["date_ambiguous", "totals_mismatch"]))[1]


def _sheet(n_flag, n):
    from app.services.excel_slot import _write_slot_excel
    rows = [{"Item": f"i{k}", "Cost": str(k + 1), "_confidence": "high", "_source": "s", "_page": 1,
             "_review_required": k < n_flag, "_review_reasons": ["totals_unreadable"] if k < n_flag else []} for k in range(n)]
    rows.append({"Item": "bad", "Cost": "7", "_confidence": "low", "_source": "s", "_page": 1,
                 "_review_required": True, "_review_reasons": ["grounding_failed"]})
    grid = {"cells": {"0,0": {"value": "Item"}, "0,1": {"value": "Cost"}}}
    ed = {"template_type": "slot", "extracted_fields": {}, "t_rows": rows, "validation": {}, "slot_map": {"fields": [], "tables": [
        {"name": "t", "header_row": 0, "start_row": 1, "end_row": 3,
         "columns": [{"col": 0, "header": "Item", "key": "Item"}, {"col": 1, "header": "Cost", "key": "Cost"}]}]}}
    ws = openpyxl.Workbook().active
    _write_slot_excel(ws, [SimpleNamespace(filename="d.pdf", get_extracted_data=lambda: ed)], grid, grid["cells"], openpyxl,
                      provenance=True, audit=False)
    return ws, sum(c.fill.fill_type == "solid" and c.row > 1 for r in ws.iter_rows() for c in r)


def test_past_one_in_ten_only_the_strong_marks_keep_their_colour():
    ws, n = _sheet(20, 30)
    assert n == 2, "the failed row only"
    assert any("Only the ones most likely to be wrong" in str(c.value) for c in ws["A"])
    assert ws["A2"].comment, "the weak ones keep their comment"
    _ws, n = _sheet(1, 40)
    assert n == 4


def test_the_second_opinion_is_off_and_never_replaces_a_value(monkeypatch):
    import second_opinion as S

    def result():
        ed = {"slot_map": {"fields": [{"ref": "B1", "row_label": "Total"}, {"ref": "B2", "row_label": "Tax"}]},
              "extracted_fields": {"B1": "$1,200.00", "B2": "96"}, "validation": {"confidence_map": {"B1": "high", "B2": "low"}},
              "field_provenance": {"B1": {"page": 1, "review_required": True, "review_reasons": ["wrong_label:x"]},
                                   "B2": {"page": 1, "review_required": True, "review_reasons": ["grounding_failed"]}}}
        return SimpleNamespace(extracted_data=ed)
    r = result()
    assert S.limit() == 0 and S.apply(None, [r], "x.pdf")[0] is r
    import extractor
    import ocr_source
    from core import preprocessor
    monkeypatch.setattr(ocr_source, "render_pdf_page", lambda *a, **k: None)
    monkeypatch.setattr(preprocessor, "_image_to_base64", lambda im, **k: "img")
    monkeypatch.setattr(extractor, "_llm_json", lambda *a, **k: ({"answers": [{"n": 1, "text": "1,200.00"},
                                                                              {"n": 2, "text": "69"}]}, None))
    S.apply(None, [r], "x.pdf", most=5)
    p = r.extracted_data["field_provenance"]
    assert p["B1"]["review_reasons"] == [] and not p["B1"]["review_required"]
    assert p["B2"]["review_reasons"][-1] == "second_opinion:69"
    assert r.extracted_data["extracted_fields"] == {"B1": "$1,200.00", "B2": "96"}
