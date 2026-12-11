"""RUN T21 P2: three checks of the fidelity checker, on tiny hand-made pages.

  - I26: an amount broken over two lines of its drawn box, written as halves;
  - I27: an amount whose sign is not the page's;
  - I28: a drawn table cell whose text is on no sheet.
Each keeps its TRUE fault caught and stays silent on what only looks like it."""
from __future__ import annotations

import sys
from pathlib import Path

import openpyxl
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tests.harness import bootstrap as _bs  # noqa: E402

_bs.bootstrap()
import fidelity_invariants as FI  # noqa: E402


def _w(i, text, x0, x1, top, size=10.0):
    return {"id": i, "text": text, "x0": x0, "x1": x1, "top": top, "bottom": top + size, "size": size,
            "origin": "text", "bold": False}


def _run(words, rows, boxes=(), kind="as_printed"):
    page = {"page": 1, "width": 600, "height": 800, "words": words, "boxes": list(boxes), "lines": [], "removed": []}
    wb = openpyxl.Workbook()
    for r, row in enumerate(rows, 1):
        for c, v in enumerate(row, 1):
            fmt = None
            if isinstance(v, tuple):
                v, fmt = v
            cell = wb.active.cell(r, c, v)
            if fmt:
                cell.number_format = fmt
    got = FI.measure([page], wb, kind=kind)
    return got["I26"]["breaches"], got["I27"]["breaches"]


BOX = {"x0": 95, "x1": 160, "top": 95, "bottom": 130}
MONEY = '"$"#,##0.00'


def _broken(up="$41,300.", low="00", low_x=(100, 112), low_top=111.0, number=True):
    words = [_w(1, "Wages", 20, 60, 100), _w(2, up, 100, 145, 100), _w(3, low, *low_x, low_top)]
    return words + ([_w(4, "7", 148, 154, 100)] if number else [])


def test_i26_the_halves_of_a_broken_amount_are_caught():
    assert _run(_broken(), [["Wages", "$41,300."], [None, 0]], [BOX])[0] == 1
    assert _run(_broken("9264.1", "8"), [["Wages", 9264.1], ["Net", 8]], [BOX])[0] == 1
    assert _run(_broken("$41,300.", number=False), [["Wages", (41300, '"$"#,##0.')], [None, 0]], [BOX])[0] == 1


def test_i26_the_whole_amount_is_no_breach():
    assert _run(_broken(), [["Wages", (41300.0, MONEY)]], [BOX])[0] == 0
    assert _run(_broken(), [["Wages $41,300.00 a year"]], [BOX])[0] == 0


@pytest.mark.parametrize("kw,boxes", [
    ({}, []),                                                   # no box: a column of two entries
    ({"up": "12.50", "low": "0"}, [BOX]),                       # the upper one is whole
    ({"up": "40", "low": "10.00"}, [BOX]),                      # a count over an amount
    ({"low_x": (170, 182)}, [{**BOX, "x1": 200}]),              # beside it, not under it
    ({"low_top": 118.0}, [{**BOX, "bottom": 140}]),             # a line further down
])
def test_i26_two_entries_are_no_broken_amount(kw, boxes):
    words = _broken(**kw)
    assert _run(words, [["Wages", words[1]["text"]], [None, words[2]["text"]]], boxes)[0] == 0


def _dash(dash, gap_left, gap_right, amount="$10,250"):
    """`Deposit <dash> <amount>` with gaps in points, type 10 pt high."""
    d0 = 60 + gap_left
    a0 = d0 + 5 + gap_right
    return [_w(1, "Deposit", 20, 60, 100), _w(2, dash, d0, d0 + 5, 100), _w(3, amount, a0, a0 + 40, 100)]


@pytest.mark.parametrize("dash", ["-", "–", "−"])
def test_i27_a_lost_minus_is_caught(dash):
    assert _run(_dash(dash, 100, 2), [["Deposit", 10250]])[1] == 1
    assert _run(_dash(dash, 100, 2), [["Deposit", -10250]])[1] == 0


