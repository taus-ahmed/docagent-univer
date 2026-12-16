"""RUN T22 step 8 (owner S1.2, S1.4): a balance-forward block solves the
figure a scan misread by one confusable digit, and the same figure printed a
second time on the page is read the same way. Synthetic geometry, neutral
figures; no document."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend" / "engine"))
sys.path.insert(0, str(ROOT / "backend"))

import self_check as C  # noqa: E402
import two_readers as T  # noqa: E402

# first 2,104.37 + 9,520.00 - 7,318.21 = last 4,306.16
FIRST, IN, OUT, LAST = "$2,104.37", "$9,520.00", "$7,318.21", "$4,306.16"


def word(i, text, x1=300.0, top=100.0):
    return {"id": f"w{i}", "text": text, "x0": x1 - 6 * len(text), "x1": x1, "top": top, "bottom": top + 10,
            "conf": 99.0, "origin": "ocr"}


def block(*texts, x1=300.0, pitch=16.0, top=100.0):
    return [word(i, t, x1=x1, top=top + pitch * i) for i, t in enumerate(texts)]


def doubt(w, other=""):
    return {"id": w["id"], "text": w["text"], "other": other}


def test_a_figure_the_block_solves_is_written_as_proved():
    p = {"page": 1, "words": block(FIRST, IN, "$7,313.21", LAST)}
    w = p["words"][2]
    bad = T._by_the_ledger(p, [doubt(w, "$7,318 Z1")])
    assert w["text"] == OUT and w["read_as"] == "$7,313.21"
    assert [(b["id"], b["now"], b["why"]) for b in bad] == [("w2", OUT, "proved")]


def test_the_same_figure_printed_again_is_read_the_same_way_and_stays_marked():
    ws = block(FIRST, IN, "$7,313.21", LAST)
    rep = word(9, "$7.313.21", x1=520.0, top=100.0)       # malformed, elsewhere on the page
    p = {"page": 1, "words": ws + [rep]}
    bad = T._by_the_ledger(p, [doubt(ws[2]), doubt(rep, "$7,212.21")])
    assert rep["text"] == OUT and rep["read_as"] == "$7.313.21"
    assert {b["id"]: b["why"] for b in bad} == {"w2": "proved", "w9": "same"}


def test_a_figure_that_adds_up_already_stays():
    p = {"page": 1, "words": block(FIRST, IN, OUT, LAST)}
    bad = T._by_the_ledger(p, [doubt(p["words"][2], "$7,313.21")])
    assert p["words"][2]["text"] == OUT and "why" not in bad[0]


def test_a_solution_more_than_one_confusable_digit_away_is_not_taken():
    p = {"page": 1, "words": block(FIRST, IN, "$7,312.21", LAST)}    # 2 is no twin of 8
    T._by_the_ledger(p, [doubt(p["words"][2])])
    assert p["words"][2]["text"] == "$7,312.21"


def test_a_short_figure_is_not_solved_a_chance_sum_is_no_proof():
    # 3.00 + 0.24 + 0.35 + 0.97 = 4.56, one digit from a printed 4.66
    p = {"page": 1, "words": block("3.00", "0.24", "0.35", "0.97", "4.66")}
    T._by_the_ledger(p, [doubt(p["words"][4])])
    assert p["words"][4]["text"] == "4.66"


def test_a_neighbour_read_two_ways_enters_with_each_reading():
    # RUN T23 R6 (was: such a block solved nothing). 9,820.00 gives 7,618.21,
    # two digits from the reading; 9,520.00 gives 7,318.21, one: ONE value
    ws = block(FIRST, IN, "$7,313.21", LAST)
    p = {"page": 1, "words": ws}
    T._by_the_ledger(p, [doubt(ws[2]), doubt(ws[1], "$9,820.00")])
    assert ws[2]["text"] == OUT and ws[1]["text"] == IN


def test_a_neighbour_whose_readings_give_two_solutions_solves_nothing():
    # 9,575.00 gives 7,373.21 (1 -> 7), 9,520.00 gives 7,318.21 (3 -> 8)
    ws = block(FIRST, IN, "$7,313.21", LAST)
    p = {"page": 1, "words": ws}
    T._by_the_ledger(p, [doubt(ws[2]), doubt(ws[1], "$9,575.00")])
    assert ws[2]["text"] == "$7,313.21"


def test_a_neighbour_read_without_its_point_still_reads_its_cents():
    # the live read: the minority reading drops the point (`$9,820 00`)
    ws = block(FIRST, IN, "$7,313.21", LAST)
    p = {"page": 1, "words": ws}
    b = doubt(ws[1], "$9,520 00")
    b["readings"] = ["$9,520 00", "$9,820 00", ""]
    T._by_the_ledger(p, [doubt(ws[2]), b])
    assert ws[2]["text"] == OUT


def test_without_readings_a_doubtful_neighbour_still_drops_its_block(monkeypatch):
    monkeypatch.setattr(T, "LEDGER_READINGS", False)
    ws = block(FIRST, IN, "$7,313.21", LAST)
    p = {"page": 1, "words": ws}
    T._by_the_ledger(p, [doubt(ws[2]), doubt(ws[1], "$9,820.00")])
    assert ws[2]["text"] == "$7,313.21"


def test_figures_far_apart_are_not_one_block():
    ws = block(FIRST, IN, "$7,313.21") + [word(3, LAST, top=100 + 16 * 2 + 10 * 8)]
    p = {"page": 1, "words": ws}
    T._by_the_ledger(p, [doubt(ws[2])])
    assert ws[2]["text"] == "$7,313.21"


def test_a_figure_no_reader_doubts_is_never_changed():
    p = {"page": 1, "words": block(FIRST, IN, "$7,313.21", LAST)}
    assert T._by_the_ledger(p, []) == [] and p["words"][2]["text"] == "$7,313.21"


def test_one_digit_apart_is_a_character_class():
    assert C.one_digit_apart("14,365.21", "14,355.21") and C.one_digit_apart("1.00", "7.00")
    assert not C.one_digit_apart("12.00", "13.00") and not C.one_digit_apart("165.21", "1,165.21")
