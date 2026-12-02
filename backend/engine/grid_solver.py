"""Grid solver (RUN T7, AP1/AP2): the columns of a sheet as the COMMON
REFINEMENT of every cell's edges, and each cell's span over them.

A cell gives the solver its text extent (`x0`, `x1`) and its ANCHOR edges:

  * a cell in a drawn box: both box edges (`left`, `right`);
  * left-aligned text with no box: its left edge only - it covers from its
    own left edge to the next cell's left edge on the same row (AP2);
  * right-aligned text (an amount column): its right edge only - it covers
    back to the previous cell's right edge;
  * centred text with no box: no anchor - it covers the grid columns its
    text lies over.

Grid lines are the anchor edges clustered within `tol` (AP1: start at 1.5
average character widths); a box edge wins over a text edge in a cluster
(the page drew it). Two lines closer than `micro` (one average character)
are one line (AP1: no micro-gaps). No grid line is ever made where no cell
edge sits: when two cells on one row would share a column, the solver adds
the right-hand cell's own left text edge as a line, and solves again.

    solve(cells, tol, micro) -> (lines, spans)
        cells: [{"row", "x0", "x1", "left"?, "right"?, "align"?, "boxed"?}]
        lines: sorted x positions (len = columns + 1)
        spans: [(col, colspan)] per cell, in the order given

Pure function, no PDF, no Excel: tests/test_t7_grid_solver.py.
"""
from __future__ import annotations


