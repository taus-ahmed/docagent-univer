"""RUN T23 R1: a cell whose text lies wholly outside its table's columns is
placed by its own text, never clamped into the table's end column.

Synthetic geometry only. On the old code the stub label (text at x 80-120,
table columns from x 230) was given the first table column's edges, so it
shared a grid column with the table's first figure and its left edge sat
110 pt right of its text."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "backend", ROOT / "backend" / "engine"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import as_printed as AP  # noqa: E402


def _words(x0, x1, text):
    return [{"x0": x0, "x1": x1, "text": text}]


def _cell(row, x0, x1, text, tcols, align="left"):
    return {"page": 0, "line": row, "row": row, "x0": x0, "x1": x1,
            "top": 10.0 * row, "bottom": 10.0 * row + 8.0, "align": align,
            "text": text, "words": _words(x0, x1, text), "tcols": tcols}


def _document():
    cols = [{"x0": 230.0, "x1": 280.0}, {"x0": 280.0, "x1": 460.0}, {"x0": 460.0, "x1": 560.0}]
    cells = []
    for r in range(4):
        # a stub label printed left of the table, carried as one of its cells
        cells.append(_cell(r, 80.0, 120.0 + r, "stub %d" % r, cols))
        cells.append(_cell(r, 240.0, 275.0, "%d.00" % r, cols, "right"))
        cells.append(_cell(r, 300.0, 380.0, "text %d" % r, cols))
        cells.append(_cell(r, 520.0, 555.0, "%d.50" % r, cols, "right"))
    return cells


def test_outside_table_is_geometry_only():
    cols = [{"x0": 230.0, "x1": 280.0}, {"x0": 280.0, "x1": 560.0}]
    assert AP._outside_table({"x0": 80.0, "x1": 120.0}, cols)
    assert AP._outside_table({"x0": 565.0, "x1": 590.0}, cols)
    assert not AP._outside_table({"x0": 200.0, "x1": 240.0}, cols)   # reaches into it
    assert not AP._outside_table({"x0": 240.0, "x1": 270.0}, cols)


def test_a_figure_set_just_past_the_end_column_is_in_it():
    """A right-aligned figure overhanging the end column's measured edge by
    less than a gutter (one body size) is in that column; a cell past a real
    gutter is outside. Same rule on the left side."""
    cols = [{"x0": 230.0, "x1": 280.0}, {"x0": 280.0, "x1": 500.0}]
    body = 9.0
    assert not AP._outside_table({"x0": 502.0, "x1": 525.0}, cols, body)
    assert AP._outside_table({"x0": 515.0, "x1": 540.0}, cols, body)
    assert not AP._outside_table({"x0": 200.0, "x1": 225.0}, cols, body)
    assert AP._outside_table({"x0": 180.0, "x1": 215.0}, cols, body)


def test_a_stub_left_of_its_table_keeps_its_own_column(monkeypatch):
    monkeypatch.setattr(AP, "OUTSIDE_TABLE_OWN_TEXT", True)
    cells = _document()
    lines, spans = AP._solve_document(cells, 2.0, 4.0, 8.0)
    stubs = [s for c, s in zip(cells, spans) if c["text"].startswith("stub")]
    first = [s for c, s in zip(cells, spans) if c["x0"] == 240.0]
    # the stub's column starts at its own text, not at the table's edge
    # (old: clamped into the 230 column, the table packed one column right)
    assert all(abs(lines[s[0]] - 80.0) <= 2.0 for s in stubs)
    # and the table's first column still starts at the table's edge
    assert all(abs(lines[f[0]] - 230.0) <= 2.0 for f in first)
