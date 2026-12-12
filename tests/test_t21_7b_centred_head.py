"""RUN T21 7B (owner addition 2, run 77): a letterhead line the page CENTRES
(`As of <date> | Doc No: <id>`) is one cell centred across the sheet's
columns, its pieces joined as printed (the separator mark comes back), when
the pieces held columns no other cell uses. Two centred lines printed
overlapping on one sheet row take a row each. A line that is not centred, a
row with a figure, or a line whose columns the body uses too stays as it is.
Synthetic geometry copied from a real balance sheet's head (page 612 pt)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend" / "engine"))
import as_printed as AP  # noqa: E402
import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def _rule_on():
    # RUN T21 7B (run 79): the switch ships OFF (I22); the rule itself is still tested
    # run 80: these tests hold the JOIN variant; the stacked one is tested below
    was, AP.CENTRED_HEAD = AP.CENTRED_HEAD, True
    st, AP.STACK_FACTS = AP.STACK_FACTS, False
    yield
    AP.CENTRED_HEAD, AP.STACK_FACTS = was, st

GRID = [40.0, 170.0, 300.0, 340.0, 500.0, 560.0]       # 5 columns


def _cell(row, col, text, x0, x1, base, size=9.0, value=None, role="kv", span=1):
    words = [{"id": f"{text}@{x0}", "text": text, "x0": x0, "x1": x1,
              "top": base - size, "bottom": base, "size": size}]
    out = {"row": row, "col": col, "colspan": span, "rowspan": 1,
           "value": text if value is None else value, "text": text,
           "word_ids": [w["id"] for w in words], "page": 1, "role": role,
           "align": "left", "x0": x0, "x1": x1}
    src = {"x0": x0, "x1": x1, "top": base - size, "bottom": base, "size": size,
           "words": words, "page": 1, "text": text}
    return out, src


def _doc(head, sep=True):
    cells = list(head) + [
        _cell(5, 0, "Cash", 52.8, 154.8, 157.2),
        _cell(5, 4, "$112,273", 521.7, 559.2, 157.2, value=112273),
        _cell(6, 0, "Inventory", 52.8, 120.0, 170.0),
        _cell(6, 4, "$680,000", 521.7, 559.2, 170.0, value=680000),
    ]
    out = [c for c, _ in cells]
    src = [s for _, s in cells]
    bar = {"id": "bar", "text": "|", "x0": 302.3, "x1": 304.7, "top": 98.7, "bottom": 107.7}
    excluded = [{"page": 1, "id": "bar", "text": "|", "reason": AP.SEPARATOR_REASON}] if sep else []
    perc = {"pages": [{"page": 1, "words": [bar]}]}
    return out, src, [list(GRID)], [{1}], excluded, perc


def DATE_LINE():
    return [_cell(1, 1, "As of June 30, 2024", 219.8, 299.8, 107.7),
            _cell(1, 2, "Doc No:", 307.2, 339.7, 107.7, role="kv:label"),
            _cell(1, 3, "BS-2024-Q2", 342.2, 392.2, 107.7, role="kv:value")]


def _run(*a):
    AP._centred_head_lines(*a)
    return a[0]


def test_centred_line_is_one_cell_centred_across():
    out, src, g, pages, excl, perc = _doc(DATE_LINE())
    _run(out, src, g, pages, excl, perc)
    head = [c for c in out if c["row"] == 1]
    assert len(head) == 1
    c = head[0]
    assert c["text"] == "As of June 30, 2024 | Doc No: BS-2024-Q2"
    assert (c["col"], c["align"]) == (0, "center") and c["colspan"] == len(g[0]) - 1
    assert len(g[0]) - 1 == 2 and excl == []            # B..D freed, the mark is in the cell
    assert len(out) == len(src) == 5


def test_no_separator_printed_joins_with_a_space():
    out, src, g, pages, excl, perc = _doc(DATE_LINE(), sep=False)
    _run(out, src, g, pages, excl, perc)
    assert [c["text"] for c in out if c["row"] == 1] == ["As of June 30, 2024 Doc No: BS-2024-Q2"]


def test_two_centred_lines_on_one_row_take_a_row_each():
    title = _cell(1, 2, "Nexus Global Trading LLC", 205.5, 406.5, 72.1, size=16.0, role="title")
    addr = _cell(1, 1, "142 West 57th Street", 174.0, 371.0, 75.5, size=8.0)
    ein = _cell(1, 3, "EIN: 47-3821654", 377.5, 438.0, 75.5, size=8.0)
    out, src, g, pages, excl, perc = _doc([title, addr, ein])
    _run(out, src, g, pages, excl, perc)
    rows = sorted((c["row"], c["text"]) for c in out if c["row"] in (1, 2))
    assert rows == [(1, "Nexus Global Trading LLC"), (2, "142 West 57th Street EIN: 47-3821654")]
    assert sorted(c["row"] for c in out if c["text"] in ("Cash", "Inventory")) == [6, 7]


def test_off_centre_line_stays():
    left = [_cell(1, 1, "As of June 30, 2024", 180.0, 260.0, 107.7),
            _cell(1, 2, "Doc No:", 307.2, 339.7, 107.7)]
    out, src, g, pages, excl, perc = _doc(left)
    _run(out, src, g, pages, excl, perc)
    assert len([c for c in out if c["row"] == 1]) == 2 and len(g[0]) - 1 == 5


def test_a_figure_row_is_never_joined():
    fig = [_cell(1, 1, "Total", 219.8, 299.8, 107.7),
           _cell(1, 3, "1,200", 342.2, 392.2, 107.7, value=1200)]
    out, src, g, pages, excl, perc = _doc(fig)
    _run(out, src, g, pages, excl, perc)
    assert len([c for c in out if c["row"] == 1]) == 2


def test_columns_the_body_uses_are_not_worth_a_join():
    body_mid = [_cell(1, 1, "As of June 30, 2024", 219.8, 299.8, 107.7),
                _cell(1, 4, "Doc", 342.2, 392.2, 107.7)]
    out, src, g, pages, excl, perc = _doc(body_mid)
    for c, s in (_cell(7, 1, "note", 180.0, 200.0, 190.0),):
        out.append(c)
        src.append(s)
    _run(out, src, g, pages, excl, perc)
    assert len([c for c in out if c["row"] == 1]) == 2


def test_switch_off():
    saved = AP.CENTRED_HEAD
    AP.CENTRED_HEAD = False
    try:
        out, src, g, pages, excl, perc = _doc(DATE_LINE())
        _run(out, src, g, pages, excl, perc)
        assert len([c for c in out if c["row"] == 1]) == 3
    finally:
        AP.CENTRED_HEAD = saved


def test_centred_heading_row_far_apart_stays_cells():
    heads = [_cell(1, 1, "Quantity", 180.0, 220.0, 107.7),
             _cell(1, 2, "Description", 280.0, 330.0, 107.7),
             _cell(1, 3, "Unit Price", 390.0, 432.0, 107.7)]
    out, src, g, pages, excl, perc = _doc(heads, sep=False)
    _run(out, src, g, pages, excl, perc)
    assert len([c for c in out if c["row"] == 1]) == 3


# RUN T21 7B (run 80): STACKED facts - each fact of a centred line on a row of its own


def _stacked(*a):
    AP.STACK_FACTS = True          # the fixture restores it
    return _run(*a)


def test_stacked_facts_one_per_row_pair_kept_two_cells():
    out, src, g, pages, excl, perc = _doc(DATE_LINE())
    _stacked(out, src, g, pages, excl, perc)
    rows = sorted((c["row"], c["col"], c["text"]) for c in out if c["row"] in (1, 2))
    assert rows == [(1, 0, "As of June 30, 2024"), (2, 0, "Doc No:"), (2, 1, "BS-2024-Q2")]
    one = [c for c in out if c["row"] == 1][0]
    assert one["align"] == "center" and one["colspan"] == len(g[0]) - 1
    assert len(excl) == 1                                   # the mark stays on the Layout check
    assert len(out) == len(src) == 7                        # nothing joined, nothing dropped
    assert sorted(c["row"] for c in out if c["text"] in ("Cash", "Inventory")) == [6, 7]
    assert len(g[0]) - 1 == 3                               # one column freed


def test_stacked_no_mark_is_one_fact_on_one_row():
    out, src, g, pages, excl, perc = _doc(DATE_LINE(), sep=False)
    _stacked(out, src, g, pages, excl, perc)
    assert sorted(c["col"] for c in out if c["row"] == 1) == [0, 1, 2]
    assert not [c for c in out if c["row"] == 2]
