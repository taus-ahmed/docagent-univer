"""RUN T15 (L1): As Printed column grouping. The pack rules of the grid
solver (a row conflict packs a cell into the next column instead of
cutting a column; a label reaching a little into the next column keeps
its own; a shared box is split at the earlier text's end; a wide cell
gives up a column before a line is minted; a placed cell's edges make no
free line), the empty-column drop, and the table rules of as_printed on
synthetic pages. The probe maxima of RUN_T15_PROMPT.md section 3 run on
the local corpus (skipped without it); a maximum not reached yet is an
xfail(strict) that flips loudly when a later item reaches it."""
from __future__ import annotations

from pathlib import Path

import pytest

from tests.harness import bootstrap as bs

bs.bootstrap()

import as_printed as AP  # noqa: E402
import grid_solver as GS  # noqa: E402
from tests.test_t12_as_printed import build  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "local_docs" / "DocAgent_testdocs"

FIXED = [40.0, 100.0, 300.0, 400.0, 500.0]        # a 4-column table's edges


def _cell(row, x0, x1, align="left", **kw):
    d = dict(row=row, x0=x0, x1=x1, align=align)
    if align == "right":
        d["right"] = x1
    elif align == "left":
        d["left"] = x0
    d.update(kw)
    return d


def _solve(cells, pack=True):
    return GS.solve(cells, tol=7, micro=4, fixed=FIXED, snap=12, min_support=3, pack=pack)


# -- the solver alone ---------------------------------------------------------

def test_a_text_inside_a_column_packs_into_the_next_one_no_new_line():
    """label | value | label | value printed over a 4-column table: the
    second label starts inside the value column and is packed into the
    third column; the T7 pass would have cut a column at its edge."""
    row = [_cell(0, 45, 95), _cell(0, 150, 180, "right"), _cell(0, 200, 240),
           _cell(0, 380, 395, "right")]
    lines, spans = _solve(row)
    assert [round(x) for x in lines] == [40, 100, 300, 400, 500]
    assert [s[0] for s in spans] == [0, 1, 2, 3]
    assert all(s[1] == 1 for s in spans)
    lines7, _ = _solve(row, pack=False)
    assert len(lines7) > 5                               # the T7 pass minted a line


def test_a_label_reaching_a_little_into_the_figure_column_keeps_its_own():
    """`Minimum payment due` 70 pt wide over a 60 pt column (1.17 times,
    under OVERRUN_MAX) keeps its column; the figure stays in the next one.
    A label almost twice as wide moves the figure on instead."""
    lines, spans = _solve([_cell(0, 45, 110), _cell(0, 150, 180, "right")])
    assert [round(x) for x in lines] == [40, 100, 300, 400, 500]
    assert spans == [(0, 1), (1, 1)]
    lines, spans = _solve([_cell(1, 45, 160), _cell(1, 150, 180, "right")])
    assert [round(x) for x in lines] == [40, 100, 300, 400, 500]
    assert spans[0][0] == 0 and spans[1][0] == 2


def test_two_texts_in_one_box_split_it_at_the_first_text_end():
    """Two cells of one table column (`02` and `Sale Price of Property`),
    both boxed over the whole column: the first keeps the columns its
    text covers, the second starts right after - never pushed past the
    whole box."""
    a = _cell(0, 45, 80, boxed=True, left=40.0, right=300.0)
    b = _cell(0, 150, 250, boxed=True, left=40.0, right=300.0)
    lines, spans = _solve([a, b])
    assert [round(x) for x in lines] == [40, 100, 300, 400, 500]
    assert spans[0] == (0, 1) and spans[1][0] == 1


def test_a_wide_cell_gives_up_a_column_before_a_line_is_minted():
    """A centred text over two columns followed by three cells: the row
    does not fit four columns until the wide cell keeps one; no line."""
    row = [_cell(0, 45, 200, "center"), _cell(0, 150, 180, "right"),
           _cell(0, 320, 390), _cell(0, 420, 480, "right")]
    lines, spans = _solve(row)
    assert [round(x) for x in lines] == [40, 100, 300, 400, 500]
    assert spans == [(0, 1), (1, 1), (2, 1), (3, 1)]


def test_a_placed_cell_makes_no_free_line():
    """Three left edges at one x inside a table column: a free line (3 =
    FREE_EDGE_SUPPORT) unless the cells are placed (`loose` False)."""
    cells = [_cell(r, 200, 240) for r in range(3)]
    lines, _ = _solve(cells)
    assert any(abs(x - 200) < 1 for x in lines)
    for c in cells:
        c["loose"] = False
    lines, spans = _solve(cells)
    assert [round(x) for x in lines] == [40, 100, 300, 400, 500]
    assert all(s[0] == 1 for s in spans)


def test_a_row_that_cannot_fit_still_gets_its_lines():
    """Six cells over four columns: the chain cannot pack, so the solver
    mints lines (the T7 conflict pass) - every cell its own column."""
    row = [_cell(0, 45 + 60 * k, 85 + 60 * k) for k in range(6)]
    lines, spans = _solve(row)
    assert len(lines) - 1 >= 6
    assert len(set(s[0] for s in spans)) == 6


def test_empty_columns_are_dropped_from_the_document_grid():
    grid = [0.0, 10.0, 20.0, 30.0, 40.0]
    cells = [dict(row=0, col=0, colspan=1, page=1), dict(row=0, col=2, colspan=2, page=1),
             dict(row=1, col=3, colspan=1, page=1)]
    AP._drop_empty_columns(cells, [grid], [set([1])])
    assert grid == [0.0, 20.0, 30.0, 40.0]              # column 1 (10-20) folded left
    assert [(c["col"], c["colspan"]) for c in cells] == [(0, 1), (1, 2), (2, 1)]


