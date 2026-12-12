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
            if TITLE_BESIDE_FORM:
                joined += _title_beside_form(by_word, cells, regions, gut)
            return joined
        c, r, s, col = hit
        c["row"], c["col"] = s, col
        _close(cells, regions, r)
        joined += 1


# RUN T21 7B (run 91): a one-line TITLE printed beside a FORM, level with one
# of the form's printed rows, was written as a region of its own above or
# under the whole form (10 rows from the line it stands beside). It joins the
# form row it is level with, by geometry only:
#   - the title (a cell of a free region: title or key/value) is the only
#     cell of its sheet row, one printed line;
#   - some word of the form row stands beside it (`_beside`); of several such
#     rows, the one holding the most such words first (where most of the
#     printed line it stands beside was placed); the form's boxes keep the
#     columns of their printed edges (`_fcol`), and so does the title;
#   - nothing of that row overlaps it across (a form's boxes stand closer
#     than the page's gutter, so the gutter is not asked), and a sheet
#     column the sheet already uses is free between its left and right
#     neighbours (no document gets wider for it), inside the form's body
#     width (`_body_width`: a column past it is packed away later, run 91's
#     first version widened a 1099 sheet 7 -> 8 there).
# WRONG FIRE: a title level with a form row by chance; it is then read beside
# that row, as printed.
TITLE_BESIDE_FORM = True   # run 91: ON after the full DEV Organized build dev122


def _beside(b, w) -> bool:
    """Word `w` stands beside title box `b`: at least half of its height lies
    within the title's height (a small box label printed level with the
    title's upper half counts, as it does on the page)."""
    top = b["foot"] - b["h"]
    h = max(0.1, w["bottom"] - w["top"])
    return min(b["foot"], w["bottom"]) - max(top, w["top"]) >= 0.5 * h


def _body_width(cells, rid) -> int:
    """The form's body width as `structure_engine._pack_form_page` measures
    it: the last column that at least FORM_WIDTH_ROWS of its rows reach. A
    column beyond it is packed away later, and a title left there would make
    the sheet wider."""
    from structure_engine import FORM_WIDTH_ROWS
    reach = {}
    for c in cells:
        if c.get("_rid") != rid:
            continue
        last = int(c["col"]) + max(1, int(c.get("colspan") or c.get("span") or 1)) - 1
        for k in range(last + 1):
            reach.setdefault(k, set()).add(c["row"])
    return max((k for k, rs in reach.items() if len(rs) >= FORM_WIDTH_ROWS), default=-1) + 1


def _title_beside_form(by_word, cells, regions, gut: float) -> int:
    kind = {r.get("id"): r.get("kind") for r in regions}
    done = 0
    while True:
        rows = {}
        for c in cells:
            rows.setdefault(c["row"], []).append(c)
        used = {c["col"] for c in cells}
        hit = None
        for r, cs in sorted(rows.items()):
            if len(cs) != 1 or kind.get(cs[0].get("_rid")) not in FREE or int(cs[0].get("span") or 1) != 1:
                continue
            c = cs[0]
            b = _box([by_word[i] for i in c.get("word_ids") or [] if i in by_word])
            if not b:
                continue
            tries = []
            for s, others in rows.items():
                if s == r or any(kind.get(o.get("_rid")) != "form" for o in others):
                    continue
                if len({o.get("_rid") for o in others}) != 1:
                    continue
                spans, share = [], 0.0
                for o in others:
                    ws = [by_word[i] for i in o.get("word_ids") or [] if i in by_word]
                    if not ws:
                        spans = None
                        break
                    x0, x1 = min(w["x0"] for w in ws), max(w["x1"] for w in ws)
                    k0 = int(o["col"])
                    spans.append((x0, x1, k0, k0 + int(o.get("span") or 1) - 1))
                    share += sum(1 for w in ws if _beside(b, w))
                if not spans or share <= 0 or not all(o.get("_fcol") for o in others):
                    continue
                if any(min(b["x1"], x1) - max(b["x0"], x0) > 0 for x0, x1, _a, _z in spans):
                    continue
                left = max((z for _x0, x1, _a, z in spans if x1 <= b["x0"]), default=-1)
                right = min((a for x0, _x1, a, _z in spans if x0 >= b["x1"]), default=None)
                taken = {k for _x0, _x1, a, z in spans for k in range(a, z + 1)}
                want = [k for k in sorted(used) if k > left and (right is None or k < right)
                        and k not in taken and k < _body_width(cells, others[0].get("_rid"))]
                if want:
                    tries.append((-share, s, want[0]))
            if tries:
                _neg, s, col = min(tries)
                hit = (c, r, s, col)
                break
        if not hit:
            return done
        c, r, s, col = hit
        c["row"], c["col"] = s, col
        c["_fcol"] = True        # a column among the form's boxes: _page_grid leaves it
        _close(cells, regions, r)
        done += 1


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
