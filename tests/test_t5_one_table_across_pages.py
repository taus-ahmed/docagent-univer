"""RUN T5 item 2: one table across pages uses one column set, taken from
where its header is printed.

Synthetic layouts (none a vendor list): a Spanish three-page statement whose
references are wider than their column; a German four-column ledger whose
model plan on a later page gives its own shifted columns and does not mark
the reprinted header; a record whose description ends with a colon; a total
caption printed under the date column; and an amount wider than its column
(never moved).
"""
from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tests.harness import bootstrap as bs  # noqa: E402

bs.bootstrap()

import perception as P        # noqa: E402
import structure_engine as S  # noqa: E402
from tests import t1_pdf      # noqa: E402


def _t(x, y, text, size=9):
    return {"x": x, "y": y, "text": text, "size": size}


def _r(x_right, y, text, size=9):
    return {"x": x_right - 0.556 * size * len(text), "y": y, "text": text, "size": size}


def _cells(lay):
    return [dict(c, _p=i) for i, pg in enumerate(lay["pages"]) for c in pg]


def _header_cols(cells):
    return {str(c["text"]): c["col"] for c in cells if c.get("role") == "header"}


def _rows(cells):
    out = {}
    for c in cells:
        out.setdefault((c["_p"], c["row"]), []).append(c)
    return out


def _statement(pages=3, per=6):
    """Referencia | Orden | Fecha | Concepto | Importe | Saldo, the heading
    on every page. Orden is a sparse right-aligned column; on the rows
    without one, the reference is wider than its column and runs under the
    Orden heading."""
    out = []
    bal = 100.0
    for p in range(pages):
        it = [_t(40, 760, "Banco del Puerto", 14),
              _t(40, 730, "Referencia"), _t(130, 730, "Orden"), _t(200, 730, "Fecha"),
              _t(270, 730, "Concepto"), _t(400, 730, "Importe"), _t(480, 730, "Saldo")]
        y = 730
        for r in range(per):
            y -= 15
            amt = 5.0 + r + p
            bal += amt
            if p > 0 and r % 3 == 0:
                # wider than any reference on page 1, whose columns the later
                # pages keep: it runs past page 1's column boundary
                it.append(_t(40, y, f"5{p}{r}2025061512345"))
            else:
                ref = ["7", "48", "913", "2604", "55", "6"][r] + str(p)
                it += [_t(40, y, ref), _r(185, y, f"77{p}{r}1088")]
            it += [_t(200, y, f"{r + 1:02d}/0{p + 1}/2025"),
                   _t(270, y, f"Pago {p}{r}"), _r(440, y, f"{amt:.2f}"), _r(520, y, f"{bal:.2f}")]
        it.append(_t(40, 40, f"Página {p + 1}", 7))
        out.append(it)
    return out


def test_wide_reference_keeps_its_column_on_every_page(tmp_path):
    lay = S.layout_document(P.read_document(t1_pdf.make(tmp_path / "es.pdf", _statement())))
    cells = _cells(lay)
    hc = _header_cols(cells)
    import re
    recs = [v for v in _rows(cells).values()
            if any(re.fullmatch(r"\d\d/\d\d/\d{4}", str(c["text"])) for c in v)]
    assert len(recs) == 18                                  # every row, every page
    for v in recs:
        cols = {c["col"]: str(c["text"]) for c in v}
        assert cols.get(hc["Referencia"], "")[:1].isdigit(), cols
        assert cols.get(hc["Concepto"], "").startswith("Pago"), cols
        # nothing glued: the reference alone in its cell
        assert len(cols[hc["Referencia"]].split()) == 1, cols
        if hc["Orden"] in cols:
            assert cols[hc["Orden"]].startswith("77"), cols
    assert sum(1 for c in cells if c.get("role") == "header" and c["text"] == "Fecha") == 1


