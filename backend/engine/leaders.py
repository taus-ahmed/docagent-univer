"""RUN T15 (L3): dot leaders.

A leader - three or more dots, printed together (`Dividends ......300.00`)
or spaced as separate words (`etc. . . . . .`) - is a printed line joining
a label to its value. It is not text: the dots are dropped, and what stood
on either side of them becomes two words with the page gap between them;
the value word is marked `cell_start`, which both segmenters honour. A
leader with nothing after it (or only a blank to write on, `____`) leaves
the value blank.

On a line that carries a leader, a leading box or line number (`1a`, `12`,
`A-3`) is its own cell, also when it is printed against the label with no
space (`1aTotal`): the number is split off and the label word marked
`cell_start`.

Nothing here names a document or a label: the rule is the dot run, the
blank run and the shape of a box number. `split_leaders(perc)` returns a
copy of the perception (the stored one is never changed); line ids are
kept, so a stored plan's line references still hold.
"""
from __future__ import annotations

import re
import statistics

#: three or more dots, or an ellipsis character
LEADER = re.compile(r"(?:\.{3,}|…+)")
#: a word that is only dots (one piece of a spaced leader)
_DOTS = re.compile(r"^(?:\.+|…+)$")
#: a blank to write on
_BLANK = re.compile(r"^_+$")
#: a box or line number alone
BOX_NUMBER = re.compile(r"^(?:\d{1,2}[a-z]?|[A-Z]-?\d{1,2}[a-z]?)$")
#: a box number printed against its label with no space (`1aTotal`)
_GLUED_BOX = re.compile(r"^(\d{1,2}[a-z]?)([A-Z][a-z].*)$")
#: a spaced leader needs this many dot words in a row
SPACED_MIN = 3


def _char_w(w) -> float:
    return (w["x1"] - w["x0"]) / max(len(w["text"]), 1)


def _piece(w, text, x0, x1, wid, **kw):
    out = dict(w)
    out.update(text=text, x0=round(x0, 2), x1=round(x1, 2), id=wid)
    out.update(kw)
    return out


def _split_word(w):
    """[words] for one word holding a leader: the label part (left) and the
    value part (right, keeping the word's right edge). None when the word
    has no leader."""
    t = w["text"]
    m = LEADER.search(t)
    if not m:
        return None
    a, b = m.start(), m.end()
    while a > 0 and t[a - 1] in ".…":
        a -= 1
    while b < len(t) and t[b] in ".…":
        b += 1
    left, right = t[:a].rstrip(), t[b:].lstrip()
    cw = _char_w(w)
    out = []
    if left:
        out.append(_piece(w, left, w["x0"], w["x0"] + len(left) * cw, w["id"] + ".a", leader=True))
    if right and not _BLANK.match(right):
        out.append(_piece(w, right, w["x1"] - len(right) * cw, w["x1"], w["id"] + ".b",
                          cell_start=True))
    return out


def _line_words(by, ln):
    return [by[i] for i in ln["word_ids"] if i in by]


def _spaced_runs(ws):
    """[(a, b)]: SPACED_MIN or more consecutive dot words."""
    runs, k = [], 0
    while k < len(ws):
        if _DOTS.match(ws[k]["text"]):
            j = k
            while j < len(ws) and _DOTS.match(ws[j]["text"]):
                j += 1
            if j - k >= SPACED_MIN:
                runs.append((k, j))
            k = j
        else:
            k += 1
    return runs


def has_leader(ws) -> bool:
    return any(LEADER.search(w["text"]) for w in ws) or bool(_spaced_runs(ws))


def _relayout_line(ws):
    """The words of one leader line, the dots dropped. A dot run trailing
    the word before a spaced leader belongs to the leader."""
    starts = {a: b for a, b in _spaced_runs(ws)}
    out, k = [], 0
    while k < len(ws):
        if k in starts:
            if out:
                prev = out[-1]
                stripped = prev["text"].rstrip(".…")
                if stripped and stripped != prev["text"]:
                    out[-1] = _piece(prev, stripped, prev["x0"],
                                     prev["x0"] + len(stripped) * _char_w(prev), prev["id"] + ".s")
                out[-1] = dict(out[-1], leader=True)
            k = starts[k]
            if k < len(ws):
                nxt = ws[k]
                k += 1
                if _BLANK.match(nxt["text"]):
                    continue                    # a blank to write on: no value
                parts = _split_word(nxt)        # `. . . .300.00`
                if parts is None:
                    out.append(dict(nxt, cell_start=True))
                else:
                    out += parts
            continue
        w = ws[k]
        parts = _split_word(w)
        if parts is None:
            if not (_BLANK.match(w["text"]) and out and out[-1].get("leader")):
                out.append(w)
        else:
            out += parts
        k += 1
    return out


