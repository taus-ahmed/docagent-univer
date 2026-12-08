"""RUN T18, phase 5: the path without a template, on invented pages. A table going
on over the page under its whole heading block, the names values get, two bare
totals, totals that are not there, and blocks printed side by side."""
from __future__ import annotations

import contextlib
import io
from decimal import Decimal

import pytest

from tests.harness import bootstrap as bs

bs.bootstrap()


def _line(text, page=1, gaps=(), y=100.0):
    """Words 10 pt tall, 5 pt a letter, 3 pt apart; `gaps`: word numbers with a wide gap before them."""
    out, x = [], 40.0
    for i, t in enumerate(text.split()):
        x += 60 if i in gaps else 0
        out.append({"text": t, "x0": x, "x1": x + 5 * len(t), "top": y, "bottom": y + 10, "page": page})
        x += 5 * len(t) + 3
    return out


# ---------------------------------------------------------------- rows over a page break
HEAD = ["Monthly report", "Account 55 Page {} of 3", "TAKINGS BY TILL", "Till Average Gross", "Sale Items Amount"]


def _two_pages(second):
    from slot_extractor import select_region
    from text_layer import source_occurrences
    rows = {1: ["T901 4.10 12 80.15", "T902 5.20 10 70.25"], 2: ["T903 6.30 11 60.35", "T904 7.40 14 50.45"]}
    lines, loc = [], []
    for p, head in ((1, HEAD), (2, second)):
        lines += [_line(t.format(p), p) for t in head] + [_line(t, p) for t in rows[p]]
    for p, rs in rows.items():
        for t in rs:
            a, b, c, d = t.split()
            loc.append(({"Till": a, "Average": b, "Items": c, "Amount": d}, t, p, t, source_occurrences(lines, t)))
    return select_region(loc, lines, [], headers=["Till", "Average", "Items", "Amount"])


def test_a_table_under_its_whole_heading_block_again_goes_on():
    kept, left = _two_pages(HEAD)
    assert len(kept) == 4 and left is None


def test_a_table_under_another_title_is_another_table():
    kept, left = _two_pages([h.replace("TILL", "SHOP") for h in HEAD])
    assert len(kept) == 2 and left["left_out"] == 2


# ---------------------------------------------------------------- names
@pytest.mark.parametrize("text, gaps, value, want", [
    ("Brook Foods Inc. Date: 4 May 2031", (3,), "4 May 2031", "Date"),            # the next column's label only
    ("Account: XXXX-4411 Period: May 2031", (), "May 2031", "Period"),            # a value is no part of a label
    ("Tax office ref: K77", (), "K77", "Tax office ref"),
])
def test_a_label_is_the_words_beside_the_value(text, gaps, value, want):
    import printed_names as PN
    ln = _line(text, gaps=gaps)
    assert PN.field_label(value, text, [ln]) == want


@pytest.mark.parametrize("printed, name, less", [
    ("Date", "Invoice Date", True), ("No", "Cheque Number", True), ("Due", "Due Date", True),
    ("Invoice", "Invoice Number", False), ("Date", "Payee", False), ("Acct No", "Account Number", False)])
def test_a_bare_word_does_not_replace_a_name_that_says_more(printed, name, less):
    import printed_names as PN
    assert PN.says_less(printed, name) is less


def test_two_tables_that_each_end_in_total_have_two_totals():
    import shape_inference as I
    two = [{"name": n, "columns": ["What", "Amount"], "row_count": 3} for n in ("Earnings", "Deductions")]
    assert I._clean({"tables": two, "totals": ["Total", "Total", "Net pay"]})["totals"] == [
        "Total Earnings", "Total Deductions", "Net pay"]
    assert I._clean({"tables": two, "totals": ["Total"]})["totals"] == ["Total"]


# ---------------------------------------------------------------- sums
def _sums(column, total_on_2):
    import source_inventory as SI
    rows = [{"What": w, column: a, "_page": p, "_source": f"{w} {a}"} for w, a, p in (
        ("Ash", "10.00", 1), ("Birch", "20.00", 1), ("Cedar", "30.00", 2), ("Elm", "40.00", 2))]
    pages = [[_line(r["_source"], p) for r in rows if r["_page"] == p] for p in (1, 2)]
    pages[1].append(_line(f"Total {column} {total_on_2}", 2))
    slots = {"tables": [{"name": "Timber", "columns": [{"header": "What"}, {"header": column}]}]}
    return SI.row_sum_checks(slots, {"Timber": rows}, pages)


def test_a_page_without_a_total_is_not_said_to_disagree_with_it():
    assert _sums("Amount", "100.00") == []
    bad = _sums("Amount", "125.00")
    assert bad and all(m["printed"] for m in bad)          # still said, and the printed total with it


def test_averages_are_not_added_up():
    assert _sums("Average price", "25.00") == []


