"""RUN T7b Stage 3: geometry first on pages read by OCR, merged with the
model's answer (slot_extractor.merge_geometry, engine/geometry_slots.py).
Synthetic pages, not from the corpus."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tests.harness import bootstrap as bs  # noqa: E402

bs.bootstrap()

import geometry_slots as GS  # noqa: E402
import perception as P  # noqa: E402
import slot_extractor as SX  # noqa: E402
from app.core.confidence import HIGH, UNVERIFIED  # noqa: E402
from tests import t7_pdf  # noqa: E402


def _t(x, y, text, size=9):
    return {"x": x, "y": y, "text": text, "size": size}


def _page(tmp_path, items, strokes=()):
    return P.read_document(t7_pdf.make(tmp_path / "g.pdf", [
        {"items": items, "strokes": list(strokes)}]))["pages"][0]


def _merge(page, fields=(), tables=(), model=None, rows=None):
    slots = {"fields": [{"ref": f"B{i + 2}", "row_label": lab, "row": i + 1}
                        for i, lab in enumerate(fields)], "tables": list(tables)}
    ef = dict(model or {})
    prov = {ref: {"source": v, "page": 1} for ref, v in ef.items()}
    conf = {ref: HIGH for ref in ef}
    flagged, notes, fails = [], [], {}
    tables_out = {t["name"]: list((rows or {}).get(t["name"], [])) for t in tables}
    stats = SX.merge_geometry(GS, {1: page}, slots, ef, prov, conf, flagged, notes, tables_out,
                              lambda r, w: fails.setdefault(r, []).append(w), HIGH)
    return ef, prov, conf, flagged, tables_out, stats, fails


def test_mode_names_the_pages_geometry_reads_first():
    origins = {1: "native", 2: "ocr", 3: "pre_ocr"}
    assert GS.wanted_pages("off", origins, [1, 2, 3]) == []
    assert GS.wanted_pages("scans", origins, [1, 2, 3]) == [2, 3]
    assert GS.wanted_pages("all", origins, [1, 2, 3]) == [1, 2, 3]


def test_a_confident_geometry_value_is_kept_and_the_model_reading_named(tmp_path):
    p = _page(tmp_path, [_t(60, 700, "Policy No:"), _t(140, 700, "PX-55-1234"),
                         _t(60, 660, "Due Date:"), _t(140, 660, "04/15/2031")])
    ef, prov, conf, flagged, _t_out, stats, fails = _merge(
        p, ["Policy No:", "Due Date:"], model={"B2": "PX-55-1284"})
    assert ef["B2"] == "PX-55-1234" and prov["B2"]["machine_read"] == "geometry"
    assert ef["B3"] == "04/15/2031"                      # geometry filled what the model left
    msg = next(f["reason"] for f in flagged if f["ref"] == "Policy No:")
    assert "PX-55-1234" in msg and "PX-55-1284" in msg
    assert fails["B2"] == [GS.REVIEW_DISAGREE]
    assert stats["geometry_kept_over_model"] == 1


def test_model_text_the_page_does_not_print_is_rejected(tmp_path):
    p = _page(tmp_path, [_t(60, 700, "Employee:"), _t(140, 700, "Jordan Sample"),
                         _t(60, 640, "Memo text the geometry cannot place")])
    # `Department:` is not printed: geometry cannot read it; the model's
    # value is not on the page either, so it is rejected
    ef, prov, conf, flagged, _t_out, stats, _f = _merge(
        p, ["Employee:", "Department:", "Note:"],
        model={"B3": "Accounts Payable", "B4": "Memo text the geometry cannot place"})
    assert "B3" not in ef and stats["model_rejected"] == 1
    assert any("rejected" in f["reason"] and f["value"] == "Accounts Payable" for f in flagged)
    assert ef["B4"] == "Memo text the geometry cannot place"   # printed: kept


def test_a_currency_sign_read_as_a_digit_is_unverified_with_a_note(tmp_path):
    p = _page(tmp_path, [_t(60, 700, "Pay Rate:"), _t(140, 700, "52,032.15 Monthly")])
    ef, _p, conf, flagged, _t_out, stats, _f = _merge(p, ["Pay Rate:"])
    assert ef["B2"] == "52,032.15 Monthly"              # not corrected
    assert conf["B2"] == UNVERIFIED                     # not exact, not Low
    assert any("$2,032.15" in f["reason"] for f in flagged)
    # the model reading the same slot is not taken as exact either
    ef, _p, conf, flagged, _t_out, _s, _f = _merge(p, ["Pay Rate:"],
                                                   model={"B2": "$2,032.15 Monthly"})
    assert conf["B2"] == UNVERIFIED and any("$2,032.15" in f["reason"] for f in flagged)


def test_band_rows_come_from_geometry_and_a_different_model_cell_is_flagged(tmp_path):
    # a drawn section printing its own title (the band's name) over its headings
    items = [_t(60, 735, "EARNINGS"),
             _t(60, 720, "Description"), _t(250, 720, "Hours"), _t(350, 720, "Amount")]
    for i, (d, h, a) in enumerate([("Regular", "80.00", "1,600.00"),
                                   ("Overtime", "4.00", "120.00"),
                                   ("Holiday", "8.00", "160.00")]):
        y = 700 - 16 * i
        items += [_t(60, y, d), _t(250, y, h), _t(350, y, a)]
    p = _page(tmp_path, items, strokes=[(50, 640, 400, 108)])
    band = {"name": "earnings", "columns": [{"header": "Description"}, {"header": "Hours"},
                                            {"header": "Amount"}]}
    model_rows = [{"Description": "Regular", "Hours": "80.00", "Amount": "1,800.00",
                   "_page": 1, "_confidence": HIGH},
                  {"Description": "Bonus Pay", "Hours": "", "Amount": "999.00",
                   "_page": 1, "_confidence": HIGH}]
    _ef, _p, _c, flagged, tout, stats, _f = _merge(p, tables=[band],
                                                   rows={"earnings": model_rows})
    rows = tout["earnings"]
    assert [r["Description"] for r in rows[:3]] == ["Regular", "Overtime", "Holiday"]
    # the row geometry did not find: its unprinted text cleared, its figure
    # kept for grounding to judge
    assert rows[3]["Description"] == "" and rows[3]["Amount"] == "999.00"
    assert rows[0]["Amount"] == "1,600.00"
    assert any("1,800.00" in f["reason"] and "1,600.00" in f["reason"] for f in flagged)
    assert any(f["value"] == "Bonus Pay" and "rejected" in f["reason"] for f in flagged)
    # its figure is not thrown away on the OCR reading alone (left to grounding)
    assert not any(f["value"] == "999.00" and "rejected" in f["reason"] for f in flagged)
    assert stats["geometry_rows"] == 2


def test_a_reading_that_runs_into_another_slots_label_is_not_used(tmp_path):
    # no box edge between two boxes: the reading right of "1 Wages" would be
    # the next box's own printed name
    p = _page(tmp_path, [_t(60, 700, "1 Wages paid"), _t(200, 700, "2 Tax withheld")])
    ef, _p, _c, _f, _t_out, stats, _x = _merge(p, ["1 Wages paid", "2 Tax withheld"])
    assert "B2" not in ef and stats["geometry_fields"] == 0


def test_a_reading_with_no_letter_or_digit_is_never_a_value(tmp_path):
    p = _page(tmp_path, [_t(60, 700, "Number of Checks"), _t(200, 700, "§")])
    ef, _p, _c, _f, _t_out, stats, _x = _merge(p, ["Number of Checks"])
    assert "B2" not in ef and stats["geometry_fields"] == 0


def test_words_continuing_a_label_without_colon_are_not_its_value(tmp_path):
    # `NET PAY DISTRIBUTION` is a heading; `Net Pay   1,514.37` is a value
    p = _page(tmp_path, [_t(60, 700, "NET PAY DISTRIBUTION"),
                         _t(60, 660, "Gross Pay"), _t(200, 660, "2,069.65")])
    ef, _p, _c, _f, _t_out, stats, _x = _merge(p, ["Net Pay", "Gross Pay"])
    assert "B2" not in ef
    assert ef["B3"] == "2,069.65"


def test_a_text_value_wrapped_onto_the_next_line_keeps_the_longer_reading(tmp_path):
    p = _page(tmp_path, [_t(60, 700, "Job Title:"), _t(140, 700, "Senior Data"),
                         _t(140, 688, "Platform Engineer"), _t(60, 660, "Rate:"), _t(140, 660, "41.50")])
    ef, _p, _c, flagged, _t_out, stats, _x = _merge(
        p, ["Job Title:", "Rate:"], model={"B2": "Senior Data Platform Engineer", "B3": "41.80"})
    assert ef["B2"] == "Senior Data Platform Engineer"
    assert not any(f["ref"] == "Job Title:" for f in flagged)
    assert ef["B3"] == "41.50"                        # a figure: the page's reading wins
