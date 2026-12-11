"""RUN T21 (P2): a text set over the end of another text.

A title in large type is printed across the line a date stands on and covers
its last letters (`August 2, 2024` under `DEMAND DRAFT`). Read by their left
edges the two are one line and one text, the words even mixed
(`September 29, DEMAND 2024 DRAFT`): the date is no date any more.

Rule: the next word of a line starts well inside the word before it and is set
in type at least OTHER_TYPE times larger or smaller (OTHER_STYLE when weight,
slant or ink differ too). Words of one text never overlap, so these are two texts. The covered text's remaining words (its own
type, an ordinary space on) are put back beside it, and the other text starts
its own cell (`cell_start`, which both segmenters honour). Not on a scan: there
the reader guesses a word's size and box.

`split_overset(perc)` returns a copy; the stored perception is never changed.
"""
from __future__ import annotations

import re

#: type this many times larger beside type is another text
OTHER_TYPE = 1.4
#: the next word starts this far inside the one before it, in small-type sizes
COVERS = 0.4
#: two words of one text stand at most this far apart, in type sizes
SPACE = 0.45


#: the same for type that also differs in weight, slant or ink (a name set over
#: the caption of the line it signs)
OTHER_STYLE = 1.1


def _size(w) -> float:
    return float(w.get("size") or 0)


def _face(w) -> tuple:
    col = w.get("color")
    col = tuple(round(float(x), 2) for x in col) if isinstance(col, (list, tuple)) else col
    return bool(w.get("bold")), bool(w.get("italic")), col


def set_over(a, b) -> bool:
    """`b`, the next word by left edge, is printed over the end of `a`."""
    if a.get("origin") == "ocr" or b.get("origin") == "ocr":
        return False
    lo, hi = sorted((_size(a), _size(b)))
    if lo <= 0 or hi < (OTHER_STYLE if _face(a) != _face(b) else OTHER_TYPE) * lo:
        return False
    level = min(a["bottom"], b["bottom"]) - max(a["top"], b["top"])
    if level < 0.5 * min(a["bottom"] - a["top"], b["bottom"] - b["top"]):
        return False                     # one under the other, not over it
    return (a["x1"] - b["x0"] > COVERS * lo and b["x1"] > a["x0"] + COVERS * lo
            and all(re.search(r"\w{2}", str(w.get("text") or "")) for w in (a, b)))


def _goes_on(w, a) -> bool:
    """`w` is the next word of the text that `a` is a word of."""
    return (abs(_size(w) - _size(a)) <= 0.05 * _size(a) and _face(w) == _face(a)
            and -0.1 * _size(a) <= w["x0"] - a["x1"] <= SPACE * _size(a))


def untangle(ws):
    """The words with every covered text whole, or None when no text is set
    over another on this line."""
    hit = False
    out = list(ws)
    i = 0
    while i + 1 < len(out):
        a, b = out[i], out[i + 1]
        if set_over(a, b):
            hit = True
            before = next((k for k in range(i - 1, -1, -1) if _goes_on(b, out[k])), None)
            if before is not None:
                # `a` is the text set over, `b` goes on with the words before it
                out.insert(before + 1, out.pop(i + 1))
                i = before + 1
                while i + 2 < len(out) and _goes_on(out[i + 2], out[i]):
                    out.insert(i + 1, out.pop(i + 2))
                    i += 1
                out[i + 1] = dict(out[i + 1], cell_start=True)
                i += 1
                continue
            # what goes on with the covered text stands behind its last word
            end, rest = a, []
            for w in out[i + 1:]:
                if _goes_on(w, end):
                    rest.append(w)
                    end = w
            if rest:
                ids = {id(w) for w in rest}
                out = out[:i + 1] + rest + [w for w in out[i + 1:] if id(w) not in ids]
                i += len(rest)
            out[i + 1] = dict(out[i + 1], cell_start=True)
        i += 1
    return out if hit else None


def split_overset(perc):
    if not perc or not perc.get("pages"):
        return perc
    pages = None
    for pi, page in enumerate(perc["pages"]):
        by = {w["id"]: w for w in page.get("words") or []}
        new = {}
        for li, ln in enumerate(page.get("lines") or []):
            ws = untangle([by[i] for i in ln["word_ids"] if i in by])
            if ws:
                new[li] = ws
        if not new:
            continue
        pages = pages or list(perc["pages"])
        copy = dict(page)
        copy.pop("_by_id", None)
        marked = {w["id"]: w for ws in new.values() for w in ws}
        copy["words"] = [marked.get(w["id"], w) for w in page["words"]]
        copy["lines"] = [dict(ln, word_ids=[w["id"] for w in new[li]],
                              text=" ".join(w["text"] for w in new[li])) if li in new else ln
                         for li, ln in enumerate(page["lines"])]
        pages[pi] = copy
    return dict(perc, pages=pages) if pages else perc
