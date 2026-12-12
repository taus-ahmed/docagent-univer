"""RUN T21 7B (owner addition 2, run 78): a run of facts printed flush against
the right edge of the page's text and joined by printed separator marks
(`<code> | <badge> | <address>` in a letterhead, `<term> | <term> | <term>`
in a footer) is one right-aligned cell, keeping its band's fill, when its
pieces held a column no other cell needs. Synthetic geometry copied from a
real one-page draft (page text 14.4 .. 597.6 pt)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend" / "engine"))
import as_printed as AP  # noqa: E402

GRID = [14.4, 94.0, 148.0, 202.0, 300.0, 339.0, 395.0, 440.0, 500.0, 597.6]   # 9 columns
DARK, LIGHT = "534AB7", "F1EFE8"


def _cell(row, col, text, x0, x1, base, size=8.0, value=None, span=1, fill=None, role="kv"):
    words = [{"id": f"{text}@{x0}", "text": text, "x0": x0, "x1": x1,
              "top": base - size, "bottom": base, "size": size}]
    out = {"row": row, "col": col, "colspan": span, "rowspan": 1,
           "value": text if value is None else value, "text": text,
           "word_ids": [w["id"] for w in words], "page": 1, "role": role,
           "align": "left", "x0": x0, "x1": x1}
    if fill:
        out["fill"] = fill
    src = {"x0": x0, "x1": x1, "top": base - size, "bottom": base, "size": size,
           "words": words, "page": 1, "text": text}
    return out, src


def _bar(x0, base):
    return {"id": f"bar@{x0}", "text": "|", "x0": x0, "x1": x0 + 2.08, "top": base - 8, "bottom": base}


def _doc(head_fill2=DARK, marks=True, amount_in_run=False, wide_body=False):
    cells = [
        _cell(0, 0, "FIRST NATIONAL BANK", 14.4, 222.78, 23.9, size=11.0, span=5, fill=DARK),
        _cell(0, 4, "ABA:", 323.98, 342.22, 23.3, fill=DARK, role="kv:label"),
        _cell(0, 5, "021000021", 344.44, 384.47, 23.3, fill=DARK, role="kv:value"),
        _cell(0, 6, "Member FDIC", 395.45, 445.67, 23.3, span=2, fill=head_fill2),
        _cell(0, 7, "330 Madison Ave", 456.65, 597.6, 23.3, span=2, fill=DARK),
        _cell(2, 0, "Date:", 14.4, 33.52, 53.5, role="kv:label"),
        _cell(2, 1, "April 30", 35.74, 85.1, 53.5),
        _cell(2, 2, "Valid Through:", 94.0, 146.02, 53.5),
        _cell(2, 3, "October 30", 148.25, 190.06, 53.5),
        _cell(2, 4, "DEMAND DRAFT", 202.17, 409.83, 54.7, size=14.0, span=3),
        _cell(2, 7, "DD No:", 486.91, 513.14, 53.5, role="kv:label"),
        _cell(2, 8, "DD-0538", 515.36, 597.6, 53.5, role="kv:value"),
        _cell(7, 0, "Brightline Ltd.", 14.4, 184.31, 120.4, size=11.0),
        _cell(7, 6, "USD", 439.5, 469.06, 119.5, size=14.0),
        _cell(7, 8, "$18,740.00", 476.84, 546.9, 119.5, size=14.0, value=18740.0),
        _cell(17, 0, "A021000021A", 14.4, 144.9, 316.2, size=7.5, span=5, fill=LIGHT),
        _cell(17, 5, "PAYABLE AT PAR", 339.05, 402.41, 316.2, size=7.5, fill=LIGHT),
        _cell(17, 6, "NON-TRANSFERABLE", 412.69, 491.45, 316.2, size=7.5, span=2, fill=LIGHT),
        _cell(17, 7, "1,250.00" if amount_in_run else "NOT VALID AFTER EXPIRY", 501.74, 597.6,
              316.2, size=7.5, span=2, fill=LIGHT, value=1250.0 if amount_in_run else None),
    ]
    if wide_body:
        cells.append(_cell(9, 8, "far right note", 560.0, 640.0, 140.0))
    out = [c for c, _ in cells]
    src = [s for _, s in cells]
    bars = [_bar(388.92, 23.3), _bar(450.12, 23.3), _bar(406.57, 316.2), _bar(495.62, 316.2)]
    excluded = [{"page": 1, "id": b["id"], "text": "|", "reason": AP.SEPARATOR_REASON}
                for b in bars] if marks else []
    perc = {"pages": [{"page": 1, "words": bars}]}
    return out, src, [list(GRID)], [{1}], excluded, perc


def _run(*a, stack=False):
    # run 80: the tests above the STACKED ones hold the JOIN variant
    was, AP.FLUSH_RIGHT_RUNS = AP.FLUSH_RIGHT_RUNS, True
    st, AP.STACK_FACTS = AP.STACK_FACTS, stack
    try:
        AP._flush_right_runs(*a)
    finally:
        AP.FLUSH_RIGHT_RUNS, AP.STACK_FACTS = was, st
    return a[0]


def _row(out, r):
    return sorted((c["col"], c.get("colspan", 1), c["text"]) for c in out if c["row"] == r)


def test_letterhead_and_footer_runs_one_cell_each_and_a_column_freed():
    out, src, g, pages, excl, perc = _doc()
    _run(out, src, g, pages, excl, perc)
    assert len(g[0]) - 1 == 8 and excl == []                 # column F freed; marks in the cells
    assert _row(out, 0) == [(0, 4, "FIRST NATIONAL BANK"),  # the name's span trimmed at E
                            (4, 4, "ABA: 021000021 | Member FDIC | 330 Madison Ave")]
    head = [c for c in out if c["row"] == 0 and c["col"] == 4][0]
    assert head["align"] == "right" and head["fill"] == DARK
    foot = [c for c in out if c["row"] == 17 and c["col"] > 0]
    assert [c["text"] for c in foot] == ["PAYABLE AT PAR | NON-TRANSFERABLE | NOT VALID AFTER EXPIRY"]
    assert foot[0]["fill"] == LIGHT and foot[0]["col"] + foot[0]["colspan"] - 1 == 7
    assert len(out) == len(src) == 14                        # 19 cells, 5 pieces joined


def test_label_value_pair_without_a_mark_stays_apart():
    out, src, g, pages, excl, perc = _doc()
    _run(out, src, g, pages, excl, perc)
    assert [t for _c, _s, t in _row(out, 2)][-2:] == ["DD No:", "DD-0538"]


def test_switch_off_changes_nothing():
    out, src, g, pages, excl, perc = _doc()
    before = [dict(c) for c in out]
    was, AP.FLUSH_RIGHT_RUNS = AP.FLUSH_RIGHT_RUNS, False
    try:
        AP._flush_right_runs(out, src, g, pages, excl, perc)
    finally:
        AP.FLUSH_RIGHT_RUNS = was
    assert out == before and len(g[0]) - 1 == 9


def test_no_printed_mark_changes_nothing():
    out, src, g, pages, excl, perc = _doc(marks=False)
    before = [dict(c) for c in out]
    _run(out, src, g, pages, excl, perc)
    assert out == before


def test_pieces_on_two_grounds_stay_apart():
    out, src, g, pages, excl, perc = _doc(head_fill2=LIGHT)
    _run(out, src, g, pages, excl, perc)
    assert len(_row(out, 0)) == 5                            # the head run is refused


def test_a_figure_in_the_run_keeps_it_apart():
    out, src, g, pages, excl, perc = _doc(amount_in_run=True)
    _run(out, src, g, pages, excl, perc)
    assert len(_row(out, 17)) == 4                           # the footer run is refused


def test_run_short_of_the_text_right_edge_is_not_flush():
    out, src, g, pages, excl, perc = _doc(wide_body=True)
    _run(out, src, g, pages, excl, perc)
    assert len(_row(out, 0)) == 5 and len(_row(out, 17)) == 4


# RUN T21 7B (run 80): STACKED facts - each fact of a marked run on a row of its own


def test_stacked_run_one_fact_per_row_nothing_joined():
    out, src, g, pages, excl, perc = _doc()
    _run(out, src, g, pages, excl, perc, stack=True)
    assert len(excl) == 4 and len(out) == len(src) == 19     # marks stay listed, no cell joined
    # letterhead: the label/value pair on the run's row, in the last two columns
    assert _row(out, 0)[-2:] == [(6, 1, "ABA:"), (7, 1, "021000021")]
    assert [t for _c, _s, t in _row(out, 1)] == ["Member FDIC"]
    assert [t for _c, _s, t in _row(out, 2)] == ["330 Madison Ave"]
    assert [t for _c, _s, t in _row(out, 4)][-2:] == ["DD No:", "DD-0538"]   # body moved down 2
    foot = sorted((c["row"], c["text"]) for c in out if c["row"] >= 19 and c["col"] > 0)
    assert [t for _r, t in foot] == ["PAYABLE AT PAR", "NON-TRANSFERABLE", "NOT VALID AFTER EXPIRY"]
    assert len({r for r, _t in foot}) == 3
    assert not any(" | " in c["text"] for c in out)
    assert len(g[0]) - 1 == 8                                # one column freed


def test_stacked_single_fact_right_aligned_to_the_last_column():
    out, src, g, pages, excl, perc = _doc()
    _run(out, src, g, pages, excl, perc, stack=True)
    last = len(g[0]) - 2
    for t in ("Member FDIC", "330 Madison Ave", "NON-TRANSFERABLE"):
        c = [c for c in out if c["text"] == t][0]
        assert c["align"] == "right" and c["col"] + c["colspan"] - 1 == last
