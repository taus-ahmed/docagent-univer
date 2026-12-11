"""RUN T21 (P1): the columns a page DRAWS for a table.

A ruled table says where each column begins and ends: its heading row is cut
into cells and the rows under it are ruled at the same places. The ink alone
cannot say it - a column whose rows are all empty has no ink, and two narrow
headings side by side look like one phrase. Both downloads read the drawn
columns first; a table without them keeps the columns its ink makes."""
from __future__ import annotations

from collections import Counter

import structure_geometry as G
from column_fold import figure_text

#: a tool's hook (tools/t21_drawn_trace.py); never set by the engine
TRACE = None


def drawn_row(page, ln) -> list:
    """[box] drawn along line `ln`, left to right: the cells one ruled row is
    cut into (a box holding another of them is a frame, not a cell)."""
    y = (ln["top"] + ln["bottom"]) / 2
    tall = 4 * (ln.get("size") or 10)
    row = [b for b in page.get("boxes") or [] if b["top"] - 1 <= y <= b["bottom"] + 1
           and b["bottom"] - b["top"] <= tall and b["x1"] - b["x0"] > 4]
    row = _without_padding(page, ln, row)
    row = [b for b in row if not any(
        o is not b and b["x0"] - 1 <= o["x0"] and o["x1"] <= b["x1"] + 1
        and o["x1"] - o["x0"] < b["x1"] - b["x0"] - 2 for o in row)]
    out = []
    for b in sorted(row, key=lambda b: (b["x0"], b["top"])):
        if not out or b["x0"] > out[-1]["x1"] - 2:
            out.append(b)
    return out


def _without_padding(page, ln, row) -> list:
    """RUN T21: a shaded cell whose paragraph is shaded too is drawn as a cell
    with one box inside it, set in by the cell's margin on both sides, and a
    narrow strip at each margin. The cell is the outer box: the strips (empty,
    narrower than a text is high, inside another box) and a lone inset box go."""
    size = float(ln.get("size") or 10)
    mids = [(w["x0"] + w["x1"]) / 2 for w in page.get("words") or []
            if ln["top"] <= (w["top"] + w["bottom"]) / 2 <= ln["bottom"]]

    def inside(a, b):
        return a is not b and b["x0"] - 1 <= a["x0"] and a["x1"] <= b["x1"] + 1 \
            and a["x1"] - a["x0"] < b["x1"] - b["x0"] - 2
    strips = [b for b in row if b["x1"] - b["x0"] < size and any(inside(b, o) for o in row)
              and not any(b["x0"] <= x <= b["x1"] for x in mids)]
    row = [b for b in row if not any(b is s for s in strips)]
    gone = []
    for o in row:
        own = [b for b in row if inside(b, o)]
        if len(own) == 1 and 2 < own[0]["x0"] - o["x0"] < size and 2 < o["x1"] - own[0]["x1"] < size:
            gone.append(own[0])
    return [b for b in row if not any(b is g for g in gone)]


def drawn_columns(page, head, rows) -> list:
    """RUN T21 (P1): [(x0, x1)] of the columns the page DRAWS for a table, or
    []. PROPERTY: the heading line stands in three or more cells of one ruled
    row, side by side with no space between them, at least two of them holding
    words, and at least half of the rows (two at least) are ruled at three or
    more of the same edges. Nobody reading such a page asks where a column
    ends; the ink alone cannot say it (a column whose rows are all empty, a
    narrow heading beside a wide one)."""
    chain, best = [], []
    for b in drawn_row(page, head):
        if chain and abs(b["x0"] - chain[-1]["x1"]) > 2:
            chain = []
        chain.append(b)
        if len(chain) > len(best):
            best = list(chain)
    if len(best) < 3:
        return []
    ws = G._words_of(page, head)
    named = sum(1 for b in best if any(b["x0"] - 1 <= (w["x0"] + w["x1"]) / 2 <= b["x1"] + 1 for w in ws))
    if named < 2 or any(w["x0"] + 2 < b["x1"] < w["x1"] - 2 for w in ws for b in best):
        return []                            # (a word across an edge: no cell of this line)
    edges = [best[0]["x0"]] + [b["x1"] for b in best]
    ruled = sum(1 for ln in rows if sum(1 for e in edges if any(
        abs(e - q) <= 2 for b in drawn_row(page, ln) for q in (b["x0"], b["x1"]))) >= 3)
    if ruled < 2 or 2 * ruled < len(rows):
        return []
    return list(zip(edges, edges[1:]))


