"""RUN T18, phase 1B: no printed row is lost without a word.

Invented long lists: no amounts, dates in three words, rows of a dozen words.
None of them was seen by the figure checks, so an answer that left rows out
finished READY."""
from __future__ import annotations

import pytest

from tests import run_q_support as Q
from tests.test_t16_label_check import lines

import doc_boundaries as DB  # noqa: E402
import format_rules as FR  # noqa: E402
import label_check as L  # noqa: E402

HEADS = ["Badge", "Person", "Room", "Extension"]
XS = [56, 130, 300, 420]
FIRST = ["Ada", "Bo", "Cleo", "Dov", "Esme", "Finn", "Greta"]
LAST = ["Marsh", "Oakley", "Pruitt", "Quill", "Rowan"]


def people(n=60):
    return [(f"K{200 + i}", f"{FIRST[i % 7]} {LAST[i % 5]}", f"Room {i % 9}", f"ext {4000 + 7 * i}") for i in range(n)]


def book(tmp_path, rows, per=30):
    pages = []
    for k in range(0, len(rows), per):
        items = [(56, 780, "STAFF BOOK 9")]
        y = 765
        if not k:
            items += [(56, y, "Telephone list"), (56, y - 15, "Fernhollow Ltd")]
            y -= 30
        for r in [HEADS] + rows[k:k + per]:
            items += [(x, y, t) for x, t in zip(XS, r)]
            y -= 16
        pages.append(items)
    return Q.make_pdf(tmp_path / "book.pdf", pages, size=8)


def answer(rows, per=30):
    def give(prompt):
        return {"fields": {}, "tables": {Q.table_names(prompt)[0]: [
            {**dict(zip(HEADS, r)), "source": " ".join(r), "page": i // per + 1} for i, r in rows]}}
    return give


TPL = Q.template(fields=[], tables=[(None, HEADS)], doc_type="other")


def _ed(tmp_path, skip, *later):
    rows = people()
    pdf = book(tmp_path, rows)
    res = Q.run(pdf, TPL, answer([x for x in enumerate(rows) if x[0] not in skip]), *later)
    assert len(res) == 1, "the second page goes on with the list: one document"
    return res[0].extracted_data


def _rows(ed):
    return next((v for k, v in ed.items() if k.endswith("_rows") and v), [])


def test_every_row_read_says_nothing(tmp_path):
    ed = _ed(tmp_path, set())
    assert len(_rows(ed)) == 60 and not ed["attention"], ed["attention"]


@pytest.mark.parametrize("skip", [{40}, {0, 1, 2}, set(range(48, 60))])
def test_rows_the_answer_left_out_are_named_and_counted(tmp_path, skip):
    ed = _ed(tmp_path, skip)
    said = " ".join(a["text"] for a in ed["attention"])
    assert "in no cell" in said and f"K{200 + min(skip)}" in said
    assert ed["validation"]["conservation"]["lost_rows"] == len(skip)
    assert ed["completeness"]["lost"] == len(skip) and "missing from it" in ed["completeness"]["text"]
    assert ed["document_state"] == "NEEDS_ATTENTION"


def test_lost_rows_are_asked_for_once_more(tmp_path):
    rows, asked = people(), []

    def later(prompt):
        asked.append(prompt)
        return answer([x for x in enumerate(rows) if x[0] >= 30])(prompt)

    ed = _ed(tmp_path, set(range(48, 60)), later)
    assert any("RECOVERY REQUEST" in p and "K250" in p for p in asked)
    assert len(_rows(ed)) == 60 and not ed["attention"], ed["attention"]


def test_two_tables_with_the_same_headings_do_not_take_each_others_rows(tmp_path):
    heads = ["Posted", "Detail", "Amount"]
    a = [(f"04/{i + 1:02d}/2031", f"Gift {i}", f"{20 + i}.10") for i in range(5)]
    b = [(f"05/{i + 1:02d}/2031", f"Fare {i}", f"{70 + i}.45") for i in range(14)]
    items, y = [(56, 790, "Fernhollow Savings")], 770
    for title, rs in (("Money in", a), ("Money out", b)):
        items.append((56, y, title))
        for r in [heads] + rs:
            y -= 16
            items += [(x, y, t) for x, t in zip((56, 160, 400), r)]
        y -= 30
    pdf = Q.make_pdf(tmp_path / "two.pdf", [items], size=8)
    tpl = Q.template(fields=[], tables=[("Money in", heads), ("Money out", heads)], doc_type="other")
    row = lambda r: {**dict(zip(heads, r)), "source": " ".join(r), "page": 1}  # noqa: E731

    def first(prompt):
        n = Q.table_names(prompt)
        return {"fields": {}, "tables": {n[0]: [row(r) for r in a], n[1]: [row(r) for r in b]}}

    def later(prompt):                # asked again, the model gives every row of the page
        return {"fields": {}, "tables": {n: [row(r) for r in a + b] for n in Q.table_names(prompt)}}

    ed = Q.run(pdf, tpl, first, later)[0].extracted_data
    assert sorted(len(v) for k, v in ed.items() if k.endswith("_rows") and v) == [5, 14]


HEAD = "Tag Asset Site Cost"


@pytest.mark.parametrize("first,second,starts", [
    # a running head and the headings: the rows' numbers are no references
    (["RPT-40", "Asset list", "Fernhollow Ltd", HEAD, "FA-100 Kiln Yard 90.10"], ["RPT-40", HEAD, "FA-140 Lathe Shop 12.00"], [0]),
    (["Creditors", "Fernhollow Ltd", HEAD, "FA-100 Kiln Yard 90.10"], ["Creditors (continued)", HEAD, "FA-140 Lathe Shop 12.00"], [0]),
    # a letterhead, another reference and the same headings: another document
    (["Fernhollow Ltd", "Order PO-1001", HEAD, "a b c 90.10"], ["Fernhollow Ltd", "Order PO-2002", HEAD, "d e f 12.00"], [0, 1]),
    (["Fernhollow Ltd", "Order PO-1001", HEAD, "a b c 90.10"], ["Fernhollow Ltd", "Order", "PO-2002", HEAD, "d e f 12.00"], [0, 1]),
])
def test_a_page_that_goes_on_with_the_table_is_not_a_new_document(first, second, starts):
    rep = {}
    got, _ = DB.find_starts(["\n".join(first), "\n".join(second)], report=rep)
    assert got == starts and not rep.get("uncertain")


def test_three_pages_under_a_continued_heading_are_one_document():
    first = ["Creditors", "Fernhollow Ltd", HEAD, "C001 Kiln Yard 90.10"]
    rep = {}
    got, _ = DB.find_starts(["\n".join(x) for x in (first, ["List (continued)", HEAD, "C002 a b 1.00"],
                                                   ["List (continued)", HEAD, "C003 a b 1.00"])], report=rep)
    assert got == [0] and not rep.get("uncertain")


@pytest.mark.parametrize("label,found", [("Guarantor", "Dear"), ("Customer name", None), ("Tenant", None)])
def test_a_greeting_answers_only_who_is_written_to(label, found):
    page = lines([(0, "Fernhollow Clinic")], [], [(0, "Dear Ada Marsh")], [(0, "You have a balance of $40.00.")])
    assert L.wrong_label(label, "Ada Marsh", page) == found


@pytest.mark.parametrize("label,value,ok", [("Payment due", "11/08/2031", True), ("Payment by", "06/09/2031", True),
                                            ("Amount due", "11/08/2031", False), ("Payment due", "12/4.00", False)])
def test_a_payment_day_is_no_broken_figure(label, value, ok):
    assert FR.check_type(value, label)[0] is ok
