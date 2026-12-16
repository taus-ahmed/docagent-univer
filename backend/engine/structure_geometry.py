"""Structure engine, geometry (Run T1, 3d): what the PAGE says about its own
structure, computed in code before any model is asked.

`proposal(page)` gives candidate ROWS (baseline clusters, already the
perception's lines), blocks (lines separated by vertical white space), and
for every table-like block candidate COLUMN BOUNDARIES: x-alleys no data
line's ink crosses, and right edges shared by numeric words (a right-aligned
amount column under a centred heading). The model is handed this proposal
and may confirm, merge or label it; it may not invent a boundary.

`fallback_plan(page)` turns the same geometry into a complete plan with no
model at all. It is used when no plan was asked for, when a plan fails
validation twice, and as the independent check every model plan is compared
with (3f).

Everything is decided from positions, sizes and the shapes of tokens
(a date, an amount, a colon after a label). No vocabulary.
"""
from __future__ import annotations

import re
import statistics
from typing import Optional

from perception import loose_key

_DATE = re.compile(r"(?<![\d/.-])(\d{1,2}[/.-]\d{1,2}(?:[/.-]\d{2,4})?|\d{4}-\d{2}-\d{2})(?![\d/])"
                   r"|\b[A-Za-z]{3,9}\.?\s+\d{1,2},?\s+\d{4}\b|\b\d{1,2}\s+[A-Za-z]{3,9}\.?\s+\d{4}\b")
_AMOUNT = re.compile(r"^[-(]?[$€£¥₹]?\d{1,3}(?:[,.\s]?\d{3})*(?:[.,]\d{1,2})\)?-?$|^[-(]?[$€£¥₹]\d+\)?-?$")
_NUMERIC = re.compile(r"^[-(]?[$€£¥₹]?[\d,.]+\)?-?$")
_PAGE_NO = re.compile(r"^\s*(page\s*)?\d+\s*(of|/)\s*\d+\s*$|^\s*page\s+\d+\s*$", re.I)
MARKUP = "markup (a coloured annotation over the page, not the page's own text)"
_CONT = re.compile(r"\(?\bcontinued\b\)?\s*$|\bcont'?d\b", re.I)


def is_furniture(text) -> bool:
    """A SEGMENT that is a page count (`Page 2 of 5`, `2 of 5`). A bare
    `Page 3` beside other text may be a value (`Details on: Page 3`), and a
    bare `1/2` may be a quantity: neither is furniture inside a line."""
    return bool(re.match(r"^\s*(page\s*)?\d+\s*of\s*\d+\s*$", str(text or ""), re.I))


def is_amount(tok: str) -> bool:
    t = str(tok or "").strip()
    return bool(_AMOUNT.match(t)) and any(ch.isdigit() for ch in t)


def is_numeric(tok: str) -> bool:
    t = str(tok or "").strip()
    return bool(_NUMERIC.match(t)) and any(ch.isdigit() for ch in t)


def has_date(text: str) -> bool:
    return bool(_DATE.search(str(text or "")))


# ── line features ────────────────────────────────────────────────────────────

def _words_of(page, line):
    by = page.setdefault("_by_id", {w["id"]: w for w in page["words"]})
    return [by[i] for i in line["word_ids"] if i in by]