@pytest.mark.parametrize("printed", ["-35.25", "$-35.25", "(35.25)", "35.25-", "-$35.25"])
def test_i27_every_notation_of_a_minus(printed):
    words = [_w(1, "Fee", 20, 40, 100), _w(2, printed, 100, 140, 100)]
    assert _run(words, [["Fee", 35.25]])[1] == 1
    assert _run(words, [["Fee", -35.25]])[1] == 0


def test_i27_an_invented_minus_is_caught():
    words = [_w(1, "Deposit", 20, 60, 100), _w(2, "812.40", 100, 140, 100)]
    assert _run(words, [["Deposit", -812.4]])[1] == 1
    assert _run(words, [["Deposit", 812.4], ["Deposit", 812.4]])[1] == 0      # written twice


@pytest.mark.parametrize("left,right", [(3, 3), (100, 50)])
def test_i27_a_dash_that_can_be_read_both_ways_is_not_judged(left, right):
    assert _run(_dash("-", left, right), [["Deposit", 10250]])[1] == 0


def test_i27_both_signs_on_one_page():
    words = [_w(1, "In", 20, 40, 100), _w(2, "77.10", 100, 140, 100),
             _w(3, "Out", 20, 40, 120), _w(4, "-77.10", 95, 140, 120)]
    assert _run(words, [["In", 77.1], ["Out", -77.1]])[1] == 0
    assert _run(words, [["In", 77.1], ["Out", 77.1]])[1] == 1
    assert _run(words, [["In", 77.1], ["Out -77.10"]])[1] == 0                # as printed, inside a text


# -- I28 -----------------------------------------------------------------------------

SENTENCES = ("Vendor bank changes were accepted without a second approval.",
             "Spare keys of the store room could not be traced.")


def _table(drawn=True):
    words, boxes, i = [], [], 0
    for r, (no, s) in enumerate((("No.", "What was found during the visit"), ("A-1", SENTENCES[0]), ("A-2", SENTENCES[1]))):
        top = 100 + 20 * r
        i += 1
        words.append(_w(i, no, 24, 44, top + 5))
        x = 64
        for t in s.split():
            i += 1
            words.append(_w(i, t, x, x + 5 * len(t), top + 5))
            x += 5 * len(t) + 3
        boxes += [{"x0": 20, "x1": 60, "top": top, "bottom": top + 20},
                  {"x0": 60, "x1": 560, "top": top, "bottom": top + 20}]
    return words, boxes if drawn else []


def _i28(rows, drawn=True, note=None):
    words, boxes = _table(drawn)
    page = {"page": 1, "width": 600, "height": 800, "words": words, "boxes": boxes, "lines": [], "removed": []}
    wb = openpyxl.Workbook()
    for r, row in enumerate(rows, 1):
        for c, v in enumerate(row, 1):
            wb.active.cell(r, c, v)
    if note:
        wb.create_sheet("Layout check")["A1"] = note
    return FI.measure([page], wb, kind="organized")["I28"]["breaches"]


def test_i28_a_table_cells_sentence_left_out():
    head = ["No.", "What was found during the visit"]
    assert _i28([head, ["A-1", SENTENCES[0]], ["A-2", None]]) == 1
    assert _i28([head, ["A-1", SENTENCES[0]], ["A-2", None]], note=SENTENCES[1]) == 1      # listed, still lost
    assert _i28([head, ["A-1", None], ["A-2", None]]) == 2


def test_i28_silent_when_it_is_there_or_no_table_is_drawn():
    head = ["No.", "What was found during the visit"]
    assert _i28([head, ["A-1", SENTENCES[0]], ["A-2", SENTENCES[1]]]) == 0
    assert _i28([head, ["A-1", SENTENCES[0].replace(" a ", "\na ")], ["A-2", SENTENCES[1]]]) == 0
    assert _i28([head], drawn=False) == 0


