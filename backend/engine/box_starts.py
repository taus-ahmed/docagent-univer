"""RUN T21 (P2): the headings of two form boxes drawn side by side are two texts.

CAUSE: a form prints a heading right up to the rule of its box, and the next
box's heading right after that rule. The gap is a word space, so the line was
one piece: `12 First thing 13 Second thing` in one cell, two facts.

TRIGGER, all drawn: two neighbouring words of a line, each whole inside its own
box, and the two boxes share the edge between the words. The second word starts its own cell (`cell_start`,
which the segmenter honours). As Printed cuts its pieces at box edges already.
Not on a scan: there a box edge may be a shadow.

Also a footnote opening with its star right after a figure (`24.69 *Taxable`):
the figure is a number in its column, the note a text of its own (scans too).
"""
from __future__ import annotations

import re

import structure_geometry as G

#: the edges of two boxes side by side, and a word and its box, agree within this
TOL = 1.5

#: a word opening with a footnote's star (`*Taxable`), never a star alone
_NOTE = re.compile(r"[*†‡]+[A-Za-z][A-Za-z]")


def starts(page) -> set:
    """The ids of the words that start a box's text right after another's."""
    by = {w["id"]: w for w in page.get("words") or []}
    out = set()
    for ln in page.get("lines") or []:
        ws = [by[i] for i in ln["word_ids"] if i in by]
        out |= {w["id"] for a, w in zip(ws, ws[1:]) if _NOTE.match(str(w["text"])) and G.is_amount(str(a["text"]))}
        if len(ws) < 2 or any(w.get("origin") == "ocr" for w in ws):
            continue
        mid = (ws[0]["top"] + ws[0]["bottom"]) / 2
        low = [b for b in page.get("boxes") or [] if b["top"] - 1 <= mid <= b["bottom"] + 1]
        if len(low) < 2:
            continue

        def held(w):
            return [b for b in low if b["x0"] - TOL <= w["x0"] and w["x1"] <= b["x1"] + TOL]
        for a, w in zip(ws, ws[1:]):
            # a lower-case word after a word goes on with its text, whatever
            # rule is drawn through it (a miniature form's loose rules)
            if str(a["text"]).isalpha() and str(w["text"]).isalpha() and str(w["text"]).islower():
                continue
            if any(abs(p["x1"] - q["x0"]) <= TOL and a["x1"] <= q["x0"] + TOL and w["x0"] >= p["x1"] - TOL
                   for p in held(a) for q in held(w)):
                out.add(w["id"])
    return out


def split_boxes(perc):
    """A copy of `perc` with those words marked; `perc` itself when none is."""
    pages = None
    for pi, page in enumerate((perc or {}).get("pages") or []):
        ids = starts(page)
        if not ids:
            continue
        pages = pages or list(perc["pages"])
        pages[pi] = dict(page, words=[dict(w, cell_start=True) if w["id"] in ids else w for w in page["words"]])
        pages[pi].pop("_by_id", None)
    return dict(perc, pages=pages) if pages else perc