def _split_box(ws, label_x0, box_edge=None):
    """The leading box number of a leader line made its own cell."""
    if not ws:
        return ws
    first = ws[0]
    if BOX_NUMBER.match(first["text"]):
        if len(ws) > 1 and ws[1]["text"][:1].isalpha():
            ws = [first, dict(ws[1], cell_start=True)] + ws[2:]
        return ws
    m = _GLUED_BOX.match(first["text"])
    if not m:
        return ws
    num, rest = m.group(1), m.group(2)
    cw = _char_w(first)
    bx1 = lx0 = first["x0"] + len(num) * cw
    # split where the page's other box numbers' labels start, when that
    # falls inside this word (the label column keeps one left edge)
    if label_x0 is not None and bx1 <= label_x0 < first["x1"] - cw:
        lx0 = label_x0
    bx0 = first["x0"]
    if box_edge is not None and label_x0 is not None and lx0 == label_x0:
        # the page's box numbers share a right edge (printed right-aligned
        # before their labels): this one ends there too
        right, per_char = box_edge
        if bx1 <= right <= lx0:
            bx1, bx0 = right, max(first["x0"], right - len(num) * per_char)
    box = _piece(first, num, bx0, bx1, first["id"] + ".n")
    lab = _piece(first, rest, lx0, max(first["x1"], lx0 + len(rest) * cw * 0.5),
                 first["id"] + ".l", cell_start=True)
    if first.get("leader"):
        lab["leader"] = True
    return [box, lab] + ws[1:]


def split_leaders(perc):
    """A copy of `perc` with every leader line re-worded (module doc). The
    same object when no page carries a leader."""
    if not perc or not perc.get("pages"):
        return perc
    hits = {}
    for pi, page in enumerate(perc["pages"]):
        by = {w["id"]: w for w in page.get("words") or []}
        for li, ln in enumerate(page.get("lines") or []):
            if has_leader(_line_words(by, ln)):
                hits.setdefault(pi, []).append(li)
    if not hits:
        return perc
    out = dict(perc)
    out["pages"] = list(perc["pages"])
    for pi, lis in hits.items():
        src = perc["pages"][pi]
        by = {w["id"]: w for w in src["words"]}
        page = dict(src)
        page.pop("_by_id", None)
        page["lines"] = [dict(ln) for ln in src["lines"]]
        new = {li: _relayout_line(_line_words(by, page["lines"][li])) for li in lis}
        lx = [ws[1]["x0"] for ws in new.values()
              if len(ws) > 1 and BOX_NUMBER.match(ws[0]["text"]) and ws[1]["text"][:1].isalpha()]
        label_x0 = statistics.median(lx) if lx else None
        boxes = [ws[0] for ws in new.values()
                 if len(ws) > 1 and BOX_NUMBER.match(ws[0]["text"]) and ws[1]["text"][:1].isalpha()]
        box_edge = None
        if len(boxes) >= 2:
            rights = [b["x1"] for b in boxes]
            if max(rights) - min(rights) <= 1.0:
                box_edge = (statistics.median(rights), statistics.median(_char_w(b) for b in boxes))
        at = {}           # first old word id of a line -> the line's new words
        gone = set()
        for li, ws in new.items():
            ws = _split_box(ws, label_x0, box_edge)
            ln = page["lines"][li]
            old = [i for i in ln["word_ids"] if i in by]
            gone.update(old)
            if old:
                at[old[0]] = ws
            ln["word_ids"] = [w["id"] for w in ws]
            ln["text"] = " ".join(w["text"] for w in ws)
            if ws:
                ln["x0"] = min(w["x0"] for w in ws)
                ln["x1"] = max(w["x1"] for w in ws)
        words = []
        for w in src["words"]:
            if w["id"] in at:
                words += at[w["id"]]
            elif w["id"] not in gone:
                words.append(w)
        page["words"] = words
        page["lines"] = [ln for ln in page["lines"] if ln["word_ids"]]
        out["pages"][pi] = page
    return out
