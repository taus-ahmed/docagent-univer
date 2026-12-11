"""RUN T21 Phase 2 (run 25): two tables set a word space apart, and an amount
printed right before a label. Invented words only."""
from __future__ import annotations

from tests.harness import bootstrap as bs

bs.bootstrap()

import structure_engine as S  # noqa: E402
import structure_geometry as G  # noqa: E402


def _w(text, x0, x1, base):
    return dict(id=text + str(x0) + str(base), text=text, x0=x0, x1=x1, bottom=base, baseline=base, size=8)


def _rows(gap, word="Name"):
    return [[_w("Regular", 10, 40, 10 * k), _w("1,20%d.50" % k, 70, 100 - 0.3 * k, 10 * k),
             _w(word, 100 + gap, 125 + gap, 10 * k), _w("3%d.00" % k, 170, 190, 10 * k)] for k in range(4)]


def test_two_tables_set_a_word_space_apart_are_two_columns():
    head = [_w("Pay", 10, 25, -10), _w("Earnings", 70, 99, -10), _w("Tax", 106, 120, -10), _w("Now", 175, 190, -10)]
    got = G.columns_for(_rows(2.6), head, 6.7, 1.7)["columns"]
    assert len(got) == 4 and abs(got[2]["x0"] - 101.3) < 1.0


def test_a_unit_after_its_amount_under_one_heading_is_one_column():
    head = [_w("Pay", 10, 25, -10), _w("Electricity-used", 70, 126, -10), _w("Now", 175, 190, -10)]
    assert len(G.columns_for(_rows(2.6, "kWh"), head, 6.7, 1.7)["columns"]) == 3


def test_an_amount_before_a_label_is_not_part_of_it():
    seg = [_w("661.25", 10, 30, 0), _w("TOTAL:", 35, 60, 0), _w("2.52", 90, 110, 0)]
    got = [(" ".join(w["text"] for w in ws), r) for ws, r in S._split_pairs(seg)]
    assert got == [("661.25", "value"), ("TOTAL:", "label"), ("2.52", "value")]


def test_a_number_that_is_no_amount_stays_in_its_label():
    seg = [_w("401", 10, 20, 0), _w("Plan:", 22, 40, 0), _w("yes", 50, 60, 0)]
    got = S._split_pairs(seg)
    assert len(got) == 2 and got[0][0][0]["text"] == "401"
