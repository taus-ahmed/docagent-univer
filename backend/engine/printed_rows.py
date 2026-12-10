"""RUN T20 P2: one printed line is one row - decided by VERTICAL OVERLAP.

Two items (lines, cells, words: anything with `top` and `bottom`) are on one
printed line when their vertical extents overlap by at least half of the
smaller height, or the centre of one lies inside the other. Font size and
baseline offset never split a printed line (a 7-pt label printed beside a
14-pt title shares its row; their baselines are 6 pt apart).

Rows never chain: an item is compared with the TALLEST item of the row it
would join (the tallest item sets the row's height), not with the union of
everything in the row, so two side-by-side panels with different line pitch
do not collapse into one row.

Used by As Printed (`as_printed.build`) and by the checker's notion of a
printed line (`fidelity_invariants.page_lines` states the same test)."""
from __future__ import annotations


def same_line(a: dict, b: dict) -> bool:
    """a and b are on one printed line (vertical overlap, see module)."""
    ha = max(0.1, float(a["bottom"]) - float(a["top"]))
    hb = max(0.1, float(b["bottom"]) - float(b["top"]))
    ov = min(a["bottom"], b["bottom"]) - max(a["top"], b["top"])
    if ov >= 0.5 * min(ha, hb):
        return True
    ma = (a["top"] + a["bottom"]) / 2
    mb = (b["top"] + b["bottom"]) / 2
    return a["top"] <= mb <= a["bottom"] or b["top"] <= ma <= b["bottom"]


def group_rows(items: list) -> list:
    """Items grouped into printed rows, top to bottom: a list of lists of
    indexes into `items`. Items are taken by vertical centre; an item joins
    the current row when it is on one line with the row's tallest item."""
    order = sorted(range(len(items)),
                   key=lambda i: ((items[i]["top"] + items[i]["bottom"]) / 2, items[i].get("x0", 0)))
    rows, anchor = [], None
    for i in order:
        it = items[i]
        # two lines stacked one above the other beside a tall item are two
        # printed lines: an item joins only a row whose every member it
        # shares a line with
        if anchor is not None and same_line(anchor, it) \
                and all(same_line(items[j], it) for j in rows[-1]):
            rows[-1].append(i)
            if it["bottom"] - it["top"] > anchor["bottom"] - anchor["top"]:
                anchor = it
            continue
        rows.append([i])
        anchor = it
    return rows
