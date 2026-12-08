"""RUN T15 (L10): fused cells in a fixed-width report.

A report printed in a fixed-width font separates its fields by ONE space,
so the gap rule that cuts a line into cells cannot see the edge between
two fields (`55501234AnnaExample 55501234`, `123.45 01/02/2030`). The
page itself shows where its columns start: on its RECORD lines (three or
more figures or dates, a bare box number `1` / `12a` not counted - never
prose) the same left edge recurs line after
line. A word on a record line starts its own cell (`cell_start`, which the
As Printed segmenter honours) when

  * the gap before it is a space (not glued: 0.5 pt or more),
  * its left edge recurs (within COLUMN_TOL pt) as the start of a word on
    at least COLUMN_SHARE of the page's other record lines (and at least
    COLUMN_MIN of them), and
  * a heading line of the page (only words, no digit, three or more of
    them starting at such recurring edges) starts a word at the same edge
    (`CODE`, `NOTE` over `AB`, `WORD`); or it or the word before it is a
    figure or a date AND the edge follows at least DISTINCT_BEFORE
    different words on those lines (an edge that recurs because the same
    word precedes it - `Deposit = 131` - is inside one text).

A line whose words overlap (text printed over text) is never read, and a
page where OVERLAP_SHARE of the lines do is left alone.

Nothing here names a document or a label: the evidence is the recurring
edge, the value shapes and the heading. WRONG FIRE: two words of a
repeated text on a record line whose second word sits at a heading word's
edge by chance; the text is then two cells.

`mark_column_starts(perc)` returns a copy (the stored perception is never
changed); word and line ids are kept.
"""
from __future__ import annotations

import re

#: a recurring edge matches within this many points
COLUMN_TOL = 0.6
#: ... on at least this share of the page's other record lines
COLUMN_SHARE = 0.25
#: ... and at least this many of them
COLUMN_MIN = 3
#: an edge with no heading over it follows at least this many different words
DISTINCT_BEFORE = 3
#: ... and at most this share of the record lines print a word across it
CROSSED_SHARE = 0.10
#: a page with this share of lines whose words overlap is left alone
OVERLAP_SHARE = 0.10
#: a record line carries at least this many figures or dates
RECORD_FIGURES = 3

_FIG = re.compile(r"^[-−(]?[$€£]?\d[\d,]*(?:\.\d+)?\)?%?$")
_DATE = re.compile(r"^\d{1,2}[/.\-]\d{1,2}[/.\-]\d{2,4}$")


_MONTH = re.compile(r"^(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?,?$", re.I)
_DAY_OR_YEAR = re.compile(r"^(?:\d{1,2}(?:st|nd|rd|th)?|\d{4}),?$")
#: a sign printed apart from its figure belongs to it
_SIGNS = {"$", "€", "£", "¥", "₹", "-", "−", "(", "+", "#"}


def _one_value(a: str, b: str) -> bool:
    """`02 Oct`, `Oct 2026`, `September 30,`: pieces of one date; `$ 6`:
    a sign and its figure."""
    if a.strip() in _SIGNS:
        return True
    if _BOX.match(a.strip()) and b[:1].isalpha():
        return True                     # a form box number and its label
    if _DAY_OR_YEAR.match(a) and a.endswith(",") and re.fullmatch(r"\d{4}", b):
        return True                     # `September 30,` and its year
    return bool((_MONTH.match(a) and _DAY_OR_YEAR.match(b))
                or (_DAY_OR_YEAR.match(a) and _MONTH.match(b)))


#: a box or line number (`1`, `12a`): not a figure that makes a record line
_BOX = re.compile(r"^\d{1,2}[a-z]?$")


def _record_figure(t: str) -> bool:
    t = (t or "").strip()
    return is_figure(t) and not _BOX.match(t)


def is_figure(t: str) -> bool:
    t = (t or "").strip()
    return bool(_FIG.match(t) or _DATE.match(t))


def _line_words(by, ln):
    return [by[i] for i in ln.get("word_ids") or [] if i in by]


def _overlaps(ws) -> bool:
    """A line whose words run into each other (each starts before the one
    before it ends): text printed over text."""
    return any(float(ws[k]["x0"]) < float(ws[k - 1]["x1"]) - 0.5 for k in range(1, len(ws)))


def _near(xs, x) -> bool:
    return any(abs(v - x) <= COLUMN_TOL for v in xs)


