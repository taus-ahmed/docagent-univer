"""RUN T20, phase 8 (finding H): template leftovers, stated as rules for any file.

  1. A long cell that carries a label with its own colon and words after it
     ("<instruction>: <options and answers>") is an instruction line, not a
     column heading: no table is made under it and it is not typed into the
     template as a value.
  2. A DocAgent download is one READ document: a value beside a label in it is
     the document's, so a small download with no figure is filled (its value
     emptied, the banner counts it), not a template with example values. A file
     that is not one of our downloads keeps the old reading.

Invented files only."""
from __future__ import annotations

from tests.harness import bootstrap as bs

bs.bootstrap()

from app.services import template_structure as TS  # noqa: E402
from app.services.template_import import import_file  # noqa: E402
from app.services.template_structure import looks_like_data  # noqa: E402
from template_sheets import sheets_of  # noqa: E402
from tests.test_t16_template_import import _bytes, _new  # noqa: E402


def _typed(got):
    return {k: str(c.get("value") or "").strip() for _n, g in sheets_of(got["grid"])
            for k, c in g["cells"].items() if str(c.get("value") or "").strip()}


def test_inner_label_shape():
    yes = ["Check to indicate if the filer is a (an): Settlement entity  Other third party  checked",
           "Transactions reported are: Payment card ✓ Third party network"]
    no = ["Gross amount of payment card and third party network transactions",
           "Name: J Smith", "Amount (USD)", "Total:"]
    assert all(TS._INNER_LABEL.match(s) for s in yes)
    assert not any(TS._INNER_LABEL.match(s) for s in no)


def _form_with_instruction_row():
    wb, ws = _new([
        ["Statement of payments"],
        [],
        ["Check to indicate if the filer is a (an): Settlement entity  Electronic facilitator  Other party  ✓",
         None,
         "Check to indicate the transactions reported are: Payment card  Third party network  ✓"],
        ["Gross amount", None, 12500.40],
        ["Card not present", None, 310.25],
        ["Merchant code", None, 5812],
        ["Federal tax withheld", None, 0.0],
    ], bold=(3,))
    return _bytes(wb)


def test_instruction_line_is_not_a_heading_nor_a_typed_value():
    got = import_file("form.xlsx", _form_with_instruction_row())
    assert got["hadData"]
    bad = [v for v in _typed(got).values() if looks_like_data(v)]
    assert not bad, bad
    heads = [h for _n, g in sheets_of(got["grid"]) for x in g.get("regions") or [] for h in (x.get("heads") or {}).values()]
    assert not any(TS._INNER_LABEL.match(str(h)) for h in heads)
    assert got["emptied"] + len(_typed(got)) == got["cellsRead"]


def _small_download(ours):
    wb, ws = _new([
        ["Sample statement notes"],
        [],
        ["eligible benefits:", "Health, Dental, Accidental Death and Dismemberment"],
        ["Insurance tax."],
    ], title="notes")
    if ours:
        wb.create_sheet("Layout check")["A1"] = "Nothing set aside."
        wb.create_sheet("Legend")["A1"] = "Nothing needs review."
    return _bytes(wb)


def test_a_small_download_is_filled():
    got = import_file("download.xlsx", _small_download(True))
    assert got["hadData"]
    assert not any((g.get("examples") or {}) for _n, g in sheets_of(got["grid"]))
    assert "Health" not in " ".join(_typed(got).values())
    assert got["emptied"] + len(_typed(got)) == got["cellsRead"]


def test_the_same_cells_outside_a_download_keep_the_old_reading():
    got = import_file("template.xlsx", _small_download(False))
    assert not got["hadData"]
    assert any((g.get("examples") or {}) for _n, g in sheets_of(got["grid"]))
