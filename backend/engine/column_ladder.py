"""RUN T21 Phase 2: the column LADDER - a column no printed edge holds goes.

`column_fold` joins two neighbouring columns when NO row has cells in both.
That is all or nothing: one letterhead line of four loose facts and one line
of three others keep every column between them apart, although each fact has a
free place beside it. A page of labels and one figure column then comes out
five or ten columns wide.

Here every cell of a column chooses its own side. A column goes when

  * the page does not print it: no two of its cells, on different rows, share
    an edge (left edge for text, right edge for right-aligned cells);
  * every one of its cells has a free place in the column on its left or on
    its right: no cell stands there on its rows, and the text before it keeps
    room for its own width;
  * no cell comes under, or over, what is not its own: a cell of a table never
    moves, nothing lands next to a table cell or a figure of another row, and
    a figure never lands in a column with a heading or figures near it.

Cells move sideways only, one column, and keep their order on the row. No
text changes, no cell goes to another row, nothing is dropped. Decided from
printed edges and the cells' own kinds, never from a word.
"""
from __future__ import annotations

import re
import statistics

import column_fold as CF

#: a cell this many rows away or fewer is read together with the moved one
NEAR_ROWS = 1
#: figures and headings name what stands this many rows under them
HEAD_ROWS = 3
#: how much further apart the edges of neighbouring rows may be
NEAR_EDGE = 4.0


def _table(c) -> bool:
    return (str(c.get("role") or "").startswith(("table", "group_heading"))
            or c.get("_rk") in ("table", "form") or bool(c.get("_panel")))      # Organized's own marks


def _edge(c) -> tuple:
    """The printed edge that places the cell: ("r", x1) or ("l", x0)."""
    return ("r", c["x1"]) if c.get("align") == "right" else ("l", c["x0"])


def _char(cells) -> float:
    ws = [(c["x1"] - c["x0"]) / len(c["text"]) for c in cells
          if c.get("text") and "\n" not in c["text"] and c["x1"] > c["x0"]]
    return statistics.median(ws) if ws else 5.0


def printed_column(cells, tol) -> bool:
    """Two cells on different rows start (or end) at one printed edge. Rows
    near each other are compared with more room: a page read by eye has one
    column there although its edges jitter by a character or two."""
    for i, a in enumerate(cells):
        sa, xa = _edge(a)
        for b in cells[i + 1:]:
            sb, xb = _edge(b)
            if sa != sb or (a["page"], a["row"]) == (b["page"], b["row"]):
                continue
            near = a["page"] == b["page"] and abs(a["row"] - b["row"]) <= HEAD_ROWS
            if abs(xa - xb) <= (NEAR_EDGE * tol if near else tol):
                return True
    return False


def _rows(c) -> range:
    return range(c["row"], c["row"] + max(1, c.get("rowspan", 1)))


def _place(c, to, cells, g, slack, text_head=HEAD_ROWS) -> bool:
    """Column `to` is free for the cell `c` (which stands beside it). A text
    keeps `text_head` rows between itself and the table cell over it."""
    rows = set(_rows(c))
    figure = CF.figure_text(c.get("text"))
    for o in cells:
        if o is c:
            continue
        if o["page"] != c["page"]:
            continue
        same_row = bool(rows & set(_rows(o)))
        if o["col"] == to:
            if same_row:
                return False
            gap = min(abs(r - q) for r in (c["row"], max(rows)) for q in (o["row"], max(_rows(o))))
            other = _table(o) or CF.figure_text(o.get("text"))
            if gap <= NEAR_ROWS and other:
                return False
            if gap <= HEAD_ROWS and figure and other \
                    or gap <= text_head and _table(o) and o["row"] < c["row"]:
                return False
        elif same_row and o["col"] < to < o["col"] + o.get("colspan", 1):
            # the text before it runs over the place: it must keep its width
            if o["x1"] - o["x0"] > g[to] - g[o["col"]] + slack:
                return False
    return True


