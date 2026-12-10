"""RUN T20 P6 rule 5 (F23): noise in what OCR hands over, fixed where the
reading itself settles it - never a word list, never a document name.

Two properties of an OCR READING (a word whose `origin` is "ocr"); words of a
text layer are never touched, so a digital page is returned VERBATIM:

  * CONFUSABLE SIGN. A word that is ONE character from the "=" family of
    signs OCR returns for a printed "=" (approximately-equal, asymptotically
    equal, congruent) is "=". The printed page carries no such sign in a
    statement's running text; the reader confuses the two bars.
  * DIACRITIC. A word whose letters differ from another word of the SAME
    document only by a diacritic (`períod` beside `period`) is read as that
    other word: the document's own spelling is the better reading. A word
    whose plain form the document never prints is left as read.

A page with nothing to fix is returned as the same object (nothing rebuilt
for nothing, as letter_spacing does)."""
from __future__ import annotations

import re
import unicodedata

#: one fixed set, the shapes OCR gives a printed "=" (never extended from files)
EQUALS_LIKE = frozenset("≈≃≅≒≓⩰⩯")

_LETTERS = re.compile(r"[^\W\d_]+")


def _plain(s: str) -> str:
    return "".join(ch for ch in unicodedata.normalize("NFD", s) if not unicodedata.combining(ch))


def _is_ocr(w) -> bool:
    return w.get("origin") == "ocr"


def _plain_words(perc) -> set:
    """Every all-ASCII letter run the document prints (any page, any reading)."""
    out = set()
    for p in (perc or {}).get("pages") or []:
        for w in p.get("words") or []:
            for t in _LETTERS.findall(str(w.get("text") or "")):
                if t.isascii():
                    out.add(t.casefold())
    return out


def fixed_text(text: str, plain_words: set) -> str:
    """The text of one OCR word with its noise fixed (the same string when
    there is none)."""
    t = str(text or "")
    if len(t.strip()) == 1 and t.strip() in EQUALS_LIKE:
        return t.replace(t.strip(), "=")

    def one(m):
        w = m.group(0)
        if w.isascii():
            return w
        p = _plain(w)
        if p != w and p.isascii() and p.casefold() in plain_words:
            return p
        return w
    return _LETTERS.sub(one, t)


def clean(perc: dict) -> dict:
    """The perception with OCR noise fixed on every page; the SAME object when
    no page has any. Fixed words keep their id and box and carry
    `read_as` = the text the reader returned."""
    if not perc:
        return perc
    pages = perc.get("pages") or []
    if not any(_is_ocr(w) for p in pages for w in p.get("words") or []):
        return perc
    plain = _plain_words(perc)
    new_pages, changed = [], False
    for p in pages:
        fixed = {}
        for w in p.get("words") or []:
            if _is_ocr(w):
                t = fixed_text(w.get("text"), plain)
                if t != w.get("text"):
                    fixed[w.get("id")] = dict(w, text=t, read_as=w.get("text"))
        if not fixed:
            new_pages.append(p)
            continue
        changed = True
        words = [fixed.get(w.get("id"), w) for w in p.get("words") or []]
        by_id = {w.get("id"): w for w in words}
        lines = []
        for ln in p.get("lines") or []:
            ids = list(ln.get("word_ids") or [])
            if any(i in fixed for i in ids):
                ln = dict(ln, text=" ".join(str(by_id[i]["text"]) for i in ids if i in by_id))
            lines.append(ln)
        new_pages.append(dict(p, words=words, lines=lines))
    return dict(perc, pages=new_pages) if changed else perc
