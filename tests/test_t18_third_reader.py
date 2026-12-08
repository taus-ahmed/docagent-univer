"""RUN T18, phase 4: the extraction as a third reader of a scanned page, the
numbers that prove themselves, and the hard rules for figures. Invented pages."""
import sys
from pathlib import Path

import openpyxl
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend" / "engine"), str(ROOT / "backend")]
import app.services.paths  # noqa: E402,F401
import printed_names as PN  # noqa: E402
import self_check as C  # noqa: E402
import third_reader as T  # noqa: E402
import two_readers as R  # noqa: E402
from app.services import excel_organized as O  # noqa: E402


def page(rows, conf=99.0):
    """rows: [(y, [(text, x0)])]"""
    ws = [{"id": f"w{i}_{k}", "text": t, "x0": x, "x1": x + 5.0 * len(t), "top": y, "bottom": y + 8, "conf": conf,
           "origin": "ocr", "size": 8, "page": 1}
          for i, (y, cells) in enumerate(rows) for k, (t, x) in enumerate(cells)]
    return {"page": 1, "width": 600.0, "height": 800.0, "words": ws, "ocr": {"reader": "rapidocr"}, "edges": {},
            "lines": [{"id": f"l{y}", "word_ids": [w["id"] for w in ws if w["top"] == y]} for y, _c in rows]}


def answer(rows, fields=(), inferred=True):
    ed = {"validation": {"independent_readers": True}, "slot_map": {"fields": [], "tables": []}, "extracted_fields": {},
          "Deductions_rows": [{"Description": a, "Current": b, "YTD": c, "_page": 1} for a, b, c in rows]}
    for i, (lab, v) in enumerate(fields):
        ed["slot_map"]["fields"].append({"ref": f"B{i}", "row_label": lab})
        ed["extracted_fields"][f"B{i}"] = v
    if inferred:
        ed["inferred_template"] = {"x": 1}
    return ed


#: a small pay slip, as the OCR reads it and as it is
SLIP = page([(100, [("Health", 20), ("Plan", 55), ("13-4.00", 160), ("268.00", 260)]),
             (112, [("Dental", 20), ("Plan", 55), ("7.50", 175), ("15.00", 265)]),
             (124, [("Pension", 20), ("10000", 165), ("200.00", 260)]),
             (136, [("Vision", 20), ("4.15", 175), ("8.30", 270)]),
             (148, [("Parking", 20), ("18.00", 170), ("00E", 270)]),
             (160, [("Cycle", 20), ("12", 170), ("60", 181), ("25.20", 265)])])
SAYS = answer([("Health Plan", "134.00", "268.00"), ("Dental Plan", "7.50", "15.00"), ("Pension", "100.00", "200.00"),
               ("Vision", "4.15", "8.30"), ("Parking", "18.00", "36.00"), ("Cycle", "12.60", "25.20")])


def fresh(p):
    import copy
    return copy.deepcopy(p)


def read(p, ed, second=lambda ask: ([], set()), monkeypatch=None):
    import ocr_rapid
    monkeypatch.setattr(ocr_rapid, "active", lambda: True)
    monkeypatch.setattr(R, "_second_look_at", lambda path, pg, ask, words, lost: (*second(ask), None))
    monkeypatch.setattr(R, "_relined", lambda pg: None)
    out = R.reconcile_perception({"pages": [p]}, "x.pdf", ed)
    return {w["id"]: w["text"] for w in p["words"]}, out.get(1, [])


def test_a_lost_point_a_stray_dash_and_a_split_figure_are_written_as_the_extraction_reads_them(monkeypatch):
    p = fresh(SLIP)
    got, doubt = read(p, SAYS, monkeypatch=monkeypatch)
    assert got["w0_2"] == "134.00" and got["w2_1"] == "100.00"
    assert got["w5_1"] == "12.60" and "w5_2" not in got        # `12` `60` is one figure
    assert {d["why"] for d in doubt if d["id"] in ("w0_2", "w2_1", "w5_1")} == {"confirmed"}


def test_a_smear_in_a_column_is_written_as_the_extraction_reads_it_and_flagged(monkeypatch):
    p = fresh(SLIP)
    got, doubt = read(p, SAYS, lambda ask: ([{"id": w["id"], "text": w["text"], "other": "", "readings": ["200", ""]}
                                             for w in ask if w["text"] == "00E"], set()), monkeypatch)
    assert got["w4_2"] == "36.00"
    assert [d["why"] for d in doubt if d["id"] == "w4_2"] == ["extraction"]


def test_two_readings_of_three_decide(monkeypatch):
    p = page([(100, [("Health", 20), ("Plan", 55), ("110.85", 165), ("221.76", 260)]), (112, [("Dental", 20), ("7.50", 175), ("15.00", 265)])])
    ed = answer([("Health Plan", "110.88", "221.76"), ("Dental", "7.50", "15.00")])
    got, doubt = read(fresh(p), ed, lambda ask: ([{"id": w["id"], "text": w["text"], "other": "110.88", "readings": ["110.88", ""]}
                                                  for w in ask if w["text"] == "110.85"], set()), monkeypatch)
    assert got["w0_2"] == "110.88" and doubt[0]["why"] == "confirmed"
    # both readings of the page say one thing and the extraction another: kept, and flagged
    got, doubt = read(fresh(p), ed, monkeypatch=monkeypatch)
    assert got["w0_2"] == "110.85" and doubt[0]["says"] == "110.88"