def stand_with_caption(out_cells) -> int:
    """A lone text printed within the width of the text right under (or over)
    it stands in that text's column: a name on a signature line over its
    caption. It had got a column of its own, or a stranger's, because it is
    centred on the line and its left edge is nobody's. Only a text alone over
    its caption on its row, in a column no printed edge gives it."""
    moved = 0
    cells = [c for c in out_cells if "x1" in c]
    ch = _char(cells) if cells else 5.0
    by_row, by_col = {}, {}
    for c in cells:
        for r in _rows(c):
            by_row.setdefault(r, []).append(c)
        by_col.setdefault(c["col"], []).append(c)
    for c in cells:
        if _table(c) or CF.figure_text(c.get("text")) or not isinstance(c.get("value"), str) \
                or str(c.get("text") or "").rstrip().endswith(":"):
            continue
        for r in (max(_rows(c)) + 1, c["row"] - 1):
            cap = [o for o in by_row.get(r, ()) if o["page"] == c["page"] and not _table(o)
                   and o["x0"] - 0.5 <= c["x0"] and c["x1"] <= o["x1"] + 0.5
                   and o["x1"] - o["x0"] > c["x1"] - c["x0"]]
            if len(cap) != 1 or not isinstance(cap[0].get("value"), str) or cap[0]["col"] >= c["col"]:
                continue
            o = cap[0]
            if any(n is not c and (n["x0"] < o["x1"] and n["x1"] > o["x0"]
                                   or o["col"] <= n["col"] < c["col"]
                                   or n["col"] < o["col"] < n["col"] + n.get("colspan", 1))
                   for q in _rows(c) for n in by_row.get(q, ())):
                continue
            # an edge shared with a text near it is a printed column; one
            # shared with a text far up the page is chance
            if any(n is not c and n["page"] == c["page"] and 0 < abs(n["row"] - c["row"]) <= HEAD_ROWS
                   and abs(n["x0"] - c["x0"]) <= 0.6 * ch for n in by_col[c["col"]]):
                continue
            by_col[c["col"]].remove(c)
            c["col"] = o["col"]
            by_col[c["col"]].append(c)
            moved += 1
            break
    return moved


def end_with_neighbours(out_cells) -> int:
    """A right-aligned text that spans columns because its LEFT edge starts a
    little before a grid line stands in the column its right edge shares with
    the right-aligned cells over AND under it: one printed right edge is one
    column (`one_edge_one_column` says so for figures). Which column a right-
    aligned cell starts in is chance - the line left of it is placed by an
    unrelated row - so a cell on the edge of the tolerance had been spread
    over a stranger's column too. Only a cell outside a table, with right-
    aligned single-column cells ending on its edge on a row above and a row
    below (within `HEAD_ROWS`), all in its last column. The columns it gives up
    hold nothing of its row (it covered them), so no cell moves but it."""
    moved = 0
    cells = [c for c in out_cells if "x1" in c]
    ch = _char(cells) if cells else 5.0
    for c in cells:
        span = c.get("colspan", 1)
        if span < 2 or c.get("align") != "right" or _table(c) or c.get("rowspan", 1) > 1:
            continue
        last = c["col"] + span - 1
        near = [o for o in cells if o is not c and o["page"] == c["page"]
                and o.get("align") == "right" and o.get("colspan", 1) == 1
                and o["col"] == last and 0 < abs(o["row"] - c["row"]) <= HEAD_ROWS
                and abs(o["x1"] - c["x1"]) <= 0.6 * ch]
        if not (any(o["row"] < c["row"] for o in near) and any(o["row"] > c["row"] for o in near)):
            continue
        c["col"], c["colspan"] = last, 1
        moved += 1
    return moved


def drop_unprinted_columns(out_cells, grids, doc_pages) -> int:
    """Remove the columns no printed edge holds (see above), in place, the
    grid lines with them. Returns how many went."""
    gone = 0
    for g, pages in zip(grids, doc_pages):
        mine = [c for c in out_cells if c["page"] in pages and "x1" in c]
        if len(mine) != sum(c["page"] in pages for c in out_cells):
            continue
        if not mine:
            continue
        ch = _char(mine)
        again = True
        while again and len(g) > 3:
            again = False
            held = {}
            for c in mine:
                held.setdefault(c["col"], []).append(c)
            order = sorted((len(held.get(k, ())), k) for k in range(1, len(g) - 1))
            for _n, k in order:
                here = held.get(k)
                if not here or any(_table(c) for c in here) or printed_column(here, 0.6 * ch):
                    continue
                side = {}
                for c in here:
                    to = [m for m in (k - 1, k + 1) if m < len(g) - 1 and _place(c, m, mine, g, ch)]
                    if not to:
                        break
                    # the nearer printed edge of the two free places
                    side[id(c)] = min(to, key=lambda m: (abs(g[m] - c["x0"]), m))
                if len(side) < len(here):
                    continue
                for c in mine:
                    if id(c) in side:
                        if side[id(c)] < k:
                            c["col"] = k - 1
                        else:
                            c["colspan"] = max(1, c.get("colspan", 1) - 1)
                    elif c["col"] > k:
                        c["col"] -= 1
                    elif c["col"] + c.get("colspan", 1) > k:
                        c["colspan"] = max(1, c.get("colspan", 1) - 1)
                del g[k]
                gone += 1
                again = True
                break
    return gone


