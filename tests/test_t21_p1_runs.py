"""RUN T21 phase 1 (run 19), As Printed. Invented values.

  - a running label is one cell although a table column begins under it, and a
    report whose columns stand one space apart is still cut at them;
  - a cluster of edges right beside a table's line makes no column of its own,
    whatever side of the distance limit its single edges fall on."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tests.test_fidelity_invariants import _boot  # noqa: E402

_boot()
import as_printed as AP  # noqa: E402
import grid_solver as GS  # noqa: E402
from tests.test_t21_p1_forms import _page, _w  # noqa: E402

COLS = [dict(x0=38.0, x1=150.0, align="left"), dict(x0=150.0, x1=220.0, align="left")]


def _word(i, text, x0, x1, y):
    return dict(_w(i, text, x0, y), x1=float(x1))


def _pieces(lines, k, body=True):
    """Line `k` cut as `page_cells` cuts it, every line in one table."""
    page = _page([w for ln in lines for w in ln], lines)
    tc = dict((ln["id"], (COLS, None, body)) for ln in page["lines"])
    starts = AP._column_starts(page, page["lines"], tc).get(id(COLS), []) if body else None
    return [" ".join(w["text"] for w in seg) for seg, _b in
            AP._segments(page, page["lines"][k], [], 12.0, COLS, None, starts)]


#: a label whose third word starts right of the column edge at 150
RUN = [_word(10, "goods", 120, 149, 100), _word(11, "sold", 152, 170, 100),
       _word(12, "elsewhere", 172.5, 215, 100)]


def test_a_label_running_over_a_column_edge_is_one_cell():
    far = [_word(1, "Fees", 40, 60, 80), _word(2, "from", 160, 180, 80)]
    assert _pieces([far, RUN], 1) == ["goods sold elsewhere"]


def test_columns_one_space_apart_are_still_cut_where_other_lines_start_a_cell():
    far = [_word(1, "Fees", 40, 60, 80), _word(2, "from", 152, 172, 80)]
    assert _pieces([far, RUN], 1) == ["goods", "sold elsewhere"]


def test_a_date_after_the_edge_stays_a_cell_of_its_own():
    far = [_word(1, "Fees", 40, 60, 80), _word(2, "from", 160, 180, 80)]
    ln = [_word(10, "Dues", 120, 149, 100), _word(11, "4/15/13", 152, 185, 100)]
    assert _pieces([far, ln], 1) == ["Dues", "4/15/13"]


def test_a_heading_line_is_cut_as_before():
    far = [_word(1, "Fees", 40, 60, 80), _word(2, "from", 160, 180, 80)]
    assert _pieces([far, RUN], 1, body=False) == ["goods", "sold elsewhere"]


def _lines(edges, fixed):
    return GS._compact_lines([(x, 1) for x in edges], [], fixed, 6.0, 12.0, 3, 8.0)


def test_a_cluster_on_the_limit_beside_a_table_line_makes_no_column():
    for shift in (-0.4, -0.2, 0.0, 0.2, 0.4):
        edges = [112.0 + shift] * 4 + [115.0 + shift]
        assert _lines(edges, [100.0, 200.0]) == [100.0, 200.0], shift


def test_a_cluster_clear_of_the_table_lines_still_makes_its_column():
    assert _lines([150.0, 150.2, 150.4], [100.0, 200.0]) == [100.0, 150.2, 200.0]
