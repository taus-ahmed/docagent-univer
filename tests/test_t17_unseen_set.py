"""RUN T17, phase 5: the faults the new invented test set found. Invented pages."""
from types import SimpleNamespace

from tests.harness import bootstrap as bs

bs.bootstrap()
import amounts  # noqa: E402
import answer_lines  # noqa: E402
import arithmetic_validators as A  # noqa: E402
import doc_boundaries as D  # noqa: E402
import format_rules  # noqa: E402
import slot_extractor as S  # noqa: E402
import source_inventory as SI  # noqa: E402
from tests.test_t16_layout import pdf  # noqa: E402


def sheet(path, renderer="regular"):
    from app.services.excel_organized import structure_result
    wb, _n, _m = structure_result([("x.pdf", None, path)], renderer=renderer)
    return [[v for v in r if v is not None] for r in wb[wb.sheetnames[0]].iter_rows(values_only=True)]


# ── correct values are not flagged ──────────────────────────────────────────

def test_whole_dollar_accounts_are_read():
    assert amounts.document_hint(["3,956", "2,886", "4,028", "(5,954)", "7,984"]) == "."
    assert amounts.document_hint(["3,956", "2,886", "4,028"]) is None             # too few to say
    assert amounts.document_hint(["1.234", "2.345", "3.456", "4.567", "5.678"]) is None


def test_a_credit_note_prints_minus_amounts():
    t = {"name": "t", "columns": [{"key": k, "header": k} for k in ("Qty", "Unit price", "Amount")]}
    row = lambda a: SimpleNamespace(tables=[t], incomplete=(), rows={"t": [{"Qty": "10", "Unit price": "74.46", "Amount": a}]})
    assert A.line_product(row("(744.60)")) == []
    assert A.line_product(row("(744.06)"))


def test_a_running_head_is_not_a_new_document():
    rows = "\n".join(f"M{i} Ann Other 4 High Street" for i in range(9))
    first = "RPT-22\nMember Directory\nSome Company\nMember Name Street Town\n" + rows
    report = {}
    assert D.find_starts([first, "RPT-22\nMember Name Street Town\n" + rows], report=report)[0] == [0]
    assert not report["uncertain"]
    report = {}                                     # the title printed again: still said
    D.find_starts([first, first], report=report)
    assert report["uncertain"]


def test_numbers_printed_in_pieces_ground():
    line = "M300 Ann Other Westerby, IL 60188 0320 9645"
    assert S.verify_span("0320 9645", line, 1, [line])[0]
    assert not S.verify_span("0320 9646", line, 1, [line])[0]
    line = "Courier fee 20 239,62 4.792,40"
    assert S.verify_span("239,62", line, 1, [line], siblings=["Courier fee", "20"])[0]
    assert not S.verify_span("239,62", line, 1, [line])[0]          # `20 239,62` may be one number


def test_a_value_right_after_its_own_label_grounds():
    ln = [{"text": t, "x0": x, "x1": x + 5 * len(t), "top": 10, "bottom": 19, "page": 1}
          for x, t in ((40, "Sheffield"), (300, "Due:"), (325, "18/07/2025"))]
    assert S.printed_by_its_label("18/07/2025", "Due date", [ln])
    assert not S.printed_by_its_label("18/07/2025", "Invoice date", [ln])
    assert not S.printed_by_its_label("18/07/2025", "Due date", [ln, ln])


def test_a_sum_the_page_prints_is_complete():
    words = lambda s: [{"text": t, "x0": 10 * i, "x1": 10 * i + 8} for i, t in enumerate(s.split())]
    lines = [words(s) for s in ("Basic 1,645.96", "Travel 372.68", "Gross: 2,018.64", "Deductions total: 915.64")]
    slots = {"tables": [{"name": "Pay", "columns": [{"header": "Payment"}, {"header": "Amount"}]}]}
    rows = {"Pay": [{"Payment": "Basic", "Amount": "1,645.96"}, {"Payment": "Travel", "Amount": "372.68"}]}
    assert SI.row_sum_checks(slots, rows, [lines]) == []
    rows["Pay"][1]["Amount"] = "372.00"
    assert SI.row_sum_checks(slots, rows, [lines])


def test_paid_on_is_a_date():
    assert format_rules.slot_type("Paid on") == "date"
    assert format_rules.slot_type("Amount paid") == "money"


# ── the layouts ─────────────────────────────────────────────────────────────

def _grid(x, ys):
    """rules closing every cell of a table with columns at `x` and rows at `ys`"""
    return [(a, b, y) for y in ys for a, b in zip(x, x[1:])]


