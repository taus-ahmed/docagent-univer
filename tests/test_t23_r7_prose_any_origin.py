"""RUN T23 R7: paragraphs out of both downloads.

`structure_geometry._prose_between` turns a label/value region standing next
to running text into running text when its lines read as sentences. It read
scanned pages only, so a digital page of two-column fine print (each printed
line joins both columns) was copied cell by cell while its scan was left out.
With `PROSE_BETWEEN_ANY_ORIGIN` the rule reads every page. Synthetic geometry
only; no document's words."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "backend", ROOT / "backend" / "engine"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import structure_geometry as G  # noqa: E402

SENTENCE = "lorem ipsum dolor sit amet consectetur adipiscing elit sed do".split()


def _page(line_texts, origin=None):
    words, lines = [], []
    for li, text in enumerate(line_texts):
        ids = []
        for wi, t in enumerate(text.split()):
            wid = f"w{li}_{wi}"
            w = {"id": wid, "text": t, "x0": 40.0 + 30 * wi, "x1": 65.0 + 30 * wi,
                 "top": 100.0 + 10 * li, "bottom": 108.0 + 10 * li}
            if origin:
                w["origin"] = origin
            words.append(w)
            ids.append(wid)
        lines.append({"id": f"l{li}", "word_ids": ids})
    return {"page": 1, "words": words, "lines": lines}


def _regions(kinds_lines):
    return [{"id": f"r{i}", "kind": k, "line_ids": [f"l{j}" for j in ls]}
            for i, (k, ls) in enumerate(kinds_lines)]


def _run(texts, plan, origin=None, on=True, monkeypatch=None):
    monkeypatch.setattr(G, "PROSE_BETWEEN_ANY_ORIGIN", on)
    page = _page(texts, origin)
    regions = _regions(plan)
    G._prose_between(page, regions)
    return [r["kind"] for r in regions]


PROSE = " ".join(SENTENCE)
SHORT = "ipsum dolor"


def test_a_digital_sentence_region_between_notes_is_running_text(monkeypatch):
    texts = [PROSE, PROSE + " " + PROSE, PROSE, PROSE]
    plan = [("note", [0]), ("kv", [1, 2]), ("note", [3])]
    assert _run(texts, plan, origin=None, on=True, monkeypatch=monkeypatch) == ["note", "note", "note"]


def test_old_code_left_the_digital_region_as_label_value(monkeypatch):
    """Fails on the new rule by design: the switch OFF is the T22 behaviour."""
    texts = [PROSE, PROSE + " " + PROSE, PROSE, PROSE]
    plan = [("note", [0]), ("kv", [1, 2]), ("note", [3])]
    assert _run(texts, plan, origin=None, on=False, monkeypatch=monkeypatch) == ["note", "kv", "note"]


def test_a_scan_region_is_judged_as_before(monkeypatch):
    texts = [PROSE, PROSE, PROSE]
    plan = [("note", [0]), ("kv", [1]), ("note", [2])]
    for on in (False, True):
        assert _run(texts, plan, origin="ocr", on=on, monkeypatch=monkeypatch) == ["note", "note", "note"]


def test_a_region_holding_an_amount_with_cents_stays(monkeypatch):
    texts = [PROSE, PROSE + " 1,204.50", PROSE]
    plan = [("note", [0]), ("kv", [1]), ("note", [2])]
    assert _run(texts, plan, on=True, monkeypatch=monkeypatch)[1] == "kv"


def test_short_label_lines_stay_label_value(monkeypatch):
    texts = [PROSE, "Lorem: ipsum", "Dolor: 12345", "Sit amet: consectetur", PROSE]
    plan = [("note", [0]), ("kv", [1, 2, 3]), ("note", [4])]
    assert _run(texts, plan, on=True, monkeypatch=monkeypatch)[1] == "kv"


def test_a_region_not_beside_running_text_stays(monkeypatch):
    texts = [PROSE, PROSE]
    plan = [("kv", [0]), ("table", [1])]
    assert _run(texts, plan, on=True, monkeypatch=monkeypatch)[0] == "kv"


def test_a_long_line_of_figures_or_codes_is_not_a_sentence(monkeypatch):
    texts = [PROSE, "A1 B2 C3 D4 E5 F6 G7 H8 J9", PROSE]
    plan = [("note", [0]), ("kv", [1]), ("note", [2])]
    assert _run(texts, plan, on=True, monkeypatch=monkeypatch)[1] == "kv"


def test_a_heading_line_between_paragraphs_stays(monkeypatch):
    texts = [PROSE, "Lorem Ipsum Dolor", PROSE]
    plan = [("note", [0]), ("kv", [1]), ("note", [2])]
    assert _run(texts, plan, on=True, monkeypatch=monkeypatch)[1] == "kv"


def test_a_capitalised_field_row_with_a_code_is_not_a_sentence(monkeypatch):
    """A label and its value in capitalised words (a place name, an office)
    holds mostly letters but has no sentence case: it stays label/value.
    On the unguarded rule this row was left out as running text."""
    texts = [PROSE, "Lorem Ipsum 700100 - Dolor Sit Amet for Lorem Ipsum Office", PROSE]
    plan = [("note", [0]), ("kv", [1]), ("note", [2])]
    assert _run(texts, plan, on=True, monkeypatch=monkeypatch)[1] == "kv"


def test_sentence_case(monkeypatch):
    w = lambda s: [{"text": t} for t in s.split()]  # noqa: E731
    assert G._sentence_case(w("we will tell you the Results within days"))
    assert not G._sentence_case(w("What To Do If You Think You Find A Mistake"))
    assert not G._sentence_case(w("123 456 -"))
    # a worksheet instruction: 4 of 10 letter words lowercase -> running text
    assert G._sentence_case(w("C. Total of lines B J. Total of lines I"))
    # a field row: 1 of 9
    assert not G._sentence_case(w("Lorem Ipsum 700100 - Dolor Sit Amet for Lorem Ipsum Office"))


def test_half_sentences_and_a_long_label_line_stays(monkeypatch):
    """`rest` lines longer than 5 words keep the region (a sentence beside a
    field row is not running text)."""
    texts = [PROSE, PROSE, "Lorem: 1 ipsum: 2 dolor: 3", PROSE]
    plan = [("note", [0]), ("kv", [1, 2]), ("note", [3])]
    assert _run(texts, plan, on=True, monkeypatch=monkeypatch)[1] == "kv"
