"""RUN T16: a tick is read with the option it ticks.

A form draws small empty squares beside its options and a tick in one of
them. Copied as text, the squares vanish and the tick lands at the end of a
line of options: nobody can tell which one it is. Here

* `drawn(page, words)` finds the drawn squares of a text page and the tick in
  each (a tick character, or strokes inside it) and says which option each
  marks: `[X]` for a ticked square, `[ ]` for an empty one - the marks a
  fillable form's checkboxes already have;
* `said(text)` writes a piece of text holding such marks in words:
  `[X] Single [ ] Married` -> `Single: checked; Married: not checked`.

Guards: a page gets marks only when two or more of its squares stand directly
beside a word and at least one is ticked (a page of empty squares may be a
decoration, and says nothing a reader needs).
"""
from __future__ import annotations

import re

#: a square's side, in points
SMALLEST, LARGEST = 5.0, 15.0
#: an option's text starts this close to its square (points)
BESIDE = 14.0
TICKS = {"x", "X", "✓", "✔", "✗", "✘", "☑", "☒", "■", "✕", "✖", "√"}
EMPTY = {"☐", "□", "▢"}
_MARK = re.compile(r"(\[X\]|\[ \]|[☑☒☐▢✓✔✗✘])")


def _light(colour) -> bool:
    if colour is None:
        return True
    c = colour if isinstance(colour, (list, tuple)) else [colour]
    try:
        v = [float(x) for x in c]
    except (TypeError, ValueError):
        return False
    return (sum(v) <= 0.1) if len(v) == 4 else min(v or [1]) >= 0.9


def _squares(page) -> list:
    out = []
    for o in list(getattr(page, "rects", None) or []) + list(getattr(page, "curves", None) or []):
        try:
            x0, x1, top, bot = (float(o[k]) for k in ("x0", "x1", "top", "bottom"))
        except (KeyError, TypeError, ValueError):
            continue
        w, h = x1 - x0, bot - top
        if not (SMALLEST <= w <= LARGEST and SMALLEST <= h <= LARGEST and abs(w - h) <= 2):
            continue
        if o.get("fill") and not _light(o.get("non_stroking_color")):
            continue
        if not any(abs(x0 - s[0]) < 3 and abs(top - s[2]) < 3 for s in out):
            out.append((x0, x1, top, bot))
    return out


def drawn(page, words):
    """({id of an option's first word: its mark}, ids of the tick words) of a
    pdfplumber page. The mark goes INTO that word's text, so no word is added
    and no column edge comes from a square."""
    sq = _squares(page)
    if len(sq) < 2:
        return {}, set()
    strokes = [(float(o["x0"]), float(o["x1"]), float(o["top"]), float(o["bottom"]))
               for k in ("lines", "curves", "rects") for o in (getattr(page, k, None) or [])]
    found, gone = [], set()
    for x0, x1, top, bot in sq:
        mid = (top + bot) / 2
        inside = [w for w in words if x0 - 2 <= (w["x0"] + w["x1"]) / 2 <= x1 + 2
                  and top - 2 <= (w["top"] + w["bottom"]) / 2 <= bot + 2]
        if any(w["text"] not in TICKS for w in inside):
            continue                                  # a box holding something else
        beside = [w for w in words if w not in inside and w["top"] - 2 <= mid <= w["bottom"] + 2
                  and 0 <= w["x0"] - x1 + 1 <= BESIDE and any(ch.isalpha() for ch in w["text"])]
        if not beside:
            continue
        marks = [s for s in strokes if s[0] >= x0 - .5 and s[1] <= x1 + .5 and s[2] >= top - .5 and s[3] <= bot + .5
                 and s[1] - s[0] < 0.97 * (x1 - x0) + .1 and s[1] - s[0] > 1.5 and s[3] - s[2] > 1.5]
        found.append((x0, x1, top, bot, bool(inside or marks), beside[0]))
        gone |= {w["id"] for w in inside if w.get("id")}
    if len(found) < 2 or not any(f[4] for f in found):
        return {}, set()
    return {f[5]["id"]: "[X]" if f[4] else "[ ]" for f in found}, gone


def _word(mark) -> str:
    return "checked" if mark in ("[X]", "☑", "☒", "✓", "✔", "✗", "✘") else "not checked"


def said(text):
    """`text` with its checkbox marks in words; unchanged when it has none."""
    if not isinstance(text, str) or not _MARK.search(text):
        return text
    parts = [p.strip() for p in _MARK.split(text)]
    marks = [i for i, p in enumerate(parts) if _MARK.fullmatch(p)]
    if not any(p for i, p in enumerate(parts) if i not in marks):
        return "; ".join(_word(parts[i]) for i in marks)
    out, head = [], ""
    after = any(parts[i + 1] for i in marks if i + 1 < len(parts))
    if after:                                         # the mark stands before its option
        head = parts[0]
        for i in marks:
            opt = parts[i + 1].rstrip(" ;,") if i + 1 < len(parts) else ""
            out.append(f"{opt}: {_word(parts[i])}" if opt else _word(parts[i]))
    else:                                             # ... or after it
        out = [f"{parts[i - 1].rstrip(' ;,')}: {_word(parts[i])}" for i in marks]
    return (head + " " if head else "") + "; ".join(out)


_UNREADABLE = re.compile(r"\(cid:\d+\)|[\ue000-\uf8ff\ufffd\ufffc]")


def tidy_cells(cells, notes) -> list:
    """The cells a sheet is written from, with checkbox marks in words and
    symbols no font can show taken out (named in `notes`). A mark in a cell
    of its own goes to the option right of it. Values only: nothing moves."""
    at = {(c["row"], c["col"]): c for c in cells}
    out, skip, told = [], set(), {}
    for c in sorted(cells, key=lambda c: (c["row"], c["col"])):
        v = c.get("value")
        if id(c) in skip or not isinstance(v, str):
            continue
        if _MARK.fullmatch(v.strip()):
            opt = at.get((c["row"], c["col"] + c.get("colspan", 1)))
            ov = opt.get("value") if opt else None
            if isinstance(ov, str) and any(ch.isalpha() for ch in ov) and not _MARK.search(ov):
                told[id(opt)] = f"{ov}: {_word(v.strip())}"
                skip.add(id(c))
                continue
        new = said(v)
        if _UNREADABLE.search(new):
            clean = " ".join(_UNREADABLE.sub(" ", new).split())
            notes.append("A symbol on the page cannot be shown in Excel and was left out"
                         + (f" (next to \"{clean[:40]}\")." if clean else "."))
            new = clean
        if new != v:
            told[id(c)] = new if new else None
    if not told and not skip:
        return cells
    for c in cells:
        if id(c) in skip or told.get(id(c), c) is None:
            continue
        out.append({**c, "value": told[id(c)]} if id(c) in told else c)
    return out
