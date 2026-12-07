"""RUN T6 Stage A step 2: glued cells.

1. A `Label:` line inside a table whose value is printed in pieces with a
   column gap between them is one cell per piece, in the column of each
   piece - two figures are never read as one number.
2. A numeric cell equals one printed figure (the hard check).
3. R2: a label and its figure printed in one piece with no colon are two
   cells; a line of pairs joined by a separator mark is one pair per two
   cells; shapes that are names, addresses or counts-first stay whole.

Synthetic layouts only (a Dutch interest table, a Spanish account strip, an
English summary strip).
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


def _t(x, y, text, size=9):
    return {"x": x, "y": y, "text": text, "size": size}


def _r(x_right, y, text, size=9):
    return {"x": x_right - 0.556 * size * len(text), "y": y, "text": text, "size": size}


def _rows(lay):
    rows = {}
    for i, pg in enumerate(lay["pages"]):
        for c in pg:
            rows.setdefault((i, c["row"]), {})[c["col"]] = c
    return [dict(sorted(v.items())) for _k, v in sorted(rows.items())]


def test_total_line_pieces_stay_in_their_columns(tmp_path):
    items = [_t(40, 740, "Datum"), _t(140, 740, "Rente"), _r(330, 740, "Dagen"),
             _r(450, 740, "Saldo"), _r(560, 740, "Bedrag")]
    y = 740
    for d, dg, sal, amt in (("01/03/2025", "12", "640.10", "3.21"),
                            ("13/03/2025", "19", "702.55", "5.80")):
        y -= 14
        items += [_t(40, y, d), _t(140, y, "7.5000%"), _r(330, y, dg), _r(450, y, sal),
                  _r(560, y, amt)]
    y -= 14
    items += [_t(140, y, "Totaal:"), _r(330, y, "31"), _r(560, y, "9.01")]
    lay = S.layout_document(P.read_document(t1_pdf.make(tmp_path / "nl.pdf", [items])))
    tot = next(r for r in _rows(lay) if any(str(c["text"]) == "Totaal:" for c in r.values()))
    vals = {c["col"]: c["value"] for c in tot.values()}
    heads = {str(c["text"]): c["col"] for r in _rows(lay) for c in r.values()
             if c.get("role") == "header"}
    assert vals[heads["Dagen"]] == 31 and abs(vals[heads["Bedrag"]] - 9.01) < 1e-9, vals
    assert 319.01 not in vals.values() and 3109.01 not in vals.values()


def test_two_figures_never_one_number():
    assert S._two_figures("31 14.09")
    assert S._two_figures("12 4,500.00")
    assert not S._two_figures("1 234,56")          # thousands grouped by a space
    assert not S._two_figures("$6")
    c = S._cell(0, 0, [{"id": "w1", "text": "31"}, {"id": "w2", "text": "14.09"}], 9, "mdy")
    assert c["value"] == "31 14.09" and c.get("glued")


def _strip(tmp_path, lines):
    items = []
    y = 740
    for pieces in lines:
        y -= 20
        for x, txt in pieces:
            items.append(_t(x, y, txt))
    lay = S.layout_document(P.read_document(t1_pdf.make(tmp_path / "s.pdf", [items])))
    return [[(c["value"] if not isinstance(c["value"], str) else str(c["text"]))
             for c in r.values()] for r in _rows(lay)], lay


def test_label_and_figure_are_two_cells(tmp_path):
    rows, lay = _strip(tmp_path, [
        [(40, "Saldo inicial 2.905,40"), (240, "Saldo final 3.118,72"), (440, "9 movimientos")],
        [(40, "Cuenta 55019387 · Oficina 0049-1500")],
    ])
    flat = [v for r in rows for v in r]
    assert "Saldo inicial" in flat and "Saldo final" in flat
    assert "9 movimientos" in flat                       # the count comes first: one cell
    assert ["Cuenta", "55019387", "Oficina", "0049-1500"] in [[str(v) for v in r] for r in rows]
    assert not any("not placed" in f for f in lay["flags"]), lay["flags"]


def test_counts_dates_and_long_numbers_split(tmp_path):
    rows, _lay = _strip(tmp_path, [
        [(40, "Number of Deposits 12")],
        [(40, "Your Transfer Is Scheduled For 03/14/2027")],
        [(40, "Member Reference 90817263")],
    ])
    assert rows[0][0] == "Number of Deposits" and str(rows[0][1]) == "12"
    assert rows[1][0] == "Your Transfer Is Scheduled For" and hasattr(rows[1][1], "year")
    assert [str(v) for v in rows[2]] == ["Member Reference", "90817263"]


def test_names_addresses_and_codes_stay_whole(tmp_path):
    rows, _lay = _strip(tmp_path, [
        [(40, "Box 14")], [(40, "Schedule 2025")], [(40, "PO Box 44120")],
        [(40, "Springfield, IL 62704")], [(40, "Rate 4.250%")], [(40, "EUR 1,200.00")],
        [(40, "Unit 7 of 12")],
    ])
    flat = [str(v) for r in rows for v in r]
    for whole in ("Box 14", "Schedule 2025", "PO Box 44120", "Springfield, IL 62704",
                  "Rate 4.250%", "Unit 7 of 12"):
        assert whole in flat, (whole, rows)
    assert "1200.0" in flat          # RUN T16: money with a currency code is a number
