"""RUN T22 step 2: a filled field is data, never part of a text-only page.

A page that prints paragraphs and, once they are out, keeps no figure, date,
amount or ID leaves Organized whole (RUN T15 L5, `TEXT_ONLY_PAGE_REASON`).
A footer such as `<label>:` | `<name>` beside a disclaimer sentence then
left Organized too: the sentence went as a paragraph and the pair had no
figure. A label ending in a colon with its value in the next cell of its row
is a field of the document, so the page is not text-only
(`structure_engine._field_pair`, switch `TEXT_ONLY_KEEPS_PAIRS`).
Synthetic cells only; no document is named.
"""
import pytest

import structure_engine as S

PARA = "you must tell us about the error within sixty days of the statement date."


def _cell(row, col, text, value=None):
    return {"row": row, "col": col, "text": text, "value": text if value is None else value}


def _figs():
    return [_cell(0, 0, "Statement summary"), _cell(2, 0, "Closing balance"),
            _cell(2, 1, "99.00", 99.0)]


def _footer_page():
    return [_cell(0, 0, "Notes To The Statement"),
            _cell(2, 0, PARA), _cell(3, 0, PARA), _cell(4, 0, PARA),
            _cell(6, 0, "Reviewed by:"), _cell(6, 1, "Northwind Partners LLP")]


def _run(pages):
    out = {"pages": pages, "excluded": [], "plan_source": {i + 1: "g" for i in range(len(pages))}}
    S._prose_out(out)
    return out


def test_a_label_value_pair_keeps_its_page(monkeypatch):
    monkeypatch.setattr(S, "TEXT_ONLY_KEEPS_PAIRS", True)
    out = _run([_figs(), _footer_page()])
    texts = [c["text"] for c in out["pages"][1]]
    assert "Reviewed by:" in texts and "Northwind Partners LLP" in texts
    assert "Notes To The Statement" in texts            # the page's heading stays with it
    assert PARA not in texts                            # the paragraph still leaves
    assert S.TEXT_ONLY_PAGE_REASON not in [e["reason"] for e in out["excluded"]]


def test_the_old_rule_dropped_the_pair(monkeypatch):
    """The fault this step fixes: with the switch off the field leaves."""
    monkeypatch.setattr(S, "TEXT_ONLY_KEEPS_PAIRS", False)
    out = _run([_figs(), _footer_page()])
    assert out["pages"][1] == []


@pytest.mark.parametrize("label,value", [
    ("Reviewed by:", ""),                      # an empty field: nothing filled in
    ("Reviewed by:", "Signature:"),            # two labels side by side
    ("Please read the notes below carefully before you sign:", "Northwind"),  # a long lead-in
])
def test_not_a_filled_field(monkeypatch, label, value):
    monkeypatch.setattr(S, "TEXT_ONLY_KEEPS_PAIRS", True)
    page = [_cell(0, 0, "Notes To The Statement"), _cell(2, 0, PARA), _cell(3, 0, PARA),
            _cell(4, 0, PARA), _cell(6, 0, label)] + ([_cell(6, 1, value)] if value else [])
    out = _run([_figs(), page])
    assert out["pages"][1] == []


def test_a_value_not_beside_its_label_is_not_a_pair():
    # the value two columns away (another cell between) does not answer the label
    rest = [_cell(6, 0, "Reviewed by:"), _cell(6, 1, "see note"), _cell(6, 2, "Northwind")]
    assert S._field_pair(rest)                     # `see note` is the value
    rest = [_cell(6, 0, "Reviewed by:"), _cell(6, 2, "Northwind")]
    assert not S._field_pair(rest)
    rest = [_cell(6, 0, "Reviewed by:"), _cell(7, 1, "Northwind")]
    assert not S._field_pair(rest)                 # on another row


def _script_page():
    return [_cell(0, 0, "Episode Two"), _cell(2, 0, PARA), _cell(3, 0, PARA), _cell(4, 0, PARA),
            _cell(6, 0, "ANNA:"), _cell(6, 1, "Hello."),
            _cell(7, 0, "BEN (laughing):"), _cell(7, 1, "Is that so?"),
            _cell(8, 0, "ANNA:"), _cell(8, 1, "Rooster crows"),
            _cell(9, 0, "Sound cue:"), _cell(9, 1, "(a door opens slowly)")]


def test_a_script_page_is_still_text_only(monkeypatch):
    """Speaker names repeat and the lines are sentences: dialogue, not fields."""
    monkeypatch.setattr(S, "TEXT_ONLY_KEEPS_PAIRS", True)
    out = _run([_figs(), _script_page()])
    assert out["pages"][1] == []
    assert S.TEXT_ONLY_PAGE_REASON in [e["reason"] for e in out["excluded"]]


def test_a_label_named_on_another_page_too_is_not_a_field():
    other = [_cell(0, 0, "ANNA:"), _cell(0, 1, "Hello there")]
    rest = [_cell(6, 0, "ANNA:"), _cell(6, 1, "Rooster crows")]
    assert S._field_pair(rest, S._label_counts([rest]))
    assert not S._field_pair(rest, S._label_counts([rest, other]))


@pytest.mark.parametrize("value,field", [
    ("Northwind Partners LLP", True), ("Smith & Co.", True), ("A. B. Jones", True),
    ("Hello.", True),                   # one capitalised word: may be a name
    ("Outside rural ambience.", False), ("Is that so?", False), ("Thank you!", False),
    ("(breaking in) Of course", False), ("“Dear sir", False), ("Won’t come…", False),
])
def test_a_value_that_reads_as_a_sentence(value, field):
    rest = [_cell(6, 0, "Reviewed by:"), _cell(6, 1, value)]
    assert S._field_pair(rest) is field


def test_ships_on():
    assert S.TEXT_ONLY_KEEPS_PAIRS is True