def test_model_plan_with_shifted_columns_on_a_later_page_uses_page_one_columns(tmp_path):
    pages = []
    for p in range(3):
        it = [_t(40, 760, "Lagerbuch Nord", 14),
              _t(40, 730, "Beleg"), _t(140, 730, "Datum"), _t(260, 730, "Artikel"),
              _t(470, 730, "Menge")]
        y = 730
        for r in range(5):
            y -= 15
            it += [_t(40, y, f"B-{p}{r}"), _t(140, y, f"0{r + 1}.0{p + 1}.2024"),
                   _t(260, y, f"Schraube M{r + 3}"), _r(500, y, f"{r + 2},00")]
        pages.append(it)
    doc = P.read_document(t1_pdf.make(tmp_path / "de.pdf", pages))
    good = [{"x0": 35, "x1": 135}, {"x0": 135, "x1": 255}, {"x0": 255, "x1": 440},
            {"x0": 440, "x1": 510, "align": "right"}]
    plans = {}
    for page in doc["pages"]:
        lines = sorted(page["lines"], key=lambda ln: ln["top"])
        title, head, body = lines[0], lines[1], lines[2:]
        if page["page"] < 3:
            regions = [{"id": "r1", "kind": "title", "line_ids": [title["id"]]},
                       {"id": "r2", "kind": "table", "line_ids": [head["id"]] + [b["id"] for b in body],
                        "header_line_ids": [head["id"]], "columns": good}]
            named = [130 + 5, 255, 440]
        else:
            # the plan neither marks the reprinted header nor keeps the columns
            shifted = [{"x0": 35, "x1": 200}, {"x0": 200, "x1": 360}, {"x0": 360, "x1": 510}]
            regions = [{"id": "r1", "kind": "title", "line_ids": [title["id"]]},
                       {"id": "r3", "kind": "kv", "line_ids": [head["id"]]},
                       {"id": "r2", "kind": "table", "line_ids": [b["id"] for b in body],
                        "header_line_ids": [], "columns": shifted, "continued": False}]
            named = [200, 360]
        plans[page["page"]] = {"version": 1, "page": page["page"], "regions": regions,
                               "ignored": [], "contradictions": [
                                   {"region": "r2", "x": x, "why": "stub"} for x in named]}
    lay = S.layout_document(doc, plans=plans)
    assert set(lay["plan_source"].values()) == {"model"}
    cells = _cells(lay)
    hc = _header_cols(cells)
    last = [c for c in cells if c["_p"] == 2 and c.get("role") == "value"]
    assert last, "page 3 rows placed"
    for c in last:
        t = str(c["text"])
        if t.startswith("B-"):
            assert c["col"] == hc["Beleg"]
        elif t.startswith("Schraube"):
            assert c["col"] == hc["Artikel"]
        elif isinstance(c.get("value"), (dt.date, dt.datetime)):
            assert c["col"] == hc["Datum"]
    assert sum(1 for c in cells if c.get("role") == "header" and c["text"] == "Artikel") == 1


def test_record_ending_in_a_colon_is_placed_word_by_word(tmp_path):
    it = [_t(40, 730, "Ref"), _t(110, 730, "Date"), _t(200, 730, "Amount"), _t(300, 730, "Memo")]
    y = 730
    for r in range(5):
        y -= 15
        memo = "Note:" if r == 2 else "ok"
        it += [_t(40, y, f"Q{r}9"), _t(110, y, f"0{r + 1}/02/2031"), _r(250, y, f"{r + 1}.10"),
               _t(300, y, memo)]
    lay = S.layout_document(P.read_document(t1_pdf.make(tmp_path / "c.pdf", [it])))
    cells = _cells(lay)
    hc = _header_cols(cells)
    row = next(v for v in _rows(cells).values() if any(str(c["text"]) == "Q29" for c in v))
    by = {c["col"]: c for c in row}
    assert str(by[hc["Ref"]]["text"]) == "Q29"
    assert str(by[hc["Memo"]]["text"]) == "Note:"
    assert isinstance(by[hc["Amount"]]["value"], float)


def test_total_caption_under_the_date_column_moves_left_amounts_never(tmp_path):
    it = [_t(40, 730, "No"), _t(120, 730, "Dated"), _t(260, 730, "Item"), _t(430, 730, "Net")]
    y = 730
    for r in range(6):
        y -= 15
        it += [_t(40, y, f"{700 + r}"), _t(120, y, f"1{r}/03/2029"), _t(260, y, f"Part {r}"),
               _r(470, y, f"{10 * (r + 1)}.00")]
    y -= 20
    it += [_t(120, y, "6 ITEMS"), _r(470, y, "210.00")]
    lay = S.layout_document(P.read_document(t1_pdf.make(tmp_path / "t.pdf", [it])))
    cells = _cells(lay)
    hc = _header_cols(cells)
    dated = [c for c in cells if c["col"] == hc["Dated"] and c.get("role") == "value"]
    assert len(dated) == 6 and all(str(c["text"]).endswith("/03/2029") for c in dated)
    cap = next(c for c in cells if str(c["text"]) == "6 ITEMS")
    assert cap["col"] == hc["No"]
    tot = next(c for c in cells if str(c["text"]) == "210.00")
    assert tot["col"] == hc["Net"]


def test_an_amount_wider_than_its_column_is_not_anchored_left(tmp_path):
    from structure_geometry import anchored_column
    cols = [{"x0": 0, "x1": 100, "align": "left"}, {"x0": 100, "x1": 160, "align": "right"}]
    amount = {"text": "1,234,567.89", "x0": 90, "x1": 158}
    ident = {"text": "XK000012345678", "x0": 90, "x1": 158}
    assert anchored_column(amount, 1, cols, set()) == 1
    assert anchored_column(ident, 1, cols, set()) == 0
    assert anchored_column(ident, 1, cols, {0}) == 1         # column taken: no move
