"""RUN T21 (P1): a title printed over several lines is ONE cell in Organized too.

CAUSE: a form's drawn boxes hold their own words; a title printed BESIDE the
boxes is no field, so each of its lines went with whatever region its printed
line fell in - one half of a title stood rows above the other.
WHERE: only text standing level with a form's boxes (or within a line of
them) - captions stacked elsewhere on a page are often separate labels.
RULE (the one As Printed has had since RUN T9, `_wrapped_in_boxes`): two pieces
of one size and style, bold or larger than the page's body text, stacked tight
(at most 1.3 sizes) on one left edge, one right edge or one centre, in the same
drawn box (or in none), each ALONE where it stands - no other printed word of
that box within two sizes on its line. Never a figure, never a cell of a table,
never a label with its value beside it.
EFFECT: the lower piece joins the upper one's cell, the line break kept.
WRONG FIRE: two separate bold captions set as tight as one wrapped title.
"""
from __future__ import annotations

import re
import statistics

TIGHT = 1.3          # line pitch, in sizes
LIST_MARKS = {"*", "\u2022", "\u25aa", "\u25cf", "\u25e6", "\u2023", "\u2043", "-"}
BIGGER = 1.15        # larger than the page's body text


def _piece(cell, by_word, boxes):
    import as_printed as AP
    ws = [by_word[i] for i in cell.get("word_ids") or [] if i in by_word]
    ws = [w for w in ws if str(w.get("text") or "").strip()]
    if not ws:
        return None
    size = statistics.median([float(w.get("size") or 10.0) for w in ws])
    base = [w.get("baseline", w["bottom"]) for w in ws]
    if max(base) - min(base) > 0.4 * size:
        return None                           # already more than one printed line
    return {"cell": cell, "words": ws, "size": max(size, 1.0),
            "x0": min(w["x0"] for w in ws), "x1": max(w["x1"] for w in ws),
            "first": statistics.median(base), "last": statistics.median(base),
            "top": min(w["top"] for w in ws), "bottom": max(w["bottom"] for w in ws),
            "bold": all(w.get("bold") for w in ws),
            "box": AP._word_box(boxes, ws[0])}


def _titles(cells, page, by_word):
    boxes = page.get("boxes") or []
    sizes = [ln["size"] for ln in page.get("lines") or [] if ln.get("size")]
    body = statistics.median(sizes) if sizes else 10.0
    rows = {}
    for c in cells:
        rows.setdefault(c["row"], []).append(c)
    out = []
    for c in cells:
        t = c.get("text")
        if c.get("role") in ("value", "header", "group") or c.get("header") or c.get("paragraph") \
                or not isinstance(c.get("value"), str) or not isinstance(t, str):
            continue
        if not re.search(r"[A-Za-z]{2,}", t) or any(ch.isdigit() for ch in t):
            continue
        after = [o for o in rows[c["row"]] if o["col"] > c["col"]]
        if after and min(after, key=lambda o: o["col"]).get("role") == "value":
            continue
        p = _piece(c, by_word, boxes)
        if p and (p["bold"] or p["size"] >= BIGGER * body):
            out.append(p)
    return out


def _small_beside_big(cells, page, by_word) -> set:
    """`as_printed._small_beside_big` for placed cells: a short word in small
    type right before a mark in large type, within its height, is one text
    with it."""
    import as_printed as AP
    import structure_geometry as G
    boxes = page.get("boxes") or []
    gut = G.gutter(page)
    ps = []
    for c in cells:
        if isinstance(c.get("value"), str) and not c.get("header") and not c.get("paragraph") \
                and c.get("role") not in ("header", "group"):
            p = _piece(c, by_word, boxes)
            if p:
                ps.append(p)
    drop = set()
    for s in ps:
        t = str(s["cell"]["text"])
        if len(s["words"]) != 1 or not t.isalpha() or len(t) < 2 or s["words"][0].get("origin") == "ocr":
            continue
        for o in ps:
            if o is s or o["box"] is not s["box"] or o["size"] < AP.BIG_TYPE * s["size"] \
                    or not re.search(r"[A-Za-z]", str(o["cell"]["text"])):
                continue
            if 0 <= o["x0"] - s["x1"] <= gut and o["top"] <= s["top"] \
                    and s["bottom"] <= o["bottom"] + 0.1 * o["size"]:
                big = o["cell"]
                big["word_ids"] = list(s["cell"]["word_ids"]) + list(big["word_ids"])
                big["text"] = t + " " + str(big["text"])
                big["value"] = str(s["cell"]["value"]) + " " + str(big["value"])
                drop.add(id(s["cell"]))
                break
    return drop


def _alone(p, page, boxes, upper, lower) -> bool:
    """No other printed word beside `p` on its line - a mark in large type
    standing beside BOTH lines of the title apart (RUN T21)."""
    import as_printed as AP
    mine = {w["id"] for w in p["words"]}
    slack = 0.3 * lower["size"]
    near = 2.0 * p["size"]
    for w in page.get("words") or []:
        if w["id"] in mine or not str(w.get("text") or "").strip():
            continue
        if abs(w.get("baseline", w["bottom"]) - p["last"]) <= 0.4 * p["size"] \
                and w["x0"] - p["x1"] < near and p["x0"] - w["x1"] < near \
                and AP._word_box(boxes, w) is p["box"] \
                    and not (float(w.get("size") or 0) >= AP.BIG_TYPE * p["size"]
                         and w["top"] <= upper["top"] + slack
                         and w["bottom"] >= lower["bottom"] - slack):
            return False
    return True