# ---------------------------------------------------------------- blocks side by side
def _slip(dy, labels=True, frame=True):
    """A box of labels beside two ruled tables whose rows are `dy` points lower."""
    import perception as P
    words, boxes, k = [], [], 0

    def word(t, x0, top, right=None):
        nonlocal k
        for part in t.split():
            w = 4.5 * len(part)
            a = right - w if right else x0
            words.append({"id": f"w{k}", "text": part, "x0": a, "x1": a + w, "top": top, "bottom": top + 9,
                          "baseline": top + 9, "size": 9.0, "rotation": 0, "origin": "text"})
            x0, k = x0 + w + 2.5, k + 1
    if labels:
        for i, (a, b) in enumerate((("Name:", "Ida Holm"), ("Staff no:", "00417"), ("Paid on:", "04/05/2031"), ("Code:", "88L"))):
            word(a, 50, 103 + 15 * i)
            word(b, 110, 103 + 15 * i)
        if frame:
            boxes.append((40, 215, 95, 180))
    for x, rows in ((230, [("Payment", "Amount"), ("Basic", "900.10"), ("Shift", "80.20"), ("Travel", "70.30")]),
                    (410, [("Stoppage", "Amount"), ("Levy", "60.40"), ("Union dues", "50.50"), ("Loan", "40.60")])):
        for i, (a, b) in enumerate(rows):
            y = 100 + dy + 17 * i
            boxes += [(x, x + 95, y, y + 17), (x + 95, x + 165, y, y + 17)]
            word(a, x + 5, y + 4)
            word(b, 0, y + 4, right=x + 160)
    h = [[a, b, y] for a, b, t, u in boxes for y in (t, u)]
    v = [[t, u, x] for a, b, t, u in boxes for x in (a, b)]
    page = {"page": 1, "width": 612.0, "height": 792.0, "words": words, "edges": {"h": h, "v": v}, "rules": [],
            "strokes": [], "removed": [], "side_split": None,
            "boxes": [{"x0": a, "x1": b, "top": t, "bottom": u, "fill": None} for a, b, t, u in boxes]}
    page["lines"] = P._lines_for(words, 1)
    return page


@pytest.mark.parametrize("dy, frame", [(0, True), (2, True), (4, True), (4, False)])
def test_a_box_of_labels_beside_two_tables(dy, frame):
    import structure_engine as S
    with contextlib.redirect_stdout(io.StringIO()):
        out = S.layout_document({"pages": [_slip(dy, frame=frame)]})
    cells = out["pages"][0]
    at = {}
    for c in cells:
        at.setdefault(str(c.get("text") or c.get("value")).strip(), []).append((c["row"], c["col"]))
    for a, b in (("Name:", "Ida Holm"), ("Staff no:", "00417"), ("Basic", "900.10"), ("Travel", "70.30"), ("Union dues", "50.50")):
        assert at[a][0][0] == at[b][0][0] and at[a][0][1] + 1 == at[b][0][1], (a, b, at)
    assert at["Payment"][0][1] == at["Basic"][0][1] == at["Travel"][0][1]
    assert at["Stoppage"][0][1] == at["Levy"][0][1] == at["Loan"][0][1]
    assert at["900.10"][0][1] in [c for _r, c in at["Amount"]]


def test_two_level_tables_alone_are_left_as_they_were():
    import structure_engine as S
    assert S._grid_bands(_slip(0, labels=False)) == []


def test_headings_stand_over_their_figures_when_one_is_a_year():
    import structure_engine as S
    words, cells = [], []

    def put(t, right, row, col):
        words.append({"id": f"w{len(words)}", "text": t, "x0": right - 5 * len(t), "x1": right, "top": 20 * row, "bottom": 20 * row + 9})
        cells.append({"row": row, "col": col, "text": t, "value": float(Decimal(t)) if t[0].isdigit() and row else t,
                      "word_ids": [words[-1]["id"]]})
    put("2031", 400, 0, 1)
    put("of_sales", 560, 0, 2)
    for r in range(1, 5):
        put("Line", 90, r, 1)
        put(f"{r}00.10", 400, r, 3)
        put(f"{r}.5", 560, r, 4)
    assert S._snap_periods(cells, {"words": words}) == 2
    assert [c["col"] for c in cells[:2]] == [3, 4]


def test_a_total_on_a_page_of_its_own_is_still_compared():
    import source_inventory as SI
    rows = [{"What": w, "Amount": a, "_page": p, "_source": f"{w} {a}"} for w, a, p in (
        ("Ash", "10.00", 1), ("Birch", "20.00", 1), ("Cedar", "30.00", 2), ("Elm", "40.00", 2))]
    pages = [[_line(r["_source"], p) for r in rows if r["_page"] == p] for p in (1, 2)] + [[_line("Total Amount 125.00", 3)]]
    slots = {"tables": [{"name": "Timber", "columns": [{"header": "What"}, {"header": "Amount"}]}]}
    got = SI.row_sum_checks(slots, {"Timber": rows}, pages)
    assert [(m["row_sum"], m["printed"]) for m in got] == [("100.00", ["125.00"])]