def _fixed_width(lines) -> bool:
    """RUN T16: the page is set in a fixed-width font: its words are as wide
    as they are long. In any other font a column is told by its gap, and an
    edge that recurs is a word met again (`Payment 210`, `Payment 324`)."""
    per = sorted((float(w["x1"]) - float(w["x0"])) / len(w["text"]) / max(float(w.get("size") or 1), 1)
                 for ws in lines for w in ws if len(w["text"]) >= 4 and w["text"].isalpha())
    if len(per) < 8:
        return True
    return per[int(0.9 * len(per))] - per[int(0.1 * len(per))] <= 0.15 * per[len(per) // 2]


def _page_marks(page) -> set:
    """Ids of the words of one page that start a column (module doc)."""
    by = dict((w["id"], w) for w in page.get("words") or [])
    lines = [_line_words(by, ln) for ln in page.get("lines") or []]
    # a page of overlapping text (sample snippets laid over each other: a
    # line's words run into each other) shows no columns to read
    tangled = [ws for ws in lines if _overlaps(ws)]
    if lines and len(tangled) >= OVERLAP_SHARE * len(lines):
        return set()
    lines = [ws for ws in lines if not _overlaps(ws)]
    if not _fixed_width(lines):
        return set()
    records = [ws for ws in lines
               if sum(_record_figure(w["text"]) for w in ws) >= RECORD_FIGURES]
    if len(records) < COLUMN_MIN + 1:
        return set()
    starts = [[float(w["x0"]) for w in ws[1:]] for ws in records]
    before = [[(float(ws[k]["x0"]), ws[k - 1]["text"]) for k in range(1, len(ws))]
              for ws in records]
    need = max(COLUMN_MIN, COLUMN_SHARE * (len(records) - 1))

    def support(x, skip=None):
        return sum(1 for j, xs in enumerate(starts) if j != skip and _near(xs, x))

    # a heading line: only words (no digit), three or more of them starting
    # at edges the record lines share - a prose line meets a column edge
    # by chance once, not three times
    heads = []
    for ws in lines:
        if len(ws) < 3 or any(ch.isdigit() for w in ws for ch in w["text"]):
            continue
        xs = [float(w["x0"]) for w in ws]
        if sum(support(x) >= need for x in xs) >= 3:
            heads += xs
    out = set()
    for i, ws in enumerate(records):
        for k in range(1, len(ws)):
            a, b = ws[k - 1], ws[k]
            if float(b["x0"]) - float(a["x1"]) < 0.5 or _one_value(a["text"], b["text"]):
                continue
            x = float(b["x0"])
            hits = [j for j, xs in enumerate(starts) if j != i and _near(xs, x)]
            if len(hits) < need:
                continue
            # RUN T17: no text runs THROUGH it: `Rent payment 617` over
            # `ATM withdrawal 561` is one column of descriptions, whose words
            # meet an edge again only because every letter is as wide
            through = sum(1 for r in records if any(float(w["x0"]) < x - 1 and float(w["x1"]) > x + 1 for w in r))
            if through > CROSSED_SHARE * len(records):
                continue
            if _near(heads, x):
                out.add(b["id"])
                continue
            # without a heading, the edge must follow DIFFERENT words: an
            # edge that recurs only because the same word precedes it
            # (`Deposit = 131`, `Check 207`) is inside one text
            prev = set(t for j in hits for xx, t in before[j] if abs(xx - x) <= COLUMN_TOL)
            if len(prev | {a["text"]}) >= DISTINCT_BEFORE and (
                    is_figure(a["text"]) or is_figure(b["text"])):
                out.add(b["id"])
    return out


def mark_column_starts(perc):
    """A copy of `perc` whose column-starting words carry `cell_start`
    (module doc). The same object when no page has one."""
    if not perc or not perc.get("pages"):
        return perc
    marks = [_page_marks(p) for p in perc["pages"]]
    if not any(marks):
        return perc
    out = dict(perc)
    out["pages"] = list(perc["pages"])
    for pi, ids in enumerate(marks):
        if not ids:
            continue
        page = dict(perc["pages"][pi])
        page.pop("_by_id", None)
        page["words"] = [dict(w, cell_start=True) if w["id"] in ids else w
                         for w in page.get("words") or []]
        out["pages"][pi] = page
    return out
