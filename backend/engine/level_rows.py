"""RUN T21 (P1): one printed line is one sheet row (Organized).

Cause: the page is cut into regions and each region gets rows of its own, one
blank row between them. A title in large type printed at the right of a page,
level with the company's name at its left, is another region: it was written
two rows lower, as if it stood under the name.

Rule (`join_level_rows`), by geometry only: a sheet row holding ONE text of a
free region (no table, no form) joins another such region's row when
  - both are one printed line each, and level: their centres or their feet lie
    within a third of the smaller text height;
  - nothing of that row overlaps it across, and there is a free sheet column
    for it between its left and its right neighbours - right of them all, only
    a column the page's sheet already uses (no document gets wider for it).
The row it leaves is closed. No text changes and nothing else moves across.
WRONG FIRE: two texts printed level by chance; they are then read level, as
they are printed."""
from __future__ import annotations

import re
import statistics

FREE = ("kv", "title")


def _box(words):
    if not words:
        return None
    h = statistics.median(max(0.1, w["bottom"] - w["top"]) for w in words)
    mids = [(w["top"] + w["bottom"]) / 2 for w in words]
    if max(mids) - min(mids) > 0.5 * h:
        return None                              # more than one printed line
    return {"x0": min(w["x0"] for w in words), "x1": max(w["x1"] for w in words), "h": h,
            "mid": statistics.median(mids), "foot": statistics.median(w["bottom"] for w in words)}


def _level(a, b) -> bool:
    return min(abs(a["mid"] - b["mid"]), abs(a["foot"] - b["foot"])) <= min(a["h"], b["h"]) / 3


def join_level_rows(page, cells, regions, gut: float) -> int:
    """Joins in place (cells' rows and columns, regions' anchors); returns how
    many rows were joined."""
    by_word = {w["id"]: w for w in page.get("words") or []}
    kind = {r.get("id"): r.get("kind") for r in regions}
    joined = 0
    while True:
        rows = {}
        for c in cells:
            rows.setdefault(c["row"], []).append(c)
        used = {c["col"] for c in cells}
        boxes = {r: [_box([by_word[i] for i in c.get("word_ids") or [] if i in by_word]) for c in cs]
                 for r, cs in rows.items()
                 if all(kind.get(c.get("_rid")) in FREE and int(c.get("span") or 1) == 1 for c in cs)}
        boxes = {r: bs for r, bs in boxes.items() if all(bs)}
        hit = None
        for r, bs in boxes.items():
            if len(bs) != 1:
                continue
            c, b = rows[r][0], bs[0]
            for s, others in boxes.items():
                if s == r or rows[s][0].get("_rid") == c.get("_rid") or not all(_level(b, o) for o in others):
                    continue
                if any(min(b["x1"], o["x1"]) - max(b["x0"], o["x0"]) > -gut for o in others):
                    continue
                left = max((q["col"] for q, o in zip(rows[s], others) if o["x1"] <= b["x0"]), default=-1)
                right = min((q["col"] for q, o in zip(rows[s], others) if o["x0"] >= b["x1"]), default=None)
                want = [k for k in sorted(used) if k > left and (right is None or k < right)]
                if len(others) == 1 and (right is not None and len(want) == 0 or s > r and right is None):
                    continue                     # judged from the other row of the pair
                if want:
                    hit = (c, r, s, c["col"] if c["col"] in want else want[0])
                    break
            if hit:
                break
        if not hit:
            return joined
        c, r, s, col = hit
        c["row"], c["col"] = s, col
        _close(cells, regions, r)
        joined += 1


def _close(cells, regions, r: int) -> None:
    """Row `r` is empty: the rows under it move up, over its blank row too."""
    used = {c["row"] for c in cells}
    n = 2 if r + 1 not in used and (r - 1 not in used or r == 0) else 1
    for c in cells:
        if c["row"] > r:
            c["row"] -= n
    for g in regions:
        m = re.fullmatch(r"([A-Z]+)(\d+)", str(g.get("anchor") or ""))
        if m and int(m.group(2)) - 1 > r:
            g["anchor"] = f"{m.group(1)}{int(m.group(2)) - n}"
        if isinstance(g.get("_trailing_group_row"), int) and g["_trailing_group_row"] > r:
            g["_trailing_group_row"] -= n