def _chain(row) -> list:
    """The longest run of cells side by side with no space between them."""
    chain, best = [], []
    for b in row:
        if chain and abs(b["x0"] - chain[-1]["x1"]) > 2:
            chain = []
        chain.append(b)
        if len(chain) > len(best):
            best = list(chain)
    return best


def _ink(w):
    col = w.get("color")
    return (bool(w.get("bold")),
            tuple(round(float(x), 1) for x in col) if isinstance(col, (list, tuple)) else col)


def _in_the_middle(ln, box) -> bool:
    """The line stands half way up its box, as a heading in a high bar does;
    a form's box label stands at the top, over the room for its answer."""
    return abs(ln["top"] + ln["bottom"] - box["top"] - box["bottom"]) <= 0.4 * (box["bottom"] - box["top"])


def ruled_under(page, ln, edges) -> list:
    """The boxes line `ln` stands in that are cut at the heading's own edges,
    however high the row is and whatever is drawn inside a cell (a coloured
    label)."""
    y = (ln["top"] + ln["bottom"]) / 2
    return [b for b in page.get("boxes") or [] if b["top"] - 1 <= y <= b["bottom"] + 1
            and all(any(abs(e - v) <= 2 for e in edges) for v in (b["x0"], b["x1"]))
            and sum(1 for e in edges if b["x0"] - 2 <= e <= b["x1"] + 2) < len(edges)]


def _amount_alone(page, ln, edges) -> bool:
    """An amount is all the line holds between two of the table's edges."""
    ws = G._words_of(page, ln)
    for a, b in zip([float("-inf")] + edges, edges + [float("inf")]):
        own = [w["text"] for w in ws if a < (w["x0"] + w["x1"]) / 2 <= b]
        if any(G.is_amount(t) for t in own) and not any(ch.isalpha() for t in own for ch in t):
            return True
    return False


def text_tables(page, lines) -> list:
    """RUN T21 (P1): [(heading line, [row lines])] of the tables a page draws
    that hold TEXT only. A table is found by its figures elsewhere; one that
    holds none was read as loose lines, and its rows stood under the wrong
    headings.

    PROPERTY: a line stands alone in three or more cells of one ruled row,
    side by side, every cell holding words and no figure, printed in one
    weight and ink that no word under it has (a form's box labels are printed
    like their answers, or smaller); below it two or more ruled rows share
    three or more of its edges, and no cell of them is an amount. An amount
    inside a sentence is part of a text (`Orders above $10,000 need ...`)."""
    out, used = [], set()
    lines = sorted(lines, key=lambda ln: ln["top"])
    for i, head in enumerate(lines):
        if head["id"] in used:
            continue
        cells = _chain(drawn_row(page, head))
        ws = G._words_of(page, head)
        if len(cells) < 3 or not ws or len(set(_ink(w) for w in ws)) != 1 \
                or any(figure_text(w["text"]) for w in ws):
            continue
        inside = [[w for w in ws if b["x0"] - 1 <= w["x0"] and w["x1"] <= b["x1"] + 1] for b in cells]
        if not all(inside) or sum(len(q) for q in inside) != len(ws) \
                or any(b["bottom"] - b["top"] > 2.5 * (head.get("size") or 10)
                       and not _in_the_middle(head, b) for b in cells):
            continue
        edges = [cells[0]["x0"]] + [b["x1"] for b in cells]
        rows, tops = [], set()
        for ln in lines[i + 1:]:
            if (ln["top"] + ln["bottom"]) / 2 <= max(b["bottom"] for b in cells):
                continue
            row = next((r for r in (drawn_row(page, ln), ruled_under(page, ln, edges)) if sum(
                1 for e in edges if any(abs(e - v) <= 2 for b in r for v in (b["x0"], b["x1"]))) >= 3), None)
            if row is None:
                if ln["x1"] < edges[0] or ln["x0"] > edges[-1]:
                    continue                 # printed beside the table
                break
            rows.append(ln)
            tops.add(round(min(b["top"] for b in row)))
        words = [w for ln in rows for w in G._words_of(page, ln)]
        if len(tops) < 2 or any(_ink(w) == _ink(ws[0]) for w in words) \
                or any(_amount_alone(page, ln, edges) for ln in rows):
            continue
        out.append((head, rows))
        used.update(ln["id"] for ln in [head] + rows)
    return out


