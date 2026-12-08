"""RUN T18: a printed row that reached no cell is said.

The other completeness checks look for FIGURES (a line with two amounts, a
date and an amount). A list of names and desks, a fixed-asset register whose
rows are twelve words long, a card statement with a date in three words: none
of them counted as rows, and an answer that left out 12 of 28 of them finished
READY. This check asks the page only one thing: which printed lines stand in
the same columns as the rows that WERE read, and belong to none of them.

Positions only, no vocabulary but the total words (a total is not a row; the
conservation check looks after it). Nothing here changes a value."""
from __future__ import annotations

import re
from bisect import bisect_left

from conservation import _TOTAL_WORD, _paragraph, kind_of
from source_inventory import _BALANCE_LINE

MIN_ROWS = 4          # fewer rows than this do not show where the columns are
MIN_ANCHORS = 3       # a label and one figure is how any line looks
SUPPORT = 0.6         # an edge is a column's when this share of the rows have it


def _norm(t) -> str:
    return re.sub(r"[^0-9a-z]+", "", str(t or "").casefold())


def _toks(s) -> list:
    return [x for x in (_norm(t) for t in str(s or "").split()) if x]


def _words(line) -> list:
    return [w for w in line or () if isinstance(w, dict) and _norm(w.get("text"))]


def _edges(ws) -> list:
    return [("L", float(w.get("x0", 0) or 0)) for w in ws] + [("R", float(w.get("x1", 0) or 0)) for w in ws]


