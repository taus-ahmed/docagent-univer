"""RUN T21 (P2): an amount too wide for its drawn box breaks over two printed
lines. Organized, every block that is not a boxed form (there
`structure_engine._join_wrapped_figure` did it already).

CAUSE: the two halves are two printed lines, so they became two cells on two
rows, and the label printed level with the second line was given the second half:
a net pay of one digit, with the rest of it alone on the row above.

TRIGGER, by geometry and the figures' own shape: one drawn box holds exactly
two figures; the lower is printed right under the upper and within its width,
in the same size; the upper alone is no whole amount and the two together are.
Outside a box nothing is joined: in a column, `12.5` over `0` is two entries.

The figure stands on the row of the text it is printed beside: the second
line's row when the first line's row holds nothing else. A row left empty goes.
No word is lost: the cell keeps both words.
"""
from __future__ import annotations


def _box_of(w, boxes):
    """The smallest drawn box holding the middle of a word, or None."""
    x, y = (w["x0"] + w["x1"]) / 2, (w["top"] + w["bottom"]) / 2
    held = [b for b in boxes if b["x0"] - 1 <= x <= b["x1"] + 1 and b["top"] - 1 <= y <= b["bottom"] + 1]
    return min(held, key=lambda b: (b["x1"] - b["x0"]) * (b["bottom"] - b["top"]), default=None)


def join(cells, page, body, order) -> int:
    """Joins the halves among a page's placed cells, in place."""
    import structure_engine as SE
    import structure_geometry as G
    boxes = page.get("boxes") or []
    if not boxes:
        return 0
    by_word = {w["id"]: w for w in page.get("words") or []}
    held = {}
    for w in by_word.values():
        if G.is_numeric(str(w["text"])):
            b = _box_of(w, boxes)
            if b is not None:
                held.setdefault(id(b), []).append(w)
    at = {c["word_ids"][0]: c for c in cells if len(c.get("word_ids") or []) == 1}
    done, emptied = 0, set()
    for ws in held.values():
        if len(ws) != 2:
            continue
        up, low = sorted(ws, key=lambda w: w["top"])
        a, s = at.get(up["id"]), at.get(low["id"])
        whole = SE._join_wrapped_figure(f"{up['text']} {low['text']}")
        size = float(up.get("size") or 10)
        tol = 0.3 * size
        if a is None or s is None or " " in whole or a["row"] >= s["row"] \
                or abs(size - float(low.get("size") or 10)) > 0.5 \
                or not 0.4 * size < low["bottom"] - up["bottom"] <= 1.6 * size \
                or low["x0"] < up["x0"] - tol or low["x1"] > up["x1"] + tol:
            continue
        one = SE._cell(a["row"], a["col"], [up, low], body, order, text=whole, role=a.get("role"))
        for k in ("value", "text", "word_ids"):
            a[k] = one[k]
        for k in ("number_format", "as_text", "glued"):
            a.pop(k, None)
            if one.get(k):
                a[k] = one[k]
        first, second = a["row"], s["row"]
        cells[:] = [c for c in cells if c is not s]
        if not any(c is not a and c["row"] == first for c in cells) \
                and any(c["row"] == second for c in cells) \
                and not any(c["row"] == second and c["col"] == a["col"] for c in cells):
            a["row"] = second
        emptied |= {first, second}
        done += 1
    gone = emptied - {c["row"] for c in cells}
    for c in cells if gone else ():
        c["row"] -= sum(1 for g in gone if g < c["row"])
    return done
