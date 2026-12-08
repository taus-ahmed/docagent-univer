"""RUN T18, phase 6: the faults the sealed set showed at first look, on invented pages."""
from __future__ import annotations

import pytest

from tests.harness import bootstrap as bs

bs.bootstrap()


def _page(*lines):
    from two_readers import Page
    out = []
    for y, t in enumerate(lines):
        x, ln = 40.0, []
        for w in t.split():
            ln.append({"text": w, "x0": x, "x1": x + 5 * len(w), "top": 20.0 * y, "bottom": 20.0 * y + 10})
            x += 5 * len(w) + 8
        out.append(ln)
    return Page(out)


PAGE = ("Mooring income 410.20 388.10", "Crane hire 95.75 61.30", "Sum of income 505.95 449.40",
        "Harbour dues 70.15 66.05")


def _rows(*rows):
    return [dict(zip(("Item", "2025", "2024"), r), _page=1, _origin="ocr") for r in rows]


def test_rows_that_slipped_a_line_are_doubted():
    from two_readers import mixed_rows
    got = mixed_rows(_page(*PAGE), _rows(("Mooring income", "", ""), ("Crane hire", "410.20", "388.10"),
                                         ("Sum of income", "95.75", "61.30"), ("Harbour dues", "70.15", "66.05")))
    assert set(got) == {0, 1, 2} and got[0] == ["Item"]
    assert set(got[1]) == {"Item", "2025", "2024"}


def test_figures_with_no_name_beside_another_rows_name_are_doubted():
    from two_readers import mixed_rows
    got = mixed_rows(_page(*PAGE), _rows(("Mooring income", "410.20", "388.10"), ("", "95.75", "61.30"),
                                         ("Crane hire", "", "")))
    assert set(got) == {1, 2}


@pytest.mark.parametrize("page,rows", [
    (PAGE, [("Mooring income", "410.20", "388.10"), ("Crane hire", "95.75", "61.30")]),
    # a record on two lines
    (("Crane hire 95.75", "61.30", "Mooring income 410.20", "388.10"),
     [("Crane hire", "95.75", "61.30"), ("Mooring income", "410.20", "388.10")]),
    # two tables side by side on one line
    (("Crane hire 95.75 Mooring income 410.20",), [("Crane hire", "95.75", ""), ("Mooring income", "410.20", "")]),
    # the same figures printed twice: nothing can be said
    (("Crane hire 95.75 61.30", "Mooring income 95.75 61.30"),
     [("Crane hire", "95.75", "61.30"), ("Mooring income", "95.75", "61.30")]),
    # a name the OCR misread
    (("Cranc hlre 95.75 61.30", "Mooring income 410.20 388.10"),
     [("Crane hire", "95.75", "61.30"), ("Mooring income", "410.20", "388.10")]),
])
def test_rows_that_stand_right_are_not_doubted(page, rows):
    from two_readers import mixed_rows
    assert mixed_rows(_page(*page), _rows(*rows)) == {}


def test_the_doubt_reaches_the_cell(monkeypatch):
    import two_readers as T
    from app.core import review
    monkeypatch.setattr(T, "pages_for", lambda f, n: {1: _page(*PAGE)})
    ed = {"validation": {"independent_readers": True}, "table_rows": _rows(
        ("Mooring income", "", ""), ("Crane hire", "410.20", "388.10"), ("Harbour dues", "70.15", "66.05"))}
    T._apply_one(ed, "x.png")
    st = review.row_cell_status(ed, ed["table_rows"][1], "2025")
    assert not st["resolved"] and "other_row" in st["reasons"]
    assert review.row_cell_status(ed, ed["table_rows"][2], "2025")["resolved"]


def _inferred(cols, totals=(), n=3):
    return {"document_type": "other", "title": "Offer", "fields": ["Name", "Date"],
            "tables": [{"name": "Choices", "columns": cols, "row_count": n}], "totals": list(totals), "novel_fields": []}


def test_a_two_column_table_at_the_end_is_filled_in():
    from shape_inference import build_grid
    from template_shape import compute_shape
    shape = compute_shape(build_grid(_inferred(["Choice", "Cost"])))
    assert [[c["header"] for c in b["columns"]] for b in shape["repeat_bands"]] == [["Choice", "Cost"]]
    assert [f["row_label"] for f in shape["field_slots"]] == ["Name", "Date"]


def test_other_tables_are_built_as_before():
    from shape_inference import build_grid
    assert "regions" not in build_grid(_inferred(["Choice", "Size", "Cost"]))
    assert "regions" not in build_grid(_inferred(["Choice", "Cost"], totals=["Total"]))


@pytest.mark.parametrize("text,ok", [("120.50 (b)", True), ("(c) 1,120.50", True), ("120.50", False),
                                     ("(120.50)", False), ("Room (b)", False), ("120.50 (b) late", False)])
def test_a_figure_with_a_mark_in_one_cell_is_marked_on_a_scan(text, ok):
    import openpyxl
    from app.services.excel_organized import scan_rules
    ws = openpyxl.Workbook().active
    ws["B2"] = text
    perc = {"pages": [{"words": [{"id": "w1", "origin": "ocr"}]}]}
    got = scan_rules([(0, {"value": text, "text": text, "word_ids": ["w1"]}, ws["B2"])], perc)
    assert bool(got) == ok
    assert not scan_rules([(0, {"value": text, "text": text, "word_ids": ["w1"]}, ws["B2"])],
                          {"pages": [{"words": [{"id": "w1", "origin": "native"}]}]})