def word_gap(page) -> float:
    """The page's ordinary gap between two words of one phrase."""
    gaps = []
    for ln in page["lines"]:
        ws = _words_of(page, ln)
        gaps += [b["x0"] - a["x1"] for a, b in zip(ws, ws[1:]) if b["x0"] > a["x1"]]
    sizes = [ln.get("size") for ln in page["lines"] if ln.get("size")]
    space = 0.35 * (statistics.median(sizes) if sizes else 10.0)
    if not gaps:
        return min(2.5, space)
    # the LOWER QUARTILE: on a table page most gaps are between columns, and
    # their median is a column gap, not the space between two words; and
    # never more than a font's own word space (~0.28 em), since a page of
    # one-word cells has no ordinary gap at all
    gaps.sort()
    return min(gaps[len(gaps) // 4], space)


def gutter(page) -> float:
    return max(6.0, 4.0 * word_gap(page))


def _display_run(page, a, b) -> bool:
    """RUN T10 (5.7): two DISPLAY words read by OCR (a logo, a big title: both
    at least 1.5x the page's body size tall) apart by less than the smaller
    one's height are one run of words, not two cells - large letters are
    spaced in proportion to their size, not to the page's body text."""
    if a.get("origin") != "ocr" or b.get("origin") != "ocr":
        return False
    sizes = page.get("_body_size")
    if sizes is None:
        ss = [ln.get("size") for ln in page.get("lines") or [] if ln.get("size")]
        sizes = page["_body_size"] = statistics.median(ss) if ss else 10.0
    h = min(a["bottom"] - a["top"], b["bottom"] - b["top"])
    return h >= 1.5 * sizes and 0 <= b["x0"] - a["x1"] < h


def segments(page, line, gut=None) -> list:
    """The line cut at gaps wider than the page's gutter: [[word], ...]."""
    gut = gutter(page) if gut is None else gut
    ws = _words_of(page, line)
    out, cur = [], []
    for w in ws:
        if cur and (w["x0"] - cur[-1]["x1"] > gut and not _display_run(page, cur[-1], w)
                    or tag_beside(cur[-1], w, page)
                    or w.get("cell_start")):     # RUN T15 L3: engine/leaders.py
            out.append(cur)
            cur = []
        cur.append(w)
    if cur:
        out.append(cur)
    return out


def _white(c) -> bool:
    if not isinstance(c, (list, tuple)) or not c:
        return False
    try:
        v = [float(x) for x in c]
    except (TypeError, ValueError):
        return False
    return all(x <= 0.03 for x in v) if len(v) == 4 else all(x >= 0.97 for x in v)


def hidden(w, page=None) -> bool:
    """RUN T8 (stage 3b): a word filled white on WHITE paper - text the PDF
    carries but the page does not show (a tag in the margin, under or beside
    a label). White text on a filled box (a heading bar, a callout) is
    printed and seen: with `page`, a word whose centre lies on a box with a
    non-white fill is not hidden. A hidden word is never one piece with a
    printed word beside it."""
    if not _white(w.get("color")):
        return False
    if page is not None and page.get("boxes"):
        cx, cy = (w["x0"] + w["x1"]) / 2, (w["top"] + w["bottom"]) / 2
        for b in page.get("boxes") or ():
            f = b.get("fill")
            if f and not _white(f if isinstance(f, (list, tuple)) else [f])                     and b["x0"] <= cx <= b["x1"] and b["top"] <= cy <= b["bottom"]:
                return False
    return True


#: a margin tag is at most this many characters (`Ent`, `Tot`, `[42]`)
TAG_MAX_CHARS = 4


def hidden_tag(w, page=None) -> bool:
    """RUN T8 (stage 3b): a SHORT word drawn white on white paper - a margin
    tag. Only such a tag is cut from the printed words beside it: longer
    white text (a heading bar whose fill is not a drawn box) is left as
    the page groups it."""
    t = str(w.get("text") or "")
    # letters: white digits and signs are callout markers printed on a
    # drawn round mark (not a box), seen on the page
    return 0 < len(t) <= TAG_MAX_CHARS and len(re.findall(r"[A-Za-z]", t)) >= 2         and hidden(w, page)


def tag_beside(a, b, page=None) -> bool:
    """RUN T21 (P1, E2): of two neighbouring words of a line, one is a margin
    tag drawn in white and the other is PRINTED text: two pieces. Two white
    words are one run of text in white ink, however short one of them is."""
    return (hidden_tag(a, page) or hidden_tag(b, page)) and hidden(a, page) != hidden(b, page)


_choice_memo = None

#: a word opening with a printed choice box: the mark `checkboxes.drawn`
#: writes into an option's first word, or the symbol itself
_CHOICE = re.compile(r"^(?:\[[ xX]\]|[☐☑☒])(?:\s|$)")


def choice_words(page, gut=None) -> set:
    """RUN T21 (P1): ids of the words of the page's CHOICE QUESTIONS - every
    piece of a line that carries a printed choice box, with the rest of its
    sentence: the pieces directly above it back to the last sentence end (the
    question it answers) and directly below it to the next one (the option's
    wrapped lines). A form's answer, however long, is never prose to leave
    out (`If you leave early, we [ ] will / [X] will not charge ...`).
    A box with no option text beside it (a square drawn on a picture) asks
    nothing. A piece follows another when they overlap by half the narrower one, one
    line pitch apart (1.8 sizes); a bold piece is a heading and ends the
    walk, and so does one that is no running text (`Sale Price $180,000`). The last page's answer is remembered HERE, never on the page: a
    page is saved as JSON with the job, and must not carry a derived answer."""
    global _choice_memo
    words, lines = page.get("words"), page.get("lines")
    key = (len(words or ()), len(lines or ()), gut)
    was = _choice_memo
    if was and was[0] is words and was[1] is lines and was[2] == key:
        return was[3]
    out = _choices(page, gut)
    _choice_memo = (words, lines, key, out)
    return out


#: the smallest drawn square `checkboxes` takes for a box, in points
SMALLEST = 5.0


def _runs_on(ws) -> bool:
    """Running text: at least half the words starting with a letter start
    lowercase (`_plain`'s measure)."""
    first = [str(w["text"])[0] for w in ws if str(w["text"])[:1].isalpha()]
    return bool(first) and 2 * sum(1 for ch in first if ch.islower()) >= len(first)


def _choices(page, gut) -> set:
    out = set()
    if not any(_CHOICE.match(str(w.get("text") or "")) for w in page.get("words") or []):
        return out
    pieces = []
    for ln in page.get("lines") or []:
        lone = False          # a box printed apart from its option's text
        before = None
        for ws in segments(page, ln, gut):
            box = False
            for w in ws:
                # a printed box takes up room on its line; a square drawn ON
                # running words (a link's frame) is no option
                box = box or bool(_CHOICE.match(str(w["text"]))) and (
                    before is None or w["x0"] - before >= SMALLEST)
                before = w["x1"]
            said = any(ch.isalpha() for w in ws for ch in _CHOICE.sub("", str(w["text"])))
            box, lone = said and (box or lone), box and not said
            pieces.append({"ws": ws, "x0": min(w["x0"] for w in ws), "x1": max(w["x1"] for w in ws),
                           "y": ln["baseline"], "size": float(ln.get("size") or 10),
                           "end": str(ws[-1]["text"]).rstrip("\"'”’)").endswith((".", "?", "!")),
                           "bold": all(w.get("bold") for w in ws),
                           "runs": _runs_on(ws), "box": box})

    def beside(p, below):
        """The nearest piece one pitch below (above) p, over its width."""
        best = None
        for q in pieces:
            dy = (q["y"] - p["y"]) if below else (p["y"] - q["y"])
            if not 0.3 * p["size"] < dy <= 1.8 * max(p["size"], q["size"]):
                continue
            if min(p["x1"], q["x1"]) - max(p["x0"], q["x0"]) < 0.5 * min(
                    p["x1"] - p["x0"], q["x1"] - q["x0"]):
                continue
            if best is None or dy < best[0]:
                best = (dy, q)
        return best and best[1]
    for p in pieces:
        if not p["box"]:
            continue
        out.update(w["id"] for w in p["ws"])
        for below in (True, False):
            cur = p
            while not (below and cur["end"]):
                q = beside(cur, below)
                if q is None or q["bold"] or q["box"] or not q["runs"] or (not below and q["end"]):
                    break
                out.update(w["id"] for w in q["ws"])
                cur = q
    return out


#: a form's box is no taller than this many times its heading's type size (a
#: heading and the line to fill in); a panel of text is
FORM_BOX_LINES = 4.5


def _in_form_boxes(page, ws) -> bool:
    """RUN T21 (P2): every word of the line stands in a drawn box as low as a
    form's, and they are two boxes or more, side by side."""
    size = max((float(w.get("size") or 0) for w in ws), default=0) or 10.0
    low = [b for b in page.get("boxes") or [] if b["bottom"] - b["top"] <= FORM_BOX_LINES * size]
    if len(low) < 2:
        return False
    held = set()
    for w in ws:
        x, y = (w["x0"] + w["x1"]) / 2, (w["top"] + w["bottom"]) / 2
        b = next((b for b in low if b["x0"] - 1 <= x <= b["x1"] + 1 and b["top"] - 1 <= y <= b["bottom"] + 1), None)
        if b is None:
            return False
        held.add((round(b["x0"]), round(b["x1"])))
    return len(held) >= 2


def features(page, line, gut=None) -> dict:
    ws = _words_of(page, line)
    segs = segments(page, line, gut)
    text = line["text"]
    amounts = [w for w in ws if is_amount(w["text"])]
    nwords = len(ws)
    # a paragraph is ONE run of words: a line the gutter splits into
    # side-by-side pieces, or one carrying a date or a form widget, is
    # content laid out on the page, not prose
    # RUN T21: a printed choice box is a form widget drawn on the page
    chosen = choice_words(page, gut)
    widget = any(w.get("origin") == "widget" or w["id"] in chosen for w in ws)
    seg_texts = [" ".join(w["text"] for w in s) for s in segs]
    pair = any(re.search(r"\S:(\s|$)", t) for t in seg_texts)
    # and a `Label: value` line is a field however long its value: when in
    # doubt a line is KEPT, since a lost value is invisible
    prose = ((nwords >= 8 and text.rstrip().endswith((".", "?", "!"))) or nwords >= 12)         and len(segs) == 1 and not has_date(text) and not widget and not pair
    # RUN T21 (P2): the headings of a form's boxes, level and close to each
    # other, are as many words as a sentence and no sentence
    prose = prose and not _in_form_boxes(page, ws)
    # RUN T8 (stage 2): two columns of running text printed side by side
    # (a disclosure page): every piece of the line is a run of sentence
    # words - no figure, no `Label:` - so the line is prose, not a row
    prose = prose or (len(segs) >= 2 and not widget and not pair and not has_date(text)
                      and all(prose_piece(t) for t in seg_texts))
    # RUN T8 (stage 3b): a dash printed alone in a figure position (after
    # the line's first piece) is a nil amount - the line is a row of
    # figures (`Other   -   -`), never text continuing the line above
    nil = sum(1 for t in seg_texts[1:] if t.strip() in NIL_MARKS)
    return {"segs": segs, "seg_texts": seg_texts, "n_amounts": len(amounts), "n_nil": nil,
            "date": has_date(text), "digits": bool(re.search(r"\d", text)),
            "prose": prose and not amounts, "pair": pair, "widget": widget,
            "choice": bool(ws) and all(w["id"] in chosen for w in ws),
            "choice_part": any(w["id"] in chosen for w in ws),
            "furniture": bool(_PAGE_NO.match(text)), "continued": bool(_CONT.search(text)),
            "nwords": nwords,
            # a reviewer's coloured annotation: every word markup, and the
            # line is no row and no label/value pair (a red amount on a
            # statement row is data, never markup)
            "markup": bool(ws) and all(w.get("markup") for w in ws)
            and not amounts and not has_date(text) and not pair and not widget}


_PROSE_WORD = re.compile(r"^[(\"'\u2018\u201c]?[A-Za-z][a-z'\u2019\-]*[.,;:)?!\"'\u2019\u201d]*$")


def prose_piece(t) -> bool:
    """RUN T8: a piece of a line that is running text - at least 6 words,
    at least 3 in 4 of them plain words, most of them in lower case, and no
    figure in it. (A heading row's pieces are short; a record's carry
    figures; a name or an address is capitalised.)"""
    ws = str(t).split()
    if len(ws) < 6 or re.search(r"\d", t):
        return False
    plain = [w for w in ws if _PROSE_WORD.match(w)]
    lower = [w for w in plain if w.lstrip("(\"'\u2018\u201c")[:1].islower()]
    return len(plain) >= 0.75 * len(ws) and len(lower) >= 0.5 * len(ws)


#: RUN T8 (stage 2): a blank to write on (`$ ________`)
_BLANK = re.compile(r"_{4,}")
#: a block of fill-in lines (a worksheet: instructions with blanks) is left
#: out when at least this many of its lines carry a blank...
FILL_IN_MIN_LINES = 2
#: ...and they are at least this share of the block's lines
FILL_IN_SHARE = 0.3
FILL_IN_REASON = "fill-in worksheet (instructions with blank lines, not copied)"


def fill_in_lines(lines) -> int:
    """Lines with a blank to write on and no figure printed (a dotted
    leader before an amount is not a blank)."""
    return sum(1 for ln in lines if (ln.get("blank") or _BLANK.search(ln.get("text") or ""))
               and not re.search(r"\d[\d,]*\.\d{2}\b|\$\s?\d", ln.get("text") or ""))


_ONE_FIGURE = re.compile(r"[(+\-−]?[$€£¥₹]?\d[\d,./\-]*%?\)?")


def label_figure_line(f) -> bool:
    """RUN T6 A3: a line printed as label/value pairs side by side - each
    piece of words (no digit) followed by a piece that is one figure
    (`Cut-off Day  02/11/2031   Notice Day  02/12/2031`). Such a line
    is a block of fields, never a row continuing the table of the page
    before: read as one, its labels and values land under that table's
    headings. TRIGGER: two or more (label, figure) pairs, in that order
    throughout. A single pair (`Freight  $1,204.00`) still continues the
    table: one text column then one figure column is a real table shape.
    WRONG FIRE: a headless table whose rows print text, figure, text,
    figure and only those (it is then laid out as label/value rows, each
    value beside its own text)."""
    segs = f["segs"]
    if len(segs) < 4 or len(segs) % 2:
        return False
    for k, sg in enumerate(segs):
        t = " ".join(w["text"] for w in sg)
        if k % 2 == 0:
            if re.search(r"\d", t) or not re.search(r"[^\W\d_]", t):
                return False
        elif len(sg) != 1 or not _ONE_FIGURE.fullmatch(t):
            return False
    return True


#: RUN T16: a heading that carries a figure (`31-60 days`, `2024`, `Q1 25`)
_YEAR_HEAD = re.compile(r"(?:(?:FY|CY)\s?)?(?:19|20)\d\d|Q[1-4]\s?(?:'?\d{2}|\d{4})?", re.I)
_WORDED_HEAD = re.compile(r"(?=.*[^\W\d_]{2})[^$€£]{2,24}")


def mark_figure_heads(blk, fs) -> None:
    """RUN T16: a heading line may hold digits (`Current  1-30 days  Over 60`,
    `2024  2023`) and was then never a heading, so its table fell apart into
    label/value lines. TRIGGER: three or more pieces, none an amount, the
    first a word, every other piece words (with or without a figure) or a
    year; and the next two lines each hold as many pieces, all but the first
    being one figure each that ends under its heading's piece. Marks the line `head`."""
    for i, f in enumerate(fs[:-2]):
        t = f["seg_texts"]
        if not f["digits"] or f["n_amounts"] or f["prose"] or f["pair"] or len(t) < 3 or re.search(r"\d", t[0]):
            continue
        if not all(_YEAR_HEAD.fullmatch(x) or _WORDED_HEAD.fullmatch(x) for x in t[1:]):
            continue
        heads = [(min(w["x0"] for w in s), max(w["x1"] for w in s)) for s in f["segs"]]

        def under(g):
            return len(g["segs"]) == len(t) and all(
                len(s) == 1 and is_numeric(s[0]["text"]) and min(
                    abs(s[0]["x1"] - h[1]), abs(s[0]["x0"] - h[0]),
                    abs((s[0]["x0"] + s[0]["x1"] - h[0] - h[1]) / 2)) <= 12
                for s, h in zip(g["segs"][1:], heads[1:]))
        if under(fs[i + 1]) and under(fs[i + 2]):
            f["head"] = True


def is_header_line(f) -> bool:
    if f.get("head"):
        return True
    if f.get("n_nil") or f["digits"] or f["prose"] or len(f["segs"]) < 2:
        return False
    if not f["pair"]:
        return True
    # RUN T8 (stage 3b): a section label ending in a colon, then column
    # headings (`Current assets:   Previous Year   Current Year`) heads the
    # figures below it: the colon is on the FIRST piece only, and at least
    # two headings follow it
    t = f["seg_texts"]
    return len(t) >= 3 and t[0].rstrip().endswith(":") and not any(
        re.search(r"\S:(\s|$)", x) for x in t[1:])


#: RUN T8: marks a statement prints for a nil amount
NIL_MARKS = {"-", "–", "—", "--", "nil", "Nil", "NIL"}


def is_row_line(f) -> bool:
    if f.get("head"):
        return False
    return f["date"] or f["n_amounts"] >= 1 or f.get("n_nil", 0) >= 1 or f.get("grid_row", False)


#: RUN T14 (AUD D-f): headings a line must have to vouch for the rows under it
GRID_MIN_HEADS = 3


def mark_grid_rows(blk, fs) -> None:
    """A line of whole numbers (`41,208`, `618 kWh`, a count) holds no amount
    and no date, so it was never a table row, and a table of readings or
    counts fell apart into label/value lines with its figures out from under
    their headings. A line is a row of the table above it when it sits under
    a heading line of >= GRID_MIN_HEADS pieces, has as many pieces itself,
    puts each of them under a DIFFERENT heading in printed order (a heading
    owns the span from half-way to the heading before it to half-way to the
    one after), at least half of them figures, and is no sentence (a line
    of names over `ID  12345` is no heading over a row). Rows below such a row are tried against
    the same heading. Marks the line's features `grid_row`. WRONG FIRE: a
    line of codes printed under a heading strip that is not their table."""
    i = 0
    while i < len(fs):
        f = fs[i]
        if not is_header_line(f) or len(f["segs"]) < GRID_MIN_HEADS:
            i += 1
            continue
        spans = [(min(w["x0"] for w in sg), max(w["x1"] for w in sg)) for sg in f["segs"]]
        cuts = [(a[1] + b[0]) / 2 for a, b in zip(spans, spans[1:])]
        k = i + 1
        while k < len(fs):
            g = fs[k]
            if is_row_line(g) or g["prose"] or g["pair"] or g["furniture"]                     or not g["digits"] or len(g["segs"]) < GRID_MIN_HEADS:
                break
            cols = [sum(1 for c in cuts if c < (min(w["x0"] for w in sg)
                                                + max(w["x1"] for w in sg)) / 2)
                    for sg in g["segs"]]
            # a figure piece: a number alone or with one short unit
            # (`618 kWh`, `39 m3`) - never a street address (`4 321 Elm Rd.`)
            figs = sum(1 for sg in g["segs"] if is_numeric(sg[0]["text"]) and (
                len(sg) == 1 or (len(sg) == 2 and len(sg[1]["text"]) <= 4)))
            # a piece ending before the first heading starts is under no
            # heading (`Name` left of `Lender`): no row of this table
            before = any(max(w["x1"] for w in sg) < spans[0][0] for sg in g["segs"])
            if before or 2 * figs < len(g["segs"]) or cols != sorted(set(cols)):
                break
            g["grid_row"] = True
            k += 1
        i = k if k > i + 1 else i + 1


def starts_table(page, blk, fs, i, gut=None) -> bool:
    """Line i of a block is a table's heading line: a header-like line
    (2+ segments, no figure, no label) DIRECTLY above its rows - the next
    line (after a stacked second heading line, and at most one group or
    section line) is a row. Two header-like lines in a row: only the LOWER
    one heads the table, so an address block printed above a table
    (`Elm Row | Harbour Quay`) is never taken for its heading.
    One row is enough when its figures sit under the heading's segments
    (`Opening | Paid In` over one line of amounts). RUN T21: a line of a
    choice question is a form's text, never a heading."""
    if not is_header_line(fs[i]) or fs[i].get("choice_part"):
        return False
    j = i + 1 + len(stacked_heads(blk, fs, i))     # stacked heading lines
    if j < len(blk) and not is_row_line(fs[j]) and not is_header_line(fs[j]) \
            and not fs[j]["prose"] and len(fs[j]["segs"]) <= 2:
        j += 1                                     # one group or section line
    if j >= len(blk) or not is_row_line(fs[j]):
        return False
    rows = sum(1 for g in fs[j:j + 5] if is_row_line(g))
    if rows >= 2:
        return True
    # one row: every figure on it sits under a heading segment
    gut = gutter(page) if gut is None else gut
    spans = [(min(w["x0"] for w in sg) - gut, max(w["x1"] for w in sg) + gut)
             for sg in fs[i]["segs"]]
    figs = [w for sg in fs[j]["segs"] for w in sg
            if is_numeric(w["text"]) or has_date(w["text"])]
    return bool(figs) and all(any(a <= (w["x0"] + w["x1"]) / 2 <= b for a, b in spans)
                              for w in figs)


MAX_HEAD_LINES = 3


def stacked_heads(blk, fs, i) -> list:
    """Indices of the heading lines stacked directly under heading line i
    (each header-like and closer to the one above than its own text
    size: less than a line of white): `Posted | Returned/` over `Date Posted | Fees`
    over `Amount | Items` is ONE heading three lines tall."""
    out, k = [], i
    while len(out) < MAX_HEAD_LINES - 1 and k + 1 < len(blk) and is_header_line(fs[k + 1]) \
            and blk[k + 1]["top"] - blk[k]["bottom"] < 1.0 * (blk[k].get("size") or 10):
        k += 1
        out.append(k)
    return out


def _same_ruled_table(page, head, line) -> bool:
    """RUN T18: both lines stand in drawn cells with the same three or more
    column edges: rows of one ruled table, whatever runs close together."""
    def cells(ln):
        y = (ln["top"] + ln["bottom"]) / 2
        return {round(b["x0"]) for b in page.get("boxes") or [] if b["top"] - 2 < y < b["bottom"] + 2
                and b["x1"] > ln["x0"] and b["x0"] < ln["x1"] and b["bottom"] - b["top"] < 4 * (line.get("size") or 10)}
    return len({x for x in cells(head) if any(abs(x - z) <= 2 for z in cells(line))}) >= 3


def across(f, head_spans) -> bool:
    """A line with a figure that is no row of the table under it: one of its
    segments, holding no date and no amount, overlaps two or more of the
    heading's segments (`Count of items 8` laid across Ref | Day). A row's
    text sits under ONE heading."""
    # heading lines stacked over one column are ONE column: overlapping
    # spans merge
    spans = []
    for x0, x1 in sorted(head_spans):
        if spans and x0 < spans[-1][1]:
            spans[-1][1] = max(spans[-1][1], x1)
        else:
            spans.append([x0, x1])
    head_spans = spans
    if len(head_spans) < 2:
        return False
    # T5 item 2: a line carrying a date AND an amount, cut into at least half
    # as many pieces as the heading has columns, is a record of the table
    # even when one wide identifier in it overlaps two headings; a summary
    # laid across a table is a phrase and a figure, not a record
    if f["date"] and f["n_amounts"] and 2 * len(f["segs"]) >= len(head_spans):
        return False
    for sg in f["segs"]:
        if any(is_amount(w["text"]) or has_date(w["text"]) for w in sg):
            continue
        a, b = min(w["x0"] for w in sg), max(w["x1"] for w in sg)
        if sum(1 for x0, x1 in head_spans if a < x1 and x0 < b) >= 2:
            return True
    return False


_NOTE_MARKS = {"|", "·", "•"}


def _note_under_rows(page, blk, j, k, edges, tol=4.0) -> bool:
    """RUN T21 P3 (I22): line k, printed after a table's rows and NOT close
    under the last of them, is a note under the table, not its last row,
    when (1) it holds a lone pair mark between two pieces (`Filed: <date> |
    Prepared by: <name>`: two facts the page sets apart), (2) it is set in
    ANOTHER TYPE SIZE than the rows (at least 1 pt and 10% off their median)
    and (3) none of its figures ends on a figure edge of the rows above (it
    fills no figure column). CAUSE: such a line holds two pieces, so it
    passed as a row line and the table took it as its last record - its
    pair mark was never cut. A total row (same type, its figure under the
    column), a wrapped record (close) and a line with no pair mark (a
    heading row in other type, a total in bold) are untouched."""
    ws = _words_of(page, blk[k])
    if not any(0 < i < len(ws) - 1 and w["text"] in _NOTE_MARKS for i, w in enumerate(ws)):
        return False
    sizes = [x.get("size") for x in blk[j:k] if x.get("size")]
    sz = blk[k].get("size")
    if not sizes or not sz:
        return False
    med = statistics.median(sizes)
    if abs(sz - med) < max(1.0, 0.1 * med):
        return False
    nums = [w for w in ws if is_numeric(w["text"])]
    return not any(abs(w["x1"] - e) <= tol for w in nums for e in edges)


def aligned_with(words, edges, tol=4.0) -> bool:
    """A `Label: figure` line whose figures end on the right edges of a
    table's figures above it is a row of that table (`Total Fees:`
    with its total under its column), not a free label/value pair."""
    nums = [w for w in words if is_numeric(w["text"])]
    return bool(nums) and bool(edges) and all(
        any(abs(w["x1"] - e) <= tol for e in edges) for w in nums)


# ── blocks and candidate rows ────────────────────────────────────────────────

def pitch(lines) -> float:
    gaps = [b["baseline"] - a["baseline"] for a, b in zip(lines, lines[1:])
            if b["baseline"] - a["baseline"] > 0.5]
    return statistics.median(gaps) if gaps else 12.0


def blocks(page) -> list:
    """Lines split where the vertical white space exceeds 1.6x the page's
    usual line pitch: [[line], ...] in page order."""
    lines = [ln for ln in page["lines"] if ln["word_ids"]]
    if not lines:
        return []
    p = pitch(lines)
    out, cur = [], [lines[0]]
    for a, b in zip(lines, lines[1:]):
        if b["top"] - a["bottom"] > 1.6 * p - (a["bottom"] - a["top"]):
            out.append(cur)
            cur = []
        cur.append(b)
    out.append(cur)
    return out


# ── side zones ───────────────────────────────────────────────────────────────

def side_split(page) -> Optional[float]:
    """The x of the alley separating a side panel, as perception found it
    (`perception.side_zone`): lines never cross it."""
    return page.get("side_split")


# ── table columns ────────────────────────────────────────────────────────────

def _coverage_alleys(lines_words, x_lo, x_hi, min_w=2.0) -> list:
    """x intervals inside [x_lo, x_hi] no word of any line covers."""
    spans = sorted((w["x0"], w["x1"]) for ws in lines_words for w in ws)
    alleys, cur = [], x_lo
    for a, b in spans:
        if a - cur >= min_w:
            alleys.append((cur, a))
        cur = max(cur, b)
    if x_hi - cur >= min_w:
        alleys.append((cur, x_hi))
    return alleys


def _right_edges(lines_words, tol=2.5) -> list:
    """x1 positions shared by numeric words of 2+ lines: right-aligned
    columns, as [(x1, count)]."""
    xs = sorted(w["x1"] for ws in lines_words for w in ws if is_numeric(w["text"]))
    groups = []
    for x in xs:
        if groups and x - groups[-1][-1] <= tol:
            groups[-1].append(x)
        else:
            groups.append([x])
    return [(statistics.median(g), len(g)) for g in groups if len(g) >= 2]


_WHOLE_DATE = re.compile(r"[A-Za-z]{3,9}\.? \d{1,2},? \d{4}|\d{1,2} [A-Za-z]{3,9}\.?,? \d{4}")


def _dates_whole(ws) -> list:
    """RUN T16: `March 02, 2030` printed in three words is one thing: the
    spaces inside it are never a column's edge, however they line up."""
    out, i = [], 0
    while i < len(ws):
        run = ws[i:i + 3]
        if len(run) == 3 and _WHOLE_DATE.fullmatch(" ".join(w["text"] for w in run)) \
                and run[2]["x0"] - run[0]["x1"] < 6 * float(run[0].get("size") or 10):
            out.append(dict(run[0], text=" ".join(w["text"] for w in run), x1=run[2]["x1"]))
            i += 3
        else:
            out.append(ws[i])
            i += 1
    return out


_TOTAL_LABEL = re.compile(r"(?:grand|sub|net)?[- ]?(?:total|subtotal|balance|vat|tax)\b", re.I)


def _without_total_labels(lines) -> list:
    """RUN T17: `Total charges` printed under the gap between two columns of
    figures crosses that gap, and the two columns became one. The LABEL of a
    total that starts inside the table (right of where the rows start) says
    nothing about the columns; its figures do."""
    rows = [ws for ws in lines if ws]
    if len(rows) < 3:
        return lines
    left = sorted(min(w["x0"] for w in ws) for ws in rows)[len(rows) // 2]
    plain = [ws for ws in rows if min(w["x0"] for w in ws) <= left + 12]
    if len(plain) < 2:
        return lines
    out = []
    for ws in lines:
        first = min(ws, key=lambda w: w["x0"]) if ws else None
        if first is not None and first["x0"] > left + 12 and _TOTAL_LABEL.match(first["text"]):
            figures = [w for w in ws if is_numeric(w["text"])]
            ws = figures or ws
        out.append(ws)
    return out


def total_label(ws, cols) -> list:
    """The words of a total's label that starts right of the first column."""
    if not ws or len(cols) < 2 or ws[0]["x0"] < cols[1]["x0"] - 2 or not _TOTAL_LABEL.match(ws[0]["text"]):
        return []
    out = [ws[0]]
    for w in ws[1:]:
        if is_numeric(w["text"]) or w["x0"] - out[-1]["x1"] > 0.8 * float(w.get("size") or 10):
            break
        out.append(w)
    return out if len(out) > 1 else []


def _set_from_left(nums, heads) -> bool:
    """RUN T14 (AUD D-a): entries of one width (`1`..`4`) share BOTH edges, so
    their right edge says nothing; the heading over the column decides - one
    starting on the entries' left edge and ending elsewhere marks a column
    printed LEFT."""
    if len(nums) < 2 or not heads or statistics.pstdev([w["x0"] for w in nums]) > 1.0:
        return False
    x0 = statistics.median([w["x0"] for w in nums])
    x1 = statistics.median([w["x1"] for w in nums])
    return abs(min(w["x0"] for w in heads) - x0) <= 1.5 and abs(max(w["x1"] for w in heads) - x1) > 1.5


def columns_for(data_words, header_words=(), gut: float = 8.0, wgap: float = 2.5) -> dict:
    """Candidate column boundaries and columns for a table.

    Columns are the x spans the DATA lines' ink covers, cut at alleys no
    data line crosses; a span holding two right-edge clusters of numeric
    words is cut between them (two right-aligned amount columns printed
    with ordinary spacing). Heading words do not make columns: a centred
    heading sits over its column, it does not define it."""
    data_words = _without_total_labels([_dates_whole(ws) for ws in data_words])
    allw = [w for ws in data_words for w in ws]
    if not allw:
        return {"boundaries": [], "columns": []}
    x_lo = min(w["x0"] for w in allw) - 1
    x_hi = max(w["x1"] for w in allw) + 1
    hw = [w for w in header_words or []]
    x_lo = min([x_lo] + [w["x0"] - 1 for w in hw])
    x_hi = max([x_hi] + [w["x1"] + 1 for w in hw])
    alleys = _coverage_alleys(data_words, x_lo, x_hi)
    # an alley is a column boundary when it is at least the page's gutter
    # wide, or - narrower, but wider than ordinary word spacing - when a
    # heading word starts just after it (`REF NO | REF DATE` printed
    # with word spacing). Gaps between the words of a description are
    # neither, and never cut a column.
    # breaks in the heading's own ink (`Member` ... `Ref No`)
    head_breaks = [(x, y) for x, y in _coverage_alleys([hw], x_lo, x_hi, 2 * wgap)] if hw else []

    def two_tables(a, b):
        """RUN T21 (P2): two tables set so close that the alley between them
        is no wider than a word space. PRINTED on both sides: three amounts or
        more end at it, three entries or more start at it (2.5 pt of slack,
        as `_right_edges`), and the headings break at it too. The last amount of one table
        and the first name of the other had been one cell."""
        ends = [w for ws in data_words for w in ws if is_amount(w["text"]) and 0 <= a - w["x1"] <= 2.5]
        starts = [w for ws in data_words for w in ws if 0 <= w["x0"] - b <= 2.5 and not is_numeric(w["text"])]
        return len(ends) >= 3 and len(starts) >= 3 and not any(
            w["x0"] < a - 1 and w["x1"] > b + 1 for w in hw) and any(
            0 <= w["x0"] - a <= 2 * gut for w in hw) and any(0 <= b - w["x1"] <= 2 * gut for w in hw)

    def real(a, b):
        if b - a >= gut:
            return True
        if two_tables(a, b):
            return True
        if b - a < 1.5 * wgap:
            return False
        # narrower than the gutter, but wider than word spacing: a boundary
        # when a heading word starts at it, or - at least half a gutter wide,
        # so the gap between two pieces of one word the text layer printed
        # apart (`ABC DEF`) never counts - when the heading itself breaks
        # over it (`Jane Roe 0001234` under `Member | Ref No`)
        return any(a - 2 <= w["x0"] <= b + 2 for w in hw) or (b - a >= 0.5 * gut and any(
            min(b, y) - max(a, x) > 0 for x, y in head_breaks))
    inner = [(a, b) for a, b in alleys if a > x_lo + 0.5 and b < x_hi - 0.5 and real(a, b)]
    bounds = [{"x": round((a + b) / 2, 1), "kind": "gap", "width": round(b - a, 1)}
              for a, b in inner]
    cuts = sorted(bd["x"] for bd in bounds)
    edges = [x_lo] + cuts + [x_hi]
    cols = [[edges[i], edges[i + 1]] for i in range(len(edges) - 1)]
    redges = _right_edges(data_words)
    out = []
    for c0, c1 in cols:
        inside = [x for x, n in redges if c0 < x <= c1]
        if len(inside) >= 2:
            # cut between consecutive right-edge clusters, at the widest gap
            # between the words ending at one and the words of the next
            inside.sort()
            pieces, start = [], c0
            for a, b in zip(inside, inside[1:]):
                lefts = [w["x0"] for w in allw if a < w["x1"] <= b + 2.5 and w["x0"] > a]
                cut = (a + min(lefts)) / 2 if lefts else (a + b) / 2
                if any(w["x0"] + 1 < cut < w["x1"] - 1 for w in allw):
                    # a data word's ink crosses it: two right edges a few
                    # points apart in ONE column (an OCR layer's jitter),
                    # not two columns
                    continue
                bounds.append({"x": round(cut, 1), "kind": "right_edge", "width": 0.0})
                pieces.append([start, cut])
                start = cut
            pieces.append([start, c1])
            out += pieces
        else:
            out.append([c0, c1])
    # a heading over NO data keeps its own column (an empty Credits column
    # is a column; its cells are blank, not merged into Debits)
    claims = []
    if hw:
        segs, cur = [], []
        for w in sorted(hw, key=lambda w: w["x0"]):
            if cur and w["x0"] - cur[-1]["x1"] > max(gut, 3 * wgap):
                segs.append(cur)
                cur = []
            cur.append(w)
        if cur:
            segs.append(cur)
        ink = []                             # each column's data ink span
        for c0, c1 in out:
            ws = [w for w in allw if c0 <= (w["x0"] + w["x1"]) / 2 <= c1]
            ink.append((min(w["x0"] for w in ws), max(w["x1"] for w in ws)) if ws else None)
        spans = [(min(w["x0"] for w in sg), max(w["x1"] for w in sg)) for sg in segs]
        headed = {i for i, sp in enumerate(ink) if sp and any(
            a < sp[1] + 2 and sp[0] - 2 < b for a, b in spans)}
        for sg in segs:
            a, b = min(w["x0"] for w in sg), max(w["x1"] for w in sg)
            if any(w["x0"] < b + 2 and a - 2 < w["x1"] for w in allw):
                continue                     # data is printed under it
            # a heading printed OFFSET from its column (centred over a wide
            # box, `Item Kind` far right of `Spare Parts`): it claims the
            # nearest data column that has no heading of its own, when no
            # headed column lies between them
            cand = []
            for i, sp in enumerate(ink):
                if not sp or i in headed:
                    continue
                lo_i, hi_i = sorted((i, next((k for k, c in enumerate(out)
                                              if c[0] <= (a + b) / 2 <= c[1]), i)))
                if any(k in headed for k in range(lo_i + 1, hi_i)):
                    continue
                cand.append((max(sp[0] - b, a - sp[1], 0.0), i))
            if cand:
                _d, i = min(cand)
                headed.add(i)
                claims.append({"col": i, "x0": a - 1, "x1": b + 1})
                continue
            # split the empty span it sits in around the heading
            for i, (c0, c1) in enumerate(out):
                if c0 <= (a + b) / 2 <= c1:
                    left = [w["x1"] for w in allw if c0 <= w["x1"] <= a]
                    right = [w["x0"] for w in allw if b <= w["x0"] <= c1]
                    lo = max(c0, (max(left) + a) / 2 if left else a - 1)
                    hi = min(c1, (b + min(right)) / 2 if right else b + 1)
                    pieces = [p for p in ([c0, lo], [lo, hi], [hi, c1])
                              if p[1] - p[0] > 0.5 and (p == [lo, hi] or any(
                                  p[0] <= (w["x0"] + w["x1"]) / 2 <= p[1] for w in allw))]
                    out[i:i + 1] = pieces
                    bounds += [{"x": round(lo, 1), "kind": "heading", "width": 0.0},
                               {"x": round(hi, 1), "kind": "heading", "width": 0.0}]
                    break
    result = []
    for ci, (c0, c1) in enumerate(out):
        ws = [w for w in allw if c0 <= (w["x0"] + w["x1"]) / 2 <= c1]
        # numeric by CELL, not by word: a description column whose entries
        # end in a number (`Item 4`) is text; a cell is numeric when every
        # word in it is
        cells_, cur = [], []
        for w in sorted(ws, key=lambda w: w.get("baseline", w["bottom"])):
            if cur and w.get("baseline", w["bottom"]) - cur[-1].get("baseline", cur[-1]["bottom"]) > 2.0:
                cells_.append(cur)
                cur = []
            cur.append(w)
        if cur:
            cells_.append(cur)
        nums = [max(cw, key=lambda w: w["x1"]) for cw in cells_
                if all(is_numeric(w["text"]) for w in cw)]
        numeric = bool(nums) and len(nums) * 2 >= len(cells_)
        right = numeric and (statistics.pstdev([w["x1"] for w in nums])
                             if len(nums) > 1 else 0) <= 3.0
        if right and _set_from_left(nums, [w for w in hw if c0 <= (w["x0"] + w["x1"]) / 2 <= c1]):
            right = False
        if not right and len(cells_) > 1:
            # RUN T14 (V2): a quantity with its unit (`618 kWh`, `39 m3`) is
            # not a number, but a column of them printed RIGHT-aligned - every
            # entry starting with a figure, all ending on one x, starting on
            # different ones - is a right-aligned column; written left it
            # sits against the figure column before it (`41,826618 kWh`)
            ends = [max(w["x1"] for w in cw) for cw in cells_]
            starts = [min(w["x0"] for w in cw) for cw in cells_]
            if all(is_numeric(min(cw, key=lambda w: w["x0"])["text"]) for cw in cells_) \
                    and statistics.pstdev(ends) <= 1.0 and statistics.pstdev(starts) > 1.0:
                right = True
        col = {"x0": round(c0, 1), "x1": round(c1, 1),
               "align": "right" if right else "left", "numeric": numeric}
        for cl in claims:
            # out[] may have been re-split after a claim was made: a claim
            # names the column holding the claimed data
            if cl["col"] == ci:
                col["heading_span"] = [round(cl["x0"], 1), round(cl["x1"], 1)]
        result.append(col)
    bounds.sort(key=lambda b: b["x"])
    return {"boundaries": bounds, "columns": result}


def anchored_column(word, ci, cols, taken) -> int:
    """T5 item 2: the column a word belongs to when it is WIDER than the
    column it starts in. A word that starts inside a left-aligned column,
    runs past its right edge, and is no amount or date belongs to the
    column it starts in when that column holds nothing yet on this row:
    a long identifier printed from the left edge of its column is not the
    next column's value. `taken` is the set of columns already used on the
    row (left to right). WRONG FIRE: a value printed starting left of its
    own column's boundary while the column before it is empty on that row."""
    if is_amount(word["text"]) or has_date(word["text"]):
        return ci
    for cs, c in enumerate(cols):
        if cs >= ci:
            break
        if c.get("align") == "right" or cs in taken:
            continue
        if c["x0"] <= word["x0"] < c["x1"] and word["x1"] > c["x1"]:
            return cs
    return ci


def column_of(word, cols) -> int:
    """The column a word belongs to: a right-aligned column takes a word
    whose RIGHT edge is within it (amounts line up on the right); otherwise
    the column the word's box overlaps most. RUN T21: a word in a drawn cell
    laid over several drawn columns belongs to the first of them."""
    if word.get("over_from") is not None and any(c.get("drawn") for c in cols):
        for i, c in enumerate(cols):
            if c["x0"] - 1 <= word["over_from"] + 1 <= c["x1"]:
                return i
    best, score = 0, -1e9
    for i, c in enumerate(cols):
        if c.get("align") == "right" and c["x0"] - 1 <= word["x1"] <= c["x1"] + 1:
            return i
        ov = min(word["x1"], c["x1"]) - max(word["x0"], c["x0"])
        if ov > score:
            best, score = i, ov
    return best


def crowded_pairs(words, cols) -> bool:
    """RUN T21 (P2): a line that is nothing but two or more `Label: figure`
    pairs, with more facts than the table has columns (`Gross to date: 58.00
    Tax to date: 22.00` under a table of a name and an amount). As a row of
    that table three facts stood in one cell; the line is label and value
    pairs, not a record."""
    ws = sorted(words, key=lambda w: w["x0"])
    colons = [i for i, w in enumerate(ws) if w["text"].endswith(":") and any(ch.isalpha() for ch in w["text"])]
    if len(colons) < 2 or 2 * len(colons) <= len(cols):
        return False
    # each label: words only; after its colon one figure, then the next label
    at = 0
    for i in colons:
        if any(is_numeric(w["text"]) for w in ws[at:i]) or i + 1 >= len(ws) or not is_amount(ws[i + 1]["text"]):
            return False
        at = i + 2
    return at == len(ws)


def header_labels(header_lines_words, cols, gut=None) -> list:
    """Each column's heading, the words over it joined in reading order (a
    heading printed on two lines reads top then bottom).

    RUN T21: with `gut` (the page's gutter), the words of ONE heading line
    closer than it are one phrase. When a phrase falls over two columns and
    the column holding its smaller piece also holds another phrase of the
    same line, that piece goes with the rest of its phrase: two phrases a
    gutter apart are two headings, and one heading is not cut in two to
    sit beside another (`TOTAL` | `FED TAXABLE GROSS` over right-aligned
    figures, `FED` left of the column edge). A phrase that is alone in each
    column it touches (two headings printed run together) stays split."""
    labels = [[] for _ in cols]
    if not cols:
        return []
    for ws in header_lines_words:
        hits = []
        for w in ws:
            cx = (w["x0"] + w["x1"]) / 2
            hit = next((i for i, c in enumerate(cols) if c.get("heading_span")
                        and c["heading_span"][0] <= cx <= c["heading_span"][1]), None)
            if hit is None:
                hit = column_of(dict(w, x1=w["x1"]), [dict(c, align="left") for c in cols])
            hits.append(hit)
        if gut is not None:
            hits = _keep_phrases(ws, hits, gut)
        for w, hit in zip(ws, hits):
            labels[hit].append(w["text"])
    return [" ".join(x) for x in labels]


def _keep_phrases(ws, hits, gut) -> list:
    """`header_labels`' phrase rule (see there): the column of each word."""
    order = sorted(range(len(ws)), key=lambda k: ws[k]["x0"])
    phrases, cur = [], []
    for k in order:
        if cur and ws[k]["x0"] - ws[cur[-1]]["x1"] > gut:
            phrases.append(cur)
            cur = []
        cur.append(k)
    if cur:
        phrases.append(cur)
    owner = {}                                # column -> phrases with a word in it
    for n, ph in enumerate(phrases):
        for k in ph:
            owner.setdefault(hits[k], set()).add(n)
    out = list(hits)
    for n, ph in enumerate(phrases):
        cols_of = {hits[k] for k in ph}
        if len(cols_of) < 2:
            continue
        width = {c: sum(ws[k]["x1"] - ws[k]["x0"] for k in ph if hits[k] == c) for c in cols_of}
        main = max(cols_of, key=lambda c: width[c])
        for c in cols_of - {main}:
            if abs(c - main) == 1 and owner.get(c, set()) - {n}:
                for k in ph:
                    if hits[k] == c:
                        out[k] = main
    return out


def repeated_groups(labels) -> int:
    """k when the heading sequence is one group printed k times side by side
    (`Number Date Amount Number Date Amount` -> 2), else 1."""
    keys = [loose_key(x) for x in labels]
    n = len(keys)
    for size in range(1, n // 2 + 1):
        if n % size:
            continue
        k = n // size
        if k >= 2 and all(keys[i] == keys[i % size] for i in range(n)) and all(keys[:size]):
            return k
    return 1


# ── the fallback plan ────────────────────────────────────────────────────────

def _region(rid, kind, lines, **kw):
    return {"id": rid, "kind": kind, "line_ids": [ln["id"] for ln in lines], **kw}


def _group_header(f, words) -> bool:
    """An identifier then a name, no date, no amount: `7711 RIVER GOODS`."""
    if f["date"] or f["n_amounts"] or len(words) < 2:
        return False
    first = words[0]["text"]
    rest = " ".join(w["text"] for w in words[1:])
    return bool(re.fullmatch(r"[A-Za-z]{0,3}\d[\w-]*", first)) and not re.search(r"\d", rest)


def proposal(page) -> dict:
    """Candidate rows, blocks and per-block candidate columns, plus the
    fallback's region guess for each block. The structure a model is asked
    to CONFIRM."""
    gut = gutter(page)
    feats = {ln["id"]: features(page, ln, gut) for ln in page["lines"]}
    side = side_split(page)
    out = {"page": page["page"], "gutter": round(gut, 2), "side_split": side,
           "rows": [{"line_id": ln["id"], "top": ln["top"], "baseline": ln["baseline"]}
                    for ln in page["lines"]],
           "blocks": []}
    for bi, blk in enumerate(blocks(page)):
        fs = [feats[ln["id"]] for ln in blk]
        entry = {"id": f"b{bi + 1}", "line_ids": [ln["id"] for ln in blk],
                 "top": blk[0]["top"], "bottom": blk[-1]["bottom"]}
        heads = [i for i, f in enumerate(fs) if is_header_line(f)
                 and sum(1 for g in fs[i + 1:i + 6] if is_row_line(g)) >= 2]
        data = [ln for ln, f in zip(blk, fs) if is_row_line(f)]
        if heads or (len(data) >= 3 and sum(1 for f in fs if len(f["segs"]) >= 2) >= 3):
            h = heads[0] if heads else None
            body = blk[h + 1:] if h is not None else blk
            dws = [_words_of(page, ln) for ln in body if is_row_line(feats[ln["id"]])]
            hws = _words_of(page, blk[h]) if h is not None else []
            entry["columns"] = columns_for(dws, hws, gut, word_gap(page))
            entry["header_line_ids"] = [blk[h]["id"]] if h is not None else []
        out["blocks"].append(entry)
    return out


#: RUN T23 R7: the rule below reads a page with a text layer too. A digital
#: page of fine print in two side-by-side columns joins both columns into one
#: line, so its lines split into label/value regions between the paragraph
#: notes and were copied cell by cell, while the scan of the same page left
#: them out. Paragraphs stay out of both downloads (owner rule); the test is
#: words and letters only, never where the page came from.
PROSE_BETWEEN_ANY_ORIGIN = False


#: Running prose has its small words (of, the, to, and) as about half its
#: words; a capitalised field row has one or two. A quarter is half the prose
#: share: a worksheet instruction (`C. Total of lines B`, 4 of 10) is still
#: running text, a field row (1 of 9) is not.
SENTENCE_LOWER_SHARE = 0.25


def _sentence_case(words) -> bool:
    """RUN T23 R7: a line of running text has the case shape of a sentence -
    at least `SENTENCE_LOWER_SHARE` of its words of letters start lowercase.
    A field row in capitalised words (`Name Of Place 123456 - Name Of Office`)
    is a label and its value, not a sentence, however many letters it holds."""
    alpha = [t for t in (str(w["text"]).strip(".,;:()") for w in words) if t.isalpha()]
    return bool(alpha) and sum(t[0].islower() for t in alpha) >= SENTENCE_LOWER_SHARE * len(alpha)


def _prose_between(page, regions) -> None:
    """RUN T18, a scanned page: a list of explanations (`Taxes: federal and
    state taxes withheld in ...`) between paragraphs is running text like them,
    not labels with values. Copied line by line it left crumbs behind (`Box
    8.`, the end of a sentence) with the sentence itself left out.
    RUN T23 R7 (`PROSE_BETWEEN_ANY_ORIGIN`): every page, not only scans."""
    by = {w["id"]: w for w in page["words"]}
    lines = {ln["id"]: [by[i] for i in ln.get("word_ids") or ln.get("words") or [] if i in by] for ln in page["lines"]}
    for k, r in enumerate(regions):
        near = [regions[j].get("kind") for j in (k - 1, k + 1) if 0 <= j < len(regions)]
        if r.get("kind") != "kv" or "note" not in near:
            continue
        ls = [lines.get(i) or [] for i in r.get("line_ids") or []]
        ws = [w for ln in ls for w in ln]
        if not ws or (not PROSE_BETWEEN_ANY_ORIGIN and any(w.get("origin") != "ocr" for w in ws)):
            continue
        prose = [ln for ln in ls if len(ln) >= 8 and sum(str(w["text"]).strip(".,;:()").isalpha() for w in ln) >= 0.7 * len(ln)
                 and (not PROSE_BETWEEN_ANY_ORIGIN or _sentence_case(ln))]
        rest = [ln for ln in ls if ln not in prose]
        if len(prose) * 2 >= len(ls) and all(len(ln) <= 5 for ln in rest) and not any(
                re.search(r"\d\.\d\d\b", str(w["text"])) for w in ws):
            r["kind"] = "note"


def fallback_plan(page, prev_table=None, known_furniture=None) -> dict:
    """A complete plan from geometry alone (3d). `prev_table` is the last
    table of the previous page, so a headless table continuing it keeps its
    columns and headings (headers printed only on page 1).

    `known_furniture` (RUN T6, R9): the ids of the lines repeated at the
    same place on >= 3 pages. When given, a page-number line is left out
    only when it is one of them; elsewhere it is printed text and kept."""
    gut = gutter(page)
    lines = page["lines"]
    feats = {ln["id"]: features(page, ln, gut) for ln in lines}
    if known_furniture is not None:
        for lid, f in feats.items():
            if f["furniture"] and lid not in known_furniture:
                f["furniture"] = False
    body_sizes = [ln["size"] for ln in lines if ln.get("size")]
    body = statistics.median(body_sizes) if body_sizes else 10.0
    side = side_split(page)
    width = float(page.get("width") or 612)
    regions, ignored = [], []
    rid = 0

    def nid():
        nonlocal rid
        rid += 1
        return f"r{rid}"

    # a fillable form: widget values next to the labels of their boxes,
    # each form on the page its own region (form_boxes).
    # T3 S7: also try the flat-form path when STRUCTURE_READ_FLAT_FORMS is on.
    import form_boxes as FB
    try:
        from app.config import settings as _s
        _flat = bool(getattr(_s, "STRUCTURE_READ_FLAT_FORMS", False))
    except Exception:
        _flat = False
    taken = set()
    # RUN T7b (stage 2): a flattened boxed form (tax forms) is read by
    # PageModel's drawn boxes and the fill-in print style (boxed_form); the
    # older size heuristic stays behind STRUCTURE_READ_FLAT_FORMS for pages
    # that do not qualify
    import boxed_form as BF
    if FB.has_widget_values(page):
        frs = FB.form_regions(page)
    else:
        import answer_lines as AL
        frs = BF.regions(page) or AL.regions(page) or (FB.form_regions(page, flat_form=True) if _flat else [])
    for fr in frs:
        regions.append({"id": nid(), "kind": "form", "line_ids": fr["line_ids"],
                        "fields": fr["fields"]})
        taken.update(fr["line_ids"])
    lines = [ln for ln in lines if ln["id"] not in taken]
    in_side = set()
    if side is not None:
        narrow_right = (width - side) < 0.35 * width
        for ln in lines:
            on_side = ln["x0"] >= side if narrow_right else ln["x1"] <= side
            if on_side:
                in_side.add(ln["id"])
    side_lines = [ln for ln in lines if ln["id"] in in_side]
    if side_lines:
        regions.append(_region(nid(), "side", side_lines))
    main = [ln for ln in lines if ln["id"] not in in_side]
    # RUN T21 (P1): a drawn table that holds text only has no figure to be
    # found by; its drawn heading row and the rows ruled under it say it
    import drawn_table as DT
    for head, rows in DT.text_tables(page, main):
        regions.append(_table_region(nid(), page, [head] + rows, [head["id"]], rows, feats))
        own = {ln["id"] for ln in [head] + rows}
        main = [ln for ln in main if ln["id"] not in own]
    sub = dict(page, lines=main)
    first_block = True
    for blk in blocks(sub):
        fs = [feats[ln["id"]] for ln in blk]
        mark_figure_heads(blk, fs)
        mark_grid_rows(blk, fs)
        i = 0
        # title: the page's first block, one line, large
        if first_block and len(blk) >= 1 and blk[0].get("size", 0) >= 1.3 * body \
                and len(fs[0]["segs"]) == 1 and not fs[0]["n_amounts"]:
            regions.append(_region(nid(), "title", [blk[0]]))
            i = 1
        first_block = False
        pending = []          # free lines waiting to become a kv region

        def flush():
            if pending:
                regions.append(_region(nid(), "kv", list(pending)))
                pending.clear()

        while i < len(blk):
            ln, f = blk[i], fs[i]
            if f["furniture"]:
                flush()
                ignored.append({"line_id": ln["id"], "reason": "page furniture"})
                i += 1
                continue
            if f["markup"]:
                flush()
                ignored.append({"line_id": ln["id"], "reason": MARKUP})
                i += 1
                continue
            pj = paragraph_run(blk, fs, i)
            if pj > i:
                flush()
                kind = "bullet text" if _BULLET.match(fs[i]["seg_texts"][0]) else \
                    "paragraph (instruction or explanation text)"
                regions.append(_region(nid(), "note", blk[i:pj], reason=kind))
                i = pj
                continue
            if f["prose"]:
                flush()
                j = i
                while j < len(blk) and (fs[j]["prose"] or (
                        j > i and not fs[j]["digits"] and not fs[j]["pair"]
                        and not fs[j]["widget"] and len(fs[j]["segs"]) == 1)):
                    j += 1
                regions.append(_region(nid(), "note", blk[i:j]))
                i = j
                continue
            starts = starts_table(sub, blk, fs, i, gut)
            headless = (prev_table is not None and not regions_has_table(regions)
                        and is_row_line(f) and len(f["segs"]) >= 2 and sum(
                            1 for g in fs[i:i + 4] if is_row_line(g)) >= 2
                        and not label_figure_line(f))
            # RUN T21 (P1): the rows under a section bar of a table whose
            # columns the page draws are that table's rows
            ruled = None
            if not starts and is_row_line(f):
                import drawn_table as DT
                ruled = DT.goes_on(page, regions, [x for x, g in zip(blk[i:], fs[i:]) if is_row_line(g)][:6])
                headless = headless or ruled is not None
            if starts or headless:
                import drawn_table as DT
                # RUN T21: a line over a heading row the page draws, itself in
                # no cell of it (a bar's title with its remark), is a line of
                # its own: cut at the columns it became headings like `to see`
                if starts:
                    free = DT.free_over_heading(page, [blk[m] for m in [i] + stacked_heads(blk, fs, i)],
                                                [x for x, g in zip(blk[i + 1:], fs[i + 1:]) if is_row_line(g)][:8])
                    if free:
                        pending += blk[i:i + free]
                        i += free
                        ln, f = blk[i], fs[i]
                # RUN T21: a group heading drawn over this heading row is the
                # table's, not a free line before it
                tier = DT.heading_tier(page, ln, pending) if starts and pending and DT.drawn_columns(
                    page, ln, [x for x, g in zip(blk[i + 1:], fs[i + 1:]) if is_row_line(g)][:8]) else []
                del pending[len(pending) - len(tier):]
                flush()
                j = i + 1 if starts else i
                # stacked heading lines directly under the first
                head_ids = [ln["id"]] if starts else []
                if starts:
                    more = stacked_heads(blk, fs, i)
                    head_ids += [blk[m]["id"] for m in more]
                    j += len(more)
                k = j
                edges, skipped = [], []
                # the heading's own columns, to tell a row from a line laid
                # across the table
                hcent = [(min(w["x0"] for w in sg), max(w["x1"] for w in sg))
                         for h in head_ids for sg in segments(sub, next(
                             x for x in blk if x["id"] == h), gut)]
                while k < len(blk):
                    g = fs[k]
                    # T5 item 3: a group line (an identifier then a name) with a
                    # record directly under it is the table's, however many
                    # words the name has; it is never prose ending the table
                    group_line = g["prose"] and _group_header(g, _words_of(page, blk[k])) \
                            and k + 1 < len(blk) and is_row_line(fs[k + 1])
                    if (g["prose"] and not group_line) or g["furniture"]:
                        break
                    if g["markup"]:
                        skipped.append(blk[k]["id"])
                        k += 1
                        continue
                    if k > j and starts_table(sub, blk, fs, k, gut):
                        break                      # the next table's heading
                    nxt = next((m for m in range(k + 1, min(k + 3, len(blk)))
                                if not fs[m]["markup"]), None)
                    close = k > j and blk[k]["baseline"] - blk[k - 1]["baseline"] <= \
                        1.5 * (blk[k].get("size") or body)
                    if k > j and not is_row_line(g) and not close and nxt is not None \
                            and starts_table(sub, blk, fs, nxt, gut):
                        break                      # the next table's title
                    if k > j and is_row_line(g) and across(g, hcent) and not (
                            starts and _same_ruled_table(page, ln, blk[k])):
                        break                      # a summary laid across the table
                    if k > j and not is_row_line(g) and not close and                             (nxt is None or not is_row_line(fs[nxt]) or across(fs[nxt], hcent)):
                        break                      # a footnote after the rows
                    if k > j and is_row_line(g) and not close and edges \
                            and _note_under_rows(page, blk, j, k, edges):
                        break                      # a note in other type under the rows
                    if k > j and g["choice"]:
                        # RUN T21: a form's options printed under a table are
                        # not its records. They may also stand BESIDE it (a
                        # panel at its left): it goes on when its next own line
                        # is a record, or the wrapped line of its last one
                        m = next((q for q in range(k, len(blk)) if not fs[q]["choice"]), None)
                        own = next((q for q in range(k - 1, j - 1, -1) if not fs[q]["choice"]), None)
                        if m is None or not (is_row_line(fs[m]) or own is not None and (
                                blk[m]["baseline"] - blk[own]["baseline"]
                                <= 1.5 * (blk[m].get("size") or body))):
                            break
                    ws_k = _words_of(page, blk[k])
                    if g["pair"] and not is_row_line(g) and not aligned_with(ws_k, edges):
                        break
                    edges += [w["x1"] for w in ws_k if is_numeric(w["text"])]
                    k += 1
                ignored += [{"line_id": lid, "reason": MARKUP} for lid in skipped]
                keep = tier + [x for x in blk[i:k] if x["id"] not in skipped]
                head_ids = [x["id"] for x in tier] + head_ids
                tlines = [x for x in blk[j:k] if x["id"] not in skipped]
                above = (ruled or prev_table) if headless else None
                reg = _table_region(nid(), page, keep, head_ids, tlines, feats, above)
                # RUN T21 (P2): closing lines of label and figure pairs that do
                # not fit the table's columns are lines of their own
                cut = 0
                while cut + 1 < len(tlines) and crowded_pairs(
                        _words_of(page, tlines[-1 - cut]), reg.get("columns") or []):
                    cut += 1
                if cut:
                    k = blk.index(tlines[-cut])
                    later = {x["id"] for x in blk[k:]}     # they are read again
                    ignored[:] = [x for x in ignored if x["line_id"] not in later]
                    reg = _table_region(reg["id"], page, keep[:-cut], head_ids, tlines[:-cut], feats, above)
                regions.append(reg)
                prev_table = regions[-1]
                i = k
                continue
            if f["continued"] and not f["n_amounts"]:
                flush()
                ignored.append({"line_id": ln["id"], "reason": "continued marker"})
                i += 1
                continue
            pending.append(ln)
            i += 1
        flush()
    # RUN T8 (stage 2): a block of label/value lines that is a fill-in
    # worksheet (instructions with blanks to write on: `Total of lines B
    # $ ______`) holds no printed value - it is left out, said
    by_id = {ln["id"]: ln for ln in page["lines"]}
    for r in regions:
        if r["kind"] != "kv":
            continue
        lns = [by_id[i] for i in r["line_ids"] if i in by_id]
        n = fill_in_lines(lns)
        if n >= FILL_IN_MIN_LINES and n >= FILL_IN_SHARE * len(lns):
            r["kind"], r["reason"] = "note", FILL_IN_REASON
    _prose_between(page, regions)
    return {"version": 1, "page": page["page"], "source": "fallback",
            "regions": regions, "ignored": ignored, "contradictions": []}


_BULLET = re.compile(r"^\s*(?:[\u2022\u25aa\u25cf\u25e6\u2023\u2043*]|\(?\d{1,2}[.)])\s+\S")


def _plain(f) -> bool:
    """A line of running text: one segment, no date, no amount, no label
    pair, no widget, and at least half its words (after a bullet or list
    marker) starting lowercase - the shape of a sentence. A capitalised
    line item (`(5) ROTARY PUMP SPEC 20240G`) or a row of form box labels
    (`15 State Employer ID no. 16 State wages`) is not running text."""
    if not (len(f["segs"]) == 1 and not f["date"] and not f["n_amounts"] and not f["pair"]
            and not f["widget"]):
        return False
    toks = f["seg_texts"][0].split()
    if toks and _BULLET.match(f["seg_texts"][0]):
        toks = toks[1:]
    words = [t for t in toks if t[:1].isalpha()]
    return bool(words) and sum(1 for t in words if t[0].islower()) * 2 >= len(toks)


def _sentence_colon(text) -> bool:
    """RUN T13 (F6b): every `word:` in the text is a colon INSIDE a sentence -
    four or more words before it on the line, at least two of the four
    nearest starting lowercase (`detailed in two boxes:`, `circled in orange.
    NOTE:`). A field label (`Pay Begin Date:`, `Employee ID:`) is short or
    capitalised. A figure within three words after a colon makes it a label
    with its value."""
    toks = text.split()
    hits = [k for k, t in enumerate(toks) if re.search(r"\S:$", t) or re.search(r"\S:\S", t)]
    if not hits:
        return True
    for k in hits:
        before = toks[max(0, k - 3):k + 1]
        if k < 3 or sum(1 for t in before if t[:1].islower()) < 2:
            return False
        # a figure right after the colon is the label's VALUE (`paid for
        # water service this month: 2.250¢ per gallon`, `envelope to:
        # Northwind Utilities, 12 Harbor Way`): a field, never paragraph text
        after = " ".join([toks[k].split(":", 1)[1]] + toks[k + 1:k + 4])
        if re.search(r"\d", after):
            return False
    return True


def _sentence_line(f, figures=False, share=0.4) -> bool:
    """RUN T13 (F6b): a line of running text that `_plain` refuses only for
    what a sentence can hold: a colon inside it (`detailed in two boxes:
    Before-Tax Deductions`), capitalised terms and signs between its words
    (`stub: Total Gross – Total Taxes = Net Pay.`) or, with `figures`, a
    figure (`balance to $0.00`). One piece, no widget, six or more words,
    at least `share` of its words starting lowercase (40%; a third for a
    line continuing a paragraph), every colon a sentence colon. Without
    `figures` no date and no amount."""
    if len(f["segs"]) != 1 or f["widget"]:
        return False
    if all(w.get("bold") for w in f["segs"][0]):
        return False                     # a bold line is a heading, not running text
    if not figures and (f["date"] or f["n_amounts"]):
        return False
    text = f["seg_texts"][0]
    words = [t for t in text.split() if t[:1].isalpha()]
    if len(words) < 6:
        return False
    if sum(1 for t in words if t[0].islower()) < share * len(words) - 1e-9:
        return False
    return _sentence_colon(text)


def paragraph_run(blk, fs, i) -> int:
    """End index of a paragraph or bullet item starting at line i, or i.

    A paragraph: two or more plain lines, starting at one left edge (the
    first may be indented), set one line under another, 8+ words in all,
    ending a sentence. A bullet item: a plain line opening with a bullet
    or `1.` / `(2)`, 4+ words, with its plain continuation lines. Text
    carrying a date or an amount is never here: a figure in a sentence may
    belong to a table, and a lost figure is invisible."""
    if not (_plain(fs[i]) or _sentence_line(fs[i])):
        return i
    bullet = bool(_BULLET.match(fs[i]["seg_texts"][0]))
    j, x0 = i + 1, None
    while j < len(blk) and not _BULLET.match(fs[j]["seg_texts"][0]) and (
            _plain(fs[j]) or _sentence_line(fs[j], share=1 / 3) or (
                # RUN T13 (F6b): a sentence carrying a figure (`will always
                # balance to $0.00 (earnings for`) continues the paragraph
                # only BETWEEN two of its lines, at its left edge
                j + 1 < len(blk) and _sentence_line(fs[j], figures=True, share=1 / 3)
                and (_plain(fs[j + 1]) or _sentence_line(fs[j + 1], share=1 / 3))
                and abs(blk[j + 1]["x0"] - blk[j]["x0"]) <= 4.0
                and blk[j + 1]["baseline"] - blk[j]["baseline"]
                <= 1.8 * (blk[j + 1].get("size") or 10))):
        size = blk[j].get("size") or 10
        if blk[j]["baseline"] - blk[j - 1]["baseline"] > 1.8 * size:
            break
        x0 = blk[j]["x0"] if x0 is None else x0
        if abs(blk[j]["x0"] - x0) > 4.0:
            break
        j += 1
    words = sum(fs[k]["nwords"] for k in range(i, j))
    text = " ".join(blk[k]["text"] for k in range(i, j)).rstrip()
    if bullet and words >= 4:
        return j
    if j - i >= 2 and words >= 8 and text.endswith((".", "?", "!")) and \
            sum(1 for ch in text if ch.islower()) > sum(1 for ch in text if ch.isupper()):
        return j
    return i


def regions_has_table(regions) -> bool:
    return any(r["kind"] == "table" for r in regions)


def _table_region(rid, page, all_lines, head_ids, data_lines, feats, prev=None):
    import drawn_table as DT
    by = {ln["id"]: ln for ln in page["lines"]}
    heads = [by[i] for i in head_ids]
    # a `Label: value` line inside a table (a group's `Date: ...` line) is no
    # row of its columns: it never cuts or shapes them
    row_lines = [ln for ln in data_lines if is_row_line(feats[ln["id"]])
                 and not feats[ln["id"]]["pair"]] or         [ln for ln in data_lines if is_row_line(feats[ln["id"]])]
    if not row_lines and heads and DT.drawn_columns(page, heads[-1], data_lines):
        row_lines = list(data_lines)         # RUN T21: rows of text, ruled like the heading
    dws = [_words_of(page, ln) for ln in row_lines]
    hws = [w for h in heads for w in _words_of(page, h)]
    geo = columns_for(dws, hws, gutter(page), word_gap(page))
    cols = geo["columns"]
    drawn = DT.drawn_columns(page, heads[-1], row_lines) if heads else []
    if drawn:
        cols = DT.table_columns(page, drawn, dws, hws, data_lines) or cols
    if not cols and heads:
        # no row line gave a column (the rows carry no date/amount the
        # detector counts): the heading's own segments are the columns
        segs = segments(page, heads[0])
        cols = [{"x0": round(min(w["x0"] for w in sg) - 1, 1),
                 "x1": round(max(w["x1"] for w in sg) + 1, 1),
                 "align": "left", "numeric": False} for sg in segs]
        for a, b in zip(cols, cols[1:]):
            mid = round((a["x1"] + b["x0"]) / 2, 1)
            a["x1"], b["x0"] = mid, mid
    spans = []
    if prev is not None and not heads:
        # headers printed only on an earlier page: its headings, and its
        # columns placed where THIS page prints them. When this page shows
        # as many columns as the earlier table they correspond in order
        # (a page whose columns are shifted); otherwise the earlier columns
        # are moved by the shift of the first column's left edge.
        pcols = [dict(c) for c in prev["columns"]]
        labels = list(prev.get("labels") or [""] * len(pcols))
        if any(c.get("drawn") for c in pcols) and DT.goes_on(page, [prev], row_lines) is not None:
            cols = pcols                     # RUN T21: the page rules both at the same places
            DT.mark_over(page, [(c["x0"], c["x1"]) for c in cols if c.get("drawn")], data_lines)
        elif len(cols) == len(pcols):
            cols = [dict(c, align=p.get("align", c.get("align"))) for c, p in zip(cols, pcols)]
        else:
            first = min((w["x0"] for ws in dws for w in ws), default=pcols[0]["x0"])
            pfirst = pcols[0]["x0"]
            shift = first - pfirst - 1 if pcols else 0.0
            cols = [dict(c, x0=c["x0"] + shift, x1=c["x1"] + shift) for c in pcols]
        cont = True
    else:
        spans, span_ids = spanning_heads(page, heads, cols, dws)
        gaps = gap_heads(page, heads, dws, span_ids)
        if gaps:
            # RUN T21: a group heading printed over the GAP between two
            # headings makes no column of its own; read the spans again on
            # the columns that are left
            cols = _drop_word_columns(cols, [sg for sg, _ in gaps], heads, dws, page)
            spans, span_ids = spanning_heads(page, heads, cols, dws)
            for sg, (left, right) in gaps:
                cen = [(left["x0"] + left["x1"]) / 2, (right["x0"] + right["x1"]) / 2]
                span = [i for i, c in enumerate(cols)
                        if any(c["x0"] <= x <= c["x1"] for x in cen)]
                if len(span) >= 2:
                    spans.append({"text": " ".join(w["text"] for w in sg),
                                  "word_ids": [w["id"] for w in sg],
                                  "cols": [span[0], span[-1]]})
                    span_ids.update(w["id"] for w in sg)
        hwords = [[w for w in _words_of(page, h) if w["id"] not in span_ids] for h in heads]
        gut_ = gutter(page)
        labels = header_labels(hwords[:1], cols, gut_)
        for hw_ in hwords[1:]:
            sub = header_labels([hw_], cols, gut_)
            labels = [a if not b else (f"{a} {b}".strip()) for a, b in zip(labels, sub)]
        cont = False
    groups = repeated_groups(labels) if labels else 1
    group_ids = [ln["id"] for ln in data_lines
                 if _group_header(feats[ln["id"]], _words_of(page, ln))
                 # RUN T21: a row ruled into the table's own drawn columns is
                 # a record whose amounts are empty, not the name of a group
                 and not DT.ruled_like(page, cols, ln)]
    out = {"id": rid, "kind": "table",
           "line_ids": [ln["id"] for ln in all_lines],
           "header_line_ids": head_ids,
            "columns": cols, "labels": labels, "boundaries": geo["boundaries"],
           "column_groups": groups, "stacked_header": len(heads) > 1,
           "group_header_line_ids": group_ids, "continued": cont}
    if not cont and spans:
        out["spanning_heads"] = spans
    return out


def spanning_heads(page, heads, cols, data_words=()):
    """([{"text", "word_ids", "cols": [first, last]}], word ids) for heading
    segments that sit over TWO OR MORE of the bottom heading line's headings
    (`Refunds` over `Items | Amount`, `Total Gross Sales` over `Items |
    Amount`): a group heading, written as its own header row over the
    columns it spans - never cut into pieces and glued to each column's
    label. It must reach over 2+ bottom headings AND have a word over none
    of them; a run of headings each over its own bottom heading
    (`Employee Employee Employer` over `Current YTD Current`) is per-column."""
    out, ids = [], set()
    if len(heads) < 2 or len(cols) < 3:
        return out, ids
    g = gutter(page) / 2
    bottom = [(min(w["x0"] for w in sg), max(w["x1"] for w in sg))
              for sg in segments(page, heads[-1])]
    for h in heads[:-1]:
        for sg in segments(page, h):
            a, b = min(w["x0"] for w in sg), max(w["x1"] for w in sg)
            under = [k for k, (x0, x1) in enumerate(bottom) if x0 < b + g and a - g < x1]
            loose = any(not any(x0 - 1 <= (w["x0"] + w["x1"]) / 2 <= x1 + 1 for x0, x1 in bottom)
                        for w in sg)
            if len(under) < 2 or not loose or len(sg) > 6:
                continue
            lo, hi = bottom[under[0]][0], bottom[under[-1]][1]
            span = [i for i, c in enumerate(cols) if c["x0"] < hi and lo < c["x1"]]
            if len(span) >= 2:
                out.append({"text": " ".join(w["text"] for w in sg),
                            "word_ids": [w["id"] for w in sg], "cols": [span[0], span[-1]]})
                ids.update(w["id"] for w in sg)
    if len(out) and len(ids) >= sum(len(_words_of(page, h)) for h in heads):
        return [], set()                 # every heading would be a group: none is
    return out, ids


def gap_heads(page, heads, data_words=(), taken=()):
    """[(segment, (left word, right word))] for heading segments of an UPPER
    line of a stacked heading that stand over the GAP between two headings
    of the bottom line, overlap none of them, and have no row's word under
    them (`YTD` over the gap of `Hours | Earnings`). Such a segment is a
    group heading over the two bottom heading WORDS either side of the gap
    (a bottom segment may run two headings together, so the words, not the
    segments, are its ends). A heading printed only on the upper line over
    a column of values (top-aligned headings) has row words under it and
    stays a column of its own."""
    if len(heads) < 2:
        return []
    bsegs = sorted(segments(page, heads[-1]), key=lambda sg: min(w["x0"] for w in sg))
    bottom = [(min(w["x0"] for w in sg), max(w["x1"] for w in sg)) for sg in bsegs]
    data = [(w["x0"], w["x1"]) for ws in data_words or () for w in ws]
    taken = set(taken)
    bwords = [w for sg in bsegs for w in sg]
    found = []
    for h in heads[:-1]:
        for sg in segments(page, h):
            if any(w["id"] in taken for w in sg) or len(sg) > 3:
                continue
            a, b = min(w["x0"] for w in sg), max(w["x1"] for w in sg)
            if any(x0 < b and a < x1 for x0, x1 in bottom):
                continue                       # over a heading: per column
            top, bot = min(w["top"] for w in sg), max(w["bottom"] for w in sg)
            if any(w["top"] < bot and top < w["bottom"] for w in bwords):
                # its height overlaps the bottom headings': the same printed
                # line, split by a word set a little higher - not above them
                continue
            k = next((i for i in range(len(bottom) - 1)
                      if bottom[i][1] <= a and b <= bottom[i + 1][0]), None)
            if k is None or any(x0 < b and a < x1 for x0, x1 in data):
                continue                       # rows under it: a column of its own
            left = max(bsegs[k], key=lambda w: w["x1"])
            right = min(bsegs[k + 1], key=lambda w: w["x0"])
            own = [w for w in _words_of(page, h) if w not in sg]
            if any(w["x0"] < e["x1"] and e["x0"] < w["x1"] for e in (left, right) for w in own):
                # a word either side is the second line of a heading printed
                # on the segment's own line (`Document` over `Type`): the
                # segment is a heading among headings, not a group over them
                continue
            found.append((sg, (left, right), k, a, b))
    # a group heading stands over its gap alone: a gap with two upper
    # segments SIDE BY SIDE (no overlap across) holds headings of columns of
    # its own that the bottom line does not show, so none of them is a group
    side = {k for _, _, k, a, b in found
            if any(k2 == k and (b2 <= a or b <= a2) for _, _, k2, a2, b2 in found)}
    return [(sg, ends) for sg, ends, k, _, _ in found if k not in side]


def _drop_word_columns(cols, segs, heads, data_words, page):
    """The columns with a gap heading's centre in them that hold no row's
    word and no bottom heading (the heading word alone made them) go; the
    width goes to the neighbours, half each. The first and last column stay."""
    cols = [dict(c) for c in cols]
    marks = [((w["x0"] + w["x1"]) / 2) for ws in data_words or () for w in ws]
    marks += [(w["x0"] + w["x1"]) / 2 for w in _words_of(page, heads[-1])]
    for sg in segs:
        mid = (min(w["x0"] for w in sg) + max(w["x1"] for w in sg)) / 2
        for i, c in enumerate(cols):
            if c["x0"] <= mid <= c["x1"]:
                if 0 < i < len(cols) - 1 and not c.get("drawn") and not any(c["x0"] <= m <= c["x1"] for m in marks):
                    m = round((c["x0"] + c["x1"]) / 2, 1)
                    cols[i - 1]["x1"], cols[i + 1]["x0"] = m, m
                    del cols[i]
                break
    return cols
