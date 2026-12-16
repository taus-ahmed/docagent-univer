"""RUN T23 R6 (owner S1.3): a doubtful date that breaks the order of its
sorted date column is put back by ONE confusable digit, and stays marked.
Synthetic geometry, neutral dates; no document."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend" / "engine"))
sys.path.insert(0, str(ROOT / "backend"))

import self_check as C  # noqa: E402
import two_readers as T  # noqa: E402


def word(i, text, x0=40.0, top=100.0):
    return {"id": f"w{i}", "text": text, "x0": x0, "x1": x0 + 6 * len(text), "top": top, "bottom": top + 10,
            "conf": 99.0, "origin": "ocr"}


def column(*texts, pitch=14.0):
    return [word(i, t, top=100 + pitch * i) for i, t in enumerate(texts)]


def doubt(w, other=""):
    return {"id": w["id"], "text": w["text"], "other": other}


def test_a_date_out_of_order_is_put_back_by_one_digit_and_stays_marked():
    ws = column("03/02/2021", "03/04/2021", "03/09/2021", "03/05/2021", "03/05/2021", "03/11/2021")
    p = {"page": 1, "words": ws}
    bad = T._by_the_dates(p, [doubt(ws[2])])            # printed 03/04 or 03/05? 9 is read for 0/6/8
    # one digit from 03/09: 03/00 (no date), 03/06, 03/08 - only... none lies in [03/04, 03/05]
    assert ws[2]["text"] == "03/09/2021" and "why" not in bad[0]
    ws = column("03/02/2021", "03/04/2021", "03/09/2021", "03/06/2021", "03/06/2021", "03/11/2021")
    p = {"page": 1, "words": ws}
    bad = T._by_the_dates(p, [doubt(ws[2])])
    assert ws[2]["text"] == "03/06/2021" and ws[2]["read_as"] == "03/09/2021"
    assert bad[0]["why"] == "ordered" and bad[0]["now"] == "03/06/2021"


def test_a_date_in_order_is_never_touched():
    ws = column("03/02/2021", "03/04/2021", "03/06/2021", "03/08/2021", "03/08/2021", "03/11/2021")
    bad = T._by_the_dates({"page": 1, "words": ws}, [doubt(ws[2], "03/08/2021")])
    assert ws[2]["text"] == "03/06/2021" and "why" not in bad[0]


def test_two_dates_in_order_one_digit_away_decide_nothing():
    # 03/18 read for 03/16 or 03/10 (8 for 6, 8 for 0): both fall in [03/10, 03/16]
    ws = column("03/02/2021", "03/10/2021", "03/18/2021", "03/16/2021", "03/16/2021", "03/21/2021")
    T._by_the_dates({"page": 1, "words": ws}, [doubt(ws[2])])
    assert ws[2]["text"] == "03/18/2021"


def test_a_column_that_is_not_sorted_decides_nothing():
    ws = column("03/09/2021", "03/02/2021", "03/09/2021", "03/06/2021", "03/12/2021", "03/04/2021")
    T._by_the_dates({"page": 1, "words": ws}, [doubt(ws[2])])
    assert ws[2]["text"] == "03/09/2021"


def test_a_doubtful_neighbour_decides_nothing():
    ws = column("03/02/2021", "03/04/2021", "03/09/2021", "03/06/2021", "03/06/2021", "03/11/2021")
    T._by_the_dates({"page": 1, "words": ws}, [doubt(ws[2]), doubt(ws[3])])
    assert ws[2]["text"] == "03/09/2021"


def test_too_few_firm_dates_is_no_sorted_column():
    ws = column("03/04/2021", "03/09/2021", "03/06/2021", "03/11/2021")
    T._by_the_dates({"page": 1, "words": ws}, [doubt(ws[1])])
    assert ws[1]["text"] == "03/09/2021"


def test_day_month_and_month_day_must_agree():
    # a falling column read day/month: 30/06 ... the date 30/08 out of order
    ws = column("30/06/2021", "29/06/2021", "28/08/2021", "27/06/2021", "26/06/2021", "25/06/2021")
    T._by_the_dates({"page": 1, "words": ws}, [doubt(ws[2])])
    assert ws[2]["text"] == "28/06/2021"


def test_another_column_is_not_this_column():
    ws = column("03/02/2021", "03/04/2021", "03/09/2021", "03/06/2021", "03/06/2021", "03/11/2021")
    for w in ws[:2] + ws[3:]:
        w["x0"] += 200.0
        w["x1"] += 200.0
    T._by_the_dates({"page": 1, "words": ws}, [doubt(ws[2])])
    assert ws[2]["text"] == "03/09/2021"


def test_switch_off_is_t22(monkeypatch):
    monkeypatch.setattr(T, "DATE_ORDER", False)
    ws = column("03/02/2021", "03/04/2021", "03/09/2021", "03/06/2021", "03/06/2021", "03/11/2021")
    T._by_the_dates({"page": 1, "words": ws}, [doubt(ws[2])])
    assert ws[2]["text"] == "03/09/2021"


def test_date_key_reads_both_ways_and_year_first():
    assert C._date_key("03/09/2021", "md") == (2021, 3, 9)
    assert C._date_key("03/09/2021", "dm") == (2021, 9, 3)
    assert C._date_key("2021-03-09", "dm") == (2021, 3, 9)
    assert C._date_key("13/09/2021", "md") is None