def test_i28_labels_wrapped_side_by_side_in_one_box_are_read_down():
    words, boxes = _table()
    words = [w for w in words if w["top"] < 125]
    for k, (a, b) in enumerate((("Regular", "employee"), ("Pension", "plan"), ("Outside", "sick"))):
        words += [_w(50 + k, a, 70 + 60 * k, 105 + 60 * k, 142), _w(60 + k, b, 70 + 60 * k, 105 + 60 * k, 151)]
    words.append(_w(70, "A-2", 24, 44, 145))
    page = {"page": 1, "width": 600, "height": 800, "words": words, "boxes": boxes, "lines": [], "removed": []}

    def count(row):
        wb = openpyxl.Workbook()
        for c, v in enumerate(["No.", "What was found during the visit"], 1):
            wb.active.cell(1, c, v)
        wb.active["A2"], wb.active["B2"] = "A-1", SENTENCES[0]
        for c, v in enumerate(row, 1):
            wb.active.cell(3, c, v)
        return FI.measure([page], wb, kind="organized")["I28"]["breaches"]
    assert count(["A-2", "Regular\nemployee", "Pension\nplan", "Outside\nsick"]) == 0
    assert count(["A-2"]) == 1


# -- the engine: the answers of a ruled list ----------------------------------------------

def _list_page(labels, answers, drawn=True):
    words, boxes, lines, i = [], [], [], 0
    for r, (a, b) in enumerate(zip(labels, answers)):
        top, ids = 100 + 20 * r, []
        for text, x in ((a, 24), (b, 204)):
            for t in text.split():
                i += 1
                words.append(_w(i, t, x, x + 3 * len(t), top + 5))
                ids.append(i)
                x += 3 * len(t) + 2
        lines.append({"id": f"l{r}", "word_ids": ids, "top": top + 5, "bottom": top + 15, "size": 10.0,
                      "x0": 24, "x1": 500})
        boxes += [{"x0": 20, "x1": 200, "top": top, "bottom": top + 20},
                  {"x0": 200, "x1": 580, "top": top, "bottom": top + 20}]
    return {"page": 1, "words": words, "lines": lines, "boxes": boxes if drawn else []}


ANSWERS = ["Agreed. Two people will count next year.", "Noted. A written note will be prepared."]


def _kept(page):
    import ruled_rows as RR
    ids = RR.row_words({"pages": [page]})
    return " ".join(w["text"] for w in page["words"] if w["id"] in ids)


def test_the_answers_of_a_ruled_list_are_values():
    assert _kept(_list_page(["Stock count", "Estimates"], ANSWERS)) == " ".join(ANSWERS)


@pytest.mark.parametrize("labels,drawn", [
    (["Stock count", "Estimates"], False),                                   # nothing is ruled
    (["We thank the staff for their help.", "Our work was planned early."], True),      # two columns of sentences
    (["The staff counted the goods on their own and", "Estimates"], True),   # a cell of running text
])
def test_other_text_is_not_kept_as_an_answer(labels, drawn):
    assert _kept(_list_page(labels, ANSWERS, drawn)) == ""


def test_a_real_letters_answers_are_all_on_the_organized_sheet():
    """Property: a ruled row with a label has its answer (every one of them)."""
    src = ROOT / "tests" / "test_pdfs" / "MGMT-LTR-2024-001.pdf"
    if not src.exists():
        pytest.skip("not on disk")
    import perception as P
    from app.services.excel_organized import structure_result
    wb, _n, _m = structure_result([(src.name, None, str(src))], renderer="regular")
    assert FI.measure(P.read_document(src)["pages"], wb, kind="organized")["I28"]["breaches"] == 0


@pytest.mark.parametrize("text", ["~=~~", "~=~~ 12", "________________", "VIN ________ PLATE ________", "|||||",
                                  "Deposit ≈ 131", "*-.:;", "((~)) a"])
def test_i7_true_junk_is_still_seen(text):
    assert FI._junk(text, ())


@pytest.mark.parametrize("text", ["Acme Bank | Member FDIC", "| EIN:", "***-**-4821", "**-***8841", "EY (%)",
                                  "EAI ($) /", "(B)", "- -", "****7743 | 12 Main St"])
def test_i7_marks_a_page_prints_are_no_junk(text):
    """RUN T21 P4, checker corrections: each was reported and is printed so."""
    assert not FI._junk(text, ())