def test_a_figure_read_surely_is_not_replaced_by_the_extraction_alone(monkeypatch):
    p = page([(100, [("Health", 20), ("Plan", 55), ("152.61", 165), ("221.76", 260)])])
    ed = answer([("Health Plan", "152.01", "221.76")])
    got, doubt = read(p, ed, lambda ask: ([{"id": w["id"], "text": w["text"], "other": "15Z.6", "readings": ["15Z.6", ""]}
                                           for w in ask if w["text"] == "152.61"], set()), monkeypatch)
    assert got["w0_2"] == "152.61" and doubt[0]["says"] == "152.01"


def test_the_extraction_never_moves_a_value_to_another_row():
    p = page([(100, [("Printing", 20), ("2,348.32", 160)]), (112, [("Insurance", 20), ("3,758.69", 160)]),
              (124, [("Repairs", 20), ("1,892.65", 160)])])
    # the extraction's column slipped by one row
    ed = {"slot_map": {}, "T_rows": [{"Description": "Printing", "2025": "3,758.69", "_page": 1},
                                     {"Description": "Insurance", "2025": "1,892.65", "_page": 1}]}
    assert [c for c in T.changes(T.match(p, ed)) if c.kind in ("marks", "hole")] == []


def test_a_value_the_ocr_did_not_see_is_put_in_its_column_and_flagged(monkeypatch):
    p = page([(100, [("Health", 20), ("134.00", 160), ("268.00", 260)]), (112, [("Dental", 20), ("27.50", 165), ("155.00", 260)]),
              (124, [("Pension", 20), ("170.46", 160)])])
    ed = answer([("Health", "134.00", "268.00"), ("Dental", "27.50", "155.00"), ("Pension", "170.46", "340.92")])
    got, doubt = read(p, ed, monkeypatch=monkeypatch)
    assert "340.92" in got.values() and [d["why"] for d in doubt] == ["extraction"]


def test_a_point_for_a_comma_is_not_what_the_extraction_read(monkeypatch):
    """`2.419.02` was taken for read by the model too: the letters and digits are the same."""
    p = page([(100, [("Deposits", 20), ("2.419.02", 160)])])
    got, doubt = read(p, answer([], [("Deposits", "2,419.02")]), monkeypatch=monkeypatch)
    assert got["w0_1"] == "2,419.02" and doubt[0]["why"] == "confirmed"


def test_a_figure_under_a_stamp_stands_in_its_own_column(monkeypatch):
    p = page([(100, [("Health", 20), ("134.00", 160), ("268.00", 260)]), (112, [("Dental", 20), ("27.50", 165), ("155.00", 260)]),
              (124, [("Pension", 20), ("RECEIVE", 130), ("340.92", 260)])])
    ed = answer([("Health", "134.00", "268.00"), ("Dental", "27.50", "155.00"), ("Pension", "170.46", "340.92")])
    got, _doubt = read(p, ed, lambda ask: ([{"id": w["id"], "text": w["text"], "other": "", "readings": ["", ""]}
                                            for w in ask if w["text"] == "RECEIVE"], set()), monkeypatch)
    w = next(x for x in p["words"] if x["text"] == "170.46")
    assert got["w2_1"] == "170.46" and w["x0"] >= 150 and w["x1"] == 190


def test_the_users_own_label_is_no_reading_of_the_page():
    p = page([(100, [("Totel", 20), ("due", 50), ("88.10", 160)])])
    ed = answer([], [("Total due", "88.10")], inferred=False)
    assert T.changes(T.match(p, ed)) == []


@pytest.mark.parametrize("t, label, ok", [
    ("071924889", "Routing number", False), ("071924888", "", False),
    ("AE070331234567890123456", "", True), ("AE070331234567890123457", "", False),
    ("4111 1111 1111 1111", "Card number", True), ("4111 1111 1111 1112", "Card number", False),
])
def test_check_digits(t, label, ok):
    assert C.proves(t, label) is ok


def test_a_routing_number_with_the_right_check_digit_is_not_flagged():
    good = next(f"07192488{d}" for d in range(10) if C.routing(f"07192488{d}"))
    bad = good[:4] + str((int(good[4]) + 1) % 10) + good[5:]
    assert C.choose(good, [bad], "Routing number") == (good, True)
    assert C.choose(bad, [good], "Routing number") == (good, True)     # the one that passes
    assert C.choose(bad, [bad[:-1] + "x"], "Routing number")[1] is False
    assert C.choose(good, [bad], "Invoice")[1] is False                # nothing says it is one