def _tol(ws) -> float:
    h = [float(w.get("bottom", 0) or 0) - float(w.get("top", 0) or 0) for w in ws]
    return max(1.5, 0.25 * (sorted(h)[len(h) // 2] if h else 0))


def _anchors(lines) -> list:
    """The word edges the rows share: [(side, x)]."""
    out = []
    for side in "LR":
        xs = sorted((x, i) for i, ws in enumerate(lines) for s, x in _edges(ws) if s == side)
        tol, k = max((_tol(ws) for ws in lines), default=1.5), 0
        while k < len(xs):
            j = k
            while j < len(xs) and xs[j][0] - xs[k][0] <= 2 * tol:
                j += 1
            if len({i for _x, i in xs[k:j]}) >= SUPPORT * len(lines):
                out.append((side, sum(x for x, _i in xs[k:j]) / (j - k)))
                k = j
            else:
                k += 1
    return out


def _hits(ws, anchors, tol) -> int:
    by = {s: sorted(x for t, x in _edges(ws) if t == s) for s in "LR"}
    n = 0
    for s, x in anchors:
        a = by[s]
        i = bisect_left(a, x - 1.5 * tol)
        n += i < len(a) and a[i] <= x + 1.5 * tol
    return n


def _overlap(line, row) -> int:
    left, n = list(row), 0
    for t in line:
        if t in left:
            left.remove(t)
            n += 1
    return n


def lost(page_lines, numbers, tables, other_text=(), scanned=()) -> list:
    """[(table name, file page, [line text])] - printed lines in the columns of
    a table's rows that no row, field or message holds.

    `tables`: [{"name", "headers": [...], "rows": [(file page or None, text)]}],
    the text being every cell of the row and its quoted line. `other_text`:
    whatever else says a line (a field's quote, a flagged row's content).
    `scanned`: pages read by machine, whose words need not match letter by letter."""
    pages = {n: [(ws, [x for w in ws for x in _toks(w.get("text"))])
                 for ws in (_words(ln) for ln in (page_lines or [])[k] if k < len(page_lines or [])) if ws]
             for k, n in enumerate(numbers)} if page_lines else {}
    used, mine = set(), {}                      # (page, line no.)
    for t in tables:
        for pg, text in t["rows"]:
            row, best = _toks(text), None
            if not row:
                continue
            # its own page first; a row whose page was said wrong, anywhere
            for n in ([pg] if pg in pages else []) + [x for x in pages if x != pg]:
                if best is not None and best[1] == pg:
                    break
                need = .5 if n in scanned else .8
                for i, (_ws, lt) in enumerate(pages[n]):
                    if (n, i) in used:
                        continue
                    o = _overlap(lt, row)
                    # the line is the row's; or the row is all on it, beside
                    # another block; or its words are printed run together
                    if not (o and o >= need * len(lt)) and not (
                            len(row) > 1 and o >= max(2, .9 * len(row)) and any(c.isdigit() for x in row for c in x)):
                        a, b = "".join(lt), "".join(row)
                        if len(a) < 6 or len(b) < 6 or (a not in b and b not in a):
                            continue
                        o = max(o, 1)
                    if best is None or (o, -len(lt)) > best[0]:
                        best = ((o, -len(lt)), n, i)
            if best is None:
                continue
            _o, n, i = best
            used.add((n, i))
            mine.setdefault(t["name"], []).append((n, i))
            for j in (i - 2, i - 1, i + 1, i + 2):      # a record printed on several lines
                if 0 <= j < len(pages[n]) and set(pages[n][j][1]) <= set(row) - set(pages[n][i][1]):
                    used.add((n, j))
    held = {}                                   # a statement printed twice: the same line on another page
    for n, i in used:
        held.setdefault(tuple(pages[n][i][1]), set()).add(n)
    said = [" ".join(_toks(s)) for s in other_text if s]
    out, told = [], set()
    for t in tables:
        own = mine.get(t["name"]) or []
        if len(own) < MIN_ROWS:
            continue
        rows = [pages[n][i][0] for n, i in own]
        anchors = _anchors(rows)
        seen = sorted(_hits(ws, anchors, _tol(ws)) for ws in rows)
        need = max(MIN_ANCHORS, -(-3 * seen[len(seen) // 2] // 4))
        figures = sorted(sum(kind_of(w.get("text")) is not None for w in ws) for ws in rows)
        figures = -(-figures[len(figures) // 2] // 2)           # half of what a row usually holds
        if not figures and (len(own) < 10 or need < 4):
            continue                            # words only: too little to know a row by
        heads = {x for h in t["headers"] for x in _toks(h)}
        for n, lines in pages.items():
            miss = []
            for i, (ws, lt) in enumerate(lines):
                text = " ".join(str(w.get("text", "")) for w in ws)
                if (n, i) in used or (n, i) in told or _hits(ws, anchors, _tol(ws)) < need:
                    continue
                if _TOTAL_WORD.search(text) or _BALANCE_LINE.search(text) or sum(x in heads for x in lt) * 2 > len(lt):
                    continue
                if sum(kind_of(w.get("text")) is not None for w in ws) < figures:
                    continue
                if n in scanned and not any(c.isdigit() for c in text):
                    continue                    # a scan's letter-spaced heading, a smudge
                if _paragraph(text.split()) and not any(
                        float(b.get("x0", 0)) - float(a.get("x1", 0)) > 4 * _tol(ws) for a, b in zip(ws, ws[1:])):
                    continue                    # a sentence: its words stand under anything
                if held.get(tuple(lt), set()) - {n}:
                    continue
                key = " ".join(lt)
                if any(key in s for s in said):
                    continue
                if not any(c.isdigit() for c in text) and any(
                        o != n and any(lt == x for _w, x in ls) for o, ls in pages.items()):
                    continue                    # printed on every page: a heading
                told.add((n, i))
                miss.append(text)
            if miss:
                out.append((t["name"], n, miss))
    return out


def sentence(name, page, lines) -> str:
    k = len(lines)
    shown = "; ".join(repr(x[:60]) for x in lines[:3]) + (f" and {k - 3} more" if k > 3 else "")
    return (f"Page {page} prints {k} line{'s' * (k != 1)} set out like the rows of table {name!r} "
            f"that {'are' if k != 1 else 'is'} in no cell: {shown}.")