def _level_with_big(cells, page, by_word) -> set:
    """Pieces printed beside a mark in large type, within its height, stand on
    ITS row (`Form X-9 | Yearly Summary | 2031` is one printed line whose
    pieces have three baselines). Moved only within two rows, whole rows only
    (no row is torn), left to right as printed, inside the columns the page
    already has. Returns the rows left."""
    import as_printed as AP
    boxes = page.get("boxes") or []
    text = {}
    width = max((c["col"] + max(1, c.get("colspan", 1)) - 1 for c in cells), default=0)
    for c in cells:
        if not c.get("word_ids") or c.get("header") or c.get("paragraph") \
                or c.get("role") in ("header", "group"):
            text.setdefault(c["row"], []).append(None)       # a row not to touch
            continue
        ws = [by_word[i] for i in c["word_ids"] if i in by_word]
        if not ws or any(w.get("origin") == "ocr" for w in ws):     # OCR guesses a word's size
            text.setdefault(c["row"], []).append(None)
            continue
        text.setdefault(c["row"], []).append(
            {"cell": c, "x0": min(w["x0"] for w in ws), "x1": max(w["x1"] for w in ws),
             "top": min(w["top"] for w in ws), "bottom": max(w["bottom"] for w in ws),
             "size": max(float(w.get("size") or 0) for w in ws),
             "box": AP._word_box(boxes, ws[0])})
    left = set()
    for r in sorted(text):
        if r in left or None in text[r]:
            continue
        big = max(text[r], key=lambda p: p["size"])
        for q in (r - 2, r - 1, r + 1, r + 2):
            if q in left or q not in text or None in text[q] or any(
                    k in text and k not in left for k in range(min(q, r) + 1, max(q, r))):
                continue
            if not all(p["box"] is big["box"] and big["size"] >= AP.BIG_TYPE * p["size"]
                       and big["top"] <= (p["top"] + p["bottom"]) / 2 <= big["bottom"] for p in text[q]):
                continue
            row = sorted(text[r] + text[q], key=lambda p: p["x0"])
            if any(b["x0"] < a["x1"] for a, b in zip(row, row[1:])):
                continue
            at, cols = -1, []
            for p in row:                            # left to right as printed, no new column
                at = max(at + 1, p["cell"]["col"])
                cols.append(at)
            if at > width:
                continue
            for p, k in zip(row, cols):
                p["cell"]["row"], p["cell"]["col"] = r, k
                for key in ("_rid", "_rk"):          # one row moves as one block from here on
                    if key in big["cell"]:
                        p["cell"][key] = big["cell"][key]
            text[r] = row
            left.add(q)
    return left


def form_extents(regions) -> list:
    """(top, bottom) of every form the page draws, from its fields' boxes."""
    out = []
    for r in regions or []:
        bs = [f["box"] for f in r.get("fields") or [] if f.get("box")] if r.get("kind") == "form" else []
        if bs:
            out.append((min(b[1] for b in bs), max(b[3] for b in bs)))
    return out


def join(cells, page, forms=()) -> int:
    """Joins wrapped titles among a page's placed cells, in place."""
    import structure_engine as SE
    by_word = {w["id"]: w for w in page.get("words") or []}
    boxes = page.get("boxes") or []
    beside = _small_beside_big(cells, page, by_word)
    pieces = [p for p in _titles(cells, page, by_word) if id(p["cell"]) not in beside
              and any(t - p["size"] <= p["top"] and p["bottom"] <= b + p["size"] for t, b in forms)]
    pieces.sort(key=lambda p: (p["first"], p["x0"]))
    gone = set()
    for s in pieces:
        tol = 0.3 * s["size"]
        for a in pieces:
            if a is s or id(a) in gone or a["box"] is not s["box"] or a["bold"] != s["bold"] \
                    or abs(a["size"] - s["size"]) > 0.5:
                continue
            if not 0.4 * s["size"] < s["first"] - a["last"] <= TIGHT * s["size"]:
                continue
            if not (abs(a["x0"] - s["x0"]) <= tol or abs(a["x1"] - s["x1"]) <= tol
                    or abs((a["x0"] + a["x1"]) - (s["x0"] + s["x1"])) / 2 <= tol):
                continue
            if not (_alone(a, page, boxes, a, s) and _alone(s, page, boxes, a, s)):
                continue
            up, low = a["cell"], s["cell"]
            if str(up["text"]).rstrip().endswith(":") or low["text"].split()[0] in LIST_MARKS \
                    or SE._prose_cell(str(up["text"]) + " " + str(low["text"])):
                continue                # a label of its own, a list item, a sentence
            up["word_ids"] = list(up["word_ids"]) + list(low["word_ids"])
            up["text"] = up["text"] + "\n" + low["text"]
            up["value"] = str(up["value"]) + "\n" + str(low["value"])
            up["wrap"] = True
            a["x0"], a["x1"] = min(a["x0"], s["x0"]), max(a["x1"], s["x1"])
            a["last"], a["bottom"] = s["last"], s["bottom"]
            a["words"] = a["words"] + s["words"]
            gone.add(id(s))
            break
    drop = beside | {id(p["cell"]) for p in pieces if id(p) in gone}
    rows = {c["row"] for c in cells if id(c) in drop}
    if drop:
        cells[:] = [c for c in cells if id(c) not in drop]
    rows |= _level_with_big(cells, page, by_word)
    if rows:
        gone = rows - {c["row"] for c in cells}      # rows that held nothing else
        for c in cells:
            c["row"] -= sum(1 for g in gone if g < c["row"])
    return len(drop)
