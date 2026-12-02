"""RUN T14 R4: one identifier decision for both layouts, read from the page
(synthetic pages, not from the corpus).

- a digit run under a column heading naming an identifier (`Check No`,
  `Invoice`, `P.O.`) is text in BOTH layouts; under `Qty` it stays a number
  whatever description is printed before it;
- `Loan ID #  12345` on one line: text; `Envelope # BX7  6`: a number;
- a numbering column (`08`, `09`, `10`, `11` at one left edge): all text;
- a figure split at its decimal point by the text layer is one figure.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tests.harness import bootstrap as bs  # noqa: E402

bs.bootstrap()

from tests import t7_pdf  # noqa: E402


def _t(x, y, text, size=9):
    return {"x": x, "y": y, "text": text, "size": size}


def _both(tmp_path, items):
    """{text: (Regular kind, As Printed kind)} for every cell text."""
    import contextlib
    import io
    import as_printed as AP
    import perception as P
    import structure_engine as S
    pdf = t7_pdf.make(tmp_path / "p.pdf", [{"items": items}])
    perc = P.read_document(pdf)
    with contextlib.redirect_stdout(io.StringIO()):
        lay = S.layout_document(perc)
        ld = AP.build(perc, "x")

    def kind(v):
        if isinstance(v, bool):
            return "text"
        return "number" if isinstance(v, (int, float)) else "date" if hasattr(v, "year") else "text"
    rg = {c["text"]: kind(c["value"]) for cells in lay["pages"] for c in cells}
    ap = {c["text"]: kind(c["value"]) for b in ld["sheets"][0]["blocks"] for c in b["cells"]}
    return rg, ap


def _table(head, rows, y0=700):
    items = [_t(40, 760, "ACME TRADING COMPANY STATEMENT OF ACCOUNT", 14)]
    xs = [40, 140, 300, 420]
    for x, h in zip(xs, head):
        items.append(_t(x, y0, h))
    for k, row in enumerate(rows):
        for x, v in zip(xs, row):
            items.append(_t(x, y0 - 16 * (k + 1), v))
    return items


def test_check_number_column_text_in_both_layouts(tmp_path):
    rg, ap = _both(tmp_path, _table(["Check No", "Date", "Payee", "Amount"],
                                    [["4416", "07/08/19", "Acme Corp", "$100.00"],
                                     ["4417", "07/09/19", "Best Store", "$266.00"],
                                     ["4419", "07/12/19", "City Water", "$69.13"]]))
    for n in ("4416", "4417", "4419"):
        assert rg[n] == "text" and ap[n] == "text", (n, rg.get(n), ap.get(n))
    assert rg["$100.00"] == "number" and ap["$100.00"] == "number"


def test_invoice_column_text_qty_column_number(tmp_path):
    rg, ap = _both(tmp_path, _table(["Invoice", "Description", "Qty", "Amount"],
                                    [["560319", "Desk Lamp Adjustable", "120", "$3,780.00"],
                                     ["560320", "Phone Stand Mini", "90", "$2,520.00"],
                                     ["560321", "Speaker Portable", "200", "$2,250.00"]]))
    for n in ("560319", "560320", "560321"):
        assert rg[n] == "text" and ap[n] == "text", n
    for n in ("120", "90", "200"):
        assert rg[n] == "number" and ap[n] == "number", n


def test_po_heading_left_of_longer_values(tmp_path):
    # the P.O. heading is short and left-aligned; its numbers run past it into
    # the gap before the next heading
    items = [_t(40, 760, "CITY OF SPRINGFIELD VENDOR INVOICE LIST", 14),
             _t(40, 700, "Vendor"), _t(140, 700, "P.O."), _t(250, 700, "Inv Date"),
             _t(360, 700, "Net Amount")]
    for k, (po, amt) in enumerate([("26008464", "45.90"), ("26008787", "889.00"),
                                   ("26009012", "12.50")]):
        y = 684 - 16 * k
        items += [_t(40, y, "Paper Co"), _t(160, y, po), _t(250, y, "04/30/2026"),
                  _t(370, y, amt)]
    rg, ap = _both(tmp_path, items)
    for n in ("26008464", "26008787", "26009012"):
        assert rg[n] == "text" and ap[n] == "text", n
    assert rg["889.00"] == "number" and ap["889.00"] == "number"


def test_same_line_label_ending_in_identifier_word(tmp_path):
    items = [_t(40, 760, "LOAN SUMMARY", 14),
             _t(40, 700, "Loan ID #"), _t(160, 700, "123456"),
             _t(40, 680, "Envelope # BX7"), _t(160, 680, "6"),
             _t(40, 660, "Term in months"), _t(160, 660, "360")]
    rg, ap = _both(tmp_path, items)
    assert rg["123456"] == "text" and ap["123456"] == "text"
    assert rg["6"] == "number" and ap["6"] == "number"
    assert rg["360"] == "number" and ap["360"] == "number"


def test_numbering_column_zero_padded_all_text(tmp_path):
    items = [_t(40, 760, "OTHER COSTS", 14)]
    for k, (n, what, amt) in enumerate([("08", "County Taxes", "$210.60"),
                                        ("09", "HOA Dues", "$80.00"),
                                        ("10", "Assessments", "$15.00"),
                                        ("11", "Title Insurance", "$95.10")]):
        y = 700 - 16 * k
        items += [_t(40, y, n), _t(70, y, what), _t(300, y, amt)]
    rg, ap = _both(tmp_path, items)
    for n in ("08", "09", "10", "11"):
        assert rg[n] == "text" and ap[n] == "text", (n, rg.get(n), ap.get(n))
    assert rg["$15.00"] == "number" and ap["$15.00"] == "number"


def test_page_rules_pure():
    import page_types as PT
    head = [(40.0, 60.0, "Number"), (120.0, 140.0, "Date"), (176.0, 210.0, "Amount")]
    assert PT._heading_of({"x0": 44.0, "x1": 62.0}, head) == "Number"
    assert PT._heading_of({"x0": 80.0, "x1": 110.0}, head) == "Number"    # in the gap: left
    assert PT._heading_of({"x0": 100.0, "x1": 130.0}, head) == "Date"     # overlaps Date
    assert PT._heading_of({"x0": 10.0, "x1": 30.0}, head) is None
    words = {i: {"id": i, "text": t, "x0": 40.0 + d} for i, (t, d) in
             enumerate([("08", 0), ("09", 0.4), ("10", 0), ("7", 0), ("10", 50)])}
    assert PT._padded_columns(words) == {0, 1, 2}


def test_split_decimal_is_one_figure():
    import structure_engine as S
    assert not S._two_figures("- 336 .50")
    assert not S._two_figures("-75. 00")
    assert S._two_figures("42 7.25")
