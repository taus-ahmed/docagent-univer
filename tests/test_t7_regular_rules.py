"""RUN T7 Stage 4: the Regular rules added in T7, each on synthetic pages
that do not come from the corpus (different layouts of the same idea)."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tests.harness import bootstrap as bs  # noqa: E402

bs.bootstrap()

import perception as P  # noqa: E402
import structure_engine as S  # noqa: E402
from tests import t1_pdf  # noqa: E402


def _t(x, y, text, size=9):
    return {"x": x, "y": y, "text": text, "size": size}


def _lay(tmp_path, pages, name="d.pdf"):
    return S.layout_document(P.read_document(t1_pdf.make(tmp_path / name, pages)))


def _cells(lay):
    return [dict(c, _p=i) for i, pg in enumerate(lay["pages"]) for c in pg]


def _at(lay, text):
    for c in _cells(lay):
        if str(c["text"]) == text:
            return c
    raise AssertionError(f"{text!r} not placed: {[c['text'] for c in _cells(lay)]}")


def _out(lay):
    return {str(e.get("text")): str(e.get("reason")) for e in lay["excluded"]}


# ── one label with its value(s) under it is one row ──────────────────────────

@pytest.mark.parametrize("label,values", [
    ("Statement period", ["09/01/2026", "-", "09/30/2026"]),
    ("Billing cycle", ["03/01/2031", "-", "03/31/2031"]),
    ("Due date", ["04/15/2031"]),
])
def test_one_label_over_its_values_is_one_row(tmp_path, label, values):
    items = [_t(40, 740, "Northwind Trading", 16), _t(420, 744, label, 7)]
    x = 400
    for v in values:
        items.append(_t(x, 734, v, 8))
        x += 50 if len(v) > 2 else 10
    items += [_t(40, 680, "Item"), _t(200, 680, "Qty"), _t(300, 680, "Price"), _t(400, 680, "Total"),
              _t(40, 666, "Pens"), _t(200, 666, "2"), _t(300, 666, "1.50"), _t(400, 666, "3.00")]
    lay = _lay(tmp_path, [items])
    lab = _at(lay, label)
    first = _at(lay, values[0])
    assert first["row"] == lab["row"] and first["col"] == lab["col"] + 1


def test_a_strip_of_labels_over_values_keeps_two_rows(tmp_path):
    items = [_t(40, 700, "Opening"), _t(150, 700, "Paid in"), _t(260, 700, "Paid out"),
             _t(370, 700, "Closing"),
             _t(40, 688, "$1,000.00"), _t(150, 688, "$200.00"), _t(260, 688, "$50.00"),
             _t(370, 688, "$1,150.00")]
    lay = _lay(tmp_path, [items])
    assert _at(lay, "$1,000.00")["row"] == _at(lay, "Opening")["row"] + 1


@pytest.mark.parametrize("label,value", [("Branch:", "Elm Street Office"),
                                         ("Contact:", "(555)010-2000"),
                                         ("Agent:", "Maria Lopez")])
def test_a_colon_label_takes_the_one_piece_under_it(tmp_path, label, value):
    items = [_t(400, 720, label), _t(400, 709, value), _t(400, 680, "Other line here"),
             _t(40, 750, "Customer copy", 14)]
    lay = _lay(tmp_path, [items])
    assert _at(lay, value)["row"] == _at(lay, label)["row"]


# ── a subtitle directly under a title: no blank row ──────────────────────────

@pytest.mark.parametrize("title,sub", [("Acme Bank", "SAMPLE ONLY - NOT A REAL BANK"),
                                       ("Riverside Clinic", "Patient statement of account"),
                                       ("Blue Lake Co-op", "Member services")])
def test_a_subtitle_follows_its_title_without_a_blank_row(tmp_path, title, sub):
    items = [_t(40, 740, title, 18), _t(40, 726, sub, 7),
             _t(40, 680, "Name: J Doe"), _t(40, 666, "Ref: 1234567")]
    lay = _lay(tmp_path, [items])
    assert _at(lay, sub)["row"] == _at(lay, title)["row"] + 1


def test_a_line_far_under_a_title_keeps_its_blank_row(tmp_path):
    items = [_t(40, 740, "Acme Bank", 18), _t(40, 690, "Name: J Doe"), _t(40, 676, "Ref: 1234567")]
    lay = _lay(tmp_path, [items])
    assert _at(lay, "Name:")["row"] >= _at(lay, "Acme Bank")["row"] + 2


# ── page counters and running headers with a field ───────────────────────────

_BODY = ["Opening entries for the month", "Transfers between accounts",
         "Closing entries and notes", "Fees charged this period", "Interest earned"]


def _pages(n, header=None, counter_at=None,
           body=lambda k: [x for j in range(4) for x in (
               _t(40, 600 - 14 * j, f"{_BODY[(k + j) % 5]} {chr(65 + j)}"),
               _t(420, 600 - 14 * j, f"{10 * k + j}.{25 * j:02d}"))]):
    out = []
    for k in range(1, n + 1):
        it = list(body(k))
        if header:
            it.append(_t(40, 760, header))
        y = (counter_at or {}).get(k, 780)
        it.append(_t(480, y, f"Page {k} of {n}"))
        out.append(it)
    return out


@pytest.mark.parametrize("n,first_at", [(3, 780), (4, 700), (5, 650)])
def test_a_page_counter_is_left_out_on_every_page(tmp_path, n, first_at):
    lay = _lay(tmp_path, _pages(n, counter_at={1: first_at}))
    texts = {str(c["text"]) for c in _cells(lay)}
    assert not any(t.startswith("Page ") for t in texts), texts


@pytest.mark.parametrize("header", ["JANE ROE Account Number: 7788",
                                    "Policy No: 55-1234 Holder: K Lee",
                                    "Statement Date: 01/31/2031"])
def test_a_running_header_with_a_field_is_kept_once(tmp_path, header):
    """RUN T9 (4.3, owner's rule) REVERSED the T7 rule that kept a running
    header carrying a field on every page: repeated, it sat in the middle of
    a table carried over the page break. It is now kept once, on its first
    page, like any running header."""
    lay = _lay(tmp_path, _pages(3, header=header))
    pages_with = {c["_p"] for c in _cells(lay) if any(ch.isdigit() for ch in str(c["text"]))
                  and str(c["text"]) in header}
    assert pages_with == {0}


def test_a_running_header_without_a_field_is_kept_once(tmp_path):
    lay = _lay(tmp_path, _pages(3, header="CITY OF NOWHERE VENDOR REPORT"))
    assert sum(1 for c in _cells(lay) if "VENDOR REPORT" in str(c["text"])) == 1


# ── footnote marks ───────────────────────────────────────────────────────────

@pytest.mark.parametrize("mark,note", [("*", "* Indicates Break In Sequence"),
                                       ("**", "** Estimated figure, not audited"),
                                       ("*", "* Paid by electronic transfer")])
def test_a_footnote_mark_stays_on_its_token_and_its_note_is_left_out(tmp_path, mark, note):
    items = [_t(40, 700, "Number"), _t(140, 700, "Date"), _t(240, 700, "Amount"),
             _t(40, 686, "1001"), _t(140, 686, "01/02/31"), _t(240, 686, "$10.00"),
             _t(40, 672, "1004"), _t(64, 672, mark), _t(140, 672, "01/05/31"),
             _t(240, 672, "$22.00"),
             _t(40, 658, "1005"), _t(140, 658, "01/06/31"), _t(240, 658, "$5.00"),
             _t(40, 640, note, 8)]
    lay = _lay(tmp_path, [items])
    assert _at(lay, "1004" + mark)
    assert note in _out(lay) and "footnote" in _out(lay)[note]


# ── R5: a label wrapped over two lines ───────────────────────────────────────

@pytest.mark.parametrize("first,second,value,value_on_first", [
    ("Last Statement", "Date", "06/28/2031", True),
    ("Previous Closing", "Balance", "$1,204.50", True),
    ("Last Statement", "Date", "06/28/2031", False),
])
def test_a_label_wrapped_over_two_lines_is_one_label_with_its_value(
        tmp_path, first, second, value, value_on_first):
    # the label column is narrow: the second word would not fit before the
    # value (a label only wraps when it must)
    vx = 40 + 4.6 * len(first) + 14
    items = [_t(40, 740, "Summary", 14), _t(40, 700, "Opened"), _t(vx, 700, "01/02/2020")]
    if value_on_first:
        items += [_t(40, 686, first), _t(vx, 686, value), _t(40, 677, second)]
    else:
        items += [_t(40, 686, first), _t(40, 677, second), _t(vx, 677, value)]
    lay = _lay(tmp_path, [items])
    lab = _at(lay, f"{first} {second}")
    val = next(c for c in _cells(lay) if str(c["text"]).replace("$", "") == value.replace("$", "")
               or c["text"] == value)
    assert val["row"] == lab["row"] and val["col"] == lab["col"] + 1
