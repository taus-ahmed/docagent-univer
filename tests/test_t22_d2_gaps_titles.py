"""RUN T22 D2: section gaps and centred titles in As Printed. Synthetic
geometry, neutral text.

1. A white gap that holds one more line of the type below it, beyond the
   page's ordinary leading, is a blank row (`SECTION_GAP`). The old rule
   asked for 1.5 type sizes of white, absolute, so a tightly set page whose
   sections sit 1.4 sizes apart (ordinary gap 0.3) had no blank rows.
2. A lone title line the page centres over its content is centred across
   the columns the page uses (`CENTRED_TITLE`); before, only a drawn box
   gave a centre."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "backend", ROOT / "backend" / "engine"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import as_printed as AP  # noqa: E402


def rows(size=10.0, lead=3.0, section=14.0, n=4):
    """Two sections of `n` lines each, `lead` points of white between lines
    and `section` points between the sections: (lines, top, bottom, size)."""
    out, y = [], 100.0
    for s in range(2):
        for k in range(n):
            out.append(([len(out)], y, y + size, size))
            y += size + lead
        y += section - lead
    return out


def blanks(measured, on):
    old = AP.SECTION_GAP
    AP.SECTION_GAP = on
    try:
        ordinary = AP._ordinary_gap(measured)
        return [k for k, (a, b) in enumerate(zip(measured, measured[1:]), 1)
                if AP._blank_row_before(b[1] - a[2], b[3], ordinary)]
    finally:
        AP.SECTION_GAP = old


def test_a_section_gap_of_one_line_beyond_the_ordinary_leading_is_a_blank_row():
    m = rows(section=14.0)               # 1.4 sizes: under the old 1.5
    assert blanks(m, False) == []        # the fault: no blank row
    assert blanks(m, True) == [4]        # one, between the sections


def test_ordinary_lines_get_no_blank_row():
    m = rows(section=3.0)                # no section gap at all
    assert blanks(m, True) == []


def test_a_double_spaced_page_does_not_get_a_blank_row_per_line():
    # ordinary gap a whole line (10 pt white at 10 pt type), sections the
    # same plus 5 pt: under one size more than ordinary, no blank row
    m = rows(lead=10.0, section=15.0)
    assert blanks(m, True) == []
    m = rows(lead=10.0, section=21.0)    # 1.1 sizes more than ordinary
    assert blanks(m, True) == [4]


def test_the_old_absolute_rule_still_holds():
    m = rows(section=16.0)               # 1.6 sizes: the old rule
    assert blanks(m, False) == [4] and blanks(m, True) == [4]


def _cell(row, col, x0, x1, text, value=None):
    v = text if value is None else value
    return ({"page": 1, "row": row, "col": col, "colspan": 1, "align": "left",
             "text": text, "value": v},
            {"x0": x0, "x1": x1, "size": 12.0, "bottom": 0.0})


def _page():
    pairs = [
        _cell(0, 0, 250.0, 350.0, "Company name"),          # centred
        _cell(1, 0, 100.0, 180.0, "Left heading"),          # at the edge
        _cell(2, 0, 330.0, 500.0, "Right line"),            # right part
        _cell(3, 0, 100.0, 200.0, "item one"),
        _cell(3, 2, 450.0, 500.0, "1,234", 1234.0),          # first figure
        _cell(4, 0, 250.0, 350.0, "Below the figure"),      # not a title
    ]
    return [p[0] for p in pairs], [p[1] for p in pairs]


@pytest.mark.parametrize("on", [False, True])
def test_a_lone_centred_title_is_centred_across_the_page_columns(on, monkeypatch):
    monkeypatch.setattr(AP, "CENTRED_TITLE", on)
    monkeypatch.setattr(AP, "_drop_empty_columns", lambda *a, **k: None)
    out, src = _page()
    AP._centred_title_lines(out, src, [[0.0, 1.0, 2.0, 3.0]], [{1}])
    t = {c["text"]: c for c in out}
    if not on:                           # the old behaviour: left in A
        assert t["Company name"]["align"] == "left"
        return
    assert t["Company name"]["align"] == "center"
    assert (t["Company name"]["col"], t["Company name"]["colspan"]) == (0, 3)
    for k in ("Left heading", "Right line", "item one", "Below the figure"):
        assert t[k]["align"] == "left" and t[k]["colspan"] == 1
    assert t["Company name"]["row"] == 0 and t["Company name"]["value"] == "Company name"


def test_a_row_of_two_pieces_is_never_joined_or_centred(monkeypatch):
    monkeypatch.setattr(AP, "CENTRED_TITLE", True)
    monkeypatch.setattr(AP, "_drop_empty_columns", lambda *a, **k: None)
    out, src = _page()
    a, sa = _cell(0, 1, 360.0, 400.0, "second piece")
    out.append(a)
    src.append(sa)
    AP._centred_title_lines(out, src, [[0.0, 1.0, 2.0, 3.0]], [{1}])
    assert all(c["align"] == "left" for c in out)


# RUN T22 D2 run 2: the two faults of run 1's SECTION_GAP.
# (i) the white between a caption and its label inside ONE drawn box is never
#     a section gap; (ii) a section-gap blank row is opened only after the
#     passes that read runs of occupied rows as blocks, so it cuts no block.

def test_a_gap_inside_one_drawn_box_is_not_a_section_gap():
    box = {"x0": 0, "x1": 100, "top": 0, "bottom": 40}
    other = {"x0": 0, "x1": 100, "top": 50, "bottom": 90}
    caption = [{"box": box, "text": "Caption"}]
    label = [{"box": box, "text": "Label words"}]
    assert AP._same_box(caption, label)
    assert not AP._same_box(caption, [{"box": other, "text": "Next box"}])
    assert not AP._same_box([{"text": "free"}], [{"text": "free too"}])


def _grid_cells():
    # two sections: rows 0-1 and rows 2-3; row 2 follows a section gap
    cs = [{"row": r, "col": 0, "rowspan": 1, "text": "line %d" % r} for r in range(4)]
    cs[2]["_gap_before"] = True
    return cs


def test_a_section_gap_row_is_opened_after_the_block_passes():
    cs = _grid_cells()
    # while the block passes run, the sections are one block (no empty row)
    assert set(AP._row_blocks(cs).values()) == {0}
    AP._open_section_gaps(cs)
    assert [c["row"] for c in cs] == [0, 1, 3, 4]
    assert not any("_gap_before" in c for c in cs)


def test_no_section_gap_row_where_the_row_above_is_empty_or_a_cell_spans_it():
    cs = _grid_cells()
    for c in cs[2:]:
        c["row"] += 1                     # an earlier rule already left a blank row
    AP._open_section_gaps(cs)
    assert [c["row"] for c in cs] == [0, 1, 3, 4]
    cs = _grid_cells()
    cs[0]["rowspan"] = 3                  # a cell printed across the gap
    AP._open_section_gaps(cs)
    assert [c["row"] for c in cs] == [0, 1, 2, 3]


def test_the_ordinary_gap_counts_overlapping_line_boxes():
    # line boxes drawn 4 pt taller than the white between them overlap
    # (gap -1); the sections are still 12 pt further apart. Leaving the
    # negative gaps out made the ordinary gap a section gap, and no blank row.
    m = rows(size=10.0, lead=-1.0, section=11.5)
    assert AP._ordinary_gap(m) == -1.0
    assert blanks(m, True) == [4]