def test_the_first_column_folds_into_the_second():
    grid = [0.0, 10.0, 20.0]
    cells = [dict(row=0, col=1, colspan=1, page=1)]
    AP._drop_empty_columns(cells, [grid], [set([1])])
    assert grid == [0.0, 20.0] and cells[0]["col"] == 0


# -- as_printed on synthetic pages ---------------------------------------------

def _statement(extra):
    """A statement page: a 6-row 4-column transactions table under a
    heading row, plus `extra` items above it."""
    items = [("t", 50, 760, 14, "Meridian Bank", "B")] + list(extra)
    items += [("t", 50, 600, 9, "Date", "B"), ("t", 130, 600, 9, "Description", "B"),
              ("t", 370, 600, 9, "Debit", "B"), ("t", 480, 600, 9, "Balance", "B")]
    for k in range(6):
        y = 585 - 14 * k
        items += [("t", 50, y, 9, "07/%02d/2026" % (k + 1), "R"),
                  ("t", 130, y, 9, "Card purchase %d" % k, "R"),
                  ("t", 362, y, 9, "%d.50" % (20 + k), "R"),
                  ("t", 470, y, 9, "1,%03d.00" % (100 + k), "R")]
    return items


def _grid(ld):
    return ld["sheets"][0]["grid_x"]


def test_a_summary_strip_packs_into_the_table_columns(tmp_path):
    """label value | label value above the table: four columns, not eight."""
    strip = []
    for k, y in enumerate((700, 686, 672)):
        strip += [("t", 50, y, 9, "Previous balance %d" % k, "R"), ("t", 150, y, 9, "1,284.37", "R"),
                  ("t", 320, y, 9, "Credit limit %d" % k, "R"), ("t", 440, y, 9, "12,000.00", "R")]
    _perc, ld, cells = build(tmp_path, _statement(strip))
    assert len(_grid(ld)) - 1 == 4, _grid(ld)
    seen = set()
    for c in cells:
        assert (c["row"], c["col"]) not in seen           # no two cells on one position
        seen.add((c["row"], c["col"]))


def test_header_lines_pack_without_spacer_columns(tmp_path):
    """Key/value header lines of a statement land in the table's columns;
    no column is left with nothing anchored in it."""
    head = [("t", 50, 720, 9, "Statement period", "R"), ("t", 400, 720, 9, "09/15/2026 - 10/14/2026", "R"),
            ("t", 50, 706, 9, "Account number", "R"), ("t", 400, 706, 9, "1234 5678", "R")]
    _perc, ld, cells = build(tmp_path, _statement(head))
    grid = _grid(ld)
    assert len(grid) - 1 == 4, grid
    anchored = set(c["col"] for c in cells)
    assert anchored == set(range(len(grid) - 1))


def test_a_panel_that_cannot_fit_the_columns_keeps_its_own(tmp_path):
    """Six texts across a row above the table: the row cannot pack into
    four columns, so lines are made for it - each text in its own column."""
    panel = [("t", 50 + 80 * k, 700, 9, "Field %d" % k, "R") for k in range(6)]
    _perc, ld, cells = build(tmp_path, _statement(panel))
    assert len(_grid(ld)) - 1 >= 6
    row = [c for c in cells if str(c["text"]).startswith("Field ")]
    assert len(set(c["col"] for c in row)) == 6


def test_a_form_page_without_a_table_keeps_its_box_edges(tmp_path):
    """No table on the page: the boxes still make the columns (T12), the
    pack rules change nothing here."""
    items = [("t", 40, 760, 12, "Form", "B")]
    for k in range(3):
        x = 40 + 150 * k
        items += [("b", x, 600, 140, 40), ("t", x + 6, 626, 8, "Box %d" % k, "R"),
                  ("t", x + 6, 608, 10, "%d,000.00" % (k + 1), "R")]
    _perc, ld, cells = build(tmp_path, items)
    vals = sorted(c["col"] for c in cells if str(c["text"]).endswith("000.00"))
    assert len(set(vals)) == 3


# -- the probes (RUN_T15_PROMPT.md section 3) ----------------------------------

def _xf(reason):
    return pytest.mark.xfail(strict=True, reason=reason)


PROBES = [
    # stem, columns allowed (the owner's maximum, or today's count as a ratchet)
    pytest.param("irs6744_1099NEC_1099K_garcia", 8, marks=_xf("9: two 1099 forms on one page, box edges; 472-482 sliver")),
    ("irs_1098_joe_angela", 7),
    pytest.param("irs6744_brokerage_1099DIV_MISC_INT_B", 3, marks=_xf("4: dot leaders make a column (L3)")),
    ("flowparse_bank_us", 5),
    ("flowparse_neobank", 5),
    pytest.param("carson_bank_6pg", 10, marks=_xf("12: a loan statement on pages 4-6 shares the sheet")),
    ("mammoth_2pg", 5),
    ("cfpb_handout", 6),
    ("flowparse_card_us", 4),
    ("bancofcal_xyz", 4),                                  # L2: indent levels are cell indent
    ("tcnj_financials", 10),
    ("mobile_vendor_list_8pg", 12),
]


def _pdf(stem):
    hits = sorted(DOCS.rglob(stem + ".pdf")) if DOCS.exists() else []
    if not hits:
        pytest.skip("local corpus not present")
    return hits[0]


@pytest.mark.parametrize("stem,allowed", PROBES)
def test_probe_as_printed_columns(stem, allowed):
    import perception as P
    perc = P.read_document(_pdf(stem))
    ld = AP.build(perc, stem)
    assert len(_grid(ld)) - 1 <= allowed, _grid(ld)
