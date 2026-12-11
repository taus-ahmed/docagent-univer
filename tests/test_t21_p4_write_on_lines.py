"""RUN T21 Phase 4, step 5: underscores to write on are a drawn line, not a value."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend" / "engine"))
import structure_geometry as G  # noqa: E402
import write_on_lines as W  # noqa: E402


def page(*lines):
    """Lines of words, each word 6 pt a character with 6 pt between."""
    words, lns = [], []
    for k, texts in enumerate(lines):
        x, ids = 50.0, []
        for t in texts:
            i = f"w{len(words)}"
            words.append({"id": i, "text": t, "x0": x, "x1": x + 6 * len(t), "top": 100 + 14 * k,
                          "bottom": 110 + 14 * k})
            ids.append(i)
            x += 6 * len(t) + 6
        lns.append({"id": f"l{k}", "word_ids": ids, "text": " ".join(texts), "x0": 50.0, "x1": x - 6,
                    "top": 100 + 14 * k, "bottom": 110 + 14 * k, "size": 10.0})
    return {"pages": [{"page": 1, "width": 612, "height": 792, "words": words, "lines": lns}]}


def cells(perc):
    p = perc["pages"][0]
    return [[" ".join(w["text"] for w in s) for s in G.segments(p, ln, gut=1000)] for ln in p["lines"]]


BLANK = "_" * 20


@pytest.mark.parametrize("line, want", [
    (["PLATE", BLANK, "FUEL", BLANK], [["PLATE", "FUEL"]]),
    (["Name:" + BLANK, "Date:" + BLANK], [["Name:", "Date:"]]),
    (["Level", BLANK, "|", BLANK, "Meter", BLANK], [["Level", "Meter"]]),
    (["Sent", "______/______/______", "Keys"], [["Sent", "Keys"]]),
    ([BLANK, "Ann", "B.", "Roe"], [["Ann B. Roe"]]),
    ([BLANK, BLANK], []),
])
def test_the_line_goes_and_what_stands_behind_it_is_a_cell(line, want):
    assert cells(W.drop(page(line))) == want


def test_every_printed_word_stays_where_it_is():
    before = page(["Total", "of", "B:" + BLANK, "12.50"], ["file_name", "a__b"])
    after = W.drop(before)
    ws = {w["text"]: w for w in after["pages"][0]["words"]}
    assert set(ws) == {"Total", "of", "B:", "12.50", "file_name", "a__b"}
    old = {w["text"]: w for w in before["pages"][0]["words"]}
    assert all(ws[t]["x0"] == old[t]["x0"] for t in ("Total", "of", "12.50"))
    assert ws["B:"]["x1"] - ws["B:"]["x0"] == 12


def test_a_page_without_one_is_the_same_object_and_the_stored_reading_is_not_touched():
    p = page(["Total", "12.50"])
    assert W.drop(p) is p
    p = page(["Name", BLANK])
    W.drop(p)
    assert p["pages"][0]["lines"][0]["text"] == "Name " + BLANK and len(p["pages"][0]["words"]) == 2


def test_a_blank_inside_a_sentence_stays():
    p = page(["Call", "the", "office", "at", "____", "with", "questions"])
    assert cells(W.drop(p)) == [["Call the office at ____ with questions"]]
    assert cells(W.drop(page(["Call", "____", "Time", "____"]))) == [["Call", "Time"]]


def test_a_worksheet_of_blanks_is_still_seen():
    p = W.drop(page(["Add", "lines", BLANK], ["Subtract", "B", BLANK]))["pages"][0]
    assert G.fill_in_lines(p["lines"]) == 2


def test_a_stored_plan_that_names_the_line_stays_valid():
    p = W.drop(page(["Signed", "by"], [BLANK], ["Ann", "Roe"]))["pages"][0]
    assert p["blank_lines"] == ["l1"]
    plan = {"regions": [{"id": "r1", "kind": "kv", "line_ids": ["l0", "l1"]}, {"id": "r2", "kind": "note",
            "line_ids": ["l1"]}], "ignored": [{"line_id": "l2", "reason": "x"}]}
    got = W.plan_without(plan, p["blank_lines"])
    assert [r["line_ids"] for r in got["regions"]] == [["l0"]] and got["ignored"] == plan["ignored"]
    assert plan["regions"][0]["line_ids"] == ["l0", "l1"]