def at_right_end(x0, x1, box) -> bool:
    """A text printed at the right end of its drawn cell: the room left of it
    is at least four times the room right of it. Laid over several columns,
    it stands in the last of them (a total under the column it adds up)."""
    return x0 - box["x0"] >= 4 * max(box["x1"] - x1, 1.0)


def mark_over(page, drawn, lines) -> dict:
    """{word id: left edge} of the words printed in a drawn cell laid over two
    or more drawn columns (a section's total centred over them); each such
    word says so (`over_from`, read by `structure_geometry.column_of`). One
    printed at the cell's right end keeps the column it stands in."""
    over = {}
    for ln in lines:
        row = drawn_row(page, ln)
        ws = G._words_of(page, ln)
        for w in ws:
            x = (w["x0"] + w["x1"]) / 2
            b = next((b for b in row if b["x0"] - 1 <= x <= b["x1"] + 1), None)
            if b is None:
                continue
            own = [v for v in ws if b["x0"] - 1 <= (v["x0"] + v["x1"]) / 2 <= b["x1"] + 1]
            if at_right_end(min(v["x0"] for v in own), max(v["x1"] for v in own), b):
                continue
            if sum(1 for x0, x1 in drawn if b["x0"] - 2 <= x0 and x1 <= b["x1"] + 2) >= 2:
                over[w["id"]] = w["over_from"] = b["x0"]
    return over


def table_columns(page, drawn, dws, hws, lines):
    """The table's columns when the page draws them (`drawn_columns`): one per
    drawn cell of the heading row; what stands left or right of them keeps the
    columns its ink makes. A drawn column that holds two or more by its ink
    (`YES | See line J` under one heading) keeps them, and its heading starts
    in the first."""
    lo, hi = drawn[0][0], drawn[-1][1]
    mid = lambda w: (w["x0"] + w["x1"]) / 2      # noqa: E731
    over = mark_over(page, drawn, lines)
    gut, wg = G.gutter(page), G.word_gap(page)

    def beside(ws, keep):
        return [w for w in ws if keep(mid(w))]
    cols = []
    for side in (lambda x: x < lo, lambda x: x > hi):
        part = [q for q in (beside(ws, side) for ws in dws) if q]
        got = G.columns_for(part, beside(hws, side), gut, wg)["columns"] if part else []
        if side(lo - 1):
            for c in got[-1:]:
                c["x1"] = round(lo, 1)
            cols += got
            for x0, x1 in drawn:
                inner = [q for q in ([w for w in ws if x0 <= mid(w) <= x1 and w["id"] not in over]
                                     for ws in dws) if q]
                one = G.columns_for(inner, (), gut, wg)["columns"] if inner else []
                one = one or [{"align": "left", "numeric": False}]
                if len(one) == 1 and one[0]["align"] == "right" and G._set_from_left(
                        [max(q, key=lambda w: w["x1"]) for q in inner],
                        [w for w in hws if x0 <= mid(w) <= x1]):
                    one = [dict(one[0], align="left")]     # the heading says it, as on a page with no rules
                cuts = [x0] + [c["x0"] for c in one[1:]] + [x1]
                for c, a, b in zip(one, cuts, cuts[1:]):
                    cols.append({"x0": round(a, 1), "x1": round(b, 1), "drawn": True,
                                 "align": c["align"], "numeric": c["numeric"]})
                if len(one) > 1:
                    for w in hws:
                        if x0 <= mid(w) <= x1:
                            w["over_from"] = x0
        else:
            for c in got[:1]:
                c["x0"] = round(hi, 1)
            cols += got
    return cols


