"""RUN T21 P3 (I22): a line under a table's rows, not close, holding a lone
pair mark, in another type size and filling no figure column, is a note under
the table - not its last record (`Filed: <date> | Prepared by: <name>` under
a schedule). Run 57 had the rule without the pair mark; run 59 added it."""
from __future__ import annotations

from tests.harness import bootstrap as bs

bs.bootstrap()

import structure_geometry as G  # noqa: E402


def _page(lines):
    words, out = [], []
    for n, (size, pieces) in enumerate(lines):
        ids = []
        for k, (t, x1) in enumerate(pieces):
            wid = "w%d_%d" % (n, k)
            words.append(dict(id=wid, text=t, x0=x1 - 6 * len(t), x1=x1))
            ids.append(wid)
        out.append(dict(id="l%d" % n, word_ids=ids, size=size))
    return {"words": words, "lines": out}, out


ROWS = [(9.0, [("Gross", 80), ("1,200.00", 400)]),
        (9.0, [("Net", 80), ("980.00", 400)])]


def test_a_note_in_smaller_type_with_no_figure_in_the_column_ends_the_table():
    page, blk = _page(ROWS + [(7.5, [("Filed:", 60), ("April", 100), ("15,", 115), ("2024", 140),
                                     ("|", 150), ("Prepared", 200), ("by:", 215)])])
    assert G._note_under_rows(page, blk, 0, 2, [400.0])


def test_a_total_in_the_same_type_stays_a_row():
    page, blk = _page(ROWS + [(9.0, [("Total", 80), ("|", 100), ("2,180.00", 400)])])
    assert not G._note_under_rows(page, blk, 0, 2, [400.0])


def test_a_line_in_other_type_with_its_figure_in_the_column_stays_a_row():
    page, blk = _page(ROWS + [(7.5, [("Total", 80), ("|", 100), ("2,180.00", 401)])])
    assert not G._note_under_rows(page, blk, 0, 2, [400.0])


def test_a_small_size_difference_is_the_same_type():
    page, blk = _page(ROWS + [(8.6, [("Filed:", 60), ("|", 80), ("note", 120)])])
    assert not G._note_under_rows(page, blk, 0, 2, [400.0])


def test_a_line_in_other_type_with_no_pair_mark_stays_a_row():
    # run 59: run 57's rule cut a heading row in other type in two and moved a
    # paystub's figures a column right; a note under rows sets two facts
    # apart with a printed pair mark, a heading or a total line does not
    page, blk = _page(ROWS + [(7.5, [("Delivery", 60), ("Date", 100), ("Original", 200),
                                     ("Ticket", 240), ("No.", 260)])])
    assert not G._note_under_rows(page, blk, 0, 2, [400.0])


def test_a_mark_first_or_last_on_the_line_is_no_pair_mark():
    page, blk = _page(ROWS + [(7.5, [("|", 40), ("Filed:", 60), ("note", 120)])])
    assert not G._note_under_rows(page, blk, 0, 2, [400.0])
