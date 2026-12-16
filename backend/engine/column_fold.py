"""RUN T20 (P1, F1/F10/F11/F24): a column must earn its place - ONE rule,
shared by As Printed (as_printed.py) and Organized (structure_engine.py).

A sheet column in which cells start on fewer than `min_support` distinct
rows (a margin, an indent step, a jittery scan edge) folds into a neighbour
column, provided NO row has a cell starting in both; when both sides are
free the side is chosen by the edge type of its cells (mostly right-aligned:
the right neighbour, otherwise the left).

Then the same test for supported columns: two neighbouring columns that NO
row fills both of are one printed column split by an edge (two indent steps,
a label and a value that never meet, a scan edge that drifted): they fold,
the pair with the fewest rows first, so a chain folds as far as the rows
allow and no further.

EXCEPT two amount levels (F10): two neighbouring columns that EACH hold
figures on two or more rows are the page's inner and outer figure columns
(items and their totals) - they never share a row by construction, and they
are two columns. A property of the cells, not of any word.

Folding moves cells sideways only: never to another row, never a changed
text. A column holding a pinned cell (a reviewer's edit) never folds.
Repeats until stable.
"""
from __future__ import annotations

import re

#: one printed amount or count: sign, currency, digits with separators,
#: decimals, brackets, percent, trailing minus. Dates are not amounts.
_AMOUNT = re.compile(r"[(+\-−]?[$€£¥₹]?\s?\d[\d,.' ]*\)?%?[-−]?")
_DATE = re.compile(r"\d{1,4}[/.\-]\d{1,2}[/.\-]\d{1,4}")


def figure_text(text) -> bool:
    """A cell text that is one printed amount (not a date, not a word)."""
    t = str(text or "").strip()
    return bool(t) and bool(_AMOUNT.fullmatch(t)) and not _DATE.fullmatch(t)


