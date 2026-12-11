"""RUN T21 Phase 2: the rung of the ladder - a sheet that is still wider than its
page gives up columns by moves of several cells.

`column_ladder.drop_unprinted_columns` drops a column when each of its cells has
a FREE place right beside it. A line of seven loose facts and, elsewhere, a line
of five others keep nine columns that way: the place beside a fact is taken by
its neighbour, although the neighbour itself could stand one further.

This pass works only while the sheet has more columns than `allowed`: the
columns the page itself prints (edges two rows share) plus two, or the cells of
its fullest row when that is more. Then a column goes when every one of its
cells can be put one column to the left or to the right, the cells in the way
moving on in the same direction. What it never does:

  * a cell of a table is never moved, and no column holding one goes;
  * cells of one column that share a printed edge, and a name and the caption
    right under it, move together or not at all;
  * every rule of `column_ladder._place` holds for every cell that moves, the
    cells of a row keep their order, and no label moves away from its value.

Nothing is dropped, joined or cut: columns go, cells stay."""
from __future__ import annotations

from collections import defaultdict

import column_ladder as CL


def _clusters(cells, tol) -> int:
    """Edges of one side that two different rows share."""
    n, cur = 0, []
    for x, row in sorted((CL._edge(c)[1], c["row"]) for c in cells):
        if cur and x - cur[-1][0] > tol:
            n += len({r for _x, r in cur}) > 1
            cur = []
        cur.append((x, row))
    return n + (len({r for _x, r in cur}) > 1)


def allowed(cells, tol) -> int:
    """The columns the sheet may have: the widest page's printed columns + 2,
    or the cells of the fullest row."""
    pages, rows = defaultdict(list), defaultdict(int)
    for c in cells:
        if str(c.get("text") or "").strip():
            pages[c["page"]].append(c)
            rows[(c["page"], c["row"])] += 1
    n = max((sum(_clusters([c for c in cs if CL._edge(c)[0] == s], tol) for s in "lr")
             for cs in pages.values()), default=0)
    return max(n + 2, max(rows.values(), default=0))


def _shares_edge(a, b, tol) -> bool:
    return (a["page"], a["row"]) != (b["page"], b["row"]) and CL.printed_column([a, b], tol)


def _stacked(a, b) -> bool:
    """One stands right under the other, printed over the same width."""
    return (a["page"] == b["page"] and a["col"] == b["col"] and a["row"] != b["row"]
            and min(abs(r - q) for r in CL._rows(a) for q in CL._rows(b)) <= CL.NEAR_ROWS
            and a["x0"] < b["x1"] and b["x0"] < a["x1"])


def _groups(cells, tol):
    """The cells of a column; those of one printed edge, and those that stand
    one under the other, are one group."""
    out = []
    for c in cells:
        hit = [g for g in out if any(_shares_edge(c, o, tol) or _stacked(c, o) for o in g)]
        out = [g for g in out if not any(g is h for h in hit)] + [[c] + [o for g in hit for o in g]]
    return out


def _span(c, cells) -> int:
    """The columns a cell really has: up to the next cell of its rows."""
    rows = set(CL._rows(c))
    end = min((o["col"] for o in cells if o["page"] == c["page"] and o["col"] > c["col"]
               and rows & set(CL._rows(o))), default=c["col"] + c.get("colspan", 1))
    return max(1, min(end, c["col"] + c.get("colspan", 1)) - c["col"])


def _push(group, step, moves, cells, groups, g, tol) -> bool:
    """Put a group one column on in the direction `step`, and what is in its
    way. A cell in the way that covers more columns gives one of them up."""
    if any(CL._table(c) for c in group):
        return False
    to = group[0]["col"] + step
    if to < 0 or to >= len(g) - 1:
        return False
    if all(id(c) in moves for c in group):
        return all(moves[id(c)] == step for c in group)
    moves.update((id(c), step) for c in group)
    for c in group:
        rows = set(CL._rows(c))
        for o in cells:
            if id(o) in moves or o["page"] != c["page"] or o["col"] != to or not rows & set(CL._rows(o)):
                continue
            if step > 0 and not CL._table(o) and _span(o, cells) > 1:
                if o["x1"] - o["x0"] > g[to + _span(o, cells)] - g[to + 1] + tol:
                    return False
                moves[id(o)] = step
            elif not _push(groups[id(o)], step, moves, cells, groups, g, tol):
                return False
    return True