#: a dash in a column of figures is a figure that is nothing
_NOTHING = frozenset("-\u2013\u2014\u2212")


def _column_figure(c) -> bool:
    v = c.get("value")
    return isinstance(v, (int, float)) and not isinstance(v, bool) \
        or isinstance(v, str) and v.strip() in _NOTHING


def _named_column(group, cells, tol):
    """The sheet column of the heading over a group of figures, or None. The
    heading is the nearest cell above its first figure (on any page) that is
    printed over it, or that stands right above it in its column, and that is
    one of two or more on its row: one text alone heads no column."""
    best = None
    for p in {c["page"] for c in group}:
        top = min((c for c in group if c["page"] == p), key=lambda c: c["row"])
        over = [o for o in cells if o["page"] == p and o["row"] < top["row"] and o is not top
                and (o["x0"] < top["x1"] + tol and o["x1"] > top["x0"] - tol
                     or o["row"] == top["row"] - 1 and o["col"] == top["col"])]
        if not over:
            continue
        h = max(over, key=lambda o: o["row"])
        mates = [o for o in cells if o["page"] == p and o["row"] == h["row"]]
        if len(mates) >= 2 and not _table(h) and h["col"] != min(o["col"] for o in cells):
            best = max(best if best is not None else -1, h["col"])
    return best