def edge_tolerance(boxes) -> float:
    """How far apart two right edges may be and still be ONE edge: 0.6 of
    the median character width of the given (x0, x1, text) boxes - taken
    from the page, never a fixed number of points."""
    ws = sorted((x1 - x0) / len(t) for x0, x1, t in boxes if t and x1 > x0)
    return 0.6 * ws[len(ws) // 2] if ws else 0.0


def amount_levels(ends, tol) -> list:
    """Right edges clustered one-dimensionally: [[edge, ...], ...] left to
    right; neighbours closer than `tol` are one edge (one amount level)."""
    out = []
    for e in sorted(ends):
        if out and e - out[-1][-1] <= tol:
            out[-1].append(e)
        else:
            out.append([e])
    return out


#: two figures this many sheet rows apart or fewer are of one block
LEVEL_ROWS = 3


def _interleaved(ra, rb) -> bool:
    """Figures of two columns belong to ONE block (items and totals): some
    figure of one lies within LEVEL_ROWS rows of a figure of the other.
    Row keys are ints or (group, row) tuples; groups (pages) never mix."""
    def split(k):
        return (k[0], k[1]) if isinstance(k, tuple) else (None, k)
    by = {}
    for k in rb:
        g, r = split(k)
        by.setdefault(g, []).append(r)
    for k in ra:
        g, r = split(k)
        if any(abs(r - x) <= LEVEL_ROWS for x in by.get(g, ())):
            return True
    return False


def _median(xs):
    xs = sorted(xs)
    return xs[len(xs) // 2]


def fold_columns(cells, ncols, on_merge=None, *, row_key=lambda c: c["row"],
                 is_figure=lambda c: False, pinned=lambda c: False,
                 align=lambda c: "left", edges=lambda c: None, min_support=2,
                 apart=None) -> int:
    """Fold the columns of `cells` (dicts with "col" and optional "colspan")
    in place. `ncols()` is the current number of columns; `on_merge(lo)` is
    told that columns lo and lo + 1 became one (after the cells moved).
    `edges(c)` gives a cell's printed (x0, x1) or None. `apart(ca, cb)`
    (optional) is True when the page draws a separation between the cells
    of two neighbouring columns (a vertical line): they never fold.
    Returns the number of folds."""
    kw = dict(row_key=row_key, is_figure=is_figure, pinned=pinned, align=align,
              edges=edges, min_support=min_support, apart=apart)
    by_distance = False
    if FOLD_BY_DISTANCE:
        # RUN T23 R3: position orders the folds only when it folds AS MANY
        # columns as the row-count order. Closest-first can let a column
        # absorb its printed neighbour and then share a row with a column
        # only the other order could fold, leaving the sheet one column
        # wider (T22 run 18: a 15-column statement became 16). Both orders
        # are tried on the cells' own columns, which are then put back.
        state = [(c["col"], c.get("colspan")) for c in cells]
        n0 = ncols()

        def trial(dist):
            left = [n0]

            def merged(_lo):
                left[0] -= 1
            got = _fold(cells, lambda: left[0], merged, dist, **kw)
            for c, (col, span) in zip(cells, state):
                c["col"] = col
                if span is None:
                    c.pop("colspan", None)
                else:
                    c["colspan"] = span
            return got
        by_distance = trial(True) >= trial(False)
    return _fold(cells, ncols, on_merge, by_distance, **kw)


def _fold(cells, ncols, on_merge, by_distance, *, row_key, is_figure, pinned,
          align, edges, min_support, apart) -> int:
    folds = 0
    changed = True
    figure_boxes = []
    for c in cells:
        e = edges(c) if is_figure(c) else None
        if e:
            figure_boxes.append((e[0], e[1], str(c.get("text") or "").strip()))
    tol = edge_tolerance(figure_boxes)
    while changed and ncols() > 1:
        changed = False
        rows_at, figs_at, ends_at, frozen = {}, {}, {}, set()
        for c in cells:
            if _no_readable_char(c):
                continue
            rows_at.setdefault(c["col"], set()).add(row_key(c))
            if is_figure(c):
                figs_at.setdefault(c["col"], set()).add(row_key(c))
                e = edges(c)
                if e:
                    ends_at.setdefault(c["col"], []).append(e[1])
            if pinned(c):
                frozen.add(c["col"])
        n = ncols()

        def may(a, b):
            if a in frozen or b in frozen or rows_at.get(a, set()) & rows_at.get(b, set()):
                return False
            if apart is not None and apart([c for c in cells if c["col"] == min(a, b)],
                                           [c for c in cells if c["col"] == max(a, b)]):
                return False
            fa, fb = figs_at.get(a, set()), figs_at.get(b, set())
            if len(fa) < 2 or len(fb) < 2 or not _interleaved(fa, fb):
                return True
            # figures of one block in both: one level only when they end on
            # one edge (a split edge), else two levels - never folded
            ea, eb = ends_at.get(a), ends_at.get(b)
            return bool(ea and eb and tol and abs(_median(ea) - _median(eb)) <= tol)

        for k in range(n):
            here = rows_at.get(k, set())
            if not here or len(here) >= min_support:
                continue
            al = [align(c) or "left" for c in cells if c["col"] == k]
            order = (k + 1, k - 1) if al.count("right") * 2 > len(al) else (k - 1, k + 1)
            for m in order:
                if 0 <= m < n and may(k, m):
                    _merge(cells, min(k, m))
                    if on_merge:
                        on_merge(min(k, m))
                    changed = True
                    break
            if changed:
                break
        if changed:
            folds += 1
            continue
        pairs = [(len(rows_at[k]) + len(rows_at[k + 1]), k) for k in range(n - 1)
                 if rows_at.get(k) and rows_at.get(k + 1) and may(k, k + 1)]
        if pairs and by_distance:
            pe = _printed_edges(cells, align, edges, is_figure)
            pairs = [(_edge_distance(pe, k), r, k) for r, k in pairs]
            pairs = [(r, k) for _d, r, k in sorted(pairs)][:1]
        if pairs:
            lo = min(pairs)[1]
            _merge(cells, lo)
            if on_merge:
                on_merge(lo)
            changed = True
            folds += 1
    return folds


#: RUN T22 D3 rule 1: when several neighbouring pairs may fold, the pair
#: whose printed edges are CLOSEST folds first (left edges of text, right
#: edges of figures), not the pair with the fewest rows. The old order let a
#: column first absorb a far neighbour, after which it shared rows with its
#: true printed neighbour and never reached it - the result followed row
#: counts, not positions. No threshold: it only orders the folds the rule
#: above already allows. Pairs without measured edges come last, in the
#: old order.
FOLD_BY_DISTANCE = False


def _printed_edges(cells, align, edges, is_figure) -> dict:
    """col -> (right?, median x0, median x1) over the cells of ONE column
    that carry printed edges. A spanning or centred cell (a title placed
    across columns) is no position of the column it starts in."""
    acc = {}
    for c in cells:
        if c.get("colspan", 1) != 1 or _no_readable_char(c) or align(c) == "center":
            continue
        e = edges(c)
        if not e:
            continue
        right = bool(is_figure(c)) or align(c) == "right"
        acc.setdefault(c["col"], []).append((right, e[0], e[1]))
    out = {}
    for k, v in acc.items():
        out[k] = (sum(r for r, _a, _b in v) * 2 > len(v),
                  _median([a for _r, a, _b in v]), _median([b for _r, _a, b in v]))
    return out


def _edge_distance(pe, k) -> float:
    """How far apart the printed edges of columns k and k + 1 are: right
    edges when both hold mostly right-aligned cells, left edges when both
    hold mostly left-aligned ones, else how far apart their printed boxes
    lie (RUN T23 R3: negative when they overlap - the more they share in x,
    the nearer). A left-aligned column's right edge is ragged and a
    right-aligned one's left edge is too, so a mixed pair has no common
    alignment edge to compare; taking the nearer of two ragged edges let a
    text column fold into a figure column it merely ended beside, away
    from the column printed over it."""
    a, b = pe.get(k), pe.get(k + 1)
    if not a or not b:
        return float("inf")
    if a[0] and b[0]:
        return abs(a[2] - b[2])
    if not a[0] and not b[0]:
        return abs(a[1] - b[1])
    return max(a[1], b[1]) - min(a[2], b[2])


#: RUN T20 P9 (F1): a glyph no reader can turn into a character - a font's
#: private-use icon, U+FFFD, an unmapped `(cid:n)` (perception._GARBLE)
_GLYPH_ONLY = re.compile(r"\(cid:\d+\)|[�-]|\s")


def _no_readable_char(c) -> bool:
    """RUN T20 P9 (F1): a cell whose text is ONLY unreadable glyphs (an icon
    before a title) holds no column: it is not content (the sheet never shows
    it), so it must not make a row "shared" and keep a margin column apart
    (an icon at the margin, the title one step in, labels at the margin).
    An empty text is not this case (an empty box keeps its cell)."""
    t = c.get("text")
    t = c.get("value") if t is None else t
    if not isinstance(t, str) or not t.strip():
        return False
    return not _GLYPH_ONLY.sub("", t)


def _merge(cells, lo) -> None:
    """Columns lo and lo + 1 become one: cells right of the line move one
    column left, a span over it shrinks by one."""
    for c in cells:
        if c["col"] > lo:
            c["col"] -= 1
        elif c["col"] + c.get("colspan", 1) > lo + 1:
            c["colspan"] = max(1, c.get("colspan", 1) - 1)