def cluster(edges, tol: float) -> list:
    """edges: [(x, weight)] -> sorted representative x per cluster. A
    cluster never grows wider than 2 x tol (single-link chains of ragged
    text edges would otherwise swallow a whole page)."""
    pts = sorted(edges)
    out, cur = [], []
    for x, wgt in pts:
        if cur and (x - cur[-1][0] > tol or x - cur[0][0] > 2 * tol):
            out.append(cur)
            cur = []
        cur.append((x, wgt))
    if cur:
        out.append(cur)
    reps = []
    for g in out:
        best = max(w for _x, w in g)
        xs = sorted(x for x, w in g if w == best)
        reps.append(xs[len(xs) // 2])
    return reps


def merge_micro(lines, support, micro: float) -> list:
    """Two grid lines closer than `micro` are one: the better supported
    one is kept."""
    out = []
    for x in sorted(lines):
        if out and x - out[-1] < micro:
            if support.get(x, 0) > support.get(out[-1], 0):
                out[-1] = x
            continue
        out.append(x)
    return out


def _nearest(lines, x):
    return min(range(len(lines)), key=lambda i: abs(lines[i] - x))


def _natural(lines, c, tol, snap=None):
    """(start, end) line indexes of a cell before row-wise extension. With
    `snap` (RUN T8, compact grids) an anchor edge with no grid line within
    `snap` of it - a stray text edge that made no line - covers from the
    last line at or left of its text (left edge) / to the first line at or
    right of it (right edge), never jumps to a line across its own text."""
    n = len(lines)
    s = e = None
    if c.get("left") is not None:
        s = _nearest(lines, c["left"])
        if snap is not None and abs(lines[s] - c["left"]) > snap:
            s = None
    if s is None:
        cand = [i for i in range(n) if lines[i] <= c["x0"] + tol]
        s = cand[-1] if cand else 0
    if c.get("right") is not None:
        e = _nearest(lines, c["right"])
        if snap is not None and abs(lines[e] - c["right"]) > snap:
            e = None
    if e is None:
        cand = [i for i in range(n) if lines[i] >= c["x1"] - tol]
        e = cand[0] if cand else n - 1
    return s, e


def cluster_counted(edges, tol: float) -> list:
    """RUN T8: like `cluster`, with how many edges each cluster holds:
    [(representative x, members)]."""
    pts = sorted(edges)
    out, cur = [], []
    for x, wgt in pts:
        if cur and (x - cur[-1][0] > tol or x - cur[0][0] > 2 * tol):
            out.append(cur)
            cur = []
        cur.append((x, wgt))
    if cur:
        out.append(cur)
    reps = []
    for g in out:
        best = max(w for _x, w in g)
        xs = sorted(x for x, w in g if w == best)
        reps.append((xs[len(xs) // 2], len(g), best))
    return reps


def _compact_lines(edges, extra, fixed, tol, snap, min_support, micro):
    """RUN T8: the grid lines of a compact solve. `fixed` lines (a table's
    column edges, already snapped across the document's tables) always
    stand; an edge within `snap` of one is that line. Any other edge makes
    a line only when at least `min_support` cell edges (a drawn box edge
    counts as enough) cluster there, or when the conflict pass asked for it
    (`extra`): one stray text edge makes no line."""
    support = {x: 10 ** 6 for x in fixed}
    loose = [(x, w) for x, w in edges if all(abs(x - f) > snap for f in fixed)]
    kept = []
    for x, n, best in cluster_counted(loose, tol):
        if n >= min_support or best >= 2:
            kept.append(x)
            support[x] = n
    for x, _w in extra:
        if all(abs(x - f) > 0.01 for f in fixed):
            kept.append(x)
            support[x] = support.get(x, 0) + 1
    return merge_micro(sorted(set(list(fixed) + kept)), support, micro)


def solve(cells, tol: float = 7.0, micro: float = 4.0, max_rounds: int = 400,
          fixed=None, snap=None, min_support=1):
    """`fixed`/`snap`/`min_support` (RUN T8): a compact solve - see
    `_compact_lines`. Without them the solve is the T7 common refinement."""
    edges, support = [], {}
    for c in cells:
        for k in ("left", "right"):
            if c.get(k) is not None:
                edges.append((float(c[k]), 2 if c.get("boxed") else 1))
    extra = []
    given_up = set()
    compact = fixed is not None
    fixed = sorted(fixed or [])
    for _ in range(max_rounds):
        if compact:
            lines = _compact_lines(edges, extra, fixed, tol, snap or tol, min_support, micro)
        else:
            lines = cluster(edges + extra, tol)
            for x, _w in edges + extra:
                r = min(lines, key=lambda L: abs(L - x)) if lines else x
                support[r] = support.get(r, 0) + 1
            lines = merge_micro(lines, support, micro)
        if not lines:
            lines = [min(c["x0"] for c in cells), max(c["x1"] for c in cells)] if cells else [0, 1]
        lo = min(c["x0"] for c in cells) if cells else 0
        hi = max(c["x1"] for c in cells) if cells else 1
        if lines[0] > lo + tol:
            lines.insert(0, lo)
        if lines[-1] < hi - tol:
            lines.append(hi)
        nat = [_natural(lines, c, tol, snap if compact else None) for c in cells]
        conflict = None
        rows = {}
        for i, c in enumerate(cells):
            rows.setdefault(c["row"], []).append(i)
        for r, idx in rows.items():
            idx.sort(key=lambda i: cells[i]["x0"])
            prev_end = None
            for i in idx:
                s, e = nat[i]
                if (e <= s or (prev_end is not None and s < prev_end)) and i not in given_up:
                    conflict = i
                    break
                prev_end = e
            if conflict is not None:
                break
        if conflict is None:
            break
        c = cells[conflict]
        s, e = nat[conflict]
        if e <= s:
            # the cell lies inside one column: its own two text edges are lines
            new = [(c["x0"], 1), (c["x1"], 1)]
        else:
            new = [(c["x0"], 1)]
        # RUN T12: nothing new only when EVERY new edge is already asked for
        # (the old test `all(... for L in extra)` was true for an empty
        # `extra`, so the pass gave up at the first conflict of every
        # document and its cells were pushed past the grid's last line)
        if all(any(abs(x - L) < 0.01 for L, _ in extra) for x, _w in new):
            # nothing new to add: give up on this cell, it shares a column.
            # RUN T12 (A8): on THIS cell only - the loop used to stop here,
            # leaving every later conflict of the document unsolved (two
            # dates of another row then shared a column and one was pushed
            # past the grid's last line)
            given_up.add(conflict)
            continue
        extra += new
    spans = [None] * len(cells)
    rows = {}
    for i, c in enumerate(cells):
        rows.setdefault(c["row"], []).append(i)
    for r, idx in rows.items():
        idx.sort(key=lambda i: cells[i]["x0"])
        se = [list(nat[i]) for i in idx]
        # AP2: left-aligned text covers to the next cell's left edge on its
        # row; right-aligned text covers back to the previous cell's right
        for k, i in enumerate(idx):
            if cells[i].get("right") is None and cells[i].get("align", "left") == "left" \
                    and k + 1 < len(idx) and cells[i].get("left") is not None \
                    and not cells[i].get("boxed"):
                se[k][1] = max(se[k][1], se[k + 1][0])
        for k, i in enumerate(idx):
            if cells[i].get("align") == "right" and cells[i].get("left") is None and k > 0:
                se[k][0] = min(se[k][0], se[k - 1][1])
        for k, i in enumerate(idx):
            s, e = se[k]
            if k > 0:
                s = max(s, se[k - 1][1])
            e = max(e, s + 1)
            se[k] = [s, e]
            spans[i] = (s, e - s)
    return lines, spans