def test_a_ruled_list_keeps_its_rows(tmp_path):
    texts = [(44, 60, "Member List", False, True)]
    for r, row in enumerate([("Member", "Name", "Street", "Town")] + [
            (f"M{i}", "Ines Calloway", f"{i} Foundry Yard", "Sharjah") for i in range(6)]):
        texts += [(x + 4, 100 + 16 * r, t, False, r == 0) for x, t in zip((40, 120, 240, 380), row)]
    # every second row closed above and below, as shading draws it
    rules = [q for k in range(1, 6, 2) for q in _grid((40, 120, 240, 380, 500), (89 + 16 * k, 104 + 16 * k))]
    rows = sheet(pdf(tmp_path / "l.pdf", texts, rules))
    assert ["M0", "Ines Calloway", "0 Foundry Yard", "Sharjah"] in rows
    assert ["M3", "Ines Calloway", "3 Foundry Yard", "Sharjah"] in rows


def _answer_page(tmp_path):
    texts = [(40, 60, "Distribution Form", False, True), (213, 120, "34,217.33"), (386, 120, "12,213.53"),
             (40, 160, "45,140.60"), (386, 160, "27,858.48")]
    path = pdf(tmp_path / "a.pdf", texts, [(x, x + 160, y) for y in (123, 163) for x in (40, 213, 386)])
    body = open(path, "rb").read()
    labels = {134: ("Pension paid", "Foreign levy", "Levy withheld"), 174: ("Grant received", "Board fees", "Rent")}
    ops = "\n".join(f"BT /F1 6 Tf {x} {792 - y} Td ({t}) Tj ET" for y, ts in labels.items() for x, t in zip((40, 213, 386), ts))
    i = body.index(b"stream\n") + 7
    j = body.index(b"\nendstream")
    stream = body[i:j] + b"\n" + ops.encode()
    objs = body[:i].rsplit(b"<</Length", 1)[0] + b"<</Length %d>>stream\n" % len(stream) + stream
    open(path, "wb").write(objs + body[j:])
    return path


def test_answers_on_ruled_lines_stay_with_the_label_under_them(tmp_path):
    rows = sheet(_answer_page(tmp_path))
    assert ["Pension paid", "Foreign levy", 34217.33, "Levy withheld", 12213.53] in rows
    assert ["Grant received", 45140.6, "Board fees", "Rent", 27858.48] in rows


def test_ordinary_rules_are_not_answer_lines():
    page = {"words": [], "lines": [], "edges": {"h": [[40, 500, 100], [40, 500, 140]]}}
    assert answer_lines.regions(page) == []


# ── the reader of scans ─────────────────────────────────────────────────────