def one_edge_one_column(cells, stay=frozenset()) -> int:
    """Figures printed on ONE right edge stand in one sheet column.

    Organized gives the parts of a page (and every page) their columns one
    after the other. A column of figures that runs on over a heading, a note
    or a page break then changed its sheet column on the way: last year's
    figure stood under this year's heading.

    The figures outside the tables are grouped by their printed right edge,
    page by page, and a group joins the group on the same edge of the next
    page. Every group takes the column of the heading printed over it; with no
    heading, the furthest column any of its figures has. The groups of one row keep their order, and what hangs together by a shared
    row or edge moves together or not at all: every place must be free, and
    the sheet never gets wider. Never a table: its columns are its
    headings'."""
    cells = [c for c in cells if "x1" in c]
    if not cells:
        return 0
    tol = _char(cells)
    width = max(c["col"] + c.get("colspan", 1) for c in cells)
    pages = sorted({c["page"] for c in cells})
    groups, prev = [], []
    for p in pages:
        here = []
        for c in sorted((c for c in cells if c["page"] == p and _column_figure(c) and not _table(c)
                         and c.get("colspan", 1) == 1), key=lambda c: c["x1"]):
            if here and c["x1"] - here[-1][-1]["x1"] <= tol:
                here[-1].append(c)
            else:
                here.append([c])
        mine = []
        for g in here:
            e = statistics.median(c["x1"] for c in g)
            same = next((q for q in prev if abs(q["edge"] - e) <= tol), None) if len(g) > 1 else None
            if same is not None:
                same["cells"] += g
                mine.append(dict(same, edge=e, of=same.get("of", same)))
            else:
                groups.append({"edge": e, "cells": g})
                mine.append(groups[-1])
        prev = [m.get("of", m) for m in mine]
        for m, q in zip(mine, prev):
            q["edge"] = m["edge"]
    # what hangs together: groups with a figure on one row
    root = list(range(len(groups)))

    def find(i):
        while root[i] != i:
            i = root[i]
        return i
    on_row = {}
    for i, g in enumerate(groups):
        for c in g["cells"]:
            on_row.setdefault((c["page"], c["row"]), {}).setdefault(i, []).append(c)
    for gs in on_row.values():
        first = min(gs)
        for i in gs:
            root[find(i)] = find(first)
    parts = {}
    for i in range(len(groups)):
        parts.setdefault(find(i), []).append(i)
    def settle(part, use_names):
        if all(len({c["col"] for c in groups[i]["cells"]}) == 1 for i in part):
            return None
        rows = [on_row[k] for k in on_row if min(on_row[k]) in part or any(i in part for i in on_row[k])]
        if any(len(cs) > 1 for gs in rows for cs in gs.values()):
            return None                     # two figures of a row on one edge: not columns
        to = {}
        for i in part:
            named = _named_column(groups[i]["cells"], cells, tol) if use_names else None
            to[i] = named if named is not None else max(c["col"] for c in groups[i]["cells"])
        for _ in part:                   # a row's figures keep their printed order
            for gs in rows:
                ids = sorted(gs, key=lambda i: gs[i][0]["x1"])
                for i, j in zip(ids, ids[1:]):
                    to[j] = max(to[j], to[i] + 1)
        if max(to.values()) >= width:
            return None
        going = [(c, to[i]) for i in part for c in groups[i]["cells"] if c["col"] != to[i]]
        if any(id(c) in stay for c, _t in going):
            return None
        ids = {id(c) for i in part for c in groups[i]["cells"]}
        # numbers printed with nothing beside them and no heading over them
        # (the marks of a guide's notes) are no column of figures
        alone = sum(1 for i in part for c in groups[i]["cells"]
                    if not any(o is not c and o["page"] == c["page"] and o["row"] == c["row"] for o in cells))
        if 2 * alone > len(ids) and not any(
                _named_column(groups[i]["cells"], cells, tol) is not None for i in part):
            return None
        # a heading printed over its figures goes with them
        for c, t in list(going):
            above = max((o for o in cells if o["page"] == c["page"] and o["col"] == c["col"]
                         and o["row"] < c["row"]), key=lambda o: o["row"], default=None)
            if above is not None and id(above) not in ids and isinstance(above.get("value"), str) \
                    and any(ch.isalnum() for ch in above["value"]) \
                    and not _table(above) and (above["row"] == c["row"] - 1 and
                                               c["x0"] - above["x1"] <= NEAR_EDGE * tol and
                                               above["x0"] - c["x1"] <= NEAR_EDGE * tol or
                                               above["x0"] <= c["x1"] + tol and above["x1"] >= c["x0"] - tol):
                going.append((above, t))
                ids.add(id(above))
        spots = [(c["page"], c["row"], t) for c, t in going]
        if len(spots) != len(set(spots)):
            return None
        # a figure under a table's figures of its very edge is at home there
        if any(o["col"] == c["col"] and _table(o) and _column_figure(o) and abs(o["x1"] - c["x1"]) <= 1.0
               for c, _t in going if _column_figure(c) for o in cells):
            return None
        # a label that stands on one left edge with the labels of other boxes
        # is no heading of a column: it and its figure stay where they are
        away = {id(c) for c, _t in going}
        if any(id(o) not in away and o["page"] == c["page"] and o["col"] == c["col"]
               and isinstance(o.get("value"), str) and abs(o["x0"] - c["x0"]) <= 1.0
               for c, _t in going if isinstance(c.get("value"), str) and not _column_figure(c) for o in cells):
            return None
        leaving = {id(c) for c, _t in going}     # a figure that stays keeps its place
        taken = {(c["page"], r, k) for c in cells if id(c) not in leaving for r in _rows(c)
                 for k in range(c["col"], c["col"] + c.get("colspan", 1))}
        if any((c["page"], r, k) in taken for c, t in going for r in _rows(c)
               for k in range(min(c["col"], t), max(c["col"], t) + 1) if k != c["col"]):
            return None
        for c, t in going:
            c["col"] = t
        return len(going)

    moved = 0
    apart, at_home = set(), set()
    for part in parts.values():
        # under their headings; where a mark stands in that place (a currency
        # sign in a column of its own), each edge in its furthest column
        for use_names in (True, False):
            n = settle(part, use_names)
            if n is not None:
                moved += n
                break
        else:
            for i in part:
                g = groups[i]["cells"]
                apart |= {c["page"] for c in g}
                at_home |= {id(c) for c in g if any(
                    o["page"] != c["page"] and o["col"] == c["col"] for o in g) or any(
                    o["page"] == c["page"] - 1 and o["col"] == c["col"] and _table(o) and _column_figure(o)
                    and abs(o["x1"] - c["x1"]) <= 1.0 for o in cells)}
    # RUN T21 (run 27): pages that cannot agree on one column (one page's edge
    # is at home in a table there, another page has notes in that place) keep
    # it at least page by page. A figure that already shares its column with
    # its edge on another page, or with a table of the page before, stays there
    if len(pages) > 1:
        for p in sorted(apart):
            moved += one_edge_one_column([c for c in cells if c["page"] == p], at_home)
    return moved


def years_over_figures(cells) -> int:
    """A line of years printed over columns of figures heads them: each year
    stands in the sheet column of the figures printed right under it."""
    cells = [c for c in cells if "x1" in c]
    at = {}
    for c in cells:
        at.setdefault((c["page"], c["row"]), []).append(c)
    moved = 0
    for (p, r), row in sorted(at.items()):
        if len(row) < 2 or any(_table(c) or not re.fullmatch(r"(19|20)\d\d", str(c.get("text") or "").strip())
                               for c in row):
            continue
        want = {}
        for c in row:
            for q in range(r + 1, r + HEAD_ROWS + 1):
                under = [o for o in at.get((p, q), ()) if _column_figure(o) and o["x0"] < c["x1"] and o["x1"] > c["x0"]]
                if len(under) == 1:
                    want[id(c)] = under[0]["col"]
                    break
        order = [want.get(id(c)) for c in sorted(row, key=lambda c: c["x0"])]
        if None in order or any(b <= a for a, b in zip(order, order[1:])):
            continue
        for c in row:
            moved += c["col"] != want[id(c)]
            c["col"] = want[id(c)]
            c["colspan"] = 1
    return moved