def _free(moves, cells, g, tol) -> bool:
    """Every moved cell may stand where it goes, beside what did not move."""
    still = [o for o in cells if id(o) not in moves]
    return all(CL._place(c, c["col"] + moves[id(c)], still, g, tol, text_head=CL.NEAR_ROWS)
               for c in cells if id(c) in moves)


def _after(c, span, k, step) -> tuple:
    """(col, colspan) of a cell once column `k` is gone."""
    col, end = c["col"] + step, c["col"] + span
    if step < 0:
        end = max(col + 1, end + step if span == 1 else end)
    elif step > 0:
        end = max(end, col + 1)
    # the lines k and k + 1 become one
    col, end = col - (col > k), end - (end > k)
    return col, max(1, end - col)


def _plan(here, k, cells, g, tol):
    """{cell id: (col, colspan)} of the whole sheet without column `k`, or None."""
    columns = defaultdict(list)
    for c in cells:
        columns[c["col"]].append(c)
    groups = {id(c): gr for cs in columns.values() for gr in _groups(cs, tol) for c in gr}
    moves, done = {}, set()
    for c in here:
        if id(c) in done:
            continue
        group = groups[id(c)]
        done.update(id(o) for o in group)
        options = []
        for step in (-1, 1):
            m = dict(moves)
            if _push(group, step, m, cells, groups, g, tol) and _free(m, cells, g, tol):
                far = sum(abs(g[o["col"] + step] - o["x0"]) for o in group)
                options.append((len(m), far, step, m))
        if not options:
            return None
        moves = min(options, key=lambda o: o[:3])[3]
    new = {id(c): _after(c, _span(c, cells), k, moves.get(id(c), 0)) for c in cells}
    rows = defaultdict(list)
    for c in cells:
        for r in CL._rows(c):
            rows[(c["page"], r)].append(c)
    for cs in rows.values():
        cs.sort(key=lambda c: c["col"])
        for a, b in zip(cs, cs[1:]):
            gap = new[id(b)][0] - new[id(a)][0]
            if gap < 1 or gap > b["col"] - a["col"] and str(a.get("text") or "").rstrip().endswith(":"):
                return None
    return new


def squeeze(out_cells, grids, doc_pages) -> int:
    """Drop columns, in place, while a sheet is wider than `allowed`. Returns
    how many went."""
    gone = 0
    for g, pages in zip(grids, doc_pages):
        cells = [c for c in out_cells if c["page"] in pages]
        if not cells or any("x1" not in c for c in cells):
            continue
        tol = CL._char(cells)
        most = allowed(cells, tol)
        # the sheet's last column may start at the last line of the grid
        n = len(g)
        g += [max(c["x1"] for c in cells)] * (max(c["col"] for c in cells) + 2 - n)
        extra = len(g) - n
        while len({c["col"] for c in cells}) > most:
            held = defaultdict(list)
            for c in cells:
                held[c["col"]].append(c)
            # a column the page does not print goes before one it prints
            order = sorted((k for k in range(1, len(g) - 1) if held.get(k)
                            and not any(CL._table(c) for c in held[k])),
                           key=lambda k: (CL.printed_column(held[k], 0.6 * tol), len(held[k]), k))
            for k in order:
                new = _plan(held[k], k, cells, g, tol)
                if new:
                    break
            else:
                break
            for c in cells:
                c["col"], span = new[id(c)]
                if span > 1 or "colspan" in c:
                    c["colspan"] = span
            del g[k]
            gone += 1
        if extra:
            del g[-extra:]
    return gone
