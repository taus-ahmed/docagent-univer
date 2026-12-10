"""RUN T20 Phase 6 - nothing silently dropped (F15, F20, F22; I1, I9, I19).

Unit tests of the completeness note; the property over real documents is the
DEV checker run and the ratchet (tests/test_fidelity_invariants.py)."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "backend", ROOT / "backend" / "engine"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import fidelity_invariants as FI  # noqa: E402


def _w(text, x0, top, page_w=8.0):
    return {"text": text, "x0": x0, "x1": x0 + page_w * len(text), "top": top, "bottom": top + 10,
            "size": 10.0}


def _page(n, lines):
    words = []
    for i, line in enumerate(lines):
        x = 40.0
        for t in line.split():
            words.append(_w(t, x, 50.0 + 14 * i))
            x += 8.0 * len(t) + 6
    return {"page": n, "words": words, "removed": [], "quality": {}}


PAGE1 = _page(1, ["Opening balance 1,200.00", "Service fee 9.99", "Deposit 300.00",
                  "Closing balance 1,490.01"])
PAGE2 = _page(2, ["Interest charged 4.10", "Late payment 25.00", "Cash advance 60.00",
                  "Annual percentage 18.99%", "Minimum due 35.00"])


def _book(values):
    import openpyxl
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Doc"
    for i, (label, v) in enumerate(values, 1):
        ws.cell(row=i, column=1, value=label)
        ws.cell(row=i, column=2, value=v)
    return wb


def test_missing_values_and_unread_page_are_named_on_the_layout_check():
    from app.services import excel_completeness as XC
    wb = _book([("Opening balance", 1200.0), ("Deposit", 300.0), ("Closing balance", 1490.01),
                ("Service", None)])
    before = FI.completeness([PAGE1, PAGE2], wb)
    assert [t for _p, t in before["missing"]] == ["9.99", "4.10", "25.00", "60.00", "18.99%", "35.00"]
    assert [p for p, _d in before["unread"]] == [2]
    told = XC.note(wb, [("doc.pdf", [PAGE1, PAGE2])])
    assert (told["pages"], told["values"]) == (1, 6)
    text = " ".join(str(c.value) for row in wb["Layout check"].iter_rows() for c in row if c.value)
    assert "page 2 not read" in text and "1 value printed on page 1 is not in this file: 9.99" in text
    # the checker now finds every value and page named (one rule, two users)
    after = FI.completeness([PAGE1, PAGE2], wb)
    assert after == {"unread": [], "missing": []}
    # nothing is written into the document's own sheet
    assert wb["Doc"].max_row == 4


def test_a_complete_file_gets_no_note_and_no_sheet():
    from app.services import excel_completeness as XC
    wb = _book([("Opening balance", 1200.0), ("Service fee", 9.99), ("Deposit", 300.0),
                ("Closing balance", 1490.01)])
    # RUN T20 P11: shown as printed, so the self-check finds nothing either
    for c in wb["Doc"]["B"]:
        c.number_format = "#,##0.00"
    assert XC.note(wb, [("doc.pdf", [PAGE1])]) == {"pages": 0, "values": 0, "checks": {}}
    assert "Layout check" not in wb.sheetnames


def test_a_percent_kept_as_its_fraction_is_present():
    wb = _book([("Interest charged", 4.10), ("Late payment", 25.0), ("Cash advance", 60.0),
                ("Annual percentage", 0.1899), ("Minimum due", 35.0)])
    assert FI.completeness([PAGE2], wb)["missing"] == []


def test_two_documents_are_measured_before_either_is_written():
    """Document B's 'page 1' note must not count as naming document A's page 1."""
    from app.services import excel_completeness as XC
    wb = _book([("x", 1.0)])
    told = XC.note(wb, [("a.pdf", [PAGE1]), ("b.pdf", [PAGE1])])
    assert told["pages"] == 2


class _Doc:
    def __init__(self, ed=None):
        self._ed = ed or {}
        self.original_filename = self.filename = "doc.pdf"
        self.model_used = ""
        self.perception_json = None
        self.id = 1

    def get_extracted_data(self):
        return self._ed


def _legend_head(wb):
    from app.services.excel_cells import _add_review_legend
    _add_review_legend(wb, [_Doc()])
    lg = wb["Legend"]
    return " ".join(str(lg.cell(row=r, column=1).value or "") for r in (1, 2))


def test_legend_never_says_no_value_needs_review_over_an_unread_page():
    from app.services import excel_completeness as XC
    wb = _book([("Opening balance", 1200.0)])
    XC.note(wb, [("doc.pdf", [PAGE1, PAGE2])])
    head = _legend_head(wb)
    assert "could not be read" in head and "No value needs review" not in head \
        and "Nothing needs review" not in head
    # and the checker's I9 agrees
    assert FI.measure([PAGE1, PAGE2], wb, kind="results")["I9"]["breaches"] == 0


def test_legend_with_missing_values_never_says_nothing_needs_review():
    from app.services import excel_completeness as XC
    wb = _book([("Opening balance", 1200.0), ("Deposit", 300.0), ("Closing balance", 1490.01)])
    XC.note(wb, [("doc.pdf", [PAGE1])])
    head = _legend_head(wb)
    assert "Nothing needs review" not in head and "1 printed value not in this file" in head


def test_legend_unchanged_when_no_note_ran():
    """The template download never runs the note: its Legend is as before."""
    wb = _book([("x", 1.0)])
    assert "not in this file" not in _legend_head(wb)


def test_download_excel_without_template_gets_the_note_even_for_one_document(monkeypatch):
    import openpyxl
    from app.services import excel_completeness as XC
    from app.services import excel_download as XD
    monkeypatch.setattr(XC, "pages_of", lambda d: [PAGE1])
    wb = XD.build_results_workbook([_Doc()], None, None, openpyxl)
    assert "Layout check" in wb.sheetnames
    text = " ".join(str(c.value) for row in wb["Layout check"].iter_rows() for c in row if c.value)
    assert "printed on page 1" in text


def test_template_download_gets_no_note(monkeypatch):
    from app.services import excel_completeness as XC
    from app.services import excel_download as XD
    calls = []
    monkeypatch.setattr(XC, "note", lambda wb, docs, kind="layout": calls.append(docs))
    XD._completeness_without_template(object(), [_Doc()], {"cells": {}}, ["doc.pdf"])
    assert calls == []


def test_two_line_heading_is_one_heading_for_i19():
    """Checker refinement (stated): a heading printed over two lines with rows
    under it is not 'headings with no rows'; a heading with nothing under it is."""
    import openpyxl
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Doc"
    ws["A1"] = "Statement"
    for c, (h1, h2) in enumerate((("Posting", "Date"), ("Trans", "Description"), ("Charge", "Amount")), 1):
        ws.cell(row=3, column=c, value=h1)
        ws.cell(row=4, column=c, value=h2)
    ws["A5"], ws["B5"], ws["C5"] = "05/01", "Coffee", 4.5
    for c, h in enumerate(("Credits", "Count", "Amount"), 1):
        ws.cell(row=8, column=c, value=h)
    got = FI.measure([], wb, kind="results")["I19"]["examples"]
    assert got == ["Doc row 8: headings with no rows under them"]