def hold_columns(out_cells, src_cells, pages) -> int:
    """As Printed: what stands in ONE drawn column of a ruled table starts in
    ONE sheet column, and each drawn column has its own, left to right.

    Cause: the page's shared grid is solved from printed edges. A heading
    centred in its drawn cell and the right-aligned figures under it have
    different edges, so a heading and its figures took neighbouring columns
    and a figure stood under the next heading.

    Rule, per heading row the page draws (`drawn_columns`): the drawn column
    takes the sheet column most of its cells start in, right of the one
    before it; its other cells move there, on their own row, when that place
    is free. A text laid over several drawn columns starts in the first of
    them, one printed at its cell's right end in the last. When the order cannot be kept nothing moves. Returns the number of
    cells moved."""
    moved = 0
    by_page, owner = {}, {}
    for c, s in zip(out_cells, src_cells):
        for r in range(c["row"], c["row"] + c.get("rowspan", 1)):
            for q in range(c["col"], c["col"] + c.get("colspan", 1)):
                owner[(c["page"], r, q)] = c
        if c.get("rowspan", 1) == 1:
            by_page.setdefault(c["page"], []).append((c, s))
    for page in pages:
        cells = by_page.get(page["page"]) or []
        lines = sorted(page.get("lines") or [], key=lambda ln: ln["top"])
        if not cells or len(page.get("boxes") or []) < 9:
            continue
        done_to = -1.0
        for k, head in enumerate(lines):
            if head["top"] < done_to:
                continue
            row = drawn_row(page, head)
            if len(row) < 3:
                continue
            size = head.get("size") or 10
            below = [ln for ln in lines[k + 1:] if ln["top"] >= head["bottom"] - 1 and len(drawn_row(page, ln)) >= 2]
            drawn = drawn_columns(page, head, below)
            if not drawn:
                continue
            if any(len(drawn_columns(page, ln, below)) > len(drawn) for ln in lines[k + 1:]
                   if ln["top"] <= head["top"] + 2.5 * size):
                continue                     # a group heading: the finer heading row under it rules
            edges = [drawn[0][0]] + [x1 for _x0, x1 in drawn]
            inside, over = [[] for _ in drawn], []
            for c, s in cells:
                if s["top"] < head["top"] - 2.5 * size:
                    continue
                q = drawn_row(page, {"top": s["top"], "bottom": s["bottom"], "size": s.get("size")})
                mid = (s["x0"] + s["x1"]) / 2
                b = next((b for b in q if b["x0"] - 1 <= mid <= b["x1"] + 1), None)
                shared = sum(1 for e in edges if any(abs(e - v) <= 2 for o in q for v in (o["x0"], o["x1"])))
                held = b is not None and all(any(abs(e - v) <= 2 for e in edges) for v in (b["x0"], b["x1"]))
                if b is None or (shared < 3 and not held) or s["x0"] < b["x0"] - 2 or s["x1"] > b["x1"] + 2:
                    continue
                at = [i for i, (x0, x1) in enumerate(drawn) if b["x0"] - 2 <= x0 and x1 <= b["x1"] + 2]
                if len(at) == 1:
                    inside[at[0]].append(c)
                elif len(at) > 1:
                    ends = (at[-1], at[0]) if at_right_end(s["x0"], s["x1"], b) else (at[0], at[-1])
                    over.append((*ends, c))
            # a drawn cell printing two texts side by side (the boxes of a
            # form) is not one sheet column: its cells stay where they are
            for i, cs in enumerate(inside):
                n = Counter(c["row"] for c in cs)
                inside[i] = [c for c in cs if n[c["row"]] == 1]
            done_to = max([ln["top"] for ln in below] + [done_to])
            start, last = [], -1
            for cs in inside:
                n = Counter(c["col"] for c in cs if c["col"] > last)
                if not cs:
                    start.append(None)
                    continue
                if not n:
                    start = None
                    break
                figures = {c["col"] for c in cs if not str(c.get("role") or "").startswith("table_header")}
                last = max(n, key=lambda q: (n[q], q in figures, -q))
                start.append(last)
            if TRACE:
                TRACE(page, head, drawn, inside, over, start)
            if start is None:
                continue
            # a heading that already lies over all of its drawn columns stays so
            # (its figures may stand in any of them); a figure never spans
            over = [(i, c) for i, j, c in over if figure_text(c.get("text")) or None in (start[i], start[j]) or not (
                c["col"] <= min(start[i], start[j]) and max(start[i], start[j]) < c["col"] + c.get("colspan", 1))]
            for i, c in [(i, c) for i, cs in enumerate(inside) for c in cs] + over:
                to = start[i]
                if to is None or (c["col"] == to and c.get("colspan", 1) == 1):
                    continue
                at = (c["page"], c["row"])
                if owner.get((*at, to), c) is not c:
                    continue
                for q in range(c["col"], c["col"] + c.get("colspan", 1)):
                    if owner.get((*at, q)) is c:
                        del owner[(*at, q)]
                moved += c["col"] != to
                c["col"], c["colspan"] = to, 1
                owner[(*at, to)] = c
    return moved


