"""RUN T16: the tables a template looks like it has (engine/table_suggest)."""
import pytest
import table_suggest as TG
import template_shape as TS


def grid(*rows, **kw):
    return {"cells": {f"{r},{c}": {"value": v} for r, row in enumerate(rows)
                      for c, v in enumerate(row) if v}, "merges": {}, **kw}


def bands(g):
    return [[c["header"] for c in b["columns"]] for b in TS.compute_shape(g)["repeat_bands"]]


def test_labels_in_a_c_e_are_one_table_without_its_spacers():
    g = grid(["Date", "", "Description", "", "Amount"], readTables=2)
    assert bands(g) == [["Date", "Description", "Amount"]]
    assert [c["col"] for c in TS.compute_shape(g)["repeat_bands"][0]["columns"]] == [0, 2, 4]


def test_two_pairs_side_by_side_are_two_tables():
    g = grid(["Earnings", "Amount", "", "Deductions", "Amount"], readTables=2)
    assert bands(g) == [["Earnings", "Amount"], ["Deductions", "Amount"]]


@pytest.mark.parametrize("rows", [
    [["Date", "", "Description", "", "Amount"]],
    [["Earnings", "Amount", "", "Deductions", "Amount"]]])
def test_a_template_saved_before_is_read_as_before(rows):
    old = grid(*rows)
    assert bands(old) == []
    assert TS.compute_shape({**old, "readTables": 1}) == TS.compute_shape(old)


def test_a_form_of_labels_is_not_a_table():
    g = grid(["Name", "", "Date"], ["Address", "", "Phone"], ["Total", "", "Paid"], readTables=2)
    assert bands(g) == [] and len(TS.compute_shape(g)["field_slots"]) == 6
    assert bands(grid(["Name:", "", "Date:", "", "Total:"], readTables=2)) == []


def test_no_is_remembered_and_unsure_is_only_asked():
    g = grid(["Date", "", "Description", "", "Amount"], readTables=2)
    s = TG.suggestions(g)[0]
    g["notTables"] = [{k: s[k] for k in ("r1", "c1", "r2", "c2")}]
    assert TG.suggestions(g) == [] and bands(g) == []
    ask = TG.suggestions(grid(["Name", "", "Date"], readTables=2))
    assert len(ask) == 1 and not ask[0]["sure"]


def test_a_table_the_rules_already_see_is_not_suggested_again():
    g = grid(["Date", "Text", "Amount"], readTables=2)
    assert TG.suggestions(g) == [] and bands(g) == [["Date", "Text", "Amount"]]
