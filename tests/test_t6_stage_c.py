"""RUN T6 Stage C: flags and checks.

- every value the Legend counts is a marked cell of the organized sheet (or
  named on the Legend); the counts agree or the export fails;
- a table heading reprinted on a continuation page is not "printed words
  not placed";
- a column sum runs only down a headed table column;
- a value with an unreadable character printed before it is flagged;
- a sheet with layout findings never says "Nothing needs review".
Synthetic layouts only.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tests.harness import bootstrap as bs  # noqa: E402

bs.bootstrap()

import perception as P        # noqa: E402
import pytest                 # noqa: E402
import structure_engine as S  # noqa: E402
from tests import t1_pdf      # noqa: E402


def _t(x, y, text, size=9):
    return {"x": x, "y": y, "text": text, "size": size}


def _r(x_right, y, text, size=9):
    return {"x": x_right - 0.556 * size * len(text), "y": y, "text": text, "size": size}


class _Doc:
    def __init__(self, ed, name="doc.pdf"):
        self._ed, self.filename, self.original_filename = ed, name, name
        self.perception_json, self.s3_key = None, None

    def get_extracted_data(self):
        return self._ed


def _ledger(heads=("Fecha", "Concepto", "Importe")):
    pages = []
    for p in range(2):
        it = [_t(40, 740, heads[0]), _t(140, 740, heads[1]), _r(420, 740, heads[2])]
        for k in range(4):
            y = 724 - 14 * k
            it += [_t(40, y, f"0{k + 1}/0{p + 1}/2031"), _t(140, y, f"Cuota {p}{k}"),
                   _r(420, y, f"{p + 1}{k}.50")]
        pages.append(it)
    return pages


def _export(tmp_path, ed):
    import openpyxl  # noqa: F401
    from app.services.excel_organized import structure_result
    from app.services.excel_cells import _add_review_legend
    pdf = t1_pdf.make(tmp_path / "x.pdf", _ledger())
    doc = _Doc(ed)
    wb, n, _missed = structure_result([("x.pdf", doc, pdf)])
    assert n == 1
    _add_review_legend(wb, [doc])
    return wb


def _ed(values):
    rows = [{"Importe": v, "_confidence": "low", "_page": 1,
             "_ungrounded": ["Importe"]} for v in values]
    return {"extraction_method": "slot_directed", "extracted_fields": {},
            "extracted_data": {}, "table_rows": rows,
            "validation": {"flagged_fields": []}}


def test_every_counted_value_is_a_marked_cell(tmp_path):
    wb = _export(tmp_path, _ed(["10.50", "11.50"]))
    ws = wb[wb.sheetnames[0]]
    marked = [c for row in ws.iter_rows() for c in row
              if c.comment is not None and c.fill is not None and c.fill.fgColor.rgb
              not in (None, "00000000")]
    legend = [c.value for row in wb["Legend"].iter_rows() for c in row if c.value]
    head = next(v for v in legend if "need" in str(v))
    n = int(str(head).split()[0])
    assert n == 2 and len(marked) == 2, (head, [(c.coordinate, c.value) for c in marked])
    assert {c.value for c in marked} == {10.5, 11.5}


def test_a_counted_value_no_cell_shows_is_said(tmp_path):
    wb = _export(tmp_path, _ed(["10.50", "999.99"]))
    legend = [[c.value for c in row] for row in wb["Legend"].iter_rows()]
    flat = [str(v) for r in legend for v in r if v is not None]
    # RUN T18, the owner: the Legend counts what its sheet shows, and says once what it does not
    assert any(v.startswith("1 more value of Download Excel needs review") for v in flat)
    assert any(v.startswith("1 value needs review") for v in flat)


def test_counts_that_disagree_fail_the_export(tmp_path):
    from app.services.excel_organized import structure_result
    from app.services.excel_cells import _add_review_legend
    pdf = t1_pdf.make(tmp_path / "x.pdf", _ledger())
    doc = _Doc(_ed(["10.50"]))
    wb, _n, _m = structure_result([("x.pdf", doc, pdf)])
    wb._organized_marks[id(doc)]["marked"] = 0          # a writer that lost a mark
    with pytest.raises(RuntimeError):
        _add_review_legend(wb, [doc])


def test_reprinted_heading_is_not_unplaced(tmp_path):
    lay = S.layout_document(P.read_document(t1_pdf.make(tmp_path / "r.pdf", _ledger())))
    assert not any("not placed" in f for f in lay["flags"]), lay["flags"]
    assert any("printed again on a continuation page" in e["reason"] for e in lay["excluded"])


def test_column_sum_only_down_a_headed_column():
    region = {"_rows": [{0: [{"text": "Saldo medio"}], 1: [{"text": "5,000.00"}]},
                        {0: [{"text": "Interes"}], 1: [{"text": "8.15"}]},
                        {0: [{"text": "Dias"}], 1: [{"text": "33"}]},
                        {0: [{"text": "Total comision"}], 1: [{"text": "6.00"}]}],
              "_n": 2, "_labels": ["", ""]}
    assert not any("does not match" in f for f in S.arithmetic({"page": 1}, region))
    region["_labels"] = ["Concepto", "Importe"]
    assert any("does not match" in f for f in S.arithmetic({"page": 1}, region))


def test_a_value_after_an_unreadable_character_is_flagged():
    words = [{"text": "12", "x0": 529.2, "x1": 550.3, "top": 709, "bottom": 720, "rotation": 0}]
    chars = [{"text": "�", "x0": 525.8, "x1": 528.9, "top": 702, "bottom": 716, "size": 11}]
    P._tag_lost_glyphs(chars, words)
    assert words[0].get("lost_glyph")
    far = [{"text": "12", "x0": 600, "x1": 620, "top": 709, "bottom": 720, "rotation": 0}]
    P._tag_lost_glyphs(chars, far)
    assert not far[0].get("lost_glyph")


def test_layout_findings_never_say_nothing_needs_review(tmp_path):
    from app.services.excel_organized import structure_result
    from app.services.excel_cells import _add_review_legend
    pdf = t1_pdf.make(tmp_path / "x.pdf", _ledger())
    doc = _Doc({"extraction_method": "slot_directed", "extracted_fields": {},
                "extracted_data": {}, "validation": {}})
    wb, _n, _m = structure_result([("x.pdf", doc, pdf)])
    wb._organized_marks[id(doc)]["layout"] = 1           # e.g. one glued cell
    _add_review_legend(wb, [doc])
    flat = [str(c.value) for row in wb["Legend"].iter_rows() for c in row if c.value]
    assert not any("Nothing needs review" in v for v in flat)
