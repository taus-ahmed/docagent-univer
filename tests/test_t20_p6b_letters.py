"""RUN T20 Phase 6 (resumed) rule 2 (F23): letter-spaced text is one word per
printed word (`engine/letter_spacing`), in both layouts and in the checker.

Unit tests of the one rule on tiny hand-made word boxes (allowed as tests of
one detector), plus a property over real documents: on the 4 repo PDFs of
the ratchet (digital text layers) the rule changes no page."""
from __future__ import annotations

from pathlib import Path

import pytest

from tests.harness import bootstrap as bs

bs.bootstrap()

import letter_spacing as LS  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def _row(texts, x0=80.0, w=35.0, gap=0.0, word_gap=18.0, top=125.0, h=25.0):
    """Letters set at a pitch; a "|" in `texts` is a wider word gap."""
    out, x, i = [], x0, 0
    for t in texts:
        if t == "|":
            x += word_gap
            continue
        width = w * len(t)
        out.append({"id": f"w{i}", "text": t, "top": top, "bottom": top + h, "x0": x,
                    "x1": x + width, "size": h, "baseline": top + h})
        x += width + gap
        i += 1
    return out


def _texts(words):
    return [w["text"] for w in words]


def test_ocr_letters_of_a_spaced_logo_become_its_words():
    ws = _row(list("CARSON") + ["|"] + list("BANK"))
    assert _texts(LS.join_words(ws)) == ["CARSON", "BANK"]


def test_two_letters_boxed_together_still_join():
    ws = _row(["C", "AR", "S", "O", "N", "|", "B", "A", "NK"], gap=4.0)
    assert _texts(LS.join_words(ws)) == ["CARSON", "BANK"]


def test_letters_at_a_chart_pitch_are_not_joined():
    # month initials under bars: about one letter width apart
    ws = _row(list("ONDJFMAMJJAS"), w=4.0, gap=3.5, h=5.5)
    assert LS.join_words(ws) is ws


def test_three_single_letters_stay_as_printed():
    ws = _row(list("abc"), w=5.0, gap=1.0, h=8.0)
    assert LS.join_words(ws) is ws


def test_another_word_between_letters_breaks_the_chain():
    ws = _row(list("ABCD"), w=5.0, gap=1.0, h=8.0)
    ws.insert(2, {"id": "x", "text": "12", "top": 125, "bottom": 133, "x0": 11.0 + 80, "x1": 11.5 + 80,
                  "size": 8.0})
    assert all(len(t) == 1 or t == "12" for t in _texts(LS.join_words(ws)))


def test_page_lines_follow_the_joined_words_and_nothing_else_changes():
    ws = _row(list("BANK"))
    other = {"id": "z", "text": "Statement", "top": 200, "bottom": 210, "x0": 80, "x1": 140, "size": 10}
    page = {"page": 1, "words": ws + [other],
            "lines": [{"id": 0, "word_ids": [w["id"] for w in ws], "text": "B A N K"},
                      {"id": 1, "word_ids": ["z"], "text": "Statement"}]}
    perc = {"pages": [page]}
    new = LS.join(perc)
    p = new["pages"][0]
    assert _texts(p["words"]) == ["BANK", "Statement"]
    assert p["lines"][0]["word_ids"] == ["w0"] and p["lines"][0]["text"] == "BANK"
    assert p["lines"][1] is page["lines"][1]
    assert p["words"][0]["joined_ids"] == ["w0", "w1", "w2", "w3"]
    assert perc["pages"][0] is page                    # the input is not changed
    plain = {"pages": [{"page": 1, "words": [other], "lines": []}]}
    assert LS.join(plain) is plain


def test_checker_reads_a_joined_word_as_printed():
    import fidelity_invariants as FI
    import openpyxl
    wb = openpyxl.Workbook()
    wb.active["A1"] = "CARSON BANK"
    pages = [{"page": 1, "words": _row(list("CARSON") + ["|"] + list("BANK"))}]
    R = FI.reading(pages, wb)
    assert "carson" in R["page_tokens"] and "bank" in R["page_tokens"]


@pytest.mark.parametrize("rel", [
    "tests/test_pdfs/round2/bank-statement-sample.pdf",
    "tests/test_pdfs/round2/SampleBill.pdf",
    "tests/test_pdfs/round2/feb2225.pdf",
    "tests/test_pdfs/round2/201403_cfpb_closing-disclosure_cover-H25B.pdf"])
def test_digital_pages_are_returned_verbatim(rel):
    import contextlib
    import io
    import perception as P
    with contextlib.redirect_stdout(io.StringIO()):
        perc = P.read_document(ROOT / rel)
    assert LS.join(perc) is perc
