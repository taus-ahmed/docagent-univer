"""RUN T21 P1: a printed choice box makes its text a form's answer, never
prose (T8 left `[X] will not allow ...` out of both downloads).

Invented page: two lines of plain prose, then a question whose two options
carry drawn boxes, each option running over two lines, then plain prose."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend" / "engine"))
import structure_geometry as G  # noqa: E402

PROSE = ["The garden is open to every visitor during the whole summer season and",
         "the gate is closed at night by the keeper of the house."]
ASK = ["If you leave the garden before noon the keeper",
       "[ ] will open, under some conditions, the small gate for you and for",
       "those who came with you on the same day.",
       "[X] will not open the small gate at any time of the day for you or",
       "those who came with you."]
AFTER = ["The keeper may also ask each visitor to leave the garden by the main",
         "gate when the weather is bad and the paths are wet."]


def _page(lines):
    words, out = [], []
    for li, text in enumerate(lines):
        x, ids, top = 40.0, [], 100.0 + 12 * li
        # the engine writes a drawn mark into the option's first word
        toks = [t.replace("~", " ") for t in text.replace("[ ] ", "[~]~").replace("[X] ", "[X]~").split(" ")]
        for t in toks:
            w = {"id": f"w{len(words)}", "text": t, "x0": x, "x1": x + 5.0 * len(t),
                 "top": top, "bottom": top + 10, "size": 10}
            words.append(w)
            ids.append(w["id"])
            x = w["x1"] + 2.5
        out.append({"id": f"l{li}", "word_ids": ids, "text": text, "x0": 40.0, "x1": x,
                    "top": top, "bottom": top + 10, "baseline": top + 10, "size": 10})
    return {"page": 1, "width": 612, "height": 792, "words": words, "lines": out}


def _kept(page):
    ids = G.choice_words(page)
    return [ln["text"] for ln in page["lines"] if set(ln["word_ids"]) <= ids]


def test_the_question_and_its_options_stay_and_the_prose_around_them_does_not():
    assert _kept(_page(PROSE + ASK + AFTER)) == ASK


def test_a_page_with_no_box_keeps_nothing_by_this_rule():
    assert G.choice_words(_page(PROSE + AFTER)) == set()


@pytest.mark.parametrize("after", [False, True])
def test_no_line_of_a_choice_is_a_paragraph(after):
    page = _page(PROSE + ASK + AFTER)
    fs = [G.features(page, ln) for ln in page["lines"]]
    n, m = len(PROSE), len(PROSE) + len(ASK)
    assert all(f["widget"] and not f["prose"] for f in fs[n:m])
    assert not any(f["widget"] for f in fs[:n] + fs[m:])
    start = m if after else 0
    assert G.paragraph_run(page["lines"], fs, start) == start + 2   # the prose still is


def test_a_word_in_square_brackets_is_no_box():
    page = _page(["the visitor [sic] may leave the garden at any time of the day and",
                  "come back to the garden on the same day."])
    assert G.choice_words(page) == set()


def test_organized_keeps_a_choice_cell_that_reads_like_a_sentence():
    import structure_engine as S
    txt = "[X] will not open the small gate at any time of the day for you."
    other = "the gate is closed at night by the keeper of the house and the garden."

    def c(row, text, wid, value=None):
        return dict(row=row, col=0, value=text if value is None else value, text=text, word_ids=[wid])
    cells = [c(0, "Visits", "w0"), c(1, txt, "w1"), c(5, other, "w2"), c(8, "12", "w3", 12)]
    out = dict(pages=[cells], excluded=[], plan_source={})
    S._prose_out(out, keep={"w1"})
    assert [x["text"] for x in out["pages"][0]] == ["Visits", txt, "12"]


# carry-in 2: one value wrapped in its column, against items stacked in it

def _stacked(second, beside=None):
    import structure_engine as S

    def w(i, text, x0, top):
        return dict(id=i, text=text, x0=x0, x1=x0 + 5.0 * len(text), top=top, bottom=top + 9)
    words = [w("a", "Northern", 40, 100), w("b", second, 40, 111), w("v", "9.00", 200, 100)]
    cells = [dict(row=1, col=0, role="value", _rk="table", value="Northern " + second, word_ids=["a", "b"]),
             dict(row=1, col=1, role="value", _rk="table", value=9, word_ids=["v"])]
    if beside:
        words.append(w("o", beside, 200, 111))
        cells[1]["word_ids"].append("o")
    S._mark_printed_lines(dict(pages=[cells]), dict(pages=[dict(words=words)]))
    return cells[0]


def test_a_wrapped_record_value_is_one_text_still_shown_wrapped():
    c = _stacked("harbour")
    assert c["value"] == "Northern harbour" and c["printed_chars"] == 8


@pytest.mark.parametrize("second,beside", [("410", None), ("harbour", "7.00")])
def test_items_stacked_in_a_record_cell_keep_their_break(second, beside):
    assert _stacked(second, beside)["value"] == "Northern\n" + second


def test_a_box_with_no_option_text_asks_nothing():
    page = _page(PROSE)
    page["words"].append(dict(id="sq", text="[ ]", x0=400.0, x1=410.0, top=80.0, bottom=90.0, size=10))
    page["lines"].insert(0, dict(id="lq", word_ids=["sq"], text="[ ]", x0=400.0, x1=410.0,
                                 top=80.0, bottom=90.0, baseline=90.0, size=10))
    assert G.choice_words(page) == set()


def test_a_choice_line_never_heads_a_table():
    f = dict(segs=[1, 2], seg_texts=["Under your terms, you", "are"], choice_part=True)
    assert not G.starts_table({}, [{}], [dict(G.features(_page(ASK), _page(ASK)["lines"][1]), **f)], 0, 8.0)


def test_form_data_around_an_option_is_not_part_of_its_question():
    page = _page(["Sale Price 180,000", "[X] Conventional", "Loan ID 0042"])
    assert _kept(page) == ["[X] Conventional"]


def test_a_square_drawn_on_running_words_is_no_option():
    page = _page([PROSE[0], "the gate is closed at [ ] night by the keeper of the house."])
    assert G.choice_words(page) == set()
