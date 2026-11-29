"""RUN T6 Stage A step 3: label/value pairing across a page break.

A block of fields printed two pairs to a line (`Label  date   Label  date`)
at the top of a page that follows a table was read as rows continuing that
table, so labels and dates landed under the table's headings and a label was
cut at a column edge. Such a line is a block of fields: each value goes with
the label printed on its own line, directly to its left. Synthetic layouts
(Italian, German, English); the guard keeps a real headless continuation.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tests.harness import bootstrap as bs  # noqa: E402

bs.bootstrap()

import perception as P        # noqa: E402
import structure_engine as S  # noqa: E402
from tests import t1_pdf      # noqa: E402


def _t(x, y, text, size=8):
    return {"x": x, "y": y, "text": text, "size": size}


def _r(x_right, y, text, size=8):
    return {"x": x_right - 0.556 * size * len(text), "y": y, "text": text, "size": size}


def _table_page(heads, rows):
    """A page ending on a three-up table (heads repeated across)."""
    items, y = [], 740
    for k, h in enumerate(heads):
        items.append(_t(40 + 95 * k, y, h))
    for row in rows:
        y -= 12
        for k, v in enumerate(row):
            items.append(_t(40 + 95 * k, y, v))
    return items


def _fields_page(pairs_by_line, then_rows=()):
    items, y = [], 740
    for pairs in pairs_by_line:
        y -= 12
        for k, (lab, val) in enumerate(pairs):
            x0 = 40 + 290 * k
            items += [_t(x0, y, lab), _r(x0 + 235, y, val)]
    for row in then_rows:
        y -= 12
        for k, v in enumerate(row):
            items.append(_t(40 + 95 * k, y, v))
    return items


def _pairs(lay, page_index):
    rows = {}
    for c in lay["pages"][page_index]:
        rows.setdefault(c["row"], {})[c["col"]] = c
    out = {}
    for r in rows.values():
        cells = [r[k] for k in sorted(r)]
        for a, b in zip(cells, cells[1:]):
            if isinstance(a["value"], str) and not isinstance(b["value"], str):
                out[str(a["text"])] = b["value"]
    return out, rows


def _check(tmp_path, heads, rows, pairs_by_line):
    pdf = t1_pdf.make(tmp_path / "p.pdf", [_table_page(heads, rows), _fields_page(pairs_by_line)])
    lay = S.layout_document(P.read_document(pdf))
    got, rows2 = _pairs(lay, 1)
    for line in pairs_by_line:
        for lab, val in line:
            assert lab in got, (lab, got)
            v = got[lab]
            assert (v.strftime("%m/%d/%Y") if hasattr(v, "strftime") else str(v)) == val, (lab, v)
    # no page-2 cell carries a heading of the page-1 table
    assert not any(c.get("role") == "header" for r in rows2.values() for c in r.values())
    return lay


def test_italian_fields_after_a_table(tmp_path):
    _check(tmp_path, ["Numero", "Data", "Importo"] * 3,
           [["101", "03/02/2024", "12,00"] * 3, ["102", "03/05/2024", "8,50"] * 3],
           [[("Data chiusura", "04/30/2024"), ("Data estratto", "04/30/2024")],
            [("Chiusura precedente", "03/31/2024"), ("Estratto precedente", "03/29/2024")]])


def test_german_fields_after_a_table(tmp_path):
    _check(tmp_path, ["Beleg", "Datum", "Betrag"] * 3,
           [["A1", "01/10/2025", "4.10"] * 3, ["A2", "01/12/2025", "9.90"] * 3],
           [[("Abschluss am", "02/28/2025"), ("Auszug vom", "02/28/2025")],
            [("Letzter Abschluss am", "01/31/2025"), ("Letzter Auszug vom", "01/30/2025")]])


def test_english_fields_after_a_table(tmp_path):
    _check(tmp_path, ["No", "Date", "Amount"] * 3,
           [["7", "05/01/2023", "1.00"] * 3, ["8", "05/02/2023", "2.00"] * 3],
           [[("Cycle End", "05/31/2023"), ("Notice Date", "06/02/2023")],
            [("Prior Cycle End", "04/30/2023"), ("Prior Notice Date", "05/01/2023")]])


def test_real_headless_rows_still_continue_the_table(tmp_path):
    """Rows printed in the table's own columns (no label/figure pairs) on
    the next page keep the page-1 headings."""
    heads = ["Ref", "Date", "Amount"] * 3
    rows = [["R1", "03/02/2024", "12.00"] * 3, ["R2", "03/05/2024", "8.50"] * 3]
    more = [["R3", "03/07/2024", "1.50"] * 3, ["R4", "03/09/2024", "2.50"] * 3]
    pdf = t1_pdf.make(tmp_path / "c.pdf", [_table_page(heads, rows), _fields_page([], more)])
    lay = S.layout_document(P.read_document(pdf))
    p2 = [c for c in lay["pages"][1]]
    # page 2's rows are under the same columns: R3 in the column of R1
    col_r1 = next(c["col"] for c in lay["pages"][0] if str(c["text"]) == "R1")
    assert next(c["col"] for c in p2 if str(c["text"]) == "R3") == col_r1
