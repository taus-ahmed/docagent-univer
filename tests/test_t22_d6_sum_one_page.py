"""RUN T22 D6 (run 2): a sum check judges only the figures of ONE table on
ONE page. Synthetic pages, neutral text.

A file of several statements prints each statement's own totals; the rows of
a table read from one page are never compared with a total printed on
another page, so a right value is not marked Low by another table's total.
"""
from __future__ import annotations

from tests.contract.run_a_driver import words

import source_inventory as SI  # noqa: E402

SLOTS = {"fields": [], "tables": [{"name": "items", "columns": [
    {"header": "Description"}, {"header": "Amount"}]}]}


def _rows(page):
    return {"items": [
        {"Description": "ITEM-A", "Amount": "40.00", "_source": "ITEM-A 40.00", "_page": page},
        {"Description": "ITEM-B", "Amount": "60.00", "_source": "ITEM-B 60.00", "_page": page}]}


def test_a_total_on_another_page_is_not_this_tables_total():
    pages = [words(1, ["DESCRIPTION AMOUNT", "ITEM-A 40.00", "ITEM-B 60.00"]),
             words(2, ["OTHER STATEMENT", "ENTRY-X 250.00", "Total 250.00"])]
    assert SI.row_sum_checks(SLOTS, _rows(1), pages, [1, 2]) == []


def test_a_wrong_total_on_the_same_page_is_still_reported():
    pages = [words(1, ["DESCRIPTION AMOUNT", "ITEM-A 40.00", "ITEM-B 60.00",
                       "Total 110.00"]),
             words(2, ["OTHER STATEMENT", "ENTRY-X 250.00", "Total 250.00"])]
    out = SI.row_sum_checks(SLOTS, _rows(1), pages, [1, 2])
    assert [(m["row_sum"], m["printed"]) for m in out] == [("100.00", ["110.00"])]


def test_rows_with_no_known_page_keep_the_old_check():
    rows = {"items": [{k: v for k, v in r.items() if k != "_page"}
                      for r in _rows(1)["items"]]}
    pages = [words(1, ["ITEM-A 40.00", "ITEM-B 60.00"]),
             words(2, ["Total 110.00"])]
    out = SI.row_sum_checks(SLOTS, rows, pages, [1, 2])
    assert [m["printed"] for m in out] == [["110.00"]]
