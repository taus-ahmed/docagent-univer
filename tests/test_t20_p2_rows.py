"""RUN T20 phase 2: rows and order (findings F2, F7).

Two rules, each stated for ANY page:
  * `engine/printed_rows.py`: items share a row when their vertical extents
    overlap by at least half of the smaller height, or the centre of one lies
    inside the other. Font size and baseline offset never split a printed
    line; a tall item never swallows two lines stacked beside it.
  * `structure_engine._column_positions`: a field printed on a record's
    continuation line is placed immediately after the nearest column of the
    record's main line that starts left of the field - by position.

Unit tests use tiny dicts (one detector each). The property test runs on the
committed real documents of the ratchet subset (no expected cell values)."""
from __future__ import annotations

import contextlib
import copy
import io
import statistics
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tests.test_fidelity_invariants import SUBSET, _boot  # noqa: E402

_boot()
import as_printed as AP  # noqa: E402
import printed_rows as PR  # noqa: E402
import structure_engine as SE  # noqa: E402


def _b(top, bottom, x0=0.0):
    return {"top": top, "bottom": bottom, "x0": x0}


# ---------------------------------------------------------------- unit
def test_a_small_label_beside_a_large_title_shares_its_row():
    # 14-pt title, 7-pt label printed on the same line: baselines 6 pt apart
    title, label = _b(42.0, 56.3), _b(43.1, 50.3, 500)
    assert PR.same_line(title, label)
    assert PR.group_rows([label, title]) == [[0, 1]]


def test_the_next_small_line_is_its_own_row():
    title, label, dates = _b(42.0, 56.3), _b(43.1, 50.3, 500), _b(54.4, 61.5, 480)
    assert PR.group_rows([title, label, dates]) == [[1, 0], [2]]


def test_two_lines_stacked_beside_a_tall_item_are_two_rows():
    tall, a, b = _b(0, 30), _b(2, 12, 300), _b(16, 26, 300)
    rows = PR.group_rows([tall, a, b])
    assert len(rows) == 2 and sorted(len(r) for r in rows) == [1, 2]


def test_side_by_side_panels_with_offset_pitch_do_not_chain():
    left = [_b(12 * i, 12 * i + 10) for i in range(5)]
    right = [_b(12 * i + 6, 12 * i + 16, 300) for i in range(5)]
    rows = PR.group_rows(left + right)
    assert len(rows) == 10


def test_a_line_with_a_rule_under_its_amount_stays_one_row():
    # the amount's box is a little taller (a double rule drawn under it is not
    # text; the glyph box sits 1.5 pt lower): one printed line
    label, amount = _b(100.0, 108.0), _b(101.5, 109.5, 400)
    assert PR.group_rows([label, amount]) == [[0, 1]]


def _cols(*xs):
    return [{"x0": x, "x1": x + 30} for x in xs]


def test_a_sub_line_field_goes_after_the_column_left_of_its_start():
    reg_out, syn_out = SE._column_positions(_cols(36, 90, 150, 220), 4, 1,
                                            ["CHECK DATE"], {"CHECK DATE": 48.6})
    assert reg_out == [0, 2, 3, 4] and syn_out == {"CHECK DATE": 1}


def test_sub_line_fields_follow_page_order():
    reg_out, syn_out = SE._column_positions(_cols(36, 90, 150), 3, 1, ["B", "A"],
                                            {"B": 160.0, "A": 95.0})
    order = sorted([(p, f"c{i}") for i, p in enumerate(reg_out)] +
                   [(p, k) for k, p in syn_out.items()])
    assert [k for _p, k in order] == ["c0", "c1", "A", "c2", "B"]


def test_a_field_left_of_every_column_leads():
    reg_out, syn_out = SE._column_positions(_cols(36, 90), 2, 1, ["X"], {"X": 10.0})
    assert syn_out == {"X": 0} and reg_out == [1, 2]


def test_unknown_position_or_column_groups_keep_the_field_last():
    assert SE._column_positions(_cols(36, 90), 2, 1, ["X"], {})[1] == {"X": 2}
    assert SE._column_positions(_cols(36, 90, 36, 90), 2, 2, ["X"], {"X": 50.0})[1] == {"X": 2}


def _oc(row, col, value, role="value"):
    return {"row": row, "col": col, "value": value, "role": role}


