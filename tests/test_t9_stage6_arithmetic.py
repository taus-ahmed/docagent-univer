"""RUN T9 stage 6: machine-read values checked by arithmetic. Synthetic
results only: relations that hold, relations that fail (values stay
unverified), and a cut-off value recovered (derived + flagged)."""
from __future__ import annotations

import pytest

from tests.harness import bootstrap as bs

bs.bootstrap()

import arithmetic_check as AC  # noqa: E402


def _ed(fields, level="unverified"):
    return {"extracted_fields": dict(fields),
            "validation": {"confidence_map": {k: level for k in fields}}}


@pytest.mark.parametrize("fields", [
    {"Gross": "1,250.00", "Regular": "1,000.00", "Other": "250.00"},
    {"Gross": "$2,000.00", "Total Deduction": "$712.00", "Net": "$1,288.00"},
    {"Total": "3,915.36", "Base": "3,517.18", "Leave": "398.18", "Hours": "157.33"}])
def test_an_exact_sum_confirms_machine_read_values(fields):
    ed = _ed(fields)
    rep = AC.check(ed)
    conf = ed["validation"]["confidence_map"]
    assert len(rep["confirmed"]) >= 3
    assert all(conf[r] == "arithmetic" for r in rep["confirmed"])
    assert any("checked by arithmetic" in n for n in ed["validation_notes"])


@pytest.mark.parametrize("fields", [
    {"Gross": "1,250.00", "Regular": "1,000.00", "Other": "300.00"},
    {"Gross": "2,000.00", "Total Deduction": "711.99", "Net": "1,288.00"},
    {"A": "100.00", "B": "0.00", "C": "100.00"}])
def test_when_the_arithmetic_fails_values_stay_unverified(fields):
    ed = _ed(fields)
    rep = AC.check(ed)
    assert rep["confirmed"] == [] and rep["derived"] == []
    assert set(ed["validation"]["confidence_map"].values()) == {"unverified"}


@pytest.mark.parametrize("gross,net,read,want", [
    ("2,000.00", "1,288.00", "12.00", "712.00"),
    ("5,400.00", "4,150.50", "49.50", "1249.50"),
    ("980.00", "860.00", "20.00", "120.00")])
def test_a_cut_off_value_is_derived_and_flagged(gross, net, read, want):
    ed = _ed({"Gross": gross, "Net": net, "Total Deduction": read})
    rep = AC.check(ed)
    assert rep["derived"] == ["Total Deduction"]
    assert ed["extracted_fields"]["Total Deduction"] == want
    assert ed["validation"]["confidence_map"]["Total Deduction"] == "derived"
    flag = ed["validation"]["flagged_fields"][0]
    assert read in flag["reason"] and want in flag["reason"]


def test_values_read_from_a_text_layer_are_not_touched():
    ed = _ed({"Gross": "1,250.00", "Regular": "1,000.00", "Other": "250.00"}, level="high")
    assert AC.check(ed) == {"confirmed": [], "derived": []}


def test_the_level_is_confident_and_named():
    from app.core.confidence import CONFIDENT_LEVELS, display
    assert "arithmetic" in CONFIDENT_LEVELS
    assert display("arithmetic") .startswith("Checked by arithmetic")
    from app.core.review import STATUSES
    assert STATUSES["arithmetic"][0] == "Checked by arithmetic"


def test_two_different_arithmetic_answers_derive_nothing():
    ed = _ed({"Gross": "2,000.00", "Net": "1,850.00", "Other": "1,750.00",
              "Total Deduction": "50.00"})
    rep = AC.check(ed)
    assert "Total Deduction" not in rep["derived"]


def test_a_value_with_annotation_words_read_in_offers_its_last_figure():
    ed = _ed({"YTD Gross": "$46560", "YTD Net": "$45848",
              "YTD Total Deduction": "proven via state income tax deductions 12"})
    rep = AC.check(ed)
    assert rep["derived"] == ["YTD Total Deduction"]
    assert ed["extracted_fields"]["YTD Total Deduction"] == "712.00"
    assert "deductions 12" in ed["validation"]["flagged_fields"][0]["reason"]


def test_table_rows_take_part_in_a_sum():
    ed = _ed({"Gross": "$5820"})
    ed["Earnings_rows"] = [{"Description": "Regular", "Current": "$5760", "_confidence": "unverified"},
                           {"Description": "Other", "Current": "$60", "_confidence": "unverified"}]
    AC.check(ed)
    assert ed["validation"]["confidence_map"]["Gross"] == "arithmetic"
    assert all(r["_confidence"] == "arithmetic" for r in ed["Earnings_rows"])
