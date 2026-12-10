"""RUN T6 Stage B: grid, row order, right edge (R1, R3, R4); what is dropped
(R9); two-line records and wrapped cells (R6, R7); types (R8).

Synthetic layouts only - a Portuguese account letter, a Swedish card
statement, a Dutch loan schedule, an English address block.
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tests.harness import bootstrap as bs  # noqa: E402

bs.bootstrap()

import organized_layout as OL  # noqa: E402
import perception as P        # noqa: E402
import structure_engine as S  # noqa: E402
import structure_geometry as G  # noqa: E402
from tests import t1_pdf      # noqa: E402


def _t(x, y, text, size=8, **kw):
    return {"x": x, "y": y, "text": text, "size": size, **kw}


def _r(x_right, y, text, size=8):
    return {"x": x_right - 0.556 * size * len(text), "y": y, "text": text, "size": size}


def _grid(lay, p=0):
    out = {}
    for c in lay["pages"][p]:
        out[(c["row"], c["col"])] = c
    return out


def _find(g, text):
    return next(k for k, c in g.items() if str(c["text"]) == text)


def _letter():
    """Title left, a field block on the right half, a 4-column table."""
    it = [_t(36, 750, "Banco Exemplo", 15), _r(560, 752, "Extrato"),
          _r(560, 741, "01/03/2031 - 31/03/2031"),
          _t(36, 733, "Conta 9081726354 · Agencia 0042"),
          _r(560, 722, "Rua Nova 10")]
    it += [_t(40, 700, "Data"), _t(140, 700, "Descricao"), _r(420, 700, "Valor"),
           _r(560, 700, "Saldo")]
    for k in range(3):
        y = 688 - 12 * k
        it += [_t(40, y, f"0{k + 2}/03/2031"), _t(140, y, f"Compra {k}"),
               _r(420, y, f"{k + 1}0.00"), _r(560, y, f"{900 - 10 * k}.00")]
    return it


def test_right_block_ends_on_the_last_column_and_shares_rows(tmp_path):
    lay = S.layout_document(P.read_document(t1_pdf.make(tmp_path / "l.pdf", [_letter()])))
    g = _grid(lay)
    width = max(c for _r_, c in g) + 1
    assert width == 4                                   # the widest table
    r_title, c_title = _find(g, "Banco Exemplo")
    r_ext, c_ext = _find(g, "Extrato")
    # RUN T7 (owner, the one-row rule): ONE label with its value(s) printed
    # under it is one row - label, start, end - ending on the last column,
    # level with the title (was: the label alone on the last column and the
    # period on the row below it)
    assert c_title == 0 and c_ext == width - 3 and r_ext == r_title     # R1, R4
    # R3: the period is two cells, start and end, ending on the last column
    starts = [k for k, c in g.items() if hasattr(c["value"], "year") and c["value"].day == 1
              and c["value"].month == 3 and k[1] >= 2]
    ends = [k for k, c in g.items() if hasattr(c["value"], "year") and c["value"].day == 31]
    assert starts and ends and ends[0] == (starts[0][0], width - 1) \
        and starts[0][1] == width - 2
    # the address line on the right ends on the last column
    assert _find(g, "Rua Nova 10")[1] == width - 1
    assert not any("not placed" in f for f in lay["flags"]), lay["flags"]


def test_two_line_records_stay_two_rows_in_one_block(tmp_path):
    """R6: description + signed amount over date + balance, each record set
    apart by white space: one block, no empty rows.
    RUN T15 L9 (owner) REVERSES the T6 "two rows, no invented heading" part:
    each record is ONE row under a header row the page does not print
    (Date, Description, Amount, Balance), and the Layout check flags say
    the header was added."""
    it, y = [], 740
    recs = [("Kortkop - Kafe Norr", "-42.50", "03 Feb 2031", "1957.50"),
            ("Insattning lon", "+21000.00", "05 Feb 2031", "22957.50"),
            ("Kortkop - Bokhandeln", "-199.00", "07 Feb 2031", "22758.50"),
            ("Overforing sparkonto", "-5000.00", "10 Feb 2031", "17758.50")]
    for d, a, dt, b in recs:
        it += [_t(47, y, d, 8.2), _r(550, y, a, 8.2)]
        it += [_t(47, y - 10, dt, 6.8), _r(550, y - 10, b, 6.8)]
        y -= 32
    lay = S.layout_document(P.read_document(t1_pdf.make(tmp_path / "s.pdf", [it])))
    rows = {}
    for c in lay["pages"][0]:
        rows.setdefault(c["row"], {})[c["col"]] = c
    assert len(rows) == 5 and max(rows) - min(rows) == 4          # no empty rows
    assert all(set(v) == {0, 1, 2, 3} for v in rows.values())     # four columns
    head = rows[min(rows)]
    assert [head[k]["value"] for k in range(4)] == ["Date", "Description", "Amount", "Balance"]
    assert any("header row added" in f for f in lay["flags"])     # said, not silent
    first = rows[min(rows) + 1]
    assert hasattr(first[0]["value"], "year") and first[0]["value"].day == 3
    assert first[2]["value"] == -42.5 and first[3]["value"] == 1957.5


def test_two_line_heading_over_two_line_records(tmp_path):
    """R6: each heading line its own row, each record line's values under
    the heading printed on its line."""
    it = [_t(40, 740, "Boekdatum"), _r(250, 740, "Bedrag"), _r(350, 740, "Aflossing"),
          _r(450, 740, "Kosten"),
          _t(40, 730, "Valutadatum"), _r(250, 730, "Totaal"), _r(350, 730, "Rente"),
          _r(450, 730, "Boete")]
    it += [_t(40, 716, "12/04/2031"), _r(250, 716, "300.00"), _r(350, 716, "250.00"),
           _r(450, 716, "0.00"),
           _t(40, 706, "13/04/2031"), _r(350, 706, "50.00"), _r(450, 706, "0.00")]
    lay = S.layout_document(P.read_document(t1_pdf.make(tmp_path / "d.pdf", [it])))
    g = _grid(lay)
    r_a, c_a = _find(g, "Aflossing")
    r_i, c_i = _find(g, "Rente")
    assert c_a == c_i and r_i == r_a + 1
    r250 = next(k for k, c in g.items() if c["value"] == 250.0)
    r50 = next(k for k, c in g.items() if c["value"] == 50.0)
    assert r250[1] == c_a and r50[1] == c_i and r50[0] == r250[0] + 1


def test_a_wrapped_line_is_one_cell(tmp_path):
    """R7: one word wrapped onto the next line of a left-aligned block."""
    it = [_t(124, 740, "Northern Coastal Institute", 10), _t(124, 729, "Bursar Office", 10),
          _t(124, 718, "7 Northern Coastal", 10), _t(124, 707, "Institute", 10),
          _t(124, 696, "Harborview, ME 04011", 10)]
    lay = S.layout_document(P.read_document(t1_pdf.make(tmp_path / "w.pdf", [it])))
    texts = [str(c["text"]) for c in lay["pages"][0]]
    assert "7 Northern Coastal Institute" in texts and "Institute" not in texts


def test_a_large_angled_word_is_a_watermark(tmp_path):
    it = [_t(40, 740, "Saldo"), _r(300, 740, "12.00"),
          _t(200, 300, "VOORBEELD", 48, angle=24, gray=0.5)]
    lay = S.layout_document(P.read_document(t1_pdf.make(tmp_path / "m.pdf", [it])))
    assert "VOORBEELD" not in [str(c["text"]) for c in lay["pages"][0]]
    assert any(e["text"] == "VOORBEELD" and "watermark" in e["reason"] for e in lay["excluded"])


def test_a_plan_that_leaves_out_a_kept_line_is_not_used(tmp_path):
    """R9: a model plan that calls an identity line 'page header' (on a
    one-page document) is overruled by the geometry, which keeps it."""
    doc = P.read_document(t1_pdf.make(tmp_path / "p.pdf", [_letter()]))
    page = doc["pages"][0]
    plan = copy.deepcopy(G.fallback_plan(page))
    plan["source"] = "model"
    ident = next(ln["id"] for ln in page["lines"] if ln["text"].startswith("Conta"))
    for r in plan["regions"]:
        r["line_ids"] = [i for i in r["line_ids"] if i != ident]
    plan["regions"] = [r for r in plan["regions"] if r["line_ids"]]
    plan.setdefault("ignored", []).append({"line_id": ident, "reason": "page header"})
    lay = S.layout_document(doc, plans={1: plan})
    assert lay["plan_source"][1] == S.REASON_PLAN_DISAGREES
    assert "Conta" in [str(c["text"]) for c in lay["pages"][0]]


def test_types():
    assert OL.typed(".00") == (0.0, "#,###.00")    # RUN T20 P5: shown `.00`, as printed
    assert OL.typed("8", label="Number of Checks")[0] == 8
    assert OL.typed("8", label="No. of Items")[0] == 8
    assert OL.typed("0042", label="Agencia")[0] == "0042"          # leading zeros: text
    assert OL.typed("1234", label="Account No")[0] == "1234"


def test_two_colour_runs_are_two_words():
    a = {"text": "h", "x0": 0, "x1": 5, "non_stroking_color": (0.0,)}
    b = {"text": "T", "x0": 5.2, "x1": 10, "non_stroking_color": (0.2, 0.2, 0.3)}
    assert P._two_runs(a, b, 0.2, 0.0)
    c = dict(b, non_stroking_color=(0.0,))
    assert not P._two_runs(a, c, 0.2, 0.0)                         # same colour
    d = dict(b, text="t")
    assert not P._two_runs(a, d, 0.2, 0.0)                         # no capital