def totals_run_on(cells) -> int:
    """The totals printed under a table stand in the columns of the total the
    table ends with.

    A table often takes the first line of its totals (`Subtotal`) as a row of
    its own; the lines under it (shipping, tax, the total due) are free pairs
    and got the sheet's first two columns: the total due stood under the
    quantities. PROPERTY: the last row of a table holds a text and, as its last
    cell, a figure; each line right under it (two empty rows at most between)
    holds one text printed on the same left edge and one figure printed on the
    same right edge, and nothing else, whether it was read as a row of the
    table or not. The run ends with the first line that does not."""
    cells = [c for c in cells if "x1" in c]
    if not cells:
        return 0
    tol = 0.6 * _char(cells)
    at = {}
    for c in cells:
        at.setdefault((c["page"], c["row"]), []).append(c)
    moved = 0
    for key in sorted(at):
        row = sorted(at[key], key=lambda c: c["x0"])
        if len(row) < 2 or not _table(row[0]) or not _column_figure(row[-1]) \
                or not isinstance(row[-2].get("value"), str):
            continue
        label, figure = row[-2], row[-1]
        r = key[1]
        while True:
            r = next((q for q in range(r + 1, r + NEAR_ROWS + 3) if (key[0], q) in at), None)
            mine = sorted(at.get((key[0], r), ()), key=lambda c: c["x0"])
            if len(mine) != 2 or not isinstance(mine[0].get("value"), str) \
                    or not _column_figure(mine[1]) or abs(mine[0]["x0"] - label["x0"]) > tol \
                    or abs(mine[1]["x1"] - figure["x1"]) > tol:
                break
            for c, o in zip(mine, (label, figure)):
                moved += c["col"] != o["col"]
                c["col"] = o["col"]
            if mine[0].get("colspan", 1) > 1:
                mine[0]["colspan"] = min(mine[0]["colspan"], figure["col"] - label["col"])
    return moved


def headings_over_years(cells) -> int:
    """A heading printed over two or more columns of a line of figures (a
    period over its two years) stands in the first column it covers. The line
    under it holds figures only: it heads the columns, the text heads it."""
    cells = [c for c in cells if "x1" in c]
    at = {}
    for c in cells:
        at.setdefault((c["page"], c["row"]), []).append(c)
    moved = 0
    for (p, r), row in sorted(at.items()):
        under = sorted(at.get((p, r + 1), ()), key=lambda c: c["x0"])
        if len(under) < 2 or not all(_column_figure(c) for c in under) \
                or not all(isinstance(c.get("value"), str) and not _table(c) for c in row):
            continue
        want = {}
        for c in row:
            mid = (c["x0"] + c["x1"]) / 2
            for a, b in zip(under, under[1:]):
                lo, hi = (a["x0"] + a["x1"]) / 2, (b["x0"] + b["x1"]) / 2
                if abs(mid - (lo + hi) / 2) <= 0.25 * (hi - lo):
                    want[id(c)] = a["col"]
        if len(want) == len(row) and len(set(want.values())) == len(row):
            for c in row:
                moved += c["col"] != want[id(c)]
                c["col"] = want[id(c)]
    return moved


def drop_unprinted(cells) -> int:
    """`drop_unprinted_columns` for a sheet that keeps no grid (Organized):
    a column stands where the middle one of its cells starts."""
    if not cells or any("x1" not in c for c in cells):
        return 0
    gone = 0
    n = max(c["col"] + c.get("colspan", 1) for c in cells)
    # a column no cell starts in is a gutter: it goes first
    for k in reversed(range(1, n)):
        if not any(c["col"] == k for c in cells):
            for c in cells:
                if c["col"] > k:
                    c["col"] -= 1
                elif c["col"] + c.get("colspan", 1) > k:
                    c["colspan"] -= 1
    n = max(c["col"] + c.get("colspan", 1) for c in cells)
    at = [statistics.median([c["x0"] for c in cells if c["col"] == k] or [0.0]) for k in range(n)]
    grid = at + [max(c["x1"] for c in cells)]
    gone += drop_unprinted_columns(cells, [grid], [{c["page"] for c in cells}])
    return gone
