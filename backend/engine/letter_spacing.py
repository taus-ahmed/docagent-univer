"""RUN T20 P6 rule 2 (F23): letter-spaced text is ONE word per printed word.

A heading or logo set with wide letter spacing (`N O R T H   B A N K`)
reaches the layout as one word per letter: OCR boxes each glyph, and a text
layer draws a space-sized gap between them. Laid out letter by letter it was
written as `N O R T H`, `N O R T H B A N K` and `N OR T H B A N K` on
different pages - three spellings of one printed name, none of them a word.

The rule is a property of the page, never of a word list:
  - a LETTER is a word whose text is one alphabetic character (or two: OCR
    boxes two letters of a spaced word together, `N OR T H`);
  - letters CHAIN when they are on one printed line (`printed_rows.same_line`),
    of similar size (within 30%), the next starting no further than one
    letter height after the previous ends (a tight overlap of OCR boxes is
    allowed), and no other word stands between them;
  - a chain is letter-spaced text when it holds at least MIN_LETTERS letters,
    mostly single ones, and its median gap is at most half its median letter
    width (labels set at a pitch - a chart's month initials - stand about a
    letter width apart and are left alone). It is cut into printed words
    where a gap exceeds the median gap by WORD_BREAK letter widths - the
    wider gap between `N` and `B`;
  - each piece becomes ONE word: its letters' text joined, its box the
    union of theirs, its id the first letter's (`joined_ids` keeps all).

RUN T21 P1 adds the same for a word set vertically (`stacked_runs`).

Nothing else changes: a page with no such chain is returned VERBATIM, so
digital pages of ordinary text are untouched. Same rule for scans and text
layers (principle 4: the reading differs, the rule does not). The checker
(the invariants module) reads the joined words as page tokens through the
same function, so `NORTH` is a printed word, not an invented one.
"""
from __future__ import annotations

import re
import statistics

import printed_rows

MIN_LETTERS = 4          # 3 single letters in a row ("a b c" items) stay as printed
WORD_BREAK = 0.4         # a gap this many letter widths over the usual gap is a word space
STACK_STEP = 1.0         # letters under one another step down by less than their size
_LETTER = re.compile(r"[^\W\d_]")
_LETTERS2 = re.compile(r"[^\W\d_]{2}")


def _is_letter(w) -> bool:
    return bool(_LETTER.fullmatch(str(w.get("text") or "").strip()))


def _h(w) -> float:
    return max(0.1, float(w["bottom"]) - float(w["top"]))


def _size(w) -> float:
    return float(w.get("size") or 0) or _h(w)


def _continues(last, w, others) -> bool:
    if not printed_rows.same_line(last, w):
        return False
    s0, s1 = _size(last), _size(w)
    if abs(s0 - s1) > 0.3 * max(s0, s1):
        return False
    gap = float(w["x0"]) - float(last["x1"])
    if not (-0.25 * min(s0, s1) <= gap <= 1.0 * min(s0, s1)):
        return False
    lo, hi = float(last["x1"]), float(w["x0"])
    mid = (lo + hi) / 2
    # no other word printed between them on the line
    return not any(o is not last and o is not w and float(o["x0"]) < hi and float(o["x1"]) > lo
                   and float(o["x0"]) <= mid <= float(o["x1"]) and printed_rows.same_line(o, w)
                   for o in others)


def _n(w) -> int:
    return len(str(w.get("text") or "").strip())


def _per_letter(w) -> float:
    return (float(w["x1"]) - float(w["x0"])) / max(1, _n(w))


def _qualifies(ch) -> bool:
    """A chain is letter-spaced text: enough letters, mostly single ones,
    and set TIGHTER than its letters are wide (median gap <= half the median
    letter width). Labels placed at a pitch - a chart's month initials under
    its bars - stand about a letter width apart and are not joined."""
    singles = sum(1 for w in ch if _n(w) == 1)
    if sum(_n(w) for w in ch) < MIN_LETTERS or len(ch) < 3 or singles < max(3, 2 * len(ch) / 3):
        return False
    gaps = [max(0.0, float(b["x0"]) - float(a["x1"])) for a, b in zip(ch, ch[1:])]
    return statistics.median(gaps) <= 0.5 * statistics.median(_per_letter(w) for w in ch)


def runs(words: list) -> list:
    """Letter-spaced printed words of ONE page: a list of word lists, each
    one printed word (left to right). Words not in a chain are not listed.
    A chain member is a word of one letter, or of two (OCR boxes two letters
    of a spaced word together: `C AR S O N`)."""
    letters = sorted((w for w in words if _is_letter(w) or _LETTERS2.fullmatch(str(w.get("text") or "").strip())),
                     key=lambda w: float(w["x0"]))
    if sum(1 for w in letters if _is_letter(w)) < 3:
        return []
    ids = {id(w) for w in letters}
    others = [w for w in words if id(w) not in ids]
    chains = []
    for w in letters:
        best = None
        for ch in chains:
            last = ch[-1]
            if float(last["x0"]) < float(w["x0"]) and _continues(last, w, others):
                g = float(w["x0"]) - float(last["x1"])
                if best is None or g < best[0]:
                    best = (g, ch)
        if best is None:
            chains.append([w])
        else:
            best[1].append(w)
    out = []
    for ch in chains:
        if not _qualifies(ch):
            continue
        gaps = [max(0.0, float(b["x0"]) - float(a["x1"])) for a, b in zip(ch, ch[1:])]
        cut = statistics.median(gaps) + WORD_BREAK * statistics.median(_per_letter(w) for w in ch)
        piece = [ch[0]]
        for g, w in zip(gaps, ch[1:]):
            if g > cut:
                out.append(piece)
                piece = []
            piece.append(w)
        out.append(piece)
    return out