def test_a_total_is_found_by_arithmetic_not_by_its_label():
    from app.services.excel_organized import _total_rows
    cs = [_oc(0, 0, "Rent"), _oc(0, 1, 1200.0), _oc(1, 0, "Power"), _oc(1, 1, 80.5),
          _oc(2, 0, "Water"), _oc(2, 1, 19.5), _oc(3, 0, "Whatever it is called"), _oc(3, 1, 1300.0),
          _oc(4, 0, "Fee"), _oc(4, 1, 7.0), _oc(5, 0, "Other"), _oc(5, 1, 3.0),
          _oc(6, 0, "Total charges"), _oc(6, 1, 99.0)]
    got = _total_rows(cs)
    assert (3, 1) in got and (3, 0) in got          # sums the rows above it
    assert not any(r == 6 for r, _k in got)          # a "Total" label that sums nothing


def test_a_full_row_with_a_figure_that_sums_nothing_is_no_total():
    from app.services.excel_organized import _total_rows
    # quantity 2 = 1 + 1, but its price sums nothing
    cs = [_oc(r, 0, q) for r, q in enumerate([1.0, 1.0, 2.0, 5.0, 4.0])] + \
         [_oc(r, 1, p) for r, p in enumerate([9.99, 4.5, 3.25, 1.1, 8.0])]
    assert _total_rows(cs) == set()


def test_an_outer_total_sums_the_inner_amount_column():
    from app.services.excel_organized import _total_rows
    cs = [_oc(0, 0, "a"), _oc(0, 1, 10.0), _oc(1, 0, "b"), _oc(1, 1, 15.0),
          _oc(2, 0, "c"), _oc(2, 1, 5.0), _oc(3, 0, "sum"), _oc(3, 2, 30.0),
          _oc(4, 0, "d"), _oc(4, 1, 2.0), _oc(5, 0, "e"), _oc(5, 1, 6.0), _oc(6, 0, "f"), _oc(6, 1, 1.0)]
    assert (3, 2) in _total_rows(cs)


# ---------------------------------------------------------------- real documents
@pytest.fixture(scope="module")
def percs():
    import perception as P
    out = {}
    for rel in SUBSET:
        with contextlib.redirect_stdout(io.StringIO()):
            out[rel] = P.read_document(ROOT / rel)
    return out


@pytest.mark.parametrize("rel", SUBSET)
def test_one_printed_line_is_one_row(percs, rel):
    """Property over every page: two single-line cells on one printed line
    (vertical overlap) share a row, unless one of them shares its row with a
    cell that is NOT on a line with the other (two lines stacked beside a tall
    item)."""
    perc = copy.deepcopy(percs[rel])
    words = {(p["page"], w["id"]): w for p in perc["pages"] for w in p.get("words") or []}
    with contextlib.redirect_stdout(io.StringIO()):
        ld = AP.build(perc, Path(rel).stem)
    boxes = []
    for b in ld["sheets"][0]["blocks"]:
        for c in b["cells"]:
            ws = [words.get((c["page"], i)) for i in c.get("word_ids") or []]
            ws = [w for w in ws if w]
            if not ws or c.get("rowspan", 1) != 1 or "\n" in str(c.get("text") or ""):
                continue
            if any(not PR.same_line(a, b2) for a in ws for b2 in ws):
                continue                      # a cell joined over printed lines
            # RUN T21 7B (run 93, test correction): a cell is judged by its
            # BODY (median top / bottom of its words), the rule As Printed
            # states for a line - one taller marker set beside a heading must
            # not stretch the heading over the half-offset line next to it
            boxes.append({"page": c["page"], "row": c["row"],
                          "top": statistics.median(w["top"] for w in ws),
                          "bottom": statistics.median(w["bottom"] for w in ws)})
    by_row = {}
    for x in boxes:
        by_row.setdefault(x["row"], []).append(x)
    bad = []
    for i, a in enumerate(boxes):
        for b2 in boxes[i + 1:]:
            if a["page"] != b2["page"] or a["row"] == b2["row"] or not PR.same_line(a, b2):
                continue
            if any(not PR.same_line(c, b2) for c in by_row[a["row"]]) or \
                    any(not PR.same_line(c, a) for c in by_row[b2["row"]]):
                continue
            bad.append((a["page"], a["row"], b2["row"]))
    assert not bad, bad[:5]