def test_a_running_balance_and_a_total_confirm_a_figure():
    p = page([(100, [("1,000.00", 300)]), (112, [("250.00", 200), ("750.00", 310)]), (124, [("100.00", 200), ("650.00", 310)])])
    w = {x["text"]: x for x in p["words"]}
    for t in ("750.00", "250.00", "650.00"):
        assert C.by_arithmetic(w[t], p["words"])
    assert not C.by_arithmetic(w["750.00"], p["words"], "780.00")
    q = page([(100, [("7,018", 200)]), (112, [("9,769", 200)]), (124, [("16,787", 195)])])
    assert C.by_arithmetic(q["words"][2], q["words"]) and C.part_of_a_sum(q["words"][0], q["words"])


# ── the sheets ───────────────────────────────────────────────────────────────

def _sheet(col, label="Plan"):
    import organized_layout as OL
    ws, out, words = openpyxl.Workbook().active, [], []
    for r, t in enumerate(col, 1):
        v, _f = OL.typed(t)
        ws.cell(r, 1, label)
        ws.cell(r, 2, v)
        words.append({"id": f"o{r}", "text": t, "origin": "ocr"})
        out += [(0, {"text": label, "value": label, "word_ids": []}, ws.cell(r, 1)), (0, {"text": t, "value": v, "word_ids": [f"o{r}"]}, ws.cell(r, 2))]
    return ws, out, {"pages": [{"page": 1, "words": words}]}


def test_an_amount_is_never_written_as_a_date():
    ws, written, perc = _sheet(["128.00", "04/13/2000", "7.50", "100.00"])
    got = O.scan_rules(written, perc)
    assert ws["B2"].value == "04/13/2000" and [c.coordinate for c, _w in got] == ["B2"]
    # a date with words beside it that name one is a date
    ws, written, perc = _sheet(["128.00", "04/13/2000", "7.50", "100.00"], "Due date")
    assert O.scan_rules(written, perc) == [] and hasattr(ws["B2"].value, "year")


def test_money_written_as_text_is_flagged():
    _ws, written, perc = _sheet(["128.00", "1.006.50", "7.50", "100.00", "097"])
    assert {c.coordinate for c, _w in O.scan_rules(written, perc)} >= {"B2"}
    for p in perc["pages"][0]["words"]:
        p["origin"] = "text"                # a digital page is as it is printed
    assert O.scan_rules(written, perc) == []


def test_two_figures_are_never_one_number():
    import structure_engine as S
    assert S._two_figures("12.53 492") and S._two_figures("12.53 4.92") and not S._two_figures("1 234,56")


# ── Download Excel: labels and totals of a badly read page ───────────────────

def test_a_label_read_with_a_letter_wrong_is_printed_all_the_same():
    lines = [[{"text": t} for t in s.split()] for s in ("Merital Stacus Federal", "Cureat 962.13", "TOTAL GROSS FED TAXABLE GROSS")]
    assert PN.printed_nearly("Marital Status Federal", lines)
    assert PN.printed_nearly("Total Gross Current", lines)
    assert not PN.printed_nearly("Company Name", lines)


def test_a_bare_total_does_not_replace_a_name_that_says_more():
    assert PN.says_less("TOTAL", "Total Taxes Current") and PN.says_less("Total:", "Total Taxes")
    assert not PN.says_less("Account No", "Account Number") and not PN.says_less("TOTAL", "Total")


def test_the_legend_of_a_layout_counts_what_its_sheet_shows():
    from app.services.excel_cells import _add_review_legend

    class D:
        filename = original_filename = "a.pdf"

        def get_extracted_data(self):
            return {"template_type": "slot", "extracted_fields": {"B1": "Reggie", "B2": "12.00"},
                    "slot_map": {"fields": [{"ref": "B1", "row_label": "Name"}, {"ref": "B2", "row_label": "Pay"}], "tables": []},
                    "validation": {"confidence_map": {"B1": "unverified", "B2": "unverified"}}}
    d = D()
    from app.core import review
    vals = [v for v in review.export_values(d.get_extracted_data()) if not v["resolved"]]
    assert len(vals) == 2
    wb = openpyxl.Workbook()
    wb._organized_marks = {id(d): {"counted": 2, "marked": 1, "unplaced": [vals[0]], "layout": 0}}
    _add_review_legend(wb, [d])
    said = [str(c.value) for r in wb["Legend"].iter_rows() for c in r if c.value]
    assert any(s.startswith("1 value needs review") for s in said)
    assert any("1 more value of Download Excel needs review there" in s for s in said)


def test_tables_side_by_side_with_the_same_headings_are_not_told_apart_by_place():
    from text_layer import column_bands
    ln = [{"text": t, "x0": x, "x1": x + 40, "top": 10, "bottom": 18} for t, x in
          (("Description", 10), ("Current", 80), ("YTD", 130), ("Description", 200), ("Current", 280), ("YTD", 330))]
    assert column_bands([ln], ["Description", "Current", "YTD"]).repeated
    assert not column_bands([ln[:3]], ["Description", "Current", "YTD"]).repeated