def _xmid(w) -> float:
    return (float(w["x0"]) + float(w["x1"])) / 2


def stacked_runs(words: list) -> list:
    """RUN T21 P1: printed words set VERTICALLY, one or two letters under
    another (the narrow `Code` beside a form's box number): a list of word
    lists, top to bottom. Laid out letter by letter each took a sheet row of
    its own, so one box was four rows high and everything printed beside it
    stood rows away from its own line.

    Letters chain when they are of one size (within 30%), share their left
    edge or their middle, and step down by LESS than the letter's own size:
    text set that tight is one word, because the lines of any table or list
    stand further apart than their letters are high (measured on 153
    documents: vertical words step 0.88 of the size, a column of one-letter
    codes 1.2). A letter with another word printed against it is part of that
    word's text and never chains. At least MIN_LETTERS letters."""
    letters = [w for w in words if _is_letter(w) or _LETTERS2.fullmatch(str(w.get("text") or "").strip())]
    if sum(_n(w) for w in letters) < MIN_LETTERS:
        return []
    chains = []
    for w in sorted(letters, key=lambda w: float(w["top"])):
        s = _size(w)
        for ch in chains:
            last = ch[-1]
            s0 = _size(last)
            if abs(s - s0) <= 0.3 * max(s, s0) \
                    and 0.4 * s0 <= float(w["bottom"]) - float(last["bottom"]) <= STACK_STEP * s0 \
                    and (abs(_xmid(w) - _xmid(last)) <= 0.3 * s0
                         or abs(float(w["x0"]) - float(last["x0"])) <= 0.2 * s0):
                ch.append(w)
                break
        else:
            chains.append([w])

    def alone(w, ch):
        return not any(o is not w and not any(o is q for q in ch) and printed_rows.same_line(o, w)
                       and float(o["x0"]) < float(w["x1"]) + 0.3 * _size(w)
                       and float(o["x1"]) > float(w["x0"]) - 0.3 * _size(w) for o in words)
    return [ch for ch in chains if len(ch) >= 2 and sum(_n(w) for w in ch) >= MIN_LETTERS
            and all(alone(w, ch) for w in ch)]


def stacked_word(ch: list) -> dict:
    """The one word, on the line of its FIRST letter, as wide as the stack:
    it reads from there, and a box four letters high would join every line
    it passes."""
    w = joined_word(ch)
    for k in ("top", "bottom", "baseline"):
        if k in ch[0]:
            w[k] = ch[0][k]
    w["stacked"] = True
    return w


def joined_word(piece: list) -> dict:
    w = dict(piece[0])
    w["text"] = "".join(str(x["text"]).strip() for x in piece)
    w["x0"] = min(float(x["x0"]) for x in piece)
    w["x1"] = max(float(x["x1"]) for x in piece)
    w["top"] = min(float(x["top"]) for x in piece)
    w["bottom"] = max(float(x["bottom"]) for x in piece)
    if all("baseline" in x for x in piece):
        w["baseline"] = statistics.median(float(x["baseline"]) for x in piece)
    if len(piece) > 1:
        w["joined_ids"] = [x.get("id") for x in piece]
        w["letter_spaced"] = True
    return w


def join_words(words: list) -> list:
    """The page's words with every letter-spaced printed word joined; the
    same list object when there is none."""
    rs = [p for p in runs(words) if len(p) > 1]
    first = {id(p[0]): joined_word(p) for p in rs}
    taken = {id(x) for p in rs for x in p}
    for ch in stacked_runs(words):
        if not any(id(x) in taken for x in ch):
            rs.append(ch)
            first[id(ch[0])] = stacked_word(ch)
    if not rs:
        return words
    drop = {id(x) for p in rs for x in p[1:]}
    return [first.get(id(w), w) for w in words if id(w) not in drop]


def join_page(page: dict) -> dict:
    words = page.get("words") or []
    new = join_words(words)
    if new is words:
        return page
    by_id = {w.get("id"): w for w in new}
    gone = {i for w in new for i in (w.get("joined_ids") or [])[1:]}
    lines = []
    for ln in page.get("lines") or []:
        ids = [i for i in ln.get("word_ids") or [] if i not in gone]
        if ids != list(ln.get("word_ids") or []):
            ln = dict(ln, word_ids=ids,
                      text=" ".join(str(by_id[i]["text"]) for i in ids if i in by_id))
            ws = [by_id[i] for i in ids if i in by_id]
            if ws:
                ln["x0"] = min(float(w["x0"]) for w in ws)
                ln["x1"] = max(float(w["x1"]) for w in ws)
        lines.append(ln)
    return dict(page, words=new, lines=lines)


def join(perc: dict) -> dict:
    """A perception with letter-spaced words joined on every page; the SAME
    object when no page has any (nothing rebuilt for nothing)."""
    if not perc:
        return perc
    pages = perc.get("pages") or []
    new = [join_page(p) for p in pages]
    if all(a is b for a, b in zip(new, pages)):
        return perc
    return dict(perc, pages=new)
