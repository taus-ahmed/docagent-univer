"""RUN T14 R4: one identifier decision for both layouts, read from the PAGE.

Regular and As Printed each typed a bare digit run (`4421`, `48151623`,
`12345`) with the label THEIR OWN sheet put near it: Regular the column
heading of its table, As Printed its own table heading or the text left of
the value on its sheet row. The two sheets are built differently, so the
same printed figure came out text in one and a number in the other (291
cells on the 140 documents: check numbers, invoice and P.O. numbers, loan
ids, a NAICS code, a locality code).

Here the evidence is taken from the printed page, which both layouts share.
A word that is a bare digit run is an IDENTIFIER when the page labels it so
(`labels_an_identifier`: identifier words, quantity words win):

  * same line - the piece printed just before it on its line, cut where
    words stand apart, whose LAST word is an identifier word or mark
    (`Loan ID #  12345`, `P.O. Number 40027110`; not `Envelope # BBDX..  6`), when no
    heading speaks for the word;
  * column - a heading line above it on the page (3+ pieces of at most
    HEAD_WORDS words, no digit),
    the heading piece its extent overlaps most (`Number` over `4416`,
    `CHECK #` over `605513`), or, printed wholly in the gap between two
    pieces, the left one (`P.O.` over `48151623`), up to the next heading
    line, on lines laid out under it (2+ pieces and half of them under
    heading pieces) - a heading naming a quantity (`Qty`) keeps the figure a
    number whatever is printed before it; a heading naming neither leaves
    the word to the same-line rule;
  * box - the label printed above it inside the smallest drawn box holding
    it (`20 Locality name` over `551177`), its leading box code dropped.

Each word found is marked `_ident` (idempotent); both layouts type a cell
whose words are all marked as an identifier (text, every character kept).
"""
from __future__ import annotations

import re

_DIGITS = re.compile(r"\d+")
#: a column heading is short: a piece of more words is a sentence (`Check to
#: indicate if FILER is a (an):`), never a heading line's piece
HEAD_WORDS = 4
_CODE = re.compile(r"^\s*\d{1,2}[a-z]?\s+")


def _labels_ident(text) -> bool:
    try:
        from app.services.excel_cells import labels_an_identifier
    except Exception:                                  # engine used on its own
        return bool(re.search(r"\b(id|no|number|invoice|check|po|zip|account)\b|#|p\.o",
                              str(text or ""), re.I))
    return labels_an_identifier(text)


def _labels_qty(text) -> bool:
    try:
        from app.services.excel_cells import _QTY_LABEL
    except Exception:                                  # engine used on its own
        return bool(re.search(r"\b(amount|total|qty|quantity|count|price|rate)\b",
                              str(text or ""), re.I))
    return bool(_QTY_LABEL.search(str(text or "")))


def _pieces(ws) -> list:
    import boxed_form as BF
    return BF.segments(sorted(ws, key=lambda w: w["x0"]))


def _text(ws) -> str:
    return " ".join(w["text"] for w in ws)


def mark(perc) -> None:
    """Mark every identifier word of every page (`w["_ident"] = True`)."""
    if perc.get("_idents_marked"):
        return
    for page in perc.get("pages") or []:
        for wid in identifier_words(page):
            for w in page.get("words") or []:
                if w["id"] == wid:
                    w["_ident"] = True
    perc["_idents_marked"] = True


def identifier_words(page) -> set:
    words = {w["id"]: w for w in page.get("words") or []}
    lines = []
    for ln in page.get("lines") or []:
        ws = [words[i] for i in ln.get("word_ids") or [] if i in words]
        if ws:
            lines.append((min(w["top"] for w in ws), ws))
    lines.sort(key=lambda t: t[0])
    out = set()
    heading = None                     # [(x0, x1, text), ...] of the last heading line
    for _top, ws in lines:
        pcs = _pieces(ws)
        if len(pcs) >= 3 and not any(ch.isdigit() for w in ws for ch in w["text"])                 and all(len(p) <= HEAD_WORDS for p in pcs):
            heading = [(p[0]["x0"], p[-1]["x1"], _text(p)) for p in pcs]
            continue
        # a heading speaks for the lines laid out under it: at least two of
        # the line's pieces, and half of them, printed under its pieces
        under = sum(1 for p in pcs if heading and _heading_of(
            {"x0": p[0]["x0"], "x1": p[-1]["x1"]}, heading) is not None)
        table_row = under >= 2 and 2 * under >= len(pcs)
        for k, p in enumerate(pcs):
            for w in p:
                if not _DIGITS.fullmatch(w["text"]):
                    continue
                # column: under a heading line, its heading piece decides
                # (in a table the column heading is the label, never the
                # description printed before the figure)
                h = _heading_of(w, heading) if heading and table_row else None
                if h is not None and _labels_ident(h):
                    out.add(w["id"])
                    continue
                if h is not None and _labels_qty(h):
                    continue
                # (a heading naming neither - `Lender` over `NMLS ID  12345` -
                # leaves the word to its own line)
                # same line: the piece printed before it (the word starts its piece)
                if w is p[0] and k and not any(ch.isdigit() for ch in _text(pcs[k - 1])) \
                        and _labels_ident(pcs[k - 1][-1]["text"]):
                    out.add(w["id"])
    out |= _boxed(page, words)
    out |= _padded_columns(words)
    return out


def _padded_columns(words) -> set:
    """Digit runs of one width printed at one left edge on the page, one of
    them zero-padded (`08`, `09`, `10`, `11` line numbers): a numbering
    column, every one an identifier (As Printed's one-column-one-type rule,
    read from the page so Regular reads it the same)."""
    groups = {}
    for w in words.values():
        if _DIGITS.fullmatch(w["text"]):
            groups.setdefault((len(w["text"]), round(w["x0"] / 1.5)), []).append(w)
    out = set()
    for (n, _x), ws in groups.items():
        if n >= 2 and len(ws) >= 2 and any(w["text"][0] == "0" for w in ws):
            out.update(w["id"] for w in ws)
    return out


def _heading_of(w, heading):
    """The heading piece printed over the word: the one its extent overlaps
    most; else, a word printed wholly in the gap between two pieces belongs
    to the LEFT one (a left-aligned heading over longer values); else None."""
    best, ov = None, 0.0
    for x0, x1, t in heading:
        o = min(x1, w["x1"]) - max(x0, w["x0"])
        if o > ov:
            best, ov = t, o
    if best is not None:
        return best
    for (a0, a1, t), (b0, _b1, _t) in zip(heading, heading[1:]):
        if a1 <= w["x0"] and w["x1"] <= b0:
            return t
    return None


def _boxed(page, words) -> set:
    import boxed_form as BF
    boxes = [tuple(b) for b in BF.field_boxes(page)] if hasattr(BF, "field_boxes") else []
    if not boxes:
        return set()
    out = set()
    for w in words.values():
        if not _DIGITS.fullmatch(w["text"]):
            continue
        b = BF.smallest_box(w, boxes)
        if b is None:
            continue
        above = [v for v in words.values() if v is not w and v["bottom"] <= w["top"] + 1
                 and b[0] - 0.5 <= (v["x0"] + v["x1"]) / 2 <= b[2] + 0.5
                 and b[1] - 0.5 <= (v["top"] + v["bottom"]) / 2 <= b[3] + 0.5]
        if not above:
            continue
        label = _CODE.sub("", _text(sorted(above, key=lambda v: (round(v["top"]), v["x0"]))))
        if label and not any(ch.isdigit() for ch in label) and _labels_ident(label):
            out.add(w["id"])
    return out
