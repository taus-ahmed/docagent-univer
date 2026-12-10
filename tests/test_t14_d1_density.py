"""RUN T14 D1: Regular density - a label the page prints wrapped over two or
more lines, with a value right of it on the sheet, is wrapped as printed:
its column is sized to its longest printed line, not to the whole joined
text. Nothing moves, no value changes. Synthetic pages, not the corpus.
"""
from __future__ import annotations

import contextlib
import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tests.harness import bootstrap as bs  # noqa: E402

bs.bootstrap()

from tests import t7_pdf  # noqa: E402


def _t(x, y, text, size=9):
    return {"x": x, "y": y, "text": text, "size": size}


def _sheet(tmp_path, items, rule=True, monkeypatch=None):
    import openpyxl
    import perception as P
    import structure_engine as S
    from app.services import excel_organized as EO
    pdf = t7_pdf.make(tmp_path / "p.pdf", [{"items": items}])
    with contextlib.redirect_stdout(io.StringIO()):
        lay = S.layout_document(P.read_document(pdf))
    if not rule:
        for cells in lay["pages"]:
            for c in cells:
                c.pop("printed_chars", None)
    wb = openpyxl.Workbook()
    EO.write_layout(wb.active, lay)
    ws = wb.active
    return ws, {c.coordinate: c.value for r in ws.iter_rows() for c in r if c.value is not None}


def _find(ws, start):
    for r in ws.iter_rows():
        for c in r:
            if isinstance(c.value, str) and c.value.startswith(start):
                return c
    raise AssertionError(start)


def _wrapped_label_page():
    return [_t(40, 760, "ACME MORTGAGE COMPANY ANNUAL STATEMENT", 14),
            _t(40, 660, "Account holder name"), _t(260, 660, "JANE Q SAMPLE"),
            _t(40, 620, "3 Points paid on purchase of the"),
            _t(40, 610, "principal residence this year"), _t(260, 620, "$1,250.00")]


def _two_wrapped_labels_page():
    return [_t(40, 760, "NORTHWIND CREDIT UNION LOAN SUMMARY", 14),
            _t(40, 660, "Borrower name"), _t(260, 660, "JOHN Q PUBLIC"),
            _t(40, 620, "1 Interest received on purchase of the"),
            _t(40, 610, "principal residence this year"), _t(260, 620, "$4,410.12"),
            _t(40, 560, "2 Insurance premiums paid for the"),
            _t(40, 550, "insured property this year"), _t(260, 560, "$880.00")]


def test_wrapped_label_is_wrapped_and_column_narrower(tmp_path, monkeypatch):
    from app.services import excel_organized as EO
    capped, _ = _sheet(tmp_path, _wrapped_label_page())
    # RUN T20 P3 (F3): a one-line text widens its column up to
    # excel_fit.ONE_LINE_CAP instead of wrapping; that is the ceiling now
    from app.services import excel_fit as XF
    assert all(d.width <= XF.ONE_LINE_CAP for d in capped.column_dimensions.values())
    # RUN T15 L8 caps every column at 40, which the joined label also reaches:
    # the D1 rule is compared under the cap it was written against (60)
    monkeypatch.setattr(EO, "MAX_COLUMN_CHARS", 60)
    ws0, v0 = _sheet(tmp_path, _wrapped_label_page(), rule=False)
    ws, v1 = _sheet(tmp_path, _wrapped_label_page())
    assert v0 == v1                                        # no value moves
    c = _find(ws, "3 Points paid")
    assert c.alignment.wrap_text
    col = c.column_letter
    # RUN T20 P3: the one-line title above widens this column for itself
    # (F3: no wrap), so the wrapped label can no longer make it narrower
    assert ws.column_dimensions[col].width <= ws0.column_dimensions[col].width
    # the column still holds the longest printed line
    assert ws.column_dimensions[col].width >= len("3 Points paid on purchase of the")
    # RUN T20 P3/P4: no fixed height is written (Excel fits a wrapped row
    # with no custom height itself); a height written must hold two lines
    h = ws.row_dimensions[c.row].height
    assert h is None or h > 15


def test_two_wrapped_labels(tmp_path):
    ws0, v0 = _sheet(tmp_path, _two_wrapped_labels_page(), rule=False)
    ws, v1 = _sheet(tmp_path, _two_wrapped_labels_page())
    assert v0 == v1 and ws0.max_column == ws.max_column
    for start in ("1 Interest received", "2 Insurance premiums"):
        assert _find(ws, start).alignment.wrap_text, start


def test_guards_one_line_and_run_on(tmp_path):
    items = [_t(40, 760, "CONTOSO PAYROLL EARNINGS NOTICE", 14),
             _t(40, 700, "Employee name"), _t(260, 700, "JOHN DOE"),
             _t(40, 650, "4 Points paid on purchase of the"),
             _t(40, 640, "principal residence this year")]
    ws, _v = _sheet(tmp_path, items)
    assert not _find(ws, "Employee name").alignment.wrap_text      # one printed line
    assert not _find(ws, "4 Points paid").alignment.wrap_text      # runs on, no neighbour


def test_marker_counts_longest_printed_line(tmp_path):
    import perception as P
    import structure_engine as S
    pdf = t7_pdf.make(tmp_path / "m.pdf", [{"items": _wrapped_label_page()}])
    with contextlib.redirect_stdout(io.StringIO()):
        lay = S.layout_document(P.read_document(pdf))
    got = {c["text"]: c.get("printed_chars") for c in lay["pages"][0]}
    assert got["3 Points paid on purchase of the principal residence this year"] == \
        len("3 Points paid on purchase of the")
    assert got["Account holder name"] is None
