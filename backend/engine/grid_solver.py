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


def _groups(edges, tol: float) -> list:
    """The members of each cluster `cluster` would make, left to right."""
    out = []
    for x, w in sorted(edges):
        if out and x - out[-1][-1][0] <= tol and x - out[-1][0][0] <= 2 * tol:
            out[-1].append((x, w))
        else:
            out.append([(x, w)])
    return out


def _compact_lines(edges, extra, fixed, tol, snap, min_support, micro):
    """RUN T8: the grid lines of a compact solve. `fixed` lines (a table's
    column edges, already snapped across the document's tables) always
    stand; an edge within `snap` of one is that line. Any other edge makes
    a line only when at least `min_support` cell edges (a drawn box edge
    counts as enough) cluster there, or when the conflict pass asked for it
    (`extra`): one stray text edge makes no line."""
    support = {x: 10 ** 6 for x in fixed}
    # RUN T21 (P1): a cluster of edges is compared with the fixed lines as a
    # WHOLE (by its middle edge, within the snap distance and half the cluster
    # tolerance) before its single edges are. Comparing each edge alone cut a
    # cluster in two where it crossed the snap distance, and the part left
    # over made a column right beside the table's own line (a list indented
    # one snap from it) - or did not, when the page was printed a fraction of
    # a point to the side.
    loose = []
    for g in _groups(edges, tol):
        mid = g[len(g) // 2][0]
        if all(abs(mid - f) > snap + 0.5 * tol for f in fixed):
            loose += [(x, w) for x, w in g if all(abs(x - f) > snap for f in fixed)]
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


#: RUN T15 (L1): a text at most this many times wider than the columns it
#: starts in keeps them when the next cell on its row starts inside its last
#: one (the writer shrinks it to fit: 1.25 = a 10 pt text down to 8 pt)
OVERRUN_MAX = 1.25


def _pack_rows(cells, nat, ncols, pinned=None, shrink=True, text=None, lines=None, torn=None):
    """RUN T15 (L1): place each row's cells in the columns that exist. A
    cell whose natural span starts inside the cell before it is moved to
    the column after that cell (its span shrinks to what is left of its
    natural end, at least one column): a text run printed inside an
    existing column does not make a column of its own. A chain of moved
    cells that runs past the last column is moved left as one, over the
    cells before it that are not PINNED (`pinned[i]`: the cell's own edge
    is a grid line - it stays on it) and as far as the cell before the
    chain leaves room; then a cell of the chain spanning 2+ columns gives
    up the columns its text only reaches into; the cells that still do not
    fit are returned as `overflow` (the solver then gives them lines of their own, as the T7
    conflict pass did). Returns ([start, end] per cell, overflow ids)."""
    se = [list(x) for x in nat]
    pinned = pinned or [False] * len(cells)
    overflow = []
    rows = {}
    for i, c in enumerate(cells):
        rows.setdefault(c["row"], []).append(i)
    row_torn = []
    for idx in rows.values():
        idx.sort(key=lambda i: cells[i]["x0"])
        prev = None
        for i in idx:
            s, e = se[i]
            if prev is not None and s < se[prev][1]:
                # the cell before it spans over this cell's start: that cell
                # keeps the columns its own TEXT covers (`text`: the span of
                # its text alone, no box or anchor) and this one starts after
                # them - a box or a table column shared by two texts on one
                # row is split between them, never the later text pushed to
                # the far side of the whole box
                te = text[prev][1] if text is not None else se[prev][1]
                pe = max(se[prev][0] + 1, min(se[prev][1], te))
                # RUN T15 (L7): the column this cell's TEXT starts in - two
                # texts sharing one table column (a glued number/name run and
                # the figure printed beside it) split at the later text's
                # start when the earlier one only reaches a little into that
                # column, so the later text keeps its column on every row
                # instead of it and every cell after it moving one right
                k = max(s, text[i][0]) if text is not None else s
                if lines is not None and se[prev][0] < k < pe                         and cells[prev]["x1"] - cells[prev]["x0"] <= OVERRUN_MAX * (lines[k] - lines[se[prev][0]]):
                    s = k
                if lines is not None and s > se[prev][0]                         and cells[prev]["x1"] - cells[prev]["x0"] <= OVERRUN_MAX * (lines[s] - lines[se[prev][0]]):
                    # the earlier text only REACHES a little into this cell's
                    # column (at most OVERRUN_MAX times its own columns' width):
                    # it keeps its columns and the writer fits it there
                    # (shrink to fit) - a label printed a few points wider
                    # than the figure column beside it does not move the
                    # figure out of its column
                    pe = s
                se[prev][1] = pe
                s = max(s, pe)
            # RUN T21 (P4): a RIGHT-aligned text whose right edge is a grid
            # line, pushed by the text before it to start at or past that
            # line, has left its own column (a heading over an empty column
            # made no line between it and the heading before it, and every
            # heading after it moved one right): it asks for a line at its
            # own left edge instead (`torn`, returned with the overflow).
            # Only when the text that pushed it stands at its OWN natural
            # start (a chain of texts printed inside one column still packs)
            # and it is a WORD, not a figure (a figure pushed by a long label
            # beside it is the label's overrun, which the pack's own rules
            # place; a line at the figure's edge cut its column in two)
            if (torn is not None and prev is not None and pinned[i]
                    and cells[i].get("right") is not None
                    and not cells[i].get("figure")
                    and cells[prev].get("loose", True)          # a `$` is its figure's
                    and se[prev][0] == nat[prev][0]
                    and nat[i][1] > nat[i][0] and s >= nat[i][1]):
                row_torn.append(i)
            e = max(e, s + 1)
            se[i] = [s, e]
            prev = i
        # ... and only when the push CARRIES ON: the next text of the row is
        # moved off its natural start too (the headings after it all one
        # column right). A value pushed past a label with room after it is
        # left as the pack placed it (label/value pairs stay aligned)
        for i in row_torn:
            k = idx.index(i)
            if k + 1 < len(idx) and se[idx[k + 1]][0] > nat[idx[k + 1]][0]:
                torn.append(i)
        row_torn = []
        over = se[idx[-1]][1] - ncols
        if over <= 0:
            continue
        # the chain ending on the last cell: contiguous, unpinned cells
        k0 = len(idx) - 1
        while (k0 > 0 and not pinned[idx[k0 - 1]]
               and se[idx[k0 - 1]][1] == se[idx[k0]][0]):
            k0 -= 1
        if not pinned[idx[k0]]:
            room = se[idx[k0]][0] - (se[idx[k0 - 1]][1] if k0 > 0 else 0)
            shift = min(over, room)
            for k in range(k0, len(idx)):
                se[idx[k]][0] -= shift
                se[idx[k]][1] -= shift
            over -= shift
        # still over: an unpinned cell of the chain spanning 2+ columns
        # gives up the columns its text only reaches into (keeping one),
        # the cells after it move left by as much - a text printed a little
        # wider than its column does not make a column for the whole sheet
        for k in (range(k0, len(idx)) if shrink else ()):
            if over <= 0:
                break
            i = idx[k]
            give = min(over, se[i][1] - se[i][0] - 1) if not pinned[i] else 0
            if give <= 0:
                continue
            se[i][1] -= give
            for k2 in range(k + 1, len(idx)):
                se[idx[k2]][0] -= give
                se[idx[k2]][1] -= give
            over -= give
        for i in idx:
            if se[i][1] > ncols:
                overflow.append(i)
    return se, overflow


def solve(cells, tol: float = 7.0, micro: float = 4.0, max_rounds: int = 400,
          fixed=None, snap=None, min_support=1, pack=False):
    """`fixed`/`snap`/`min_support` (RUN T8): a compact solve - see
    `_compact_lines`. Without them the solve is the T7 common refinement.
    `pack` (RUN T15, L1): a row conflict moves the cell into the next
    column instead of making a line at its edge (`_pack_rows`); lines are
    added only for cells no column is left for."""
    edges, support = [], {}
    for c in cells:
        if not c.get("loose", True):
            continue                    # RUN T15 (L1): placed, never a line of its own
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
        if pack:
            pinned = [any(c.get(k) is not None and abs(L - float(c[k])) <= tol for L in lines
                          for k in ("left", "right")) for c in cells]
            text = [_natural(lines, dict(x0=c["x0"], x1=c["x1"]), tol) for c in cells]
            torn = []
            packed, overflow = _pack_rows(cells, nat, len(lines) - 1, pinned, text=text,
                                          lines=lines, torn=torn)
            # a torn text asks for a line only when it is a separate fact:
            # it may make lines at all (a lone sign may not), and it stands
            # further from the text before it than two snap tolerances (a
            # word gap inside one printed phrase, `Form 1099-NEC`, does not),
            # and the column its line makes holds a text of another row too
            # (a right-aligned text ending on the same edge and starting at
            # or right of its left edge: the figures under a heading)
            for i in torn:
                c = cells[i]
                before = [o["x1"] for o in cells
                          if o["row"] == c["row"] and o is not c and o["x0"] < c["x0"]]
                under = any(o["row"] != c["row"] and o.get("right") is not None
                            and abs(o["right"] - c["right"]) <= tol
                            and o["x0"] >= c["x0"] - tol for o in cells)
                if (c.get("loose", True) and i not in overflow and under
                        and (not before or c["x0"] - max(before) > 2 * tol)):
                    overflow = list(overflow) + [i]
            new = []
            for i in overflow:                 # the T7 conflict pass's own lines
                c, (s, e) = cells[i], nat[i]
                for x in ((c["x0"], c["x1"]) if e <= s else (c["x0"],)):
                    if not any(abs(x - L) < 0.01 for L, _ in extra):
                        new.append((x, 1))
            if not overflow or not new:
                nat = [tuple(x) for x in packed]
                break
            extra += new
            continue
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
    ncols = len(lines) - 1
    for r, idx in rows.items():
        idx.sort(key=lambda i: cells[i]["x0"])
        se = [list(nat[i]) for i in idx]
        if pack:
            # a packed cell past the last column (no room was found) is
            # clipped to the grid: its last columns, never past the sheet
            for k in range(len(se)):
                if se[k][1] > ncols:
                    w = max(1, se[k][1] - se[k][0])
                    se[k] = [max(0, ncols - w), ncols]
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
