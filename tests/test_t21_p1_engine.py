"""RUN T21 phase 1 - engine rules (unit tests on tiny dicts, no document).

E1 (open, run 9): on a real table (headings left-aligned, amounts right-
aligned under them) `column_fold.fold_columns` folded the line where one
heading's span ends and the next heading starts, so the figure under the
first heading ended under the second. A first fix (no fold across a line two
cells of one row meet on) broke the T20 jitter property on two documents and
was reverted. The guard below keeps the rule that must survive any fix: one
cell spanning two columns never by itself stops them folding."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend" / "engine"))
import column_fold as CF  # noqa: E402


def _cell(row, col, span, text, align="left"):
    return {"row": row, "col": col, "colspan": span, "text": text, "align": align}


def test_one_cell_spanning_both_columns_still_lets_them_fold():
    # a title over cols 0-1 and labels starting only in col 0: one printed column
    cells = [_cell(0, 0, 2, "Title"), _cell(1, 0, 1, "Name"), _cell(2, 0, 1, "Date"),
             _cell(3, 1, 1, "x"), _cell(4, 1, 1, "y")]
    n = [2]

    def merged(lo):
        n[0] -= 1
    assert CF.fold_columns(cells, lambda: n[0], merged) == 1
    assert n[0] == 1
