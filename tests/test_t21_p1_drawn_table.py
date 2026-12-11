"""RUN T21 phase 1 (run 18): the columns a page DRAWS for a table
(`engine/drawn_table.py`). Tiny ruled pages of one rule each, through the
geometry both downloads read, and the As Printed column pass."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tests.test_t21_p1_forms import _page, _w  # noqa: E402

import drawn_table as DT  # noqa: E402
import structure_geometry as G  # noqa: E402

EDGES = [300, 354, 408, 462, 516, 570]
COLS = list(zip(EDGES, EDGES[1:]))


def _ruled(rows, tier=None, edges=EDGES, top=100, h=12, boxes=True):
    """A page with one ruled table. `rows`: [(label, [figure per column])],
    the first one the heading; `tier`: [(first, last, text)] over it."""
    words, lines, bx = [], [], []

    def line(y, items):
        ws = []
        for x, text in items:
            for t in text.split():
                ws.append(_w(len(words) + len(ws), t, x, y, 7.0))
                x = ws[-1]["x1"] + 2
        words.extend(ws)
        lines.append(sorted(ws, key=lambda w: w["x0"]))
    y = top
    if tier:
        line(y, [(edges[a] + 20, t) for a, _b, t in tier])
        bx += [dict(x0=edges[a], x1=edges[b + 1], top=y - 2, bottom=y + h - 2) for a, b, _t in tier]
        y += h
    for k, (label, cells) in enumerate(rows):
        items = [(40, label)] if label else []
        for c, t in enumerate(cells):
            if t:
                items.append((edges[c] + 6 if k == 0 else edges[c + 1] - 4 - 3.5 * len(t), t))
        line(y, items)
        if boxes:
            bx += [dict(x0=a, x1=b, top=y - 2, bottom=y + h - 2) for a, b in zip(edges, edges[1:])]
        y += h
    return _page(words, lines, boxes=bx)


HEAD = ("Costs", ["At Close", "Before Close", "At Close", "Before Close", "Others"])
ROWS = [("01 Survey", ["$405.00"]), ("02 Report", ["", "$29.80"]), ("03 Flood", ["$20.00"]),
        ("04 Binder", ["", "", "", "", "$650.00"]), ("05 Search", ["$800.00", "$1.50"])]


def _table(page):
    return next(r for r in G.fallback_plan(page)["regions"] if r["kind"] == "table")


def test_the_drawn_cells_are_the_columns_also_where_no_row_holds_a_figure():
    t = _table(_ruled([HEAD] + ROWS))
    assert [x.strip() for x in t["labels"]][-5:] == HEAD[1]
    assert [(c["x0"], c["x1"]) for c in t["columns"] if c.get("drawn")] == COLS


def test_without_drawn_cells_nothing_changes():
    page = _ruled([HEAD] + ROWS, boxes=False)
    assert DT.drawn_columns(page, page["lines"][0], page["lines"][1:]) == []
    assert not any(c.get("drawn") for c in _table(page)["columns"])


def test_a_word_across_an_edge_or_two_cells_only_are_no_drawn_heading():
    page = _ruled([("", ["Wide-heading-words", "", "B", "C"])] + ROWS)
    assert DT.drawn_columns(page, page["lines"][0], page["lines"][1:]) == []
    page = _ruled([("Costs", ["A", "B"]), ("x", ["1.00"]), ("y", ["", "2.00"])], edges=EDGES[:3])
    assert DT.drawn_columns(page, page["lines"][0], page["lines"][1:]) == []


def test_a_group_heading_drawn_over_the_heading_row_is_the_tables():
    t = _table(_ruled([HEAD] + ROWS, tier=[(0, 1, "Buyer"), (2, 3, "Seller")]))
    assert t["header_line_ids"][:2] == ["p1l0", "p1l1"]


def test_a_title_bar_over_the_heading_row_is_a_line_of_its_own():
    page = _ruled([HEAD] + ROWS)
    bar = [_w(900 + i, t, x, 89, 7.0) for i, (t, x) in enumerate(
        [("Costs", 40), ("This", 290), ("table", 310), ("shows", 340), ("what", 366)])]
    free = dict(_page(bar, [bar])["lines"][0], id="bar")
    page["words"] = page["words"] + bar
    page.pop("_by_id", None)
    assert DT.free_over_heading(page, [free, page["lines"][0]], page["lines"][1:]) == 1
    tiered = _ruled([HEAD] + ROWS, tier=[(0, 1, "Buyer"), (2, 3, "Seller")])
    assert DT.free_over_heading(tiered, tiered["lines"][:2], tiered["lines"][2:]) == 0


def test_a_figure_laid_over_two_drawn_columns_goes_to_the_first():
    page = _ruled([HEAD] + ROWS + [("B. Total", [])])
    over = _w(990, "$2,655.50", 340, 172, 7.0)
    page["words"].append(over)
    page["lines"][-1]["word_ids"].append("w990")
    page.pop("_by_id", None)
    page["boxes"] = [b for b in page["boxes"] if not (b["top"] == 170 and b["x1"] <= 408)]
    page["boxes"].append(dict(x0=300, x1=408, top=170, bottom=182))
    cols = [dict(x0=a, x1=b, align="right", drawn=True) for a, b in COLS]
    assert G.column_of(over, cols) == 1            # by its ink alone: the next heading's column
    DT.mark_over(page, COLS, page["lines"])
    assert G.column_of(over, cols) == 0


def test_a_row_ruled_like_the_table_is_a_record_not_a_group_name():
    rows = ROWS[:2] + [("7711 RIVER GOODS", [])] + ROWS[2:]
    assert _table(_ruled([HEAD] + rows))["group_header_line_ids"] == []
    assert _table(_ruled([HEAD] + rows, boxes=False))["group_header_line_ids"]    # unruled: as before


def test_the_table_goes_on_under_a_section_bar():
    page = _ruled([HEAD] + ROWS)
    region, rows = _table(page), page["lines"][1:]
    assert DT.goes_on(page, [region], rows) is region
    other = dict(region, columns=[dict(c, x0=c["x0"] + 9, x1=c["x1"] + 9) for c in region["columns"]])
    assert DT.goes_on(page, [other], rows) is None


def _at(w):
    return next((i for i, (a, b) in enumerate(COLS) if a <= w["x0"] < b), None)


def _cells(page, col):
    out, src = [], []
    for ln in page["lines"]:
        head = ln is page["lines"][0]
        for w in G._words_of(page, ln):
            i = _at(w)
            if i is None or w["text"] == "Close":
                continue
            out.append(dict(page=1, row=round(w["top"]), col=col(i, head), colspan=1, text=w["text"],
                            role="table_header" if head else "table"))
            src.append(dict(x0=w["x0"], x1=w["x1"], top=w["top"], bottom=w["bottom"], size=7.0))
    return out, src


def test_as_printed_one_drawn_column_is_one_sheet_column():
    """The shared grid gave a centred heading and the right-aligned figures
    under it different columns: each figure stood right of its heading."""
    page = _ruled([HEAD] + ROWS)
    out, src = _cells(page, lambda i, head: 5 + 2 * i + (0 if head else 1))
    before = sorted((c["row"], c["text"]) for c in out)
    assert DT.hold_columns(out, src, [page]) > 0
    used = [sorted({c["col"] for c, s in zip(out, src) if _at(s) == i}) for i in range(5)]
    assert all(len(ks) == 1 for ks in used), used
    assert used == sorted(used)                                   # each its own, left to right
    assert sorted((c["row"], c["text"]) for c in out) == before   # no row and no text changed


def test_as_printed_a_taken_place_is_never_written_over():
    page = _ruled([HEAD] + ROWS)
    out, src = _cells(page, lambda i, head: 5 + i)
    first = next(c for c in out if c["role"] == "table")
    first["col"] = 11
    stranger = dict(first, col=5, text="kept")
    out.append(stranger)
    src.append(dict(x0=40, x1=60, top=112, bottom=119, size=7.0))
    DT.hold_columns(out, src, [page])
    places = [(c["row"], c["col"]) for c in out]
    assert len(places) == len(set(places)) and stranger["col"] == 5


def test_a_figure_at_the_right_end_of_a_cell_over_two_columns_goes_to_the_last():
    """A grand total whose box is drawn over the last two columns is printed
    under the amounts it adds up; its place is theirs, not the column before."""
    page = _ruled([HEAD] + ROWS + [("Total", [])])
    total = _w(990, "$656.00", 540, 172, 7.0)
    total["x1"] = 566
    page["words"].append(total)
    page["lines"][-1]["word_ids"].append("w990")
    page.pop("_by_id", None)
    page["boxes"] = [b for b in page["boxes"] if not (b["top"] == 170 and b["x0"] >= 462)]
    page["boxes"].append(dict(x0=462, x1=570, top=170, bottom=182))
    assert DT.mark_over(page, COLS, page["lines"]) == {}      # Organized: the column it stands in
    out, src = _cells(page, lambda i, head: 5 + i)
    DT.hold_columns(out, src, [page])                         # As Printed: the same
    assert next(c["col"] for c in out if c["text"] == "$656.00") == 9


def test_a_heading_already_over_both_its_columns_keeps_its_span():
    page = _ruled([HEAD] + ROWS + [("Group", [])])
    name = _w(990, "Hours", 470, 172, 7.0)
    page["words"].append(name)
    page["lines"][-1]["word_ids"].append("w990")
    page.pop("_by_id", None)
    page["boxes"] = [b for b in page["boxes"] if not (b["top"] == 170 and b["x0"] >= 462)]
    page["boxes"].append(dict(x0=462, x1=570, top=170, bottom=182))
    out, src = _cells(page, lambda i, head: 5 + i)
    cell = next(c for c in out if c["text"] == "Hours")
    cell["col"], cell["colspan"] = 8, 2
    DT.hold_columns(out, src, [page])
    assert (cell["col"], cell["colspan"]) == (8, 2)
