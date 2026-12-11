"""RUN T21 (P2): the last heading of a table stands over the figures printed in
its own ruled column.

CAUSE: a heading centred over a wide ruled column ends left of the amounts,
which stand at the column's right edge. The two share no printed edge, so they
came to stand in two sheet columns: a heading over nothing, figures under none.

TRIGGER, printed: the last text of a line of two texts or more, with no figure
in the line; right under it two lines or more that each END in a figure, all in
ONE later sheet column, with nothing in the columns between; and the page draws
a vertical rule between the heading and the text before it, on the heading's
line and on every one of those figures' lines, and none between the heading
and the figures. Then the heading and the figures are in one drawn column.
A page that draws no such rule is left alone."""
from __future__ import annotations

#: rows looked at under the heading
DEEP = 12
TOL = 1.5


def _rules(page) -> list:
    return [(float(a), float(b), float(x)) for a, b, x in (page.get("edges") or {}).get("v") or []]


def _between(rules, y, x0, x1) -> list:
    return [x for a, b, x in rules if a - TOL <= y <= b + TOL and x0 - TOL <= x <= x1 + TOL]


def pairs(cells, pages, is_figure) -> list:
    """[(heading cell, the figures' column)]. A cell carries page, row, col,
    colspan, x0, x1 and `y`, the middle of its printed line; `pages` maps a
    cell's page to its perception page."""
    rows = {}
    for c in cells:
        rows.setdefault((c["page"], c["row"]), []).append(c)
    for cs in rows.values():
        cs.sort(key=lambda c: c["col"])
    out = []
    for (p, r), cs in rows.items():
        if len(cs) < 2 or any(is_figure(c) for c in cs) or any(c.get("y") is None for c in cs):
            continue
        h, before = cs[-1], cs[-2]
        end = h["col"] + (h.get("colspan") or 1) - 1
        rules = _rules(pages.get(p) or {})
        if not rules or not _between(rules, h["y"], before["x1"], h["x0"]):
            continue
        under = []
        for q in range(r + 1, r + 1 + DEEP):
            ln = rows.get((p, q))
            if not ln:
                continue
            f = ln[-1]
            if f.get("y") is None or not is_figure(f) or f["col"] <= end or (f.get("colspan") or 1) > 1 \
                    or under and f["col"] != under[0]["col"] \
                    or any(c is not f and c["col"] + (c.get("colspan") or 1) > h["col"] for c in ln) \
                    or len(ln) < 2 or not _between(rules, f["y"], ln[-2]["x1"], h["x0"]) \
                    or _between(rules, f["y"], h["x0"] + TOL + 0.1, f["x1"] - TOL - 0.1):
                break
            under.append(f)
        if len(under) >= 2 and h["x1"] <= max(f["x1"] for f in under) + TOL:
            out.append((h, under[0]["col"]))
    return out


def stand(cells, pages, is_figure, span) -> int:
    """Puts each such heading over its figures, in place: As Printed (`span`)
    lays it over the sheet columns of the drawn column, Organized writes it in
    the figures' own column. No other cell and no text changes."""
    by_word = {(p, w["id"]): w for p, page in pages.items() for w in page.get("words") or [] if "id" in w}
    got = []
    for c in cells:
        ws = [by_word[(c["page"], i)] for i in c.get("word_ids") or [] if (c["page"], i) in by_word]
        if ws and "x0" in c and "x1" in c:
            got.append(dict(c, y=(ws[0]["top"] + ws[0]["bottom"]) / 2, _cell=c))
        else:
            got.append(dict(c, x0=0.0, x1=0.0, y=None, _cell=c))
    moves = pairs(got, pages, is_figure)
    for h, col in moves:
        c = h["_cell"]
        if span:
            c["colspan"] = col - c["col"] + 1
        else:
            c["col"], c["colspan"] = col, 1
    return len(moves)
