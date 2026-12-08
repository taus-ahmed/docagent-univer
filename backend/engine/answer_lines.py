"""RUN T17: a form whose answers stand on ruled lines, the label printed small
UNDER each line:

    34,217.33          12,213.53
    ____________  ____________  ____________
    Pension paid  Foreign levy  Levy withheld

Read as a table, the labels look like the headings of the NEXT line's answers,
and an answer lands under a label it does not belong to. Here the rules say
which is which: each rule carries the answer on it (or none) and the label
under it.

Deliberately narrow: two or more levels of two or more separate rules, every
rule with a label under it printed smaller than the answers, and every word of
the lines used belonging to one of the rules. Anything else is left to the
ordinary reading.
"""
from __future__ import annotations

import re
import statistics

MIN_RULE, GAP, SMALLER = 40.0, 4.0, 0.9


def _levels(page):
    hs = []
    for e in (page.get("edges") or {}).get("h") or []:
        try:
            a, b, y = float(e[0]), float(e[1]), float(e[2])
        except (TypeError, ValueError, IndexError):
            continue
        if b - a >= MIN_RULE:
            hs.append((y, a, b))
    levels = []
    for y, a, b in sorted(hs):
        if levels and y - levels[-1][0] <= 2.5:
            if not any(abs(a - x0) < 3 and abs(b - x1) < 3 for x0, x1 in levels[-1][1]):
                levels[-1][1].append((a, b))
        else:
            levels.append((y, [(a, b)]))
    out = []
    for y, rs in levels:
        rs.sort()
        if len(rs) >= 2 and all(q[0] - p[1] >= GAP for p, q in zip(rs, rs[1:])):
            out.append((y, rs))
    return out


def regions(page) -> list:
    """[{"line_ids", "fields"}] like form_boxes.form_regions, or []."""
    levels = _levels(page)
    if len(levels) < 2:
        return []
    by_word = {w["id"]: w for w in page["words"]}
    lines = [(ln, [by_word[i] for i in ln["word_ids"] if i in by_word]) for ln in page["lines"]]
    lines = [(ln, ws) for ln, ws in lines if ws]
    fields, used, sizes = [], [], ([], [])
    for y, rules in levels:
        size = lambda ln: float(ln.get("size") or 9)
        up = [(ln, ws) for ln, ws in lines if 0 <= y + 2 - ln["bottom"] <= 1.2 * size(ln)]
        down = [(ln, ws) for ln, ws in lines if -1 <= ln["top"] - y <= 1.2 * size(ln)]
        if len(down) != 1 or len(up) > 1:
            continue
        got, ids = [], set()
        for a, b in rules:
            def mine(ws):
                return [w for w in ws if a - 3 <= w["x0"] and w["x1"] <= b + GAP + 3
                        and (w["x0"] + w["x1"]) / 2 <= b + 3]
            labs, vals = mine(down[0][1]), mine(up[0][1]) if up else []
            if not any(re.search(r"[A-Za-z]{2}", str(w["text"])) for w in labs):
                got = None
                break
            got.append({"label_ids": [w["id"] for w in labs], "value_ids": [w["id"] for w in vals],
                        "box": [a, up[0][0]["top"] if up else y - 12, b, down[0][0]["bottom"]]})
            ids.update(w["id"] for w in labs + vals)
        own = [w for _ln, ws in up + down for w in ws]
        if not got or any(w["id"] not in ids for w in own):
            continue                        # a word of the line belongs to no rule
        fields += got
        used += [ln["id"] for ln, _ws in up + down]
        sizes[0].extend(float(w.get("size") or 0) for _l, ws in down for w in ws)
        sizes[1].extend(float(w.get("size") or 0) for _l, ws in up for w in ws)
    tops = {f["box"][1] for f in fields}
    if len(tops) < 2 or not sizes[1] or len(used) != len(set(used)) \
            or statistics.median(sizes[0]) > SMALLER * statistics.median(sizes[1]):
        return []
    return [{"line_ids": used, "fields": fields}]