def heading_tier(page, head, above) -> list:
    """The lines right above a drawn heading row that stand in cells of the
    SAME drawn heading (`Borrower-Paid` over `At Closing | Before Closing`):
    every word in a drawn cell whose edges are edges of the heading row and
    which touches that row or runs down beside it. A bar as wide as the whole
    heading row is the table's title, no heading of its columns. `above` is the list of free
    lines before the heading, in order; the ones returned end it."""
    chain = [b for b in drawn_row(page, head)]
    edges = sorted({b["x0"] for b in chain} | {b["x1"] for b in chain})
    top = min((b["top"] for b in chain), default=0.0)
    out = []
    for ln in reversed(above):
        row = [b for b in drawn_row(page, ln)
               if all(any(abs(e - v) <= 2 for e in edges) for v in (b["x0"], b["x1"])) and b["bottom"] >= top - 2
               and b["x1"] - b["x0"] < edges[-1] - edges[0] - 4]
        ws = G._words_of(page, ln)
        if not ws or not all(any(b["x0"] - 1 <= w["x0"] and w["x1"] <= b["x1"] + 1 for b in row) for w in ws):
            break
        out.insert(0, ln)
    return out


def goes_on(page, regions, rows):
    """The last table of this page when its columns are drawn and most of
    `rows` (two at least) are ruled at three or more of the same edges: the
    same table goes on under a section bar. Else None."""
    last = next((r for r in reversed(regions) if r["kind"] == "table"), None)
    cols = [c for c in (last or {}).get("columns") or [] if c.get("drawn")]
    if len(cols) < 3 or len(rows) < 2:
        return None
    same = sum(1 for ln in rows if ruled_like(page, cols, ln))
    return last if same >= 2 and 2 * same > len(rows) else None


def ruled_like(page, cols, ln) -> bool:
    """Line `ln` is ruled at three or more edges of the table's drawn columns."""
    drawn = [c for c in cols if c.get("drawn")]
    edges = ([drawn[0]["x0"]] + [c["x1"] for c in drawn]) if drawn else []
    row = drawn_row(page, ln) if edges else []
    return sum(1 for e in edges if any(abs(e - v) <= 2 for b in row for v in (b["x0"], b["x1"]))) >= 3


def free_over_heading(page, heads, rows) -> int:
    """How many of the stacked heading lines `heads`, from the first, are no
    part of the drawn heading row the LAST of them stands in."""
    if len(heads) < 2 or not drawn_columns(page, heads[-1], rows):
        return 0
    return len(heads) - 1 - len(heading_tier(page, heads[-1], heads[:-1]))