def test_a_box_grown_over_a_ruling_is_as_tall_as_its_line(monkeypatch):
    import ocr_rapid as O
    from PIL import Image
    quad = lambda x0, y0, x1, y1: [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    ws = [("04007", 99, quad(40, 180, 110, 238)), ("Vantoor", 99, quad(200, 200, 280, 217)),
          ("Hold", 99, quad(400, 200, 440, 217)), ("284-555", 99, quad(600, 200, 700, 217))]
    monkeypatch.setattr(O, "installed", lambda: True)
    monkeypatch.setattr(O, "_run", lambda arr: [(q, [(t, c / 100, q)]) for t, c, q in ws])
    monkeypatch.setattr(O, "_tight", lambda g, x0, y0, x1, y1: (y0, y1))
    monkeypatch.setattr(O, "MIN_WIDTH", 10)
    _img, data, _a = O.read(Image.new("RGB", (800, 400), (255, 255, 254)))
    assert data["text"] == ["04007", "Vantoor", "Hold", "284-555"] and max(data["height"]) <= 18


def test_a_description_keeps_the_number_it_ends_in(tmp_path):
    import as_printed
    import column_starts as C
    names = ["Rent payment 617", "ATM withdrawal 561", "Fuel station 278", "Online transfer 775", "Interest earned 389"]
    lines, words = [], []
    for r in range(15):
        ids, x = [], 40.0
        for k, part in enumerate(["01/02/2030", names[r % 5], f"{r + 10}5.17", f"{r + 10}4,501.94"]):
            x = (40, 140, 370, 480)[k]
            for t in part.split():
                w = {"id": f"w{len(words)}", "text": t, "x0": x, "x1": x + 5.1 * len(t), "top": 10 * r, "bottom": 10 * r + 8, "size": 8.5}
                words.append(w)
                ids.append(w["id"])
                x = w["x1"] + 5.1
        lines.append({"word_ids": ids})
    marked = C._page_marks({"words": words, "lines": lines})
    assert not {w["text"] for w in words if w["id"] in marked} & {"617", "561", "278", "775", "389"}
    seg = [{"text": t, "x0": 20.0 * i, "x1": 20.0 * i + 15} for i, t in enumerate("Juniper Row Studio 4".split())]
    assert len(as_printed._split_label_value(seg)) == 2 and len(as_printed._split_label_value(seg, True)) == 1


def test_a_label_column_beside_a_narrow_figure_column_is_not_a_box():
    import structure_engine as SE
    words, edges = [], []

    def w(text, x0, x1, top):
        words.append({"id": f"w{len(words)}", "text": text, "x0": x0, "x1": x1, "top": top, "bottom": top + 8})
    for x, name in ((34, "SUMMARY"), (190, "RATES")):
        w(name, x, x + 40, 126)
        for y, lab in ((140, "Opening"), (155, "Closing")):
            w(lab, x, x + 50, y)
            w("12.50", x + 100, x + 125, y)
        for y in (136.5, 151.5, 166.5):
            edges += [[x, x + 86, y], [x + 86, x + 136, y]]
    page = {"page": 1, "words": words, "lines": [], "edges": {"h": edges, "v": []}}
    assert SE._panel_bands(page) == []
    # the same two boxes standing alone are boxes
    page["edges"]["h"] = [e for e in edges if e[1] - e[0] > 60]
    page["words"] = [x for x in words if x["text"] != "12.50"]
    assert len(SE._panel_bands(page)) == 1


def test_a_dated_table_goes_on_over_the_page_with_its_undated_end():
    def row(d, p):
        return ({"Date": d, "Amount": "10.00"}, "", p, "", []), {p}

    def run(ds1, ds2):
        rows = [row(d, 1) for d in ds1] + [row(d, 2) for d in ds2]
        return S._dates_run_on([r for r, _p in rows], [p for _r, p in rows], 1, "Date")
    first, then = ["05/01/18", "05/02/18", "05/03/18"], ["05/04/18", "05/05/18", "05/06/18", "05/07/18"]
    assert run(first, then + ["Month end charge", "Total"])
    assert not run(first, ["Fees", "Interest"])                       # no dates: another table
    assert not run(first, ["04/01/18", "04/02/18"])                   # the dates start again
    assert not run(first, ["05/04/18", "Fees", "Interest", "Other", "Tax"])


# ── two tables of one name ──────────────────────────────────────────────────

def test_a_table_described_once_per_page_is_one_table():
    import shape_inference as I
    t = {"name": "Transactions", "columns": ["Date", "Text", "Amount"]}
    got = I._clean({"fields": [], "totals": [], "tables": [{**t, "row_count": 37}, {**t, "row_count": 11}]})["tables"]
    assert [(x["name"], x["row_count"]) for x in got] == [("Transactions", 48)]
    other = {"name": "Transactions", "columns": ["Date", "Fee"], "row_count": 4}
    assert len(I._clean({"fields": [], "totals": [], "tables": [{**t, "row_count": 5}, other]})["tables"]) == 2


def test_two_tables_of_one_name_have_two_names():
    import template_shape as T
    cells = {}
    for top in (0, 6):
        cells[f"{top},0"] = {"value": "Items"}
        for c, h in enumerate(("Code", "Text", "Amount")):
            cells[f"{top + 1},{c}"] = {"value": h}
    cells["12,0"] = {"value": "Total"}
    bands = T.compute_shape({"cells": cells, "merges": {}, "regions": []})["repeat_bands"]
    assert [b["name"] for b in bands] == ["Items", "Items (2)"]


# ── two columns of figures ──────────────────────────────────────────────────

def test_two_figures_side_by_side_are_no_date():
    import dates
    for t in ("30 1.0907", "30.1.0907", "12/31/0907", "30 1.2024"):
        assert not dates.looks_like_a_date(t) and dates.parse_date(t, None).value is None, t
    for t in ("30.1.2024", "30 01 2024", "12/31/2024", "2024-01-30"):
        assert dates.looks_like_a_date(t), t


def test_a_total_under_the_gap_does_not_join_two_columns(tmp_path):
    rows = [("Charge", "Units", "Rate", "Amount"), ("Energy", "2,118", "0.3150", "667.17"), ("Meter rent", "30", "1.0804", "32.41")]
    texts = [(44, 60, "Corvane Power", False, True)]
    for r, row in enumerate(rows):
        texts += [(x, 150 + 15 * r, t, k > 0, r == 0) for k, (x, t) in enumerate(zip((53, 307, 387, 497), row))]
    texts += [(290, 210, "Total charges", False, True), (497, 210, "699.58", True, True)]
    for how in ("regular", "as_printed"):
        got = sheet(pdf(tmp_path / f"{how}.pdf", texts), how)
        assert ["Meter rent", 30, 1.0804, 32.41] in got, got
        assert ["Total charges", 699.58] in got, got
