"""RUN T5 item 3: sub-lines belong to the record above.

Synthetic layouts (none a vendor list): a French grouped payment register
over three pages with a `Label: value` sub-line under every record (one at
the top of page 2, a group heading at the foot of page 2 whose records open
page 3, subtotals and a closing total); the same register through a
stubbed model plan; a Spanish table whose `Nota:` lines are in a smaller
size and whose `Total:` line is set apart (neither is a sub-line); and a
form whose values wrap onto the next line.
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
import structure_geometry as G  # noqa: E402
from tests import t1_pdf      # noqa: E402

SIZE = 8


def _t(x, y, text, size=SIZE):
    return {"x": x, "y": y, "text": text, "size": size}


def _r(x_right, y, text, size=SIZE):
    return {"x": x_right - 0.556 * size * len(text), "y": y, "text": text, "size": size}


def _register():
    """Pages of (group line, records each with an `Échéance:` sub-line,
    subtotal). Page 1 ends on a record whose sub-line opens page 2; page 2
    ends on a group line whose records open page 3; page 3 closes with a
    count-and-total line."""
    head = [_t(40, 740, "Pièce"), _t(120, 740, "Date"), _t(200, 740, "Libellé"),
            _r(420, 740, "Montant")]
    groups = [("4410", "ATELIER DU PORT", 3), ("4411", "BOULANGERIE CENTRALE", 2),
              ("4412", "CAVE SAINT JEAN", 2), ("4413", "DROGUERIE MODERNE", 2)]
    pages, items, y = [], list(head), 740
    expected = {}
    page_no = 0

    def new_page():
        nonlocal items, y, page_no
        pages.append(items)
        page_no += 1
        items, y = list(head), 740

    for gi, (gid, name, nrec) in enumerate(groups):
        if gi == 3:                       # page 2 ends on this group's heading
            y -= 22
            items += [_t(48, y, gid), _t(80, y, name)]
            new_page()
        else:
            y -= 22
            items += [_t(48, y, gid), _t(80, y, name)]
        tot = 0.0
        for r in range(nrec):
            y -= 14
            amt = 10.0 * (gi + 1) + r
            tot += amt
            items += [_t(40, y, f"P{gi}{r}"), _t(120, y, f"1{r}/0{gi + 1}/2024"),
                      _t(200, y, f"Facture {gi}{r}"), _r(420, y, f"{amt:.2f}")]
            if gi == 0 and r == nrec - 1:
                new_page()                # the sub-line opens the next page
                y = 748
                items.append(_t(48, y - 14, f"Échéance: 2{gi}/0{gi + 1}/2024"))
                y -= 14
            else:
                y -= 7
                items.append(_t(48, y, f"Échéance: 2{gi}/0{gi + 1}/2024"))
        expected[name] = round(tot, 2)
        if nrec > 1:
            y -= 9
            items.append(_r(420, y, f"{tot:.2f}"))
    y -= 20
    items += [_t(120, y, "9 PIÈCES"), _r(420, y, f"{sum(expected.values()):.2f}")]
    pages.append(items)
    return pages, expected


def _check_register(lay, expected):
    cells = [dict(c, _p=i) for i, pg in enumerate(lay["pages"]) for c in pg]
    heads = {str(c["text"]): c["col"] for c in cells if c.get("role") == "header"}
    assert "Échéance" in heads, heads
    sub_col = heads["Échéance"]
    rows = {}
    for c in cells:
        rows.setdefault((c["_p"], c["row"]), []).append(c)
    records = [v for v in rows.values() if any(str(c["text"]).startswith("Facture") for c in v)]
    assert len(records) == 9
    # every record has its sub-line value, in the one sub-line column, typed
    for v in records:
        sub = [c for c in v if c["col"] == sub_col]
        assert len(sub) == 1 and not isinstance(sub[0]["value"], str), v
    # no row begins with the sub-line label, no orphan sub-line value
    assert not any("Échéance" in str(c["text"]) for c in cells if c.get("role") != "header")
    assert all(c in [x for v in records for x in v] for c in cells
               if c["col"] == sub_col and c.get("role") == "value")
    # group id and name on every record; no group row without values
    for v in records:
        assert {0, 1} <= {c["col"] for c in v if c.get("role") == "group"}
    # RUN T7 (owner): a group heading printed at the FOOT of a page is placed
    # where it is printed - the only group row without values is the last
    # row of its page (was: no group row without values at all)
    last_row = {}
    for (pg, r) in rows:
        last_row[pg] = max(last_row.get(pg, -1), r)
    for (pg, r), v in rows.items():
        if any(c.get("role") == "group" for c in v) and r != last_row[pg]:
            assert any(c.get("role") == "value" for c in v), v
    # subtotals equal their records; the closing total belongs to no group
    net = heads["Montant"]
    by = {}
    for v in rows.values():
        g = next((str(c["text"]) for c in v if c.get("role") == "group" and c["col"] == 1), None)
        amt = next((c["value"] for c in v if c["col"] == net and c.get("role") == "value"), None)
        if amt is None:
            continue
        if any(str(c["text"]).startswith("Facture") for c in v):
            by.setdefault(g, {"sum": 0.0, "sub": None})["sum"] += amt
        elif g is not None:
            by.setdefault(g, {"sum": 0.0, "sub": None})["sub"] = amt
    for g, d in by.items():
        if d["sub"] is not None:
            assert abs(d["sum"] - d["sub"]) < 0.005, (g, d)
        assert abs(d["sum"] - expected[g]) < 0.005, (g, d)
    total = next(v for v in rows.values() if any(str(c["text"]) == "9 PIÈCES" for c in v))
    assert not any(c.get("role") == "group" for c in total)


def test_register_through_the_geometry_fallback(tmp_path):
    pages, expected = _register()
    lay = S.layout_document(P.read_document(t1_pdf.make(tmp_path / "reg.pdf", pages)))
    _check_register(lay, expected)
    assert not any("not placed" in f for f in lay["flags"]), lay["flags"]


def test_register_through_a_stubbed_model_plan(tmp_path):
    pages, expected = _register()
    doc = P.read_document(t1_pdf.make(tmp_path / "reg.pdf", pages))
    plans = {}
    for page in doc["pages"]:
        lines = sorted(page["lines"], key=lambda ln: ln["top"])
        head, body = lines[0], lines[1:]
        groups = [ln["id"] for ln in body
                  if G._group_header(G.features(page, ln), G._words_of(page, ln))]
        cols = [{"x0": 35, "x1": 115}, {"x0": 115, "x1": 195}, {"x0": 195, "x1": 340},
                {"x0": 340, "x1": 425, "align": "right"}]
        plans[page["page"]] = {"version": 1, "page": page["page"], "regions": [
            {"id": "r1", "kind": "table", "line_ids": [ln["id"] for ln in lines],
             "header_line_ids": [head["id"]], "columns": cols,
             "group_header_line_ids": groups}], "ignored": [],
            "contradictions": [{"region": "r1", "x": x, "why": "stub"} for x in (115, 195, 340)]}
    lay = S.layout_document(doc, plans=plans)
    assert set(lay["plan_source"].values()) == {"model"}
    _check_register(lay, expected)


def test_smaller_note_and_a_set_apart_total_are_not_sub_lines(tmp_path):
    it = [_t(40, 740, "Fecha", 10), _t(140, 740, "Concepto", 10), _r(420, 740, "Importe", 10)]
    y = 740
    for r in range(4):
        y -= 18
        it += [_t(40, y, f"0{r + 1}/05/2026", 10), _t(140, y, f"Cuota {r}", 10),
               _r(420, y, f"{r + 1}0.00", 10)]
        y -= 8
        it.append(_t(48, y, f"Nota: pagado {r}", 6))
    y -= 30
    it += [_t(140, y, "Total:", 10), _r(420, y, "100.00", 10)]
    lay = S.layout_document(P.read_document(t1_pdf.make(tmp_path / "es.pdf", [it])))
    heads = [str(c["text"]) for pg in lay["pages"] for c in pg if c.get("role") == "header"]
    assert "Nota" not in heads and "Total" not in heads
    texts = [str(c["text"]) for pg in lay["pages"] for c in pg]
    assert "100.00" in texts                       # the total is kept, on its own row


def test_wrapped_form_values_join_their_cell(tmp_path):
    it = [_t(40, 740, "Job Title:", 11), _t(160, 740, "Senior Data", 11),
          _t(320, 740, "Anschrift:", 11), _t(420, 740, "Hauptstr. 5", 11),
          _t(160, 726, "Analyst", 11), _t(420, 726, "10115 Berlin", 11),
          _t(40, 700, "Start:", 11), _t(160, 700, "01/04/2025", 11)]
    lay = S.layout_document(P.read_document(t1_pdf.make(tmp_path / "f.pdf", [it])))
    texts = [str(c["text"]) for pg in lay["pages"] for c in pg]
    assert "Senior Data Analyst" in texts, texts
    assert "Hauptstr. 5 10115 Berlin" in texts, texts
