"""RUN T20: the invariants of a layout download (true to the page), measured from the page.

`measure(pages, wb, names=())` -> {"I1": {"breaches": n, "examples": [...], ...}, ...}

`pages`: the perception pages of the source document(s) (perception.read_document,
OCR'd where the page has no text layer): per page `words` with x0/x1/top/bottom,
size, bold, origin, and `removed` (words the reader set aside, with reasons).
`wb`: an openpyxl workbook (Organized, As Printed or Download Excel) loaded
with styles. `names`: the source file names (a header strip naming the file
is not an invented word).

Nothing here knows a document type, a form, a company or a label word. Every
rule is a property of any page: geometry (edges, overlaps, gaps), font flags,
character classes, repetition and arithmetic. The one fixed word list is
SYSTEM_WORDS (words the writers themselves print); it is never extended from a
test file.

Invariants (see docs/RUN_T20_PROMPT.md, phase 0):
  I1 coverage, I2 display equals print, I3 no invented words, I4 column budget,
  I5 same line same row, I6 style, I7 no junk, I8 flag sanity, I9 no silent page,
  I10 no furniture as value, I11 no number in a merged cell, I12 alignment,
  I13 indent base, I14 one line stays one line, I15 types, I16 widths,
  I17 cross-download agreement (`cross`), I18 column ceiling, I19 printed value present,
  I30 figure edge (RUN T22 D4: figures of one block-column share one right edge).
  I31 figure colour (RUN T22 D5: a figure printed in one colour keeps it, filled rows too).
"""
from __future__ import annotations

import datetime as _dt
import bisect
import re
import statistics
import unicodedata
from collections import Counter, defaultdict

import letter_spacing
import overset
import tall_fields

try:                                    # imported as a module of the `engine` package
    from . import printed_rows as _rows
except ImportError:                     # or bare, with backend/engine on sys.path
    import printed_rows as _rows

#: I20 (no-loss) compares two builds and lives in `no_loss`, not here.
INVARIANTS = tuple(f"I{i}" for i in range(1, 20)) + ("I21", "I22", "I23", "I24", "I25", "I26", "I27", "I28", "I30", "I31")

#: RUN T21 I22: a separator a writer puts between two facts in one cell
JOIN_SEP = re.compile(r"\s[|•·]\s")

#: words the writers print themselves (sheet furniture, never page text).
#: One short fixed list, in one place; never extended from a test file.
SYSTEM_WORDS = frozenset({
    "page", "pages", "of", "document", "documents", "sheet", "row", "rows", "column",
    "continued", "see", "layout", "check", "legend", "file", "pdf", "jpg", "jpeg", "png",
    "tif", "tiff", "not", "read", "unread", "value", "values", "review", "needs", "need",
})
#: sheets the writers add that are not a page copy
SYSTEM_SHEETS = frozenset({"Layout check", "Legend", "Categories", "Anomalies", "Charts", "Provenance"})

_CUR = "$€£¥₹"
AMOUNT = re.compile(
    r"^[(\-−+]?\s?[" + _CUR + r"]?\s?[(\-−]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?\)?\s?[\-−]?%?\)?$")
DATE = re.compile(r"^(?:\d{1,2}[/.\-]\d{1,2}[/.\-]\d{2,4}|\d{4}[/.\-]\d{1,2}[/.\-]\d{1,2}|\d{1,2}/\d{1,2})$")
#: a date written with a month word: letters, a day and a four-digit year in either order (a shape)
DATE_WORDS = re.compile(r"^(?:[^\W\d_]{3,9}\.?\s+\d{1,2},?\s+\d{4}|\d{1,2}[\s\-][^\W\d_]{3,9}\.?[\s\-,]+\d{4})$")
LETTER_SPACED = re.compile(r"(?:^|\s)(?:[^\W\d_]\s){3,}[^\W\d_](?:\s|$)")
#: a day and a month with no year (`03/16`): text by the owner's decision (T21), never a date cell
YEARLESS = re.compile(r"^\d{1,2}/\d{1,2}$")
IDENT = re.compile(r"^\d+$")
DASH = re.compile(r"^[\-−–—]$")
_LETTERS = re.compile(r"[^\W\d_]{2,}", re.UNICODE)


# ---------------------------------------------------------------- tokens
def norm(s) -> str:
    return re.sub(r"\s+", "", str(s or "")).casefold()


def _printed_empty(head_cells, next_cells, all_lines) -> bool:
    """RUN T21 P4 (checker correction, I19): the PAGE prints no rows under these
    headings - a blank form, an empty table. True when the headings' own printed
    line is found (one line holds every heading cell) and the sheet's next row is
    the next thing printed below it: the first line below that holds every cell
    of that row, with no line between them inside the headings' x span (or, when
    the sheet's next row is empty, nothing printed below in the span at all).
    Anything else - rows printed and not in the sheet, a heading word one row
    low - stays reported. No page words: never."""
    texts = [norm(c.value) for c in head_cells if norm(c.value)]
    if not texts or not all_lines:
        return False
    hits = [(pg, ln) for pg, ln in all_lines if all(t in ln["compact"] for t in texts)]
    if len(hits) != 1:
        return False
    pg, hl = hits[0]
    x0 = min(float(w["x0"]) for w in hl["words"])
    x1 = max(float(w["x1"]) for w in hl["words"])
    below = [ln for p2, ln in all_lines if p2 == pg and ln["top"] >= hl["bottom"] - 0.5 and ln is not hl]
    in_span = [ln for ln in below
               if any(float(w["x1"]) > x0 and float(w["x0"]) < x1 for w in ln["words"])]
    nxt = [norm(c.value) for c in next_cells if norm(c.value)]
    if not nxt:
        return not in_span
    if len("".join(nxt)) < 3:
        return False
    holds = [ln for ln in below if all(t in ln["compact"] for t in nxt)]
    if not holds:
        return False
    nb = min(holds, key=lambda ln: ln["top"])
    return not any(ln["top"] < nb["top"] for ln in in_span if ln is not nb)


def _spelling_run(words, t: str) -> list:
    """The shortest run of consecutive WORDS whose joined text contains the
    compact text T (I6: the words a cell was read from). Empty if none."""
    texts = [norm(w["text"]) for w in words]
    best = None
    for i in range(len(words)):
        acc = ""
        for j in range(i, len(words)):
            acc += texts[j]
            if t in acc:
                if best is None or j - i < best[1] - best[0]:
                    best = (i, j)
                break
    return list(words[best[0]:best[1] + 1]) if best else []


def _printed_styles(pages, text: str, cache: dict) -> set:
    """RUN T20 P4 (attempt 2): the styles (bold, size rounded) of EVERY place
    the words of TEXT are printed one after another on one line of a page,
    found from the words themselves (not from the checker's line grouping,
    which can join two regions side by side). Empty when the text is not
    printed word for word."""
    toks = [norm(t) for t in str(text).split()]
    if not toks or not all(toks):
        return set()
    idx = cache.get("idx")
    if idx is None:
        idx = cache["idx"] = []
        for p in pages:
            d = defaultdict(list)
            for w in p.get("words") or []:
                if str(w.get("text") or "").strip():
                    d[norm(w["text"])].append(w)
            idx.append(d)
    styles = set()
    for d in idx:
        for w0 in d.get(toks[0], []):
            run, ok = [w0], True
            for tk in toks[1:]:
                prev = run[-1]
                h = max(float(prev["bottom"]) - float(prev["top"]), 1.0)
                nxt = [w for w in d.get(tk, [])
                       if float(w["x0"]) >= float(prev["x1"]) - 1
                       and float(w["x0"]) - float(prev["x1"]) < 3 * h
                       and min(float(w["bottom"]), float(prev["bottom"]))
                       - max(float(w["top"]), float(prev["top"])) > 0.3 * h]
                if not nxt:
                    ok = False
                    break
                run.append(min(nxt, key=lambda w: float(w["x0"])))
            if not ok:
                continue
            known = [w for w in run if w.get("origin") == "text" and not w.get("style_unknown")]
            if not known:
                continue
            b = sum(1 for w in known if w.get("bold")) * 2 > len(known)
            s = statistics.median(float(w.get("size") or 0) for w in known)
            styles.add((b, round(s * 4) / 4))
    return styles


def _styles_differ(styles: set) -> bool:
    """Two printings of one text in different bold or size (> 25 %)."""
    st = sorted(styles, key=lambda x: x[1])
    if len({b for b, _s in st}) > 1:
        return True
    return bool(st) and st[0][1] > 0 and st[-1][1] - st[0][1] > 0.25 * st[0][1]


def is_amount_text(t: str) -> bool:
    """A token that reads as a quantity: digits with a decimal part, a
    thousands separator, a sign, brackets, a currency or a percent."""
    t = str(t or "").strip()
    if not t or not AMOUNT.match(t) or not re.search(r"\d", t):
        return False
    return bool(re.search(r"[.,()" + _CUR + r"%\-−+]", t))


def is_quantity_or_date_text(t: str) -> bool:
    t = str(t or "").strip()
    if not t or IDENT.match(t) or DASH.match(t):
        return False
    return is_amount_text(t) or bool(DATE.match(t)) or bool(DATE_WORDS.match(t))


def amount_value(t: str):
    """The number a printed amount token means, or None."""
    t = str(t or "").strip()
    if not is_amount_text(t) and not IDENT.match(t):
        return None
    neg = t.startswith(("(", "-", "−")) or t.endswith((")", "-", "−")) and not t.endswith("%)")
    pct = "%" in t
    d = re.sub(r"[^\d.]", "", t)
    try:
        v = float(d)
    except ValueError:
        return None
    v = -v if neg else v
    return v / 100.0 if pct else v


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _date(v):
    return isinstance(v, (_dt.date, _dt.datetime))


def key(v) -> float:
    return round(abs(float(v)), 2)


# ---------------------------------------------------------------- the page
def char_width(words) -> float:
    ws = [(w["x1"] - w["x0"]) / max(1, len(str(w["text"]))) for w in words
          if str(w.get("text") or "").strip() and w["x1"] > w["x0"]]
    return statistics.median(ws) if ws else 5.0


C29_INSIDE_EXTENT = True
C29_ONE_WORD_SPAN = True
C31_CORE_LEVEL = False   # run 108: measured, new reports not yet classified
C30_WRAPPED_LEAD = True


def page_lines(words, bounded=False):
    """Printed lines by VERTICAL OVERLAP: a word joins a line when it overlaps
    the line's extent by half of the smaller height, or its centre lies inside.

    RUN T21 P1 (checker correction C2): a line's extent no longer grows
    without bound. (a) A word more than twice the page's median word height
    (a drawn `[ ]` box, rotated or picture text) joins the line holding its
    centre WITHOUT widening it, or stands alone; (b) a word joins a line only
    if the line stays within twice its words' median height. Before, one tall
    box bridged three printed rows and a skewed picture chained 116 words
    over 900 pt into one "line", so cells of different printed rows looked
    like one line printed on several sheet rows (false I5).
    Only with `bounded` (the I5 measurement): the job's own self-check reads
    the old grouping, so the downloads cannot change through the checker."""
    hs = [w["bottom"] - w["top"] for w in words if w["bottom"] > w["top"]]
    page_h = statistics.median(hs) if (hs and bounded) else 0.0
    tall = (lambda w: page_h > 0 and w["bottom"] - w["top"] > 2 * page_h)
    lines = []
    for w in sorted((w for w in words if not tall(w)), key=lambda w: (w["top"], w["x0"])):
        h = max(0.1, w["bottom"] - w["top"])
        mid = (w["top"] + w["bottom"]) / 2
        for ln in lines:
            ov = min(ln["bottom"], w["bottom"]) - max(ln["top"], w["top"])
            lh = max(0.1, ln["bottom"] - ln["top"])
            if ov >= 0.5 * min(h, lh) or ln["top"] <= mid <= ln["bottom"]:
                top, bot = min(ln["top"], w["top"]), max(ln["bottom"], w["bottom"])
                # RUN T21 7B (checker correction C29): a word lying wholly
                # inside the line's extent cannot stretch it, so the bound
                # never refuses it (a small word level with a large title
                # glyph was left alone on a line of its own when the extent
                # was exactly twice the median height).
                # RUN T21 7B (run 108, C29 narrowed, switch C29_ONE_WORD_SPAN):
                # only when that extent is ONE word's own span, so the word is
                # wholly level with it. An extent chained by several words can
                # already cover two printed rows (a tall OCR box on the next
                # line), and a word inside it is not level with the line.
                inside = C29_INSIDE_EXTENT and top == ln["top"] and bot == ln["bottom"] and (
                    not C29_ONE_WORD_SPAN or any(
                        o["top"] == top and o["bottom"] == bot for o in ln["words"]))
                if bounded and not inside and bot - top > 2 * max(ln["h"], h):
                    continue                 # would stretch over another printed row
                # RUN T21 7B (run 108, checker correction C31): a word is
                # level with a line only when its middle lies inside the
                # line's CORE (median top to median bottom of its words) or
                # the core's middle lies inside the word. The extent alone
                # let a word half a row lower join the line above (`Federal`
                # left the `4 ... income tax` it is printed with).
                if bounded and C31_CORE_LEVEL and not inside:
                    ct = statistics.median(o["top"] for o in ln["words"])
                    cb = statistics.median(o["bottom"] for o in ln["words"])
                    if not (ct <= mid <= cb or w["top"] <= (ct + cb) / 2 <= w["bottom"]):
                        continue
                ln["words"].append(w)
                ln["top"], ln["bottom"] = top, bot
                ln["hs"].append(h)
                ln["h"] = statistics.median(ln["hs"])
                break
        else:
            lines.append({"top": w["top"], "bottom": w["bottom"], "words": [w], "hs": [h], "h": h})
    for w in (w for w in words if tall(w)):
        mid = (w["top"] + w["bottom"]) / 2
        home = [ln for ln in lines if ln["top"] <= mid <= ln["bottom"]]
        if home:
            home[0]["words"].append(w)
        else:
            lines.append({"top": w["top"], "bottom": w["bottom"], "words": [w], "hs": [], "h": 0})
    for ln in lines:
        ln.pop("hs", None)
        ln.pop("h", None)
    for ln in lines:
        ln["words"].sort(key=lambda w: w["x0"])
        ln["compact"] = norm("".join(str(w["text"]) for w in ln["words"]))
    return sorted(lines, key=lambda ln: ln["top"])


def text_x(ln, t: str):
    """Where a cell's text starts on its printed line: the x of the word in
    which its ONE occurrence in the line's compact text begins.
    RUN T21 P1 (checker correction C1): this was the smallest x of any word
    of the line contained in the text, so a word printed earlier on the line
    as well (`Cash` in `Cash to Close ... See Calculating Cash t`, `$6` in
    `$60`) placed the cell at the wrong word and made a false I5 order
    breach (18 of 40 sampled breaches)."""
    t = norm(t)
    if not t or ln["compact"].count(t) != 1:
        return None                          # not on it, or printed twice: no one place
    p = ln["compact"].index(t)
    pos = 0
    for w in ln["words"]:
        n = len(norm(w["text"]))
        if n and pos <= p < pos + n:
            return w["x0"]
        pos += n
    return None


def text_box(ln, t: str):
    """(x0, centre y, height, bottom) of the words a cell's ONE occurrence on
    a printed line covers, or None."""
    t = norm(t)
    if not t or ln["compact"].count(t) != 1:
        return None
    p = ln["compact"].index(t)
    pos, hit = 0, []
    for w in ln["words"]:
        n = len(norm(w["text"]))
        if n and pos < p + len(t) and p < pos + n:
            hit.append(w)
        pos += n
    if not hit:
        return None
    return (min(w["x0"] for w in hit),
            statistics.median((w["top"] + w["bottom"]) / 2 for w in hit),
            statistics.median(max(0.1, w["bottom"] - w["top"]) for w in hit),
            statistics.median(w["bottom"] for w in hit))


def level_box(ln, t: str):
    """RUN T21 7B (checker correction C25): `text_box`, and for a text the
    line prints MORE than once, the box of its first print when every print
    is whole words (never part of a longer word) and stands at one height
    (centres within a third of a text height). A grouped
    line of a small picture region can hold two printed lines (`+Bought` over
    `-Taken`, 3.6 pt apart); a label printed twice on the upper one had no
    box, joined the lower one's group and outvoted its row."""
    b = text_box(ln, t)
    if b is not None:
        return b
    t = norm(t)
    if not t or ln["compact"].count(t) < 2:
        return None
    boxes, p = [], -1
    while True:
        p = ln["compact"].find(t, p + 1)
        if p < 0:
            break
        pos, hit = 0, []
        for w in ln["words"]:
            n = len(norm(w["text"]))
            if n and pos < p + len(t) and p < pos + n:
                hit.append(w)
            pos += n
        if not hit or "".join(norm(w["text"]) for w in hit) != t:
            return None                          # a print inside a longer word (`INVOICE` in `Invoice#`)
        boxes.append((min(w["x0"] for w in hit),
                      statistics.median((w["top"] + w["bottom"]) / 2 for w in hit),
                      statistics.median(max(0.1, w["bottom"] - w["top"]) for w in hit),
                      statistics.median(w["bottom"] for w in hit)))
    h = min(b[2] for b in boxes)
    if max(b[1] for b in boxes) - min(b[1] for b in boxes) > h / 3:
        return None
    return boxes[0]


def _same_height(cells) -> list:
    """RUN T21 P1 (checker correction C11): the cells one grouped line gave,
    split by the height they are PRINTED at. `cells` = [(cell, box or None)].
    A cell joins a group when its centre or its foot is within a third of a
    text height of the group's nearest cell along the line (nearest, so a
    tilted scan's line stays one; the foot, so a large and a small text on one
    base line stay one). Two boxes of a form whose rows are half a pitch apart overlap
    and were grouped into one "line"; nobody reading the page sees one line."""
    groups = []
    for c, b in sorted((q for q in cells if q[1]), key=lambda q: q[1][0]):
        for g in groups:
            _x, y, h, foot = g[-1][1]
            if min(abs(b[1] - y), abs(b[3] - foot)) <= min(h, b[2]) / 3:
                g.append((c, b))
                break
        else:
            groups.append([(c, b)])
    for c, b in cells:
        if b:
            continue
        same = [g for g in groups if any(o.row == c.row for o, _b in g)]
        home = same or groups
        if home:
            max(home, key=len).append((c, home[0][0][1]))
        else:
            groups.append([(c, (0.0, 0.0, 1.0, 1.0))])
    return [[c for c, _b in g] for g in groups]


def text_spans(ln, t: str) -> list:
    """[(x0, x1)] of every printed occurrence of a cell's text on a line."""
    t, out, p = norm(t), [], -1
    while t:
        p = ln["compact"].find(t, p + 1)
        if p < 0:
            break
        pos, hit = 0, []
        for w in ln["words"]:
            n = len(norm(w["text"]))
            if n and pos < p + len(t) and p < pos + n:
                hit.append(w)
            pos += n
        if hit:
            out.append((min(w["x0"] for w in hit), max(w["x1"] for w in hit)))
    return out


def segments(line, cw):
    """A line split where the gap between words is wider than 1.5 characters."""
    out, cur = [], []
    for w in line["words"]:
        if cur and w["x0"] - cur[-1]["x1"] > 1.5 * cw:
            out.append(cur)
            cur = []
        cur.append(w)
    if cur:
        out.append(cur)
    return [{"x0": s[0]["x0"], "x1": s[-1]["x1"], "text": " ".join(str(w["text"]) for w in s),
             "words": s} for s in out]


def cluster(values, tol):
    """1-D clusters of (edge, line index): [(centre, support = distinct lines)]."""
    out = []
    for x, li in sorted(values):
        if out and x - out[-1]["last"] <= tol:
            out[-1]["xs"].append(x)
            out[-1]["lines"].add(li)
            out[-1]["last"] = x
        else:
            out.append({"xs": [x], "lines": {li}, "last": x})
    return [(statistics.median(c["xs"]), len(c["lines"])) for c in out]


def page_levels(page):
    """(label levels, amount levels, edge clusters with support >= 2, blocks):
    text segments counted by their LEFT edge, amounts by their RIGHT edge,
    clustered with a tolerance of one median character width of the page.
    Blocks are runs of lines separated by a vertical gap wider than two
    median line heights; each block gets its own (label + amount) levels."""
    words = [w for w in page.get("words") or [] if str(w.get("text") or "").strip()]
    if not words:
        return 0, 0, 0, []
    cw = char_width(words)
    lines = page_lines(words)
    hs = [ln["bottom"] - ln["top"] for ln in lines] or [10]
    lh = statistics.median(hs)
    blocks, cur = [], []
    for ln in lines:
        if cur and ln["top"] - cur[-1]["bottom"] > 2 * lh:
            blocks.append(cur)
            cur = []
        cur.append(ln)
    if cur:
        blocks.append(cur)

    def earned(lns):
        """RUN T20 P9: the page's own columns by Phase 1 rule 4 - edge clusters
        (text by left edge, amounts by right edge); a cluster with support < 2
        folds into its nearest neighbour when NO line has items in both, and
        otherwise earns its place (an item printed beside another on its line).
        Without this a form whose every field sits at its own x (each edge used
        once) was allowed only its margin column plus the widest line."""
        tl, nr = [], []
        for i, ln in enumerate(lns):
            for s in segments(ln, cw):
                if is_amount_text(s["text"]):
                    nr.append((s["x1"], i))
                else:
                    tl.append((s["x0"], i))
        cl = []
        for vals in (tl, nr):
            cur = None
            for x, li in sorted(vals):
                if cur and x - cur["last"] <= cw:
                    cur["xs"].append(x)
                    cur["lines"].add(li)
                    cur["last"] = x
                else:
                    cur = {"xs": [x], "lines": {li}, "last": x}
                    cl.append(cur)
        cl = sorted(({"x": statistics.median(c["xs"]), "lines": c["lines"]} for c in cl), key=lambda c: c["x"])
        changed = True
        while changed:
            changed = False
            for i, c in enumerate(cl):
                if len(c["lines"]) >= 2:
                    continue
                nb = [j for j in (i - 1, i + 1) if 0 <= j < len(cl) and not (cl[j]["lines"] & c["lines"])]
                if nb:
                    j = min(nb, key=lambda j: abs(cl[j]["x"] - c["x"]))
                    cl[j]["lines"] |= c["lines"]
                    del cl[i]
                    changed = True
                    break
        return len(cl)

    def levels(lns, base):
        tl, nr, most = [], [], 0
        for i, ln in enumerate(lns):
            segs = segments(ln, cw)
            most = max(most, len(segs))       # items printed side by side on one line
            for s in segs:
                (nr if is_amount_text(s["text"]) else tl).append(
                    (s["x1"], base + i) if is_amount_text(s["text"]) else (s["x0"], base + i))
        t = [c for c in cluster(tl, cw) if c[1] >= 2]
        n = [c for c in cluster(nr, cw) if c[1] >= 2]
        return len(t), len(n), most
    lab, amt, most = levels(lines, 0)
    per_block = [max(a + b, m) for a, b, m in (levels(b, 0) for b in blocks)]
    return lab, amt, max(lab + amt + 1, most, earned(lines)), per_block


# ---------------------------------------------------------------- the workbook
def doc_sheets(wb):
    return [ws for ws in wb.worksheets if ws.title not in SYSTEM_SHEETS]


def used_cells(ws):
    return [c for row in ws.iter_rows() for c in row if c.value is not None and str(c.value).strip() != ""]


def sheet_blocks(ws, bridge_merges=False):
    """Runs of non-empty rows separated by at least one empty row: [[cells]].

    RUN T21 P1 (I21 checker correction C9): with `bridge_merges`, a row that
    a merged cell WITH TEXT covers is not empty - a heading printed over two
    lines and merged down over a third row stands right above its values on
    screen, so that row does not cut the heading off from its table."""
    rows = defaultdict(list)
    for c in used_cells(ws):
        rows[c.row].append(c)
    held = set()
    if bridge_merges:
        for m in ws.merged_cells.ranges:
            if m.max_row > m.min_row and \
                    str(ws.cell(m.min_row, m.min_col).value or "").strip():
                held.update(range(m.min_row, m.max_row + 1))
    out, cur, last = [], [], None
    for r in sorted(rows):
        if last is not None and r > last + 1 and cur and \
                not all(q in held for q in range(last + 1, r)):
            out.append(cur)
            cur = []
        cur += rows[r]
        last = r
    if cur:
        out.append(cur)
    return out


def merged_parent(ws):
    """cell coordinate -> merged range (for the first cell of each range)."""
    return {(m.min_row, m.min_col): m for m in ws.merged_cells.ranges}


def display(v, fmt: str) -> str:
    """The text Excel shows for value `v` under number format `fmt` (the
    common subset: sections, literals, currency, separators, decimals,
    percent, brackets, dates)."""
    if isinstance(v, str):
        return v
    fmt = fmt or "General"
    if _date(v):
        f = fmt.split(";")[0]
        f = re.sub(r"\[[^\]]*\]", "", f).replace('"', "").replace("\\", "")
        if f == "General" or not re.search(r"[ymd]", f, re.I):
            return v.strftime("%Y-%m-%d")
        rep = [("yyyy", "%Y"), ("yy", "%y"), ("mmmm", "%B"), ("mmm", "%b"), ("mm", "%m"),
               ("dddd", "%A"), ("ddd", "%a"), ("dd", "%d"), ("m", "%-m"), ("d", "%-d")]
        out, i, low = "", 0, f.lower()
        while i < len(f):
            for a, b in rep:
                if low.startswith(a, i):
                    if b == "%-m":
                        out += str(v.month)
                    elif b == "%-d":
                        out += str(v.day)
                    else:
                        out += v.strftime(b)
                    i += len(a)
                    break
            else:
                out += f[i]
                i += 1
        return out
    if not _num(v):
        return str(v)
    if fmt == "General":
        if float(v).is_integer():
            return str(int(v))
        return ("%.10g" % v)
    secs = fmt.split(";")
    if v < 0 and len(secs) >= 2:
        sec, sign = secs[1], ""
    elif v == 0 and len(secs) >= 3:
        sec, sign = secs[2], "-" if v < 0 else ""
    else:
        sec, sign = secs[0], "-" if v < 0 else ""
    sec = re.sub(r"\[\$([^\-\]]*)(?:-[^\]]*)?\]", lambda m: '"' + m[1] + '"', sec)
    sec = re.sub(r"\[[^\]]*\]", "", sec)
    sec = re.sub(r"_.", "", sec)
    sec = re.sub(r"\*.", "", sec)
    lits = []
    # literals are held as private-use characters (never a digit the number pattern could take)
    sec = re.sub(r'"([^"]*)"', lambda m: (lits.append(m[1]), chr(0xE000 + len(lits) - 1))[1], sec)
    sec = re.sub(r"\\(.)", lambda m: (lits.append(m[1]), chr(0xE000 + len(lits) - 1))[1], sec)
    if sec.strip() == "@":
        return str(v)
    mm = re.search(r"[#0?][#0?,]*(?:\.[#0?]*)?", sec)
    if not mm:
        txt = sec
    else:
        part = mm[0]
        x = abs(v) * (100 if "%" in sec else 1)
        dec = len(part.split(".")[1]) if "." in part else 0
        body = f"{x:,.{dec}f}" if "," in part else f"{x:.{dec}f}"
        if "." in part and dec and set(part.split(".")[1]) <= {"#"}:
            body = body.rstrip("0").rstrip(".")
        if "0" not in part.split(".")[0] and body.startswith("0"):
            body = body[1:]                  # `#,###.00`: no integer digit for a zero part
        if part.endswith(".") and not dec:
            body += "."                      # `#,##0.`: Excel shows the bare point
        txt = sec[:mm.start()] + body + sec[mm.end():]
    txt = "".join(lits[ord(ch) - 0xE000] if 0xE000 <= ord(ch) < 0xE000 + len(lits) else ch for ch in txt)
    return sign + txt


def page_named(text_low: str, n) -> bool:
    """The Layout check names page n: "page 3", "pages 3, 5 and 6", "pages 2-4"."""
    if isinstance(n, float) or str(n).count(".") == 2:     # RUN T21 P4: a picture on a page
        import picture_text
        return picture_text.said("page " + ".".join(str(n).split(".")[-2:])) in text_low
    n = str(n).split(".")[-1]
    for m in re.finditer(r"pages?\s+((?:\d+\s*(?:,|and|to|-|–)?\s*)+)", text_low):
        nums = m[1]
        for a, b in re.findall(r"(\d+)\s*(?:-|–|to)\s*(\d+)", nums):
            if int(a) <= int(n) <= int(b):
                return True
        if n in re.findall(r"\d+", nums):
            return True
    return False


def is_flagged(c) -> bool:
    """A review mark: a comment that is not a provenance quote (Download
    Excel's comments quote the printed line the value was read from)."""
    t = str(c.comment.text if c.comment is not None else "").lstrip()
    return bool(t) and t[0] not in "“\"'‘"


def total_of_above(ws, c) -> int:
    """k when `c` equals, to the cent, (a) the sum of the k figures directly
    above it in its column (blank cells skipped, a dash or text ends the run)
    or (b) the sum of the last figure of each of the k runs of figures above
    it (subtotals), looking back 80 rows; else 0."""
    v = float(c.value)
    run, lasts, in_run, first_done = [], [], False, False
    for r in range(c.row - 1, max(0, c.row - 81), -1):
        x = ws.cell(r, c.column).value
        dash = isinstance(x, str) and bool(DASH.match(x.strip()))
        if _num(x) or dash:                  # a dash is a zero for the check, never stored
            f = 0.0 if dash else float(x)
            if not in_run:
                lasts.append(f)              # walking up, a run's first figure met is its last printed
                in_run = True
            if not first_done:
                run.append(f)
            continue
        blank = x is None or str(x).strip() == ""
        if not blank and run:
            first_done = True                # text ends the run directly above
        in_run = False
    for seq in (run, lasts):
        for k in range(2, len(seq) + 1):
            if abs(sum(seq[:k]) - v) <= 0.005:
                return k
    return 0


def adds_up(ws, c) -> int:
    """RUN T20 P7: k when the page's own column proves `c` a total
    (`total_of_above`) AND the sum is evidence: a zero is the sum of any run
    of zeros, and small whole numbers (a day count of 31 under 10 and 21)
    add up by chance, so the figure must be non-zero and carry cents or at
    least three digits. ONE rule: the checker's I8 and the export's review
    marks (app/services/excel_organized.mark_review_cells) both call it."""
    v = c.value
    if not _num(v) or isinstance(v, bool):
        return 0
    v = float(v)
    if abs(v) < 0.005 or (abs(v - round(v)) < 0.005 and abs(v) < 100):
        return 0
    return total_of_above(ws, c)


def is_marked(c) -> bool:
    """RUN T20 P7: a review MARK is a review comment on a filled cell (the
    Legend: "No fill" = nothing owed). A comment on an unfilled cell is a
    note - a settled reading, a document note - not a flag."""
    if not is_flagged(c):
        return False
    f = c.fill
    return bool(f is not None and f.fill_type == "solid" and
                str(getattr(f.fgColor, "rgb", "") or "").upper() in _REVIEW_FILLS)


#: the review fills of app/core/review.EXPORT_FILLS (red, amber, grey)
_REVIEW_FILLS = {"FFFFC7CE", "FFFFEB9C", "FFD9D9D9"}


# ---------------------------------------------------------------- measure
def ragged_figures(cs) -> str:
    """I30 FIGURE EDGE (RUN T22 D4): the figures of one block-column share
    one right edge. Some inset and others flush is a ragged column (a gap
    the writer put beside a neighbour, not one the page prints). Only a
    column whose least inset figure is flush is judged, so a column the
    page prints wholly inset is not counted. '' when the column is fine."""
    ins = [int(c.alignment.indent or 0) if c.has_style else 0 for c in cs
           if _num(c.value) and (c.alignment.horizontal if c.has_style else None)
           in (None, "general", "right")]
    if len(ins) >= 2 and min(ins) == 0 and max(ins) > 0:
        return f"figure inset ragged {sorted(set(ins))}"
    return ""


def ink_hex(color):
    """I31: a glyph's printed colour as hex when it is a colour (not black,
    not white, not a near-black grey); None otherwise. Gray / RGB / CMYK."""
    if not color:
        return None
    c = list(color)
    if len(c) == 1:
        c = c * 3
    elif len(c) == 4:
        k = c[3]
        c = [(1 - c[0]) * (1 - k), (1 - c[1]) * (1 - k), (1 - c[2]) * (1 - k)]
    elif len(c) != 3:
        return None
    if max(c) < 0.2 or min(c) >= 0.9 or (max(c) - min(c) < 0.08 and max(c) < 0.45):
        return None
    return "".join(f"{max(0, min(255, round(float(v) * 255))):02X}" for v in c)


def printed_figure_colours(pages) -> dict:
    """I31: {figure key: set of colours (hex or None)} over every printing of
    each figure on the text layer (OCR words carry no colour: not judged)."""
    out = {}
    for p in pages:
        for w in p.get("words") or []:
            if w.get("origin", "text") != "text":
                continue
            t = str(w.get("text") or "").strip()
            if is_amount_text(t):
                v = amount_value(t)
            elif re.fullmatch(r"\d{1,15}", t):
                # RUN T23 R5 (iii): a bare whole number (`0`) is a printing
                # of that figure too; without it a cell was judged against
                # ANOTHER printing of its value (a `0.00` total elsewhere)
                v = float(int(t))
            else:
                continue
            if v is not None:
                out.setdefault(key(v), set()).add(ink_hex(w.get("color")))
    return out


def figure_colour_breach(c, printed) -> str:
    """I31 FIGURE COLOUR (RUN T22 D5): a figure cell whose every printing on
    the page is in ONE colour carries that colour on its font (a red total on
    a filled band is red). A figure printed in several colours, or in black,
    is not judged. '' when fine."""
    v = c.value
    if isinstance(v, str):
        v = amount_value(v) if is_amount_text(v) else None
    elif not _num(v):
        v = None
    if v is None:
        return ""
    cols = printed.get(key(v))
    if not cols or len(cols) != 1:
        return ""
    want = next(iter(cols))
    if want is None:
        return ""
    col = c.font.color if c.has_style and c.font is not None else None
    got = (col.rgb[-6:].upper() if col is not None and col.type == "rgb"
           and isinstance(col.rgb, str) else "000000")
    return "" if same_colour(got, want) else f"font {got} printed {want}"


def same_colour(a, b) -> bool:
    """I31 (RUN T22 run 31): two hex colours are the same printed colour when
    no channel differs by more than one 8-bit step: the page states colour as
    a 0-1 fraction, and truncating or rounding it to 0-255 (writer vs checker)
    gives values one step apart for the same ink."""
    try:
        return all(abs(int(a[i:i + 2], 16) - int(b[i:i + 2], 16)) <= 1 for i in (0, 2, 4))
    except (TypeError, ValueError):
        return a == b


def _ex(d, k, s, n=6):
    d[k]["breaches"] += 1
    if len(d[k]["examples"]) < n:
        d[k]["examples"].append(str(s)[:90])


def ignored_text_numbers(path) -> set:
    """Sheet positions (0-based) whose XML suppresses Excel's "number stored
    as text" marker (openpyxl does not read <ignoredErrors>)."""
    import zipfile
    out = set()
    try:
        with zipfile.ZipFile(path) as z:
            for n in z.namelist():
                m = re.fullmatch(r"xl/worksheets/sheet(\d+)\.xml", n)
                if m and b"numberStoredAsText" in z.read(n):
                    out.add(int(m[1]) - 1)
    except (OSError, zipfile.BadZipFile):
        pass
    return out


def measure(pages, wb, names=(), kind="as_printed", path=None) -> dict:
    """kind: "as_printed", "organized" or "results" (Download Excel); it only
    decides I5's rule (As Printed: exactly the printed row; else within one).
    path: the workbook file, to read what openpyxl does not (I15's marker)."""
    wb._t20_as_printed = kind == "as_printed"
    suppressed = ignored_text_numbers(path) if path else None
    out = {k: {"breaches": 0, "examples": []} for k in INVARIANTS if k != "I17"}
    sheets = doc_sheets(wb)
    R = reading(pages, wb)
    name_words = {t.casefold() for n in names for t in _LETTERS.findall(str(n))}
    sys_words = SYSTEM_WORDS | name_words

    # I1 coverage and unread pages; I19 printed value present (one rule,
    # shared with the downloads' own completeness note: `completeness`)
    C = completeness(pages, wb, R)
    unread = [pg for pg, _d in C["unread"]]
    for pg, detail in C["unread"]:
        _ex(out, "I1", f"page {pg}: {detail}")
    out["I1"]["unread_pages"] = unread

    # I9 no silent page
    if "Legend" in wb.sheetnames and unread:
        head = " ".join(str(c.value) for c in used_cells(wb["Legend"])[:3])
        if re.search(r"No value needs review|Nothing needs review", head):
            _ex(out, "I9", f"Legend says '{head[:40]}' with pages {unread} unread")

    for pg, tok in C["missing"]:
        _ex(out, "I19", f"p{pg} {tok}")
    for name in R.get("derived_out") or ():       # RUN T21 P5
        _ex(out, "I3", f"heading made up for a table with a printed header: {name}")
    return _measure_sheets(out, pages, wb, sheets, R, sys_words, kind, suppressed)


def reading(pages, wb) -> dict:
    """What the page prints and what the workbook holds, as token sets (the
    page side and the workbook side every invariant compares)."""
    # what the file says about itself: the Layout check and the Legend
    lc_text = " ".join(str(c.value) for n in ("Layout check", "Legend") if n in wb.sheetnames
                       for c in used_cells(wb[n]))
    lc_low = lc_text.casefold()

    # the page side
    kept_tokens, removed_tokens = set(), set()
    all_lines = []                                   # (page no, line)
    page_amounts = []                                # (page no, token, value)
    for p in pages:
        ws_ = [w for w in p.get("words") or [] if str(w.get("text") or "").strip()]
        for w in ws_:
            kept_tokens.update(t.casefold() for t in _LETTERS.findall(str(w["text"])))
        # RUN T20 P6: a letter-spaced word (`N O R T H`) is printed as that
        # word - the engine's own rule (`letter_spacing`) says which
        for w in letter_spacing.join_words(ws_):
            if w.get("letter_spaced"):
                kept_tokens.update(t.casefold() for t in _LETTERS.findall(str(w["text"])))
            if is_amount_text(str(w["text"])):
                v = amount_value(str(w["text"]))
                if v is not None:
                    page_amounts.append((p["page"], str(w["text"]), v))
        for r in p.get("removed") or []:
            if r.get("count"):          # a note on hidden text, not words of the page
                continue
            removed_tokens.update(t.casefold() for t in _LETTERS.findall(str(r.get("text") or "")))
        for ln in page_lines(ws_):
            all_lines.append((p["page"], ln))
    page_tokens = kept_tokens | removed_tokens
    # what the page prints as whole tokens: each word and each run of up to
    # three adjacent words of a line ("$" "2,180" -> "$2,180")
    printed = set()
    for _pg, ln in all_lines:
        ws_ = ln["words"]
        for i in range(len(ws_)):
            for j in range(i + 1, min(i + 4, len(ws_) + 1)):
                tok = norm("".join(str(w["text"]) for w in ws_[i:j]))
                printed.add(tok)
                # RUN T20 P5: a figure glued to its dot leaders ("....300.00")
                # prints "300.00" (leaders are a run of 3+ dots, never digits)
                printed.add(re.sub(r"^(?:\.{3,}|…+)", "", tok))
                # P5 attempt 2: and a label glued in front of the leaders
                # ("2d)......350.00") - the figure is what follows them
                printed.add(re.sub(r"^.*(?:\.{3,}|…+)", "", tok))
    # RUN T20 P5 (attempt 2): `page_lines` lets a line's extent grow as words
    # join it, so a tall item can chain several printed lines into one and
    # interleave their words by x ("14" "Card" "17" "Oct" "Oct" ...): a date
    # printed whole on its own line then matched no run. The runs are also
    # taken from the engine's printed rows, which never chain (P2 rule).
    for p in pages:
        ws_ = [w for w in p.get("words") or [] if str(w.get("text") or "").strip()
               and w.get("top") is not None and w.get("bottom") is not None]
        for row in _rows.group_rows(ws_):
            rw = sorted((ws_[i] for i in row), key=lambda w: w.get("x0", 0))
            # RUN T21 P2 (C23): where one text is set over the end of another,
            # the covered one is read whole (`overset`, the engine's own rule)
            for rw in (rw, overset.untangle(rw) or ()):
                for i in range(len(rw)):
                    for j in range(i + 1, min(i + 4, len(rw) + 1)):
                        printed.add(norm("".join(str(w["text"]) for w in rw[i:j])))
        # a figure WRAPPED in its box (`$87,500.` over `00`): the digit word
        # directly beneath a figure word, inside its horizontal extent, on the
        # next line, continues it - one printed token when the join reads as
        # an amount (the D9 wrapped-value shape; never a word of letters)
        digs = [w for w in ws_ if re.search(r"\d", str(w["text"]))]
        for a in digs:
            ha = max(0.1, float(a["bottom"]) - float(a["top"]))
            sl = 0.25 * ha
            for b in digs:
                if b is a or not re.fullmatch(r"[\d.,)%-]+", str(b["text"])):
                    continue
                if not (0.5 * ha <= float(b["top"]) - float(a["top"]) <= 1.6 * ha):
                    continue
                if float(b["x0"]) < float(a["x0"]) - sl or float(b["x1"]) > float(a["x1"]) + sl:
                    continue
                j = str(a["text"]) + str(b["text"])
                if is_amount_text(j):
                    printed.add(norm(j))
    # an OCR confusable sign: `18.041.50` (dots between groups of three AND
    # before the cents) is a number in no notation - its group dots are
    # commas read as dots (P6 rule 5: a confusable sign is fixed, not kept)
    for tok in list(printed):
        if re.search(r"\d{1,3}(?:\.\d{3})+\.\d{1,2}(?!\d)", tok):
            printed.add(re.sub(r"(?<=\d)\.(?=\d{3}[.,])", ",", tok))

    # the workbook side
    wb_tokens, wb_numbers = set(), set()
    for ws in wb.worksheets:
        for c in used_cells(ws):
            v = c.value
            if _num(v):
                wb_numbers.add(key(v))
                wb_tokens.add(norm(display(v, c.number_format)))
            else:
                s = str(v)
                wb_tokens.update(t.casefold() for t in _LETTERS.findall(s))
                for t in re.findall(r"[(\-−]?[" + _CUR + r"]?\d[\d,]*(?:\.\d+)?\)?%?", s):
                    av = amount_value(t)
                    if av is not None:
                        wb_numbers.add(key(av))
                        if t.endswith("%"):
                            wb_numbers.add(key(av * 100))
    card_heads, derived_out = derived_headings(wb)
    return {"lc_text": lc_text, "lc_low": lc_low, "kept": kept_tokens, "removed": removed_tokens,
            "page_tokens": page_tokens, "lines": all_lines, "printed": printed,
            "page_amounts": page_amounts, "wb_tokens": wb_tokens, "wb_numbers": wb_numbers,
            "card_heads": card_heads, "derived_out": derived_out}


#: RUN T21 P5: the two kinds of made-up heading the Layout check lists
_CARD_HEADS = re.compile(r"header row added, not printed:\s*(.+)$", re.I)
_DERIVED_HEADS = re.compile(r"header added, not printed \(derived[^)]*\):\s*(.+)$", re.I)


def derived_headings(wb):
    """RUN T21 P5 (owner decision on derived headings). From the Layout check:
    (card_heads, derived_out).
      card_heads   the heading rows added to a table that prints NO header and
                   whose columns the page labels nowhere else, >= 2 names (the
                   records fold: >= 2 records x >= 2 columns by construction) -
                   the one place the owner allows a derived heading; each a
                   tuple of casefolded names.
      derived_out  every heading added to a table that DOES print a header
                   row (a completion) - outside the owner's rule, a breach of
                   I3 whatever word it uses, also one the page prints
                   elsewhere (`Description 2`)."""
    card, out = [], []
    if "Layout check" not in wb.sheetnames:
        return card, out
    for c in used_cells(wb["Layout check"]):
        s = str(c.value or "")
        m = _CARD_HEADS.search(s)
        if m:
            names = tuple(n.strip().casefold() for n in m.group(1).split(",") if n.strip())
            if len(names) >= 2:
                card.append(names)
            else:
                out += list(names)
            continue
        m = _DERIVED_HEADS.search(s)
        if m:
            out += [n.strip() for n in m.group(1).split(",") if n.strip()]
    return card, out


def _allowed_derived(ws, c, R) -> bool:
    """A cell of a heading row the owner's rule allows (`derived_headings`):
    its text is one of a card heading row's names and its sheet row holds
    every name of that row."""
    t = str(c.value or "").strip().casefold()
    for names in R.get("card_heads") or ():
        if t in names:
            row = {str(ws.cell(c.row, k).value or "").strip().casefold()
                   for k in range(1, ws.max_column + 1)}
            if set(names) <= row:
                return True
    return False


def completeness(pages, wb, R=None) -> dict:
    """I1 and I19 - what the page prints that the workbook does not hold.
    {"unread": [(page, detail)], "missing": [(page, printed token)]}.

    I1: a page is covered when half of its words AND half of its printed
    amounts are in the file (or the Layout check names the page); a picture
    page with almost no text is never covered. I19: every amount token a page
    prints is in a cell (a percent may be its fraction) or quoted on the
    Layout check. No model, no new reading: the page words given."""
    R = R or reading(pages, wb)
    lc_text, lc_low, wb_tokens, wb_numbers = R["lc_text"], R["lc_low"], R["wb_tokens"], R["wb_numbers"]
    unread, missing = [], []
    amt_pages = defaultdict(list)
    for pg, tok, v in R["page_amounts"]:
        amt_pages[pg].append((tok, v))
    for p in pages:
        ws_ = [w for w in p.get("words") or [] if len(_LETTERS.findall(str(w.get("text") or ""))) or
               re.search(r"\d", str(w.get("text") or ""))]
        toks = [t.casefold() for w in ws_ for t in _LETTERS.findall(str(w["text"]))]
        q = p.get("quality") or {}
        pictured = ((q.get("image_share") or 0) > 0.3 and not any(w.get("origin") == "ocr" for w in ws_)) \
            or bool(p.get("figures"))
        named = page_named(lc_low, p["page"])
        share = (sum(1 for t in toks if t in wb_tokens) / len(toks)) if toks else 0.0
        am = amt_pages.get(p["page"], [])
        a_share = (sum(1 for tok, v in am if key(v) in wb_numbers or tok in lc_text) / len(am)) if am else 1.0
        if (not toks and (pictured or p.get("needs_ocr"))) or (toks and share < 0.5) \
                or (pictured and len(toks) < 10) or (len(am) >= 3 and a_share < 0.5):
            if not named:
                unread.append((p["page"], f"{len(toks)} words {share:.0%} in a cell, "
                                          f"{len(am)} amounts {a_share:.0%}"))
    for pg, tok, v in R["page_amounts"]:
        if key(v) in wb_numbers or (tok.endswith("%") and key(v * 100) in wb_numbers):
            continue
        if tok in lc_text:
            continue
        missing.append((pg, tok))
    return {"unread": unread, "missing": missing}


def merged_figures(ws, parents=None) -> list:
    """I11 - [("I11", example)] for every merged range whose first cell holds
    a number or a date (limit 0)."""
    parents = merged_parent(ws) if parents is None else parents
    return [("I11", f"{ws.title}!{m}: {ws.cell(r, cc).value}") for (r, cc), m in parents.items()
            if _num(ws.cell(r, cc).value) or _date(ws.cell(r, cc).value)]


def cell_checks(ws, c, R, sys_words, have_pages=True) -> list:
    """I2, I15 and I3 for ONE cell - [(invariant, example)]. The one rule the
    checker and the runtime self-check (`self_check`) share.
      I2  a number or date cell shows what the page prints;
      I15 a text cell does not read as a quantity or a date;
      I3  every word of a text cell is on the page (or a system word)."""
    v = c.value
    s = str(v).strip()
    if _num(v) or _date(v):
        if have_pages and norm(display(v, c.number_format)) not in R["printed"]:
            return [("I2", f"{ws.title}!{c.coordinate} shows {display(v, c.number_format)!r}")]
        return []
    out = []
    # a yearless date is written as printed, as text (owner decision, T21)
    if is_quantity_or_date_text(s) and not YEARLESS.match(s):
        out.append(("I15", f"{ws.title}!{c.coordinate} text {s[:30]!r}"))
    bad = [t for t in _LETTERS.findall(s) if t.casefold() not in R["page_tokens"]
           and t.casefold() not in sys_words]
    if bad and have_pages and not _allowed_derived(ws, c, R):
        out.append(("I3", f"{ws.title}!{c.coordinate} {bad[:3]}"))
    return out


#: RUN T20 Phase 11: the cheap invariants every job checks on what it built
SELF_CHECK = ("I1", "I2", "I3", "I9", "I11", "I15", "I19")


def self_check(pages, wb, names=(), only=SELF_CHECK) -> dict:
    """RUN T20 Phase 11 - the cheap invariants on a workbook just built, from
    the page words the job already holds (no model, no new reading).
    {invariant: {"breaches": n, "examples": [...]}} for `only`. The same
    rules as `measure` (I1/I19 `completeness`, I2/I3/I15 `cell_checks`, I11
    `merged_figures`), so the download and the checker cannot disagree.
    I9 is judged only when the workbook already has its Legend."""
    out = {k: {"breaches": 0, "examples": []} for k in only}
    R = reading(pages, wb)
    sys_words = SYSTEM_WORDS | {t.casefold() for n in names for t in _LETTERS.findall(str(n))}
    if "I1" in only or "I19" in only or "I9" in only:
        C = completeness(pages, wb, R)
        unread = [pg for pg, _d in C["unread"]]
        if "I1" in only:
            for pg, detail in C["unread"]:
                _ex(out, "I1", f"page {pg}: {detail}")
        if "I19" in only:
            for pg, tok in C["missing"]:
                _ex(out, "I19", f"p{pg} {tok}")
        if "I9" in only and "Legend" in wb.sheetnames and unread:
            head = " ".join(str(c.value) for c in used_cells(wb["Legend"])[:3])
            if re.search(r"No value needs review|Nothing needs review", head):
                _ex(out, "I9", f"Legend says '{head[:40]}' with pages {unread} unread")
    if "I3" in only:                               # RUN T21 P5
        for name in R.get("derived_out") or ():
            _ex(out, "I3", f"heading made up for a table with a printed header: {name}")
    for ws in doc_sheets(wb):
        if "I11" in only:
            for k, ex in merged_figures(ws):
                _ex(out, k, ex)
        if not ({"I2", "I3", "I15"} & set(only)):
            continue
        parents = merged_parent(ws)
        covered = {(r, cc) for m in ws.merged_cells.ranges
                   for r in range(m.min_row, m.max_row + 1) for cc in range(m.min_col, m.max_col + 1)}
        for c in used_cells(ws):
            if (c.row, c.column) in covered and (c.row, c.column) not in parents:
                continue
            for k, ex in cell_checks(ws, c, R, sys_words, bool(pages)):
                if k in only:
                    _ex(out, k, ex)
    return out


def value_bag(wb) -> Counter:
    """The multiset of values a workbook's document sheets show (as Excel
    displays them, whitespace and case folded). A cell holding several
    printed lines counts each line once."""
    bag = Counter()
    for ws in doc_sheets(wb):
        for c in used_cells(ws):
            shown = c.value if isinstance(c.value, str) else display(c.value, c.number_format)
            for part in str(shown).split("\n"):
                if norm(part):
                    bag[norm(part)] += 1
    return bag


def no_loss(wb_before, wb_after) -> dict:
    """RUN T21 I20 NO-LOSS: the values of two builds of one document are the
    same multiset - nothing lost, nothing added. A value moved to another
    cell is not a breach; split or joined text is (its pieces differ)."""
    a, b = value_bag(wb_before), value_bag(wb_after)
    lost, added = a - b, b - a
    ex = [f"lost {k[:30]!r} x{n}" for k, n in lost.most_common(3)] + \
         [f"added {k[:30]!r} x{n}" for k, n in added.most_common(3)]
    return {"breaches": sum(lost.values()) + sum(added.values()), "lost": sum(lost.values()),
            "added": sum(added.values()), "examples": ex}


def _line_unlabelled(lines, t: str, row_texts) -> bool:
    """RUN T21 P1 (I21 checker correction): True when some printed line
    holding `t` prints nothing but this sheet row's own values - each row
    text is taken off the line once and nothing but punctuation is left.
    and no word with letters heads the value's column (walking up its
    x-span through the figures above, never across a gap of more than three
    line heights). The page then names that value
    no more than the sheet does (a callout number, a date standing alone),
    so the sheet cannot be blamed for writing no label."""
    for pg, ln in lines:
        if t not in ln["compact"]:
            continue
        rest = ln["compact"]
        for rt in sorted(row_texts, key=len, reverse=True):
            if rt and rt in rest:
                rest = rest.replace(rt, "", 1)
        if re.sub(r"[\W_]", "", rest):
            continue
        # ... and no heading printed above it: a word with letters over the
        # value's own x-span names its column
        mine = [w for w in ln["words"] if norm(w["text"]) and norm(w["text"]) in t]
        if not mine:
            return True
        x0, x1 = min(w["x0"] for w in mine), max(w["x1"] for w in mine)
        h = max(1.0, max(float(w["bottom"]) - float(w["top"]) for w in mine))
        # walk up the value's column through the figures above it (a
        # table's body), never across a gap of more than three line heights
        over = sorted(((o["top"], w) for opg, o in lines if opg == pg and o["top"] < ln["top"] - 0.5 * h
                       for w in o["words"] if w["x0"] < x1 and w["x1"] > x0), key=lambda tw: -tw[0])
        prev, named = ln["top"], False
        for otop, w in over:
            if prev - otop > 3 * h:
                break
            if re.search(r"[^\W\d_]{2}", str(w["text"])):
                named = True
                break
            prev = otop
        if not named:
            return True
    return False


def _orphans(out, ws, block, lines=None, *, figures=True, heads=True) -> None:
    """RUN T21 I21 ORPHAN VALUE, in one sheet block:
    (a) a figure or date that nothing names - no text cell on its row and no
        text cell above it in its column (inside the block);
    (b) a heading with no values - the block's first row is a heading row
        (>= 2 cells, all text without digits), the block has >= 2 rows under
        it, and a heading's column holds nothing under it while at least two
        other headings' columns do.
    A figure on a printed line that holds nothing but its row's values is
    not an orphan: the page names it no more than the sheet does; nor is a
    figure under a row of box labels (C8). A row holding `Label:` and a cell
    after it (C6) or a cell of more than six words (C7) is not a heading row.
    A column with values and no heading is fine (the page may print none)."""
    rows, cols = defaultdict(list), defaultdict(list)
    for c in block:
        rows[c.row].append(c)
        cols[c.column].append(c)

    def text(c):
        return isinstance(c.value, str) and bool(norm(c.value)) and not _num(c.value) and not _date(c.value)

    def shown(c):
        return norm(c.value if isinstance(c.value, str) else display(c.value, c.number_format))
    # RUN T21 P1 (checker correction C10): a text cell merged across columns
    # stands above EVERY column of its span on screen, so it names a figure
    # under any of them, not only under its first column
    spans = merged_parent(ws)
    named_cols = defaultdict(list)
    # (the same for centre-across-selection: the empty cells right of the
    # text that continue its `centerContinuous` alignment)
    for o in block:
        if text(o):
            m = spans.get((o.row, o.column))
            last = m.max_col if m else o.column
            if not m and getattr(o.alignment, "horizontal", None) == "centerContinuous":
                while True:
                    nx = ws.cell(o.row, last + 1)
                    if nx.value is not None or \
                            getattr(nx.alignment, "horizontal", None) != "centerContinuous":
                        break
                    last += 1
            for k in range(o.column, last + 1):
                named_cols[k].append(o.row)
    for c in (block if figures else ()):
        if not (_num(c.value) or _date(c.value)):
            continue
        if any(text(o) for o in rows[c.row]):
            continue
        if any(r < c.row for r in named_cols.get(c.column, ())):
            continue
        if lines and _line_unlabelled(lines, shown(c), [shown(o) for o in rows[c.row]]):
            continue
        # C8: a box form prints its label at the top left of the box and the
        # figure under it - a row of labels only, directly above, with a
        # label in this column or left of it names the figure
        above = rows.get(c.row - 1, [])
        if above and all(text(o) for o in above) and any(o.column <= c.column for o in above):
            continue
        _ex(out, "I21", f"{ws.title}!{c.coordinate} {str(c.value)[:20]!r} named by nothing")
    if not heads:
        return
    top = min(rows)
    head = rows[top]
    if len(head) < 2 or not all(isinstance(c.value, str) and not re.search(r"\d", c.value) for c in head):
        return
    # C6: a label ending in a colon with a cell right of it is a key/value
    # line, not a heading row; C7: a heading is short - a cell of more than
    # six words is prose (side-by-side paragraphs), not a column heading
    ordered = sorted(head, key=lambda c: c.column)
    if any(c.value.rstrip().endswith(":") for c in ordered[:-1]):
        return
    if any(len(c.value.split()) > 6 for c in head):
        return
    if len([r for r in rows if r > top]) < 2:
        return
    span = merged_parent(ws)

    def has_under(c):
        last = span[(c.row, c.column)].max_col if (c.row, c.column) in span else c.column
        return any(o.row > top for k in range(c.column, last + 1) for o in cols.get(k, []))
    under = {c.column: has_under(c) for c in head}
    # RUN T21 P1 (checker correction): a heading row is only a table's when
    # at least two of its headings have values under them; a name beside a
    # title, or a label beside its value, is not a heading row
    if sum(under.values()) >= 2:
        for c in head:
            if not under[c.column]:
                _ex(out, "I21", f"{ws.title}!{c.coordinate} heading {c.value[:20]!r} has no values")


def _wrong_heading(out, ws, block, lines, cw) -> None:
    """RUN T21 I23 WRONG HEADING, in one sheet block: a figure standing under
    one heading on the sheet while the page prints it under ANOTHER heading
    of the same heading line. (I21 cannot see it: the figure is named, by the
    wrong heading.)

    Judged only when everything is certain: the figure's printed line is the
    one line holding every figure of its sheet row, and prints it once; the
    heading line is the nearest printed line above it, on its page, that
    holds its sheet heading; the figure stands clear of EVERY place that
    heading is printed on it by a character, and overlaps the other heading's
    printed extent by half of the narrower one."""
    rows = defaultdict(list)
    for c in block:
        rows[c.row].append(c)
    spans = merged_parent(ws)

    def last_col(c):
        m = spans.get((c.row, c.column))
        last = m.max_col if m else c.column
        while not m and getattr(c.alignment, "horizontal", None) == "centerContinuous":
            nx = ws.cell(c.row, last + 1)
            if nx.value is not None or getattr(nx.alignment, "horizontal", None) != "centerContinuous":
                break
            last += 1
        return last
    heads = {}
    for r, cs in rows.items():
        hs = [c for c in cs if isinstance(c.value, str) and norm(c.value)]
        if len(hs) >= 2 and len(hs) == len(cs) and not any(
                re.search(r"\d", c.value) or c.value.rstrip().endswith(":")
                or len(c.value.split()) > 6 for c in hs):
            heads[r] = [(c, c.column, last_col(c)) for c in hs]
    # a heading row is a table's only when at least two of its headings have
    # figures or dates under them before the next heading row (the property
    # I21 uses): a company name beside a document title heads nothing
    for r in list(heads):
        end = min([h for h in heads if h > r], default=max(rows) + 1)
        under = {c.column for q, cs in rows.items() if r < q < end
                 for c in cs if _num(c.value) or _date(c.value)}
        if sum(any(a <= k <= b for k in under) for _c, a, b in heads[r]) < 2:
            heads[r] = []
    if not any(heads.values()):
        return

    def pieces(c):
        return [t for t in str(c.value).split("\n") if norm(t)]
    for r, cs in sorted(rows.items()):
        above = [h for h in heads if h < r]
        figs = [c for c in cs if _num(c.value)]
        if not above or not figs or r in heads:
            continue
        hrow = heads[max(above)]
        shown = [norm(display(c.value, c.number_format)) for c in figs]
        at = [(pg, ln) for pg, ln in lines if all(t in ln["compact"] for t in shown)]
        if len(at) != 1:
            continue
        pg, ln = at[0]
        over = sorted((q for q in lines if q[0] == pg and q[1]["bottom"] <= ln["top"] + 1),
                      key=lambda q: -q[1]["top"])
        for c, t in zip(figs, shown):
            own = next((h for h, a, b in hrow if a <= c.column <= b), None)
            box = text_spans(ln, t)
            if own is None or len(box) != 1:
                continue
            box = box[0]
            for _pg, hl in over:
                mine = [x for q in pieces(own) for x in text_spans(hl, q)]
                if not mine:
                    continue
                if any(min(m[1], box[1]) - max(m[0], box[0]) > -cw for m in mine):
                    break                        # printed under its own heading
                hit = None
                for h, _a, _b in hrow:
                    if h is own:
                        continue
                    for x in (x for q in pieces(h) for x in text_spans(hl, q)):
                        if min(x[1], box[1]) - max(x[0], box[0]) >= \
                                0.5 * min(x[1] - x[0], box[1] - box[0]):
                            hit = h
                if hit is not None:
                    _ex(out, "I23", f"{ws.title}!{c.coordinate} {t[:16]!r} under {own.value[:20]!r}, "
                                    f"printed under {hit.value[:20]!r}")
                break


def _under(ws, r, k0, k1, ln0, ln1) -> bool:
    """The cell (r, k1), printed on line ln1, stands under the cell (r, k0) of
    line ln0: their printed widths overlap by half of the narrower one."""
    spans = []
    for k, ln in ((k0, ln0), (k1, ln1)):
        v = ws.cell(r, k)
        got = text_spans(ln, v.value if isinstance(v.value, str) else display(v.value, v.number_format))
        if len(got) != 1:
            return False
        spans.append(got[0])
    (a0, a1), (b0, b1) = spans
    return min(a1, b1) - max(a0, b0) >= 0.5 * max(0.1, min(a1 - a0, b1 - b0))


def _drawn_headings(out, ws, cells, pages, parents) -> None:
    """I24 (RUN T21): in a table whose columns the page DRAWS, a figure stands
    under the heading of its own drawn column.

    For each heading row the page draws (`drawn_table.drawn_columns`) and each
    figure printed below it inside ONE of its drawn columns (a figure printed
    once on the page and written once on the sheet): the sheet row above it
    that holds the same headings in the same order names the column each
    heading covers. A figure in another heading's columns is a breach; a
    figure under no heading at all is I21's."""
    import drawn_table as DT
    import structure_geometry as G
    by_text = defaultdict(list)
    by_row = defaultdict(list)
    for c in cells:
        t = norm(c.value if isinstance(c.value, str) else display(c.value, c.number_format))
        by_text[t].append(c)
        by_row[c.row].append((c, t))

    def cover(c):
        m = parents.get((c.row, c.column))
        return c.column, (m.max_col if m else c.column)
    for p in pages:
        if len(p.get("boxes") or []) < 9 or not p.get("lines"):
            continue
        count = Counter(norm(w["text"]) for w in p.get("words") or [])
        lines = sorted(p["lines"], key=lambda ln: ln["top"])
        seen = set()
        for k, head in enumerate(lines):
            below = [ln for ln in lines[k + 1:] if ln["top"] >= head["bottom"] - 1
                     and len(DT.drawn_row(p, ln)) >= 2]
            drawn = DT.drawn_columns(p, head, below)
            if not drawn:
                continue
            ws_ = G._words_of(p, head)
            names = [norm("".join(w["text"] for w in ws_ if a <= (w["x0"] + w["x1"]) / 2 <= b)) for a, b in drawn]
            want = [(i, n) for i, n in enumerate(names) if n]
            heads = []                           # [(sheet row, {drawn column: (first, last)})]
            for r, cs in by_row.items():
                at, got = 0, {}
                for c, t in sorted(cs, key=lambda q: q[0].column):
                    if at < len(want) and t == want[at][1]:
                        got[want[at][0]] = cover(c)
                        at += 1
                if len(got) == len(want) >= 2:
                    heads.append((r, got))
            if not heads:
                continue
            for ln in below:
                row = DT.drawn_row(p, ln)
                for w in G._words_of(p, ln):
                    t = norm(w["text"])
                    if w["id"] in seen or not is_amount_text(w["text"]) or len(t) < 3 or count[t] != 1                             or len(by_text.get(t) or []) != 1:
                        continue
                    b = next((b for b in row if b["x0"] - 1 <= w["x0"] and w["x1"] <= b["x1"] + 1), None)
                    i = next((i for i, (x0, x1) in enumerate(drawn) if b and abs(b["x0"] - x0) <= 2
                              and abs(b["x1"] - x1) <= 2), None)
                    if i is None:
                        continue
                    c = by_text[t][0]
                    over = [got for r, got in heads if r < c.row]
                    if not over:
                        continue
                    seen.add(w["id"])
                    got = over[-1]
                    under = next((j for j, (a, z) in got.items() if a <= c.column <= z), None)
                    if under is not None and under < i and not any(names[under + 1:i + 1]) \
                            and got[under][1] > got[under][0]:
                        continue                 # C22: a title merged over the unnamed columns beside it
                    if under is not None and under != i:
                        _ex(out, "I24", f"{ws.title}!{c.coordinate} {str(c.value)[:16]!r}: the page draws it in "
                                        f"column {i + 1} ({names[i][:14]!r}), the sheet heads it {names[under][:14]!r}")


def _stacked_records(out, ws, cells, lines, parents) -> None:
    """I25 (RUN T21): one cell holds the texts of SEVERAL records (the payees
    of eight fees in the first fee's cell).

    A cell written on two or more lines is read against the printed lines its
    pieces come from, one after the other. It is a breach when
      * two of those printed lines each hold a figure outside the piece, the
        two on one left or right edge and in the piece's own type size, the
        lower line with at least half as many figures as the upper one, and the
        sheet writes the two figures on different rows: the sheet itself calls
        them two records; or
      * two pieces are the same text (`YES` over `YES`): answers of a list."""
    by_text = defaultdict(set)
    for c in cells:
        by_text[norm(c.value if isinstance(c.value, str) else display(c.value, c.number_format))].add(c.row)
    for c in cells:
        if not isinstance(c.value, str) or "\n" not in c.value:
            continue
        pieces = [norm(t) for t in c.value.split("\n") if norm(t)]
        if len(pieces) < 2:
            continue
        m = parents.get((c.row, c.column))
        r0, r1 = c.row, max(m.max_row if m else c.row, c.row + len(pieces) - 1)
        found = None
        for i, (pg, ln) in enumerate(lines):
            if pieces[0] not in ln["compact"]:
                continue
            run, at = [ln], i
            for t in pieces[1:]:
                nxt = next((j for j in range(at + 1, min(at + 4, len(lines)))
                            if lines[j][0] == pg and t in lines[j][1]["compact"]), None)
                if nxt is None:
                    break
                run.append(lines[nxt][1])
                at = nxt
            if len(run) == len(pieces):
                found = run
                break
        if not found:
            continue
        why = "the same text twice" if any(a == b for a, b in zip(pieces, pieces[1:])) else ""
        figs = []                                # (line, x0, x1, sheet rows)
        for k, (ln, t) in enumerate(zip(found, pieces)):
            size = statistics.median([w["bottom"] - w["top"] for w in ln["words"] if norm(w["text"]) in t] or [0])
            for w in ln["words"]:
                if abs(w["bottom"] - w["top"] - size) > 0.1 * size:
                    continue                     # another panel level with it
                n = norm(w["text"])
                if is_quantity_or_date_text(w["text"]) and n not in t:
                    rows = {r for r in by_text.get(n, ()) if r0 <= r <= r1}
                    if rows:
                        figs.append((k, w["x0"], w["x1"], rows))
        many = Counter(f[0] for f in figs)
        for i, a in enumerate(figs):
            for b in figs[i + 1:]:
                if a[0] != b[0] and 2 * many[b[0]] >= many[a[0]] and (abs(a[1] - b[1]) <= 2 or abs(a[2] - b[2]) <= 2) and not a[3] & b[3]:
                    why = why or "its lines stand beside figures the sheet writes on different rows"
        if why:
            _ex(out, "I25", f"{ws.title}!{c.coordinate} {c.value[:50]!r}: {why}")


_WHOLE_FIGURE = re.compile(r"[" + _CUR + r"]?(?:\d{1,3}(?:,\d{3})+|\d+)\.\d{2}")
_FIGURE_IN_TEXT = re.compile(r"[" + _CUR + r"]?\d[\d,]*(?:\.\d+)?%?")


def _broken_figures(out, figures, pages) -> None:
    """I26 (RUN T21): an amount too wide for its drawn box is printed over two
    lines of the box; the sheet holds its halves, not the amount.

    On the page: two words of digits in one smallest box (a form box also holds
    its number), the lower right under the upper, within its width, in its
    height; the upper has a point or a comma, alone it is no whole amount and
    the two together are. A breach when the
    workbook writes the whole amount fewer times than the page prints it AND a
    cell holds the upper half. (A whole amount merely absent is I19's.)"""
    pairs, plain = Counter(), Counter()
    halves = defaultdict(set)
    for p in pages:
        words = [w for w in p.get("words") or [] if re.search(r"\d", str(w.get("text") or ""))]
        for w in words:
            if _WHOLE_FIGURE.fullmatch(str(w["text"])):
                plain[key(amount_value(w["text"]))] += 1
        held = defaultdict(list)
        boxes = p.get("boxes") or []
        for w in words:
            x, y = (w["x0"] + w["x1"]) / 2, (w["top"] + w["bottom"]) / 2
            at = [b for b in boxes if b["x0"] - 1 <= x <= b["x1"] + 1 and b["top"] - 1 <= y <= b["bottom"] + 1]
            if at:
                held[id(min(at, key=lambda b: (b["x1"] - b["x0"]) * (b["bottom"] - b["top"])))].append(w)
        for up, low in ((u, w) for ws_ in held.values() for u in ws_ for w in ws_ if u is not w):
            a, b = str(up["text"]), str(low["text"])
            h = max(0.1, up["bottom"] - up["top"])
            if not re.search(r"[.,]", a) or not re.fullmatch(r"[\d.,]+", b) or _WHOLE_FIGURE.fullmatch(a) or not _WHOLE_FIGURE.fullmatch(a + b) \
                    or abs(low["bottom"] - low["top"] - h) > 0.15 * h \
                    or not 0.4 * h < low["bottom"] - up["bottom"] <= 1.6 * h \
                    or low["x0"] < up["x0"] - 0.3 * h or low["x1"] > up["x1"] + 0.3 * h:
                continue
            v = key(amount_value(a + b))
            pairs[v] += 1
            halves[v].add(a)
    if not pairs:
        return
    written = Counter()
    half_at = defaultdict(list)
    shown_half = {norm(a) for hs in halves.values() for a in hs}
    for ws, c in figures:
        shown = display(c.value, c.number_format)
        if _num(c.value):
            # `$41,300.` is the upper half still, although it equals the whole
            written[key(c.value)] += norm(shown) not in shown_half
        elif not _date(c.value):
            for t in _FIGURE_IN_TEXT.findall(shown):
                if _WHOLE_FIGURE.fullmatch(t):
                    written[key(amount_value(t))] += 1
        half_at[re.sub(r"\D", "", shown) if _num(c.value) else norm(shown)].append(f"{ws.title}!{c.coordinate}")
        if isinstance(c.value, str):
            for t in shown.split():
                half_at[norm(t)].append(f"{ws.title}!{c.coordinate}")
    for v, n in pairs.items():
        where = [x for a in halves[v] for k in (norm(a), re.sub(r"\D", "", a)) for x in half_at.get(k, ())]
        for _ in range(min(n, n + plain[v] - written[v]) if where else 0):
            _ex(out, "I26", f"{where[0]}: the page prints {v:,.2f} over two lines of one box")


def _signs(out, figures, lines) -> None:
    """I27 (RUN T21): a figure the page prints as a minus stands on the sheet
    as a plus, or the other way round.

    Counted per amount over the whole document, so a value written twice is no
    breach: the sheet has MORE of the one sign than the page and FEWER of the
    other. The page's sign is what touches the figure, or a dash word within
    0.4 of its height before it and twice as far (0.8) from anything on the
    left. Any other dash beside a figure (a range, a sentence's dash, a dash
    column, a dash after the figure) can be read both ways: that amount is not
    judged. An amount inside a text cell is as printed and fills the gap."""
    page, unsure = defaultdict(Counter), set()
    for _pg, ln in lines:
        ws_ = ln["words"]
        for i, w in enumerate(ws_):
            t = str(w["text"]).strip()
            v = amount_value(t)
            if not v:
                continue
            if re.match(r"\(?[" + _CUR + r"]\s?[\-−–—]", t):
                v = -abs(v)                      # `$-11.25`: the minus behind the currency sign
            h = max(0.1, w["bottom"] - w["top"])
            prev = ws_[i - 1] if i else None
            if prev is not None and re.fullmatch(r"[\-−–—][" + _CUR + r"]?", str(prev["text"]).strip()):
                left = prev["x0"] - ws_[i - 2]["x1"] if i > 1 else 99 * h
                if v < 0 or w["x0"] - prev["x1"] > 0.4 * h or left < 0.8 * h:
                    unsure.add(round(abs(v), 4))
                v = -abs(v)
            nxt = ws_[i + 1] if i + 1 < len(ws_) else None
            if nxt is not None and DASH.match(str(nxt["text"]).strip()) and nxt["x0"] - w["x1"] < 0.8 * h:
                unsure.add(round(abs(v), 4))
            page[round(abs(v), 4)][v < 0] += 1
    sheet, texts, where = defaultdict(Counter), Counter(), defaultdict(list)
    for ws, c in figures:
        if _num(c.value) and c.value:
            k = round(abs(float(c.value)), 4)
            sheet[k][c.value < 0] += 1
            where[k, c.value < 0].append(f"{ws.title}!{c.coordinate}")
        elif isinstance(c.value, str):
            for t in _FIGURE_IN_TEXT.findall(c.value):
                v = amount_value(t)
                if v:
                    texts[round(abs(v), 4)] += 1
    for k, want in page.items():
        if k in unsure:
            continue
        got = sheet.get(k) or Counter()
        for neg in (True, False):
            n = min(got[not neg] - want[not neg], want[neg] - got[neg] - texts[k])
            for j in range(max(0, n)):
                at = where[k, not neg]
                _ex(out, "I27", f"{at[min(j, len(at) - 1)]}: the page prints {'-' if neg else ''}{k:,.2f}, "
                                f"the sheet writes {'' if neg else '-'}{k:,.2f}")


def _drawn_cell_texts(out, figures, pages) -> None:
    """I28 (RUN T21): the text of a cell of a DRAWN table is not on the sheet
    (a findings table's sentences left out as running prose).

    A drawn table: two or more rows of two or more boxes side by side, level
    and touching, a word in each, on the same left edges. The text of such a
    box (four words of letters or more) is on the sheet when at least half of
    its words stand there with a neighbour: the word right of it, or the one
    right under it (labels wrapped side by side in one box are read down), or
    as a whole line of a cell. What the Layout check lists is still a breach: a table's
    cell is no paragraph."""
    sheet = "|".join(norm(c.value) for _ws, c in figures if isinstance(c.value, str))
    alone = {norm(t) for _ws, c in figures if isinstance(c.value, str) for t in c.value.split("\n")}
    for p in pages:
        boxes = [b for b in p.get("boxes") or [] if b["x1"] - b["x0"] > 8 and b["bottom"] - b["top"] > 5]
        if len(boxes) < 4 or p.get("ocr"):
            continue
        inside = defaultdict(list)
        for w in p.get("words") or []:
            x, y = (w["x0"] + w["x1"]) / 2, (w["top"] + w["bottom"]) / 2
            at = [i for i, b in enumerate(boxes) if b["x0"] <= x <= b["x1"] and b["top"] <= y <= b["bottom"]]
            if at and norm(w.get("text")):
                inside[min(at, key=lambda i: (boxes[i]["x1"] - boxes[i]["x0"])
                           * (boxes[i]["bottom"] - boxes[i]["top"]))].append(w)
        rows = []                                    # boxes side by side, each with a word
        for i in sorted(inside, key=lambda i: (boxes[i]["top"], boxes[i]["x0"])):
            b = boxes[i]
            for row in rows:
                last = boxes[row[-1]]
                if abs(last["top"] - b["top"]) <= 2 and abs(last["bottom"] - b["bottom"]) <= 2 \
                        and -2 <= b["x0"] - last["x1"] <= 4:
                    row.append(i)
                    break
            else:
                rows.append([i])
        rows = [r for r in rows if len(r) >= 2]
        edges = [{round(boxes[i]["x0"] / 3) for i in r} for r in rows]
        for k, row in enumerate(rows):
            if not any(j != k and len(edges[k] & edges[j]) >= 2 for j in range(len(rows))):
                continue
            for i in row:
                if sum(1 for w in inside[i] if _LETTERS.search(str(w["text"]))) < 4:
                    continue
                lns = page_lines(inside[i], bounded=True)
                found = []
                for k2, ln in enumerate(lns):
                    under = lns[k2 + 1]["words"] if k2 + 1 < len(lns) else []
                    for a, b in zip(ln["words"], ln["words"][1:] + [None]):
                        near = [b] * (b is not None) + [w for w in under if w["x0"] < a["x1"] and w["x1"] > a["x0"]]
                        if near or len(ln["words"]) == 1:
                            found.append(norm(a["text"]) in alone or any(
                                norm(a["text"]) + norm(w["text"]) in sheet for w in near))
                if found and 2 * sum(found) < len(found):
                    first = " ".join(str(w["text"]) for w in lns[0]["words"])
                    _ex(out, "I28", f"p{p['page']}: a drawn cell's text is on no sheet: {first[:44]!r}")


PANEL_PARTS = True        # C24 switch (the tests compare it on and off)
LEVEL_BOX = True          # C25 switch
# C26 (run 95) switches: C19's "printed apart" place may be on any page, a
# wrapped text goes on under its first word, one word may be printed in pieces
C26_ANY_PAGE = True
C26_WRAP = True
C26_PIECES = True
C26_NEARER = True
# C27 (run 98): an empty sheet column between two of the line's cells that is
# NOT a page gutter (a gap inside one panel) joins its two sides instead of
# refusing the whole split; the gutter cuts still split
C27_JOIN_CUTS = True
# C28 (run 105): a lone figure across a gutter joins the nearest part beside
# it on the line instead of tying every panel of the line together; a line of
# two parts only (one of them a lone figure) is still never split
C28_LONE_NEIGHBOUR = True


def _panel_parts(ws, placed, ln, page_lines) -> list:
    """RUN T21 7B (checker correction C24): ONE printed line crossing two
    PANELS printed side by side. Organized writes each panel in its own
    columns and its own top-to-bottom order (Phase 1's panel rule), so the two
    panels' halves of one printed line need not share a sheet row; each half
    is a line of its own for I5.

    `placed` = [(cell, x0 on the line or None)]. The line is split where
      * a sheet column between two groups of its cells is EMPTY on every row
        the line's cells use (the sheet's gutter between the panels),
      * every group holds >= 2 cells with a known x (a label and its value),
        or is ONE cell of words with no digit (a panel's own heading); a lone
        figure across a gutter stays tied to the line,
      * the groups stand left to right on the page as in the sheet, and
      * the page has a vertical white gap there at least one text height wide
        that no word within 8 text heights above or below the line enters,
        with at least 3 printed lines on each side of it in that band (a
        panel gutter, not a gap of one line; the two panels' lines need not
        stand level).
    Otherwise the line is one part (unchanged)."""
    cells = [c for c, _x in placed]
    if len(cells) < 3:
        return [cells]
    r0, r1 = min(c.row for c in cells), max(c.row for c in cells)
    used = {o.column for r in range(r0, r1 + 1) for o in ws[r] if o.value not in (None, "")}
    cols = sorted({c.column for c in cells})
    cuts = [k for k in range(cols[0] + 1, cols[-1]) if k not in used]
    if not cuts:
        return [cells]
    groups, start = [], cols[0]
    for k in cuts + [cols[-1] + 1]:
        g = [(c, x) for c, x in placed if start <= c.column < k]
        if g:
            groups.append(g)
        start = k
    def whole(g):
        known = [(c, x) for c, x in g if x is not None]
        return len(known) >= 2 or len(g) == 1 and known and isinstance(g[0][0].value, str) \
            and not any(ch.isdigit() for ch in g[0][0].value)
    h = statistics.median([w["bottom"] - w["top"] for w in ln["words"]] or [0]) or 1.0

    def span(g):
        xs = [x for _c, x in g if x is not None]
        return (min(xs), max(xs)) if xs else None

    def gutter(b0, a_last=None):
        """a page gutter left of `b0`: a white gap of at least one text height
        that no word near the line enters, with 3+ lines on each side."""
        left = [w for w in ln["words"] if w["x0"] < b0 - 0.5]
        if not left:
            return False
        band = [l for l in page_lines if abs(l["top"] - ln["top"]) <= 8 * h]
        g0, g1 = max(w["x1"] for w in left), b0
        if C27_JOIN_CUTS and a_last is not None:
            # C27: the gap is any white strip between the left group's last
            # cell and `b0` that no word of the band covers (a panel's own
            # lines end a little further right or start a little further left
            # than this one line's words)
            ivs = sorted((w["x0"], w["x1"]) for l in band for w in l["words"]
                         if w["x1"] > a_last and w["x0"] < b0)
            cur, best = a_last, None
            for x0, x1 in ivs:
                if x0 - cur >= h and (best is None or x0 - cur > best[1] - best[0]):
                    best = (cur, x0)
                cur = max(cur, x1)
            if b0 - cur >= h and (best is None or b0 - cur > best[1] - best[0]):
                best = (cur, b0)
            if best is None:
                return False
            g0, g1 = best
        if any(w["x0"] < g1 - 0.5 and w["x1"] > g0 + 0.5 for l in band for w in l["words"]):
            return False
        return sum(1 for l in band if any(w["x1"] <= g0 + 0.5 for w in l["words"])) >= 3 and \
            sum(1 for l in band if any(w["x0"] >= g1 - 0.5 for w in l["words"])) >= 3

    if C27_JOIN_CUTS and len(groups) > 2 and all(span(g) for g in groups):
        # join the two sides of every cut that is no page gutter (a gap inside
        # one panel); the line is then split at its gutters only
        k = 0
        while k < len(groups) - 1:
            a, b = span(groups[k]), span(groups[k + 1])
            if a[1] < b[0] and gutter(b[0], a[1]):
                k += 1
            else:
                groups[k:k + 2] = [groups[k] + groups[k + 1]]
    if C28_LONE_NEIGHBOUR and len(groups) > 2 and all(span(g) for g in groups):
        # C28: a group that is no whole part (a lone figure) stays tied to
        # the NEAREST group beside it on the line, not to every panel of it
        k = 0
        while k < len(groups) and len(groups) > 2:
            if whole(groups[k]):
                k += 1
                continue
            s = span(groups[k])
            gl = s[0] - span(groups[k - 1])[1] if k > 0 else None
            gr = span(groups[k + 1])[0] - s[1] if k + 1 < len(groups) else None
            j = k - 1 if gr is None or (gl is not None and gl <= gr) else k + 1
            lo, hi = min(j, k), max(j, k)
            groups[lo:hi + 1] = [groups[lo] + groups[hi]]
            k = 0
    if len(groups) < 2 or not all(whole(g) for g in groups):
        return [cells]
    spans = [span(g) for g in groups]
    if any(a[1] >= b[0] for a, b in zip(spans, spans[1:])):
        return [cells]
    for (_a0, a1), (b0, _b1) in zip(spans, spans[1:]):
        if not gutter(b0, a1):
            return [cells]
    return [[c for c, _x in g] for g in groups]


def _side_by_side_records(placed) -> bool:
    """RUN T21 P1 (checker correction C3): ONE printed line holding several
    records side by side (a list printed in repeated column groups) is
    written by Organized one record per sheet row - that is not a row fault.

    `placed` = [(row, column, x on the line or None)] for the cells read from
    one printed line. True when the cells fall on >= 2 sheet rows and
    - every row holds >= 2 cells whose x is known (a record, not a stray value),
    - every two rows share >= 2 columns (the same columns repeated),
    - the rows' x spans do not overlap (each record is its own stretch of the line),
    - inside each row, columns go left to right as printed.
    A record split over two rows fails: its pieces hold different columns.
    C21 (run 18): a record the reading lost a cell of still counts, when its
    columns are all columns of a whole record of the same line and hold
    figures or dates in both: one line gives one column two figures only when
    it prints two records. (Four-part entries carry the cell's text.)"""
    rows = defaultdict(list)
    figure = defaultdict(dict)
    for r, k, x, *text in placed:
        if x is not None:
            rows[r].append((x, k))
            signs = re.sub(r"[\W_]", "", str(text[0])) if text else ""
            figure[r][k] = 2 * sum(ch.isdigit() for ch in signs) > len(signs)
    if len(rows) < 2 or len({p[0] for p in placed}) != len(rows):
        return False
    spans, cols = [], []
    for r, xk in rows.items():
        xk.sort()
        ks = [k for _x, k in xk]
        if ks != sorted(ks):
            return False
        spans.append((xk[0][0], xk[-1][0]))
        cols.append(set(ks))
    fig = [figure[r] for r in rows]
    best = max(range(len(cols)), key=lambda i: len(cols[i]))

    def lost_cells(i):
        return len(cols[best]) >= 2 and cols[i] <= cols[best] and all(fig[i][k] and fig[best][k] for k in cols[i])
    if any(len(a & b) < 2 and not (a & b and lost_cells(i) and lost_cells(i + 1 + j))
           for i, a in enumerate(cols) for j, b in enumerate(cols[i + 1:])):
        return False
    spans.sort()
    return all(b[0] > a[1] for a, b in zip(spans, spans[1:]))


def _measure_sheets(out, pages, wb, sheets, R, sys_words, kind, suppressed=None):
    """The sheet-side invariants of `measure` (I4-I8, I10-I16, I18)."""
    kept_tokens, removed_tokens, page_tokens = R["kept"], R["removed"], R["page_tokens"]
    all_lines, printed = R["lines"], R["printed"]
    wb_tokens = R["wb_tokens"]
    _i31_printed = None                  # I31: built once, on first use
    # page levels (I4 budget, I18 ceiling)
    budget = ceiling = 0
    for p in pages:
        _lab, _amt, edges, per_block = page_levels(p)
        budget = max(budget, edges)
        ceiling = max([ceiling] + per_block)

    line_by_compact = defaultdict(list)
    for pg, ln in all_lines:
        line_by_compact[ln["compact"]].append((pg, ln))

    def line_of(text, lines=None):
        """The ONE printed line holding this cell text, or None (unknown or ambiguous)."""
        t = norm(text)
        if len(t) < 3:
            return None
        hits = [(pg, ln) for pg, ln in (all_lines if lines is None else lines) if t in ln["compact"]]
        return hits[0] if len(hits) == 1 else None
    # RUN T21 P1: I5 reads the BOUNDED lines (C2), computed here so the
    # job's own self-check (`reading`) is untouched
    # RUN T21 P1 (checker correction C17): the value of a field several lines
    # high is a block of text that reads from its first line; its box as high
    # as the field made it level with whatever is printed beside its middle
    i5_lines = [(p["page"], ln) for p in pages
                for ln in page_lines([tall_fields.first_line(w) for w in p.get("words") or []
                                      if str(w.get("text") or "").strip()], bounded=True)]

    i23_cw = char_width([w for _pg, ln in i5_lines for w in ln["words"]])

    as_printed = _is_as_printed(wb)
    for ws in sheets:
        cells = used_cells(ws)
        parents = merged_parent(ws)
        covered = set()
        for m in ws.merged_cells.ranges:
            for r in range(m.min_row, m.max_row + 1):
                for cc in range(m.min_col, m.max_col + 1):
                    covered.add((r, cc))
        cols_used = {c.column for c in cells}

        # I19 (completeness): a table written with headings and no rows - a
        # block with no figure whose last row is three or more digit-free
        # text cells and is not the sheet's first block
        rowcells = defaultdict(list)
        for c in cells:
            rowcells[c.row].append(c)

        # RUN T21 P4 (checker correction): a heading cell holds a LETTER - a
        # cell of tick boxes or a lone sign (`□`, `$`) is a mark of a record,
        # so a row of them under headings is a row, not more headings
        def heading(cs):
            return len(cs) >= 3 and all(isinstance(c.value, str) and not re.search(r"\d", c.value)
                                        and re.search(r"[^\W\d_]", c.value) for c in cs)

        def figure(c):
            v = c.value
            if isinstance(v, (int, float)) or hasattr(v, "year"):
                return True
            return isinstance(v, str) and re.fullmatch(r"[-+($]*\d[\d,./:-]*\)?%?", v.strip()) is not None
        for r, cs in rowcells.items():
            if not heading(cs) or r == min(rowcells):
                continue
            # RUN T20 P6: a heading printed over two or three lines is ONE
            # heading - judged once, by the row under its last line
            if heading(rowcells.get(r - 1, [])):
                continue
            end = r
            while heading(rowcells.get(end + 1, [])) and end - r < 2:
                end += 1
            nxt = rowcells.get(end + 1, [])
            # RUN T21 P4 (checker correction): a lone text row right under the
            # headings, directly followed by a row holding a figure, is a group
            # label or a record's own first line (`Pre-Tax Deductions`, a
            # transaction's description over its amounts): the rows are there.
            # Only in the headings' FIRST column: a lone word further right is
            # a heading word that fell one row low (`YTD`), not a group label
            lone = (len(nxt) == 1 and isinstance(nxt[0].value, str)
                    and not re.search(r"\d", nxt[0].value))
            if (lone and nxt[0].column <= min(c.column for c in cs)
                    and any(figure(c) for c in rowcells.get(end + 2, []))):
                continue
            if (not nxt or heading(nxt) or lone) and not _printed_empty(rowcells.get(end, []), nxt,
                                                                         all_lines):
                _ex(out, "I19", f"{ws.title} row {r}: headings with no rows under them")

        # I11 merged numbers / dates
        for k, ex in merged_figures(ws, parents):
            _ex(out, k, ex)

        # I4 column budget, I18 ceiling per block
        if pages and len(cols_used) > budget:
            _ex(out, "I4", f"{ws.title}: {len(cols_used)} columns, page edges allow {budget}")
        # a column that earns no place: two neighbouring used columns of the
        # sheet that no row fills both of fold into one (a margin, an indent
        # or a split edge made a second column; phase 1 rule 4)
        rows_of = defaultdict(set)
        for c in cells:
            if (c.row, c.column) in covered and (c.row, c.column) not in parents:
                continue
            rows_of[c.column].add(c.row)
        cs = sorted(rows_of)
        for x, y in zip(cs, cs[1:]):
            if len(rows_of[x]) >= 2 and len(rows_of[y]) >= 2 and not rows_of[x] & rows_of[y]:
                _ex(out, "I4", f"{ws.title}: columns {x} and {y} share no row")
        for b in sheet_blocks(ws):
            n = len({c.column for c in b})
            if pages and ceiling and n > ceiling:
                _ex(out, "I18", f"{ws.title} rows {b[0].row}-{b[-1].row}: {n} columns, ceiling {ceiling}")

        # I21 (RUN T21) orphan value
        # (a) figures named by nothing: blocks bridged over merged heading
        # rows (C9); (b) headings with no values: plain blocks, as before
        for b in sheet_blocks(ws, bridge_merges=True):
            _orphans(out, ws, b, all_lines, heads=False)
            _wrong_heading(out, ws, b, i5_lines, i23_cw)     # I23 (RUN T21)
        for b in sheet_blocks(ws):
            _orphans(out, ws, b, all_lines, figures=False)

        if pages:
            _drawn_headings(out, ws, cells, pages, parents)     # I24 (RUN T21)
            _stacked_records(out, ws, cells, i5_lines, parents)     # I25 (RUN T21)
    if pages:
        figures = [(ws, c) for ws in sheets for c in used_cells(ws)]
        _broken_figures(out, figures, pages)                    # I26 (RUN T21)
        _signs(out, figures, i5_lines)                          # I27 (RUN T21)
        _drawn_cell_texts(out, figures, pages)                  # I28 (RUN T21)

        # I12 alignment, I13 indent base
        for b in sheet_blocks(ws):
            bycol = defaultdict(list)
            for c in b:
                bycol[c.column].append(c)
            for col, cs in bycol.items():
                dates = [c for c in cs if _date(c.value)]
                figures = sum(1 for c in cs if _num(c.value))
                for c in cs:
                    h = c.alignment.horizontal if c.has_style else None
                    span = (c.row, c.column) in parents and parents[(c.row, c.column)].max_col > c.column
                    if isinstance(c.value, str) and DASH.match(c.value.strip()) and figures >= 2 and h != "right":
                        _ex(out, "I12", f"{ws.title}!{c.coordinate} dash among figures {h or 'general'}")
                    elif _num(c.value) and h not in (None, "general", "right"):
                        _ex(out, "I12", f"{ws.title}!{c.coordinate} number {h}")
                    elif _date(c.value) and len(dates) >= 2 and h != "left":
                        _ex(out, "I12", f"{ws.title}!{c.coordinate} table date {h or 'general'}")
                    elif isinstance(c.value, str) and not DASH.match(c.value.strip()) \
                            and h in ("right", "center", "centerContinuous", "justify", "distributed") \
                            and not (h in ("center", "centerContinuous") and (span or h == "centerContinuous")):
                        _ex(out, "I12", f"{ws.title}!{c.coordinate} text {h}: {c.value[:30]}")
                msg = ragged_figures(cs)               # I30 (RUN T22 D4)
                if msg:
                    _ex(out, "I30", f"{ws.title} col {col} rows {cs[0].row}-{cs[-1].row}: {msg}")
                labels = [c for c in cs if isinstance(c.value, str) and not re.search(r"\d", c.value)]
                if len(labels) >= 2:
                    ind = min((c.alignment.indent or 0) if c.has_style else 0 for c in labels)
                    if ind > 0:
                        _ex(out, "I13", f"{ws.title} col {col} rows {labels[0].row}-{labels[-1].row}: base indent {ind}")

        # per cell
        for c in cells:
            v = c.value
            if (c.row, c.column) in covered and (c.row, c.column) not in parents:
                continue
            s = str(v).strip()
            found = cell_checks(ws, c, R, sys_words, bool(pages))
            for k, ex in found:
                _ex(out, k, ex)
            if _num(v) or _date(v):
                continue
            # I15: an identifier stays text with Excel's marker suppressed
            if not any(k == "I15" for k, _e in found) and suppressed is not None and len(s) >= 2 \
                    and IDENT.match(s) and wb.worksheets.index(ws) not in suppressed:
                _ex(out, "I15", f"{ws.title}!{c.coordinate} identifier {s[:20]!r} shows Excel's marker")
            # I10 furniture as value
            toks = [t.casefold() for t in _LETTERS.findall(s) if len(t) >= 3]
            if toks and pages and all(t in removed_tokens and t not in kept_tokens for t in toks):
                _ex(out, "I10", f"{ws.title}!{c.coordinate} {s[:30]!r}")
            elif LETTER_SPACED.search(s):         # single characters at regular gaps: a logo, a badge
                _ex(out, "I10", f"{ws.title}!{c.coordinate} letter-spaced {s[:30]!r}")
            # I7 junk
            if not is_flagged(c) and _junk(s, wb_tokens):
                _ex(out, "I7", f"{ws.title}!{c.coordinate} {s[:30]!r}")
            # I22 (RUN T21) joined fact: a separator the page does not print
            # there joins two printed pieces into one cell
            if pages and JOIN_SEP.search(s):
                parts = [p for p in JOIN_SEP.split(s) if len(norm(p)) >= 2]
                # RUN T21 P3 (stricter): a LABEL after the mark (`<date> |
                # Ref:`) is a fact of its own whose value stands elsewhere,
                # even where the page prints the mark itself
                # RUN T21 P3 run 55 (stricter, gate honesty of run 54): a lone
                # pair mark between two pieces of two or more characters is a
                # fact boundary whether or not the page prints it (57 of 57
                # printed-mark cells on DEV Organized were two facts or, once,
                # two parts of an address - counted too: two cells hold it as well)
                if len(parts) >= 2:
                    _ex(out, "I22", f"{ws.title}!{c.coordinate} {s[:40]!r}")
            # I14 one line stays one line
            if c.has_style and c.alignment.wrap_text and "\n" not in s and len(norm(s)) >= 3 \
                    and any(norm(s) in ln["compact"] for _pg, ln in all_lines):
                _ex(out, "I14", f"{ws.title}!{c.coordinate} {s[:30]!r}")

        # I5 same line, same row
        mapped = defaultdict(list)
        line_of_cell = {}
        pending = []
        for c in cells:
            if isinstance(c.value, str) and "\n" in c.value:
                continue
            hit = line_of(display(c.value, c.number_format) if not isinstance(c.value, str) else c.value,
                          i5_lines)
            if hit:
                mapped[(hit[0], id(hit[1]))].append(c)
                line_of_cell[(c.row, c.column)] = (hit[0], id(hit[1]))
            else:
                pending.append(c)
        # column order follows page position: along a sheet row, the cells
        # read from the page go left to right as printed; a field printed on
        # a record's next line further LEFT than the column before it is out
        # of place (it belongs by its horizontal position)
        lines_by_id = {(pg, id(ln)): ln for pg, ln in i5_lines}
        by_row = defaultdict(list)

        def _x_of(ln, t):
            return text_x(ln, t)
        for (r, k), lid in line_of_cell.items():
            ln = lines_by_id[lid]
            t = norm(ws.cell(r, k).value if isinstance(ws.cell(r, k).value, str)
                     else display(ws.cell(r, k).value, ws.cell(r, k).number_format))
            x = _x_of(ln, t)
            if x is not None:
                by_row[r].append((k, lid, x, ln["top"]))
        # a text or figure printed on several lines: RUN T20 P2 - first the
        # one candidate line printed within 1.6 line heights of a line THIS
        # sheet row's other cells were read from (a date repeated on every
        # record's continuation line); else (P0) the one line among them
        # that a cell within two sheet rows of it was read from
        row_txt = defaultdict(list)
        for o in cells:
            row_txt[o.row].append((o, norm(o.value if isinstance(o.value, str)
                                           else display(o.value, o.number_format))))
        # RUN T21 P1 (checker correction C12): As Printed writes the pages in
        # order, so a sheet row lies on a page between those of the nearest
        # rows above and below it that were read from ONE printed line; a
        # candidate on another page is not where this cell was read
        row_pages = defaultdict(set)
        for (r, _k), lid in line_of_cell.items():
            row_pages[r].add(lid[0])
        known = sorted(row_pages)

        def pages_at(r):
            if r in row_pages:
                return min(row_pages[r]), max(row_pages[r])
            i = bisect.bisect_left(known, r)
            lo = max(row_pages[known[i - 1]]) if i else 0
            hi = min(row_pages[known[i]]) if i < len(known) else 10 ** 9
            return (lo, hi) if lo <= hi else (0, 10 ** 9)
        all_txt = {m for cs0 in row_txt.values() for _o, m in cs0 if m}
        for c in pending:
            t = norm(display(c.value, c.number_format) if not isinstance(c.value, str) else c.value)
            if len(t) < (2 if _num(c.value) else 3):
                continue
            cand = {(pg, id(ln)) for pg, ln in i5_lines if t in ln["compact"]}
            if len(cand) < 2:
                continue
            # RUN T21 P1 (checker correction C14): a line whose every print of
            # this text lies inside a LONGER cell (`Total` in `Total Due`) was
            # read into that cell, not into this one
            longer = [m for m in all_txt if len(m) > len(t) and t in m]
            cand = {l for l in cand if not any(
                m in lines_by_id[l]["compact"]
                and lines_by_id[l]["compact"].count(t) <= lines_by_id[l]["compact"].count(m) * m.count(t)
                for m in longer)} or cand
            if as_printed:
                lo, hi = pages_at(c.row)
                cand = {l for l in cand if lo <= l[0] <= hi} or cand
            # RUN T21 P1 (checker correction C4): a value printed on several
            # lines belongs to the one among them that prints the most of its
            # OWN sheet row's other values (strictly more than any other, and
            # at least two). Before, the "near" rule below took the line of a
            # neighbouring row when this row's values were all repeated
            # (an id or date shared by consecutive records), a false I5.
            mates = [m for o, m in row_txt[c.row] if o is not c and len(m) >= 2]
            score = sorted(((sum(1 for m in mates if m in lines_by_id[l]["compact"]), l) for l in cand),
                           key=lambda q: -q[0]) + [(0, None)]
            # (only for a value written ONCE on its row: a row holding the
            # same date twice, as a group's date and a record's own, cannot
            # put both on the record line's one printing)
            # As Printed only: Organized writes a group's value (a check
            # date) on every record row, and a record line printing the same
            # date would claim it
            if as_printed and t not in mates and score[0][0] >= 2 and score[0][0] > score[1][0]:
                lid = score[0][1]
                mapped[lid].append(c)
                x = _x_of(lines_by_id[lid], t)
                if x is not None:
                    by_row[c.row].append((c.column, lid, x, lines_by_id[lid]["top"]))
                continue
            row_lines = {lid for _k, lid, _x, _t in by_row.get(c.row, [])}
            hits = set()
            for pg, lidn in cand:
                ln = lines_by_id[(pg, lidn)]
                for lid in row_lines:
                    m = lines_by_id[lid]
                    if lid[0] == pg and abs(ln["top"] - m["top"]) <= 1.6 * max(1.0, m["bottom"] - m["top"]):
                        hits.add((pg, lidn))
            if len(hits) == 1:
                lid = hits.pop()
                mapped[lid].append(c)
                x = _x_of(lines_by_id[lid], t)
                if x is not None:
                    by_row[c.row].append((c.column, lid, x, lines_by_id[lid]["top"]))
                continue
            # RUN T21 P1 (checker correction C13): a neighbouring row's line
            # is this cell's only if no other candidate prints MORE of this
            # row's own values (`CHECK DATE:` beside a date belongs to a line
            # printing both, not to the record above that holds the date too)
            best = max((q for q, _l in score if _l in cand), default=0)
            own = {l for q, l in score if q == best and l in cand} if best else cand
            # C15: when those lines print the WHOLE sheet row, it is the one
            # (or those) with the least other text on it
            if as_printed and best == len(mates):
                left = {l: len(lines_by_id[l]["compact"]) for l in own}
                own = {l for l in own if left[l] == min(left.values())}
            near = {line_of_cell[(r, k)] for (r, k) in line_of_cell if abs(r - c.row) <= 2} & own
            if len(near) == 1:
                mapped[near.pop()].append(c)
        # RUN T20 P2 (the gate's property, refined from P0's pairwise test):
        # a row's MAIN line is the line most of its cells were read from;
        # lines printed ABOVE it are group headings (leading columns, any
        # x); a field printed on a line BELOW it belongs immediately after
        # the nearest main-line column starting left of the FIELD's start
        # (its line's first word: the field's own label). Main-line cells go
        # left to right as printed.
        for r, xs in by_row.items():
            kc = defaultdict(list)
            for k, lid, _x, _t in xs:
                kc[lid].append(k)
            # a group heading: printed above the row's other lines, its
            # cells in columns before all of theirs (leading columns)
            lead = {l for l in kc if len(kc) > 1 and all(
                max(kc[l]) < min(kc[o]) and lines_by_id[l]["top"] < lines_by_id[o]["top"]
                for o in kc if o != l)}
            cand = [l for l in kc if l not in lead]
            if not cand:
                continue
            main = max(cand, key=lambda l: (len(kc[l]), -lines_by_id[l]["top"]))
            mains = sorted((k, x) for k, lid, x, _t in xs if lid == main)
            mtop = lines_by_id[main]["top"]
            for (k0, x0), (k1, x1) in zip(mains, mains[1:]):
                if x1 < x0 - 3:
                    _ex(out, "I5", f"{ws.title} row {r}: column {k1} printed left of column {k0}")
            for k, lid, x, t in xs:
                if lid == main or lid[0] != main[0] or t <= mtop:
                    continue
                ln = lines_by_id[lid]
                start = min(x, ln["words"][0]["x0"]) if sum(1 for q in xs if q[1] == lid) == 1 else x
                # RUN T21 7B (checker correction C30): the words before the
                # field on its line are its own label only if they are not the
                # CONTINUATION of a wrapped cell in an earlier column (its text
                # begins on a line above: a box label's second line, a name
                # and address block); then the field starts at itself
                if C30_WRAPPED_LEAD and start < x - 3:
                    pre = norm("".join(str(w["text"]) for w in ln["words"] if w["x0"] < x - 3))
                    if pre and any(m.find(pre) > 0 for rr in range(r - 2, r + 3)
                                   for o, m in row_txt.get(rr, []) if o.column < k):
                        start = x
                # RUN T21 P1 (checker correction C16): a value printed UNDER its
                # own label and written in the column right after it is in
                # place, also when it starts a few points left of the label
                prev = max((km for km, _x in mains if km < k), default=None)
                if prev is not None and _under(ws, r, prev, k, lines_by_id[main], ln) \
                        and not any(km < prev and xm > start + 3 for km, xm in mains) \
                        and not any(km > k and xm <= start - 3 for km, xm in mains):
                    continue
                if any(km < k and xm > start + 3 for km, xm in mains) or \
                        any(km > k and xm <= start - 3 for km, xm in mains):
                    _ex(out, "I5", f"{ws.title} row {r}: column {k} printed left of column "
                                   f"{min((km for km, xm in mains if xm > start + 3), default=k)} "
                                   f"on the next line")
        xs_of = {}
        for lid, cs0 in mapped.items():
            ln = lines_by_id[lid]
            for c in cs0:
                t = norm(c.value if isinstance(c.value, str) else display(c.value, c.number_format))
                xs_of[(c.row, c.column, lid)] = _x_of(ln, t)
        # RUN T21 P1 (checker correction C18): a value printed on several lines
        # and tied to a line whose own sheet row already holds it is that
        # value's OTHER print - when the page prints it at least as often as
        # the sheet writes it, and another line printing it was read into this
        # cell's row or into no other row. A value written more often than
        # printed, or missing from the row of its other line, stays a fault
        line_rows = {lid: {c.row for c in cs} for lid, cs in mapped.items()}

        def other_print(c, home, lid):
            t = text_of(c)
            ln = lines_by_id[lid]
            at_home = sum(m.count(t) for o, m in row_txt[home] if o is not c)
            if C26_NEARER and at_home < ln["compact"].count(t):
                # C26 (run 95): the line's print is the cell tied to the same
                # line NEARER its home row than this one (that cell is still
                # judged itself; this one is another print)
                at_home += sum(1 for o in mapped[lid] if o is not c and o.row != home
                               and text_of(o) == t and abs(o.row - home) < abs(c.row - home))
            if not t or at_home < ln["compact"].count(t):
                return False
            if printed_apart(c, lid, t):
                return True
            if sum(l["compact"].count(t) for _p, l in i5_lines) < \
                    sum(m.count(t) for cs0 in row_txt.values() for _o, m in cs0):
                return False
            slack = 0 if as_printed else 1
            return any(
                t in l["compact"] and (pg, id(l)) != lid
                and all(abs(r - c.row) <= slack for r in line_rows.get((pg, id(l)), ()))
                for pg, l in i5_lines)

        def other_reading(c, home, lid):
            """C20 (run 18): on a page read from a picture, a value the sheet
            already holds on the row of the line printing it, written once
            more on THIS row, whose own line shows something no cell of the
            row holds, between the row's neighbouring cells: the engine read
            that place differently (a reading matter: I2, I3, I7), no value
            changed rows. A value MOVED is missing from its line's row, so a
            swap stays a fault."""
            t = text_of(c)
            if not any(ch.isdigit() for ch in t) or not any(t in m for o, m in row_txt[home] if o is not c):
                return False                     # (figures and dates only: a word may be printed twice)
            pg = lid[0]
            for oid, ocs in mapped.items():
                if oid == lid or oid[0] != pg:
                    continue
                at = sorted((o.column, x) for o in ocs if o.row == c.row
                            for x in [xs_of.get((o.row, o.column, oid))] if x is not None)
                if not at:
                    continue
                lo = max((x for k, x in at if k < c.column), default=None)
                hi = min((x for k, x in at if k > c.column), default=float("inf"))
                held = [m for o, m in row_txt[c.row] if m]
                for w in lines_by_id[oid]["words"]:
                    q = norm(w["text"])
                    if w.get("origin") != "ocr" or len(q) < 2 or any(q in m for m in held):
                        continue
                    if w["x0"] < hi and (lo is None or w["x0"] > lo) and                             any(ch.isdigit() for ch in q):
                        return True
            return False

        def printed_apart(c, lid, t):
            """C19: the cell's words stand together in ANOTHER place of the
            page, over two lines, stacked or beside larger type, so that no
            one line holds the text - in at least as many such places as the
            sheet has cells with it beyond those the claimed line gave.
            Letters only: a figure is never excused this way."""
            raw = str(c.value).split()
            if any(ch.isdigit() for ch in str(c.value)) and not any(
                    len(re.sub(r"[^A-Za-z]", "", q)) >= 4 for q in raw):
                return False
            ln = lines_by_id[lid]
            need = sum(1 for cs0 in row_txt.values() for _o, m in cs0 if m == t) - ln["compact"].count(t)
            taken = set()
            on_line = {id(w) for w in ln["words"]}
            # RUN T21 7B run 95 (C26): the other place may be on ANY page of
            # the document (a footnote every page repeats; Organized writes
            # each print where its page is)
            ws = [w for pg, l in i5_lines if (pg == lid[0] or C26_ANY_PAGE)
                  for w in l["words"] if id(w) not in on_line]
            toks = [norm(q) for q in raw] if len(raw) > 1 else list(norm(raw[0])) if raw else []
            if len(toks) < 2:
                return False

            def near(a, b, first):
                h = max(a["bottom"] - a["top"], b["bottom"] - b["top"], 1.0)
                dy = max(a["top"], b["top"]) - min(a["bottom"], b["bottom"])
                dx = max(a["x0"], b["x0"]) - min(a["x1"], b["x1"])
                below = b["top"] > a["top"] + 0.4 * h
                # C26: a wrapped text goes on at the next line's start, under
                # the text's FIRST word
                wrap = C26_WRAP and below and abs(b["x0"] - first["x0"]) <= h
                return dy <= 0.8 * h and (dx <= h or below and dx <= 8 * h or wrap)

            def walk(w0, pieces):
                at, used = w0, {id(w0)}
                for q in pieces:
                    nxt = [w for w in ws if id(w) not in used | taken and norm(w["text"]) == q and near(at, w, w0)]
                    if not nxt:
                        return None
                    at = min(nxt, key=lambda w: abs(w["x0"] - at["x1"]) + 3 * abs(w["top"] - at["top"]))
                    used.add(id(at))
                return used

            whole = norm(raw[0]) if len(raw) == 1 else ""
            for w0 in ws:
                if id(w0) in taken:
                    continue
                q0 = norm(w0["text"])
                if q0 == toks[0]:
                    used = walk(w0, toks[1:])
                elif C26_PIECES and whole and len(q0) >= 2 and len(q0) < len(whole) \
                        and whole.startswith(q0):
                    # C26: ONE word printed in pieces (a caption broken over
                    # two short lines): each piece two letters or more
                    rest, used = whole[len(q0):], None
                    for w1 in ws:
                        q1 = norm(w1["text"])
                        if id(w1) != id(w0) and len(q1) >= 2 and rest == q1 and id(w1) not in taken \
                                and near(w0, w1, w0):
                            used = {id(w0), id(w1)}
                            break
                else:
                    continue
                if used:
                    taken |= used
                    need -= 1
                    if need <= 0:
                        return True
            return False

        def text_of(c):
            return norm(c.value if isinstance(c.value, str) else display(c.value, c.number_format))
        for lid, cs in mapped.items():
            ln = lines_by_id[lid]
            # RUN T20 P2: a value repeated down its column on consecutive
            # rows (a group heading written on every row it heads) is ONE
            # placement - its first row
            seen_fill, keep = {}, []
            for c in sorted(cs, key=lambda c: c.row):
                fk = (c.column, str(c.value))
                if fk in seen_fill and c.row - seen_fill[fk] <= 1:
                    seen_fill[fk] = c.row
                    continue
                seen_fill[fk] = c.row
                keep.append(c)
            cs = keep
            if len(cs) < 2:
                continue
            if not as_printed and _side_by_side_records(
                    [(c.row, c.column, xs_of.get((c.row, c.column, lid)), text_of(c)) for c in cs]):
                continue
            parts = [cs] if as_printed or not PANEL_PARTS else _panel_parts(
                ws, [(c, xs_of.get((c.row, c.column, lid))) for c in cs], ln,
                [l for pg, l in i5_lines if pg == lid[0]])
            for group in (g for part in parts for g in _same_height(
                    [(c, (level_box if LEVEL_BOX else text_box)(ln, c.value if isinstance(c.value, str)
                                  else display(c.value, c.number_format))) for c in part])):
                rows = Counter(c.row for c in group)
                home = rows.most_common(1)[0][0]
                for c in group:
                    if (as_printed and c.row != home) or (not as_printed and abs(c.row - home) > 1):
                        if other_print(c, home, lid) or other_reading(c, home, lid):
                            continue
                        _ex(out, "I5", f"{ws.title}!{c.coordinate} row {c.row}, its line is on row {home}")

        # I6 style: bold and size against the words of the cell's line
        _i6_cache = {}
        for c in cells:
            if not isinstance(c.value, str) or not c.has_style:
                continue
            # RUN T20 P4 (attempt 2, stated): a cell carrying the page's line
            # breaks holds several printed lines - it is judged by its FIRST
            # line (the whole text on one line is another printing of it)
            first = c.value.split("\n")[0]
            hit = line_of(first)
            if not hit:
                continue
            # the cell's words are the
            # SHORTEST run of consecutive line words that spells its text,
            # not every line word whose text occurs inside it (a box number
            # "1" or "4" printed 4 pt on the line matched inside "$14,210.")
            # A text printed twice on its line cannot say which copy the
            # cell is (unknown, as I5 treats it)
            if hit[1]["compact"].count(norm(first)) > 1:
                continue
            # ... nor a text the page prints in several places in different
            # styles (which printing the cell is cannot be told from its text)
            _sts = _printed_styles(pages, first, _i6_cache)
            if _styles_differ(_sts):
                continue
            # ... and a cell styled like the printing of its text found word
            # for word is right whatever line the grouping matched
            if c.font.sz and any(bool(c.font.b) == b and s and abs(float(c.font.sz) - s) <= 0.25 * s
                                 for b, s in _sts):
                continue
            ws_ = _spelling_run(hit[1]["words"], norm(first))
            # the printing matched must spell the cell with the same letter
            # case ("Payment card" is not the heading "Payment Card")
            if re.sub(r"\s+", "", first) not in "".join(re.sub(r"\s+", "", str(w["text"])) for w in ws_):
                continue
            ws_ = [w for w in ws_ if w.get("origin") == "text" and not w.get("style_unknown")]
            if not ws_:
                continue
            bold = sum(1 for w in ws_ if w.get("bold")) * 2 > len(ws_)
            if bool(c.font.b) != bold:
                _ex(out, "I6", f"{ws.title}!{c.coordinate} bold {bool(c.font.b)} page {bold}: {c.value[:25]}")
            size = statistics.median(float(w.get("size") or 0) for w in ws_)
            if size and c.font.sz and abs(float(c.font.sz) - size) > 0.25 * size:
                _ex(out, "I6", f"{ws.title}!{c.coordinate} size {c.font.sz} page {size:.1f}")

        # I31 figure colour (RUN T22 D5): every printing of a figure in one
        # colour -> its cell's font carries that colour (filled rows included)
        if _i31_printed is None:
            _i31_printed = printed_figure_colours(pages)
        if _i31_printed:
            for c in cells:
                msg = figure_colour_breach(c, _i31_printed)
                if msg:
                    _ex(out, "I31", f"{ws.title}!{c.coordinate} {msg}")

        # I8 flag sanity
        for c in cells:
            if not is_marked(c):
                continue
            # a label marked as a value: text with no digit, printed as such,
            # and no note that two readings of it disagree
            disagree = re.search(r"second reading|reading says|readings? (?:differ|disagree)",
                                 c.comment.text, re.I)
            if isinstance(c.value, str) and not re.search(r"\d", c.value) and norm(c.value) and \
                    not disagree and any(norm(c.value) in ln["compact"] for _pg, ln in all_lines):
                _ex(out, "I8", f"{ws.title}!{c.coordinate} label flagged: {c.value[:30]}")
            elif _num(c.value):
                k = adds_up(ws, c)
                if k:
                    _ex(out, "I8", f"{ws.title}!{c.coordinate} {c.value} = sum of {k} figures above, flagged")

    # I16 widths, every sheet
    for ws in wb.worksheets:
        widths = _widths(ws)
        cells = used_cells(ws)
        filled = {(c.row, c.column) for c in cells}
        for col in sorted({c.column for c in cells}):
            if col not in widths:
                _ex(out, "I16", f"{ws.title} column {col}: no width")
        parents = merged_parent(ws)
        for c in cells:
            if not isinstance(c.value, str) or (c.has_style and c.alignment.wrap_text):
                continue
            span = parents.get((c.row, c.column))
            last = span.max_col if span else c.column
            if (c.row, last + 1) not in filled:
                continue
            w = sum(widths.get(k, 8.43) for k in range(c.column, last + 1))
            sz = float(c.font.sz or 11) if c.has_style else 11.0
            need = max(len(x) for x in c.value.split("\n")) * sz / 11.0 * (1.1 if c.has_style and c.font.b else 1.0)
            if need > w + 1:
                _ex(out, "I16", f"{ws.title}!{c.coordinate} cut: {len(c.value)} chars in width {w:.0f}")
    return out


def _widths(ws) -> dict:
    """column index -> width, for the columns the sheet sets a width on."""
    from openpyxl.utils import column_index_from_string
    out = {}
    for k, d in ws.column_dimensions.items():
        if d.width is None or not (d.customWidth or d.width):
            continue
        lo = d.min or column_index_from_string(k)
        hi = d.max or lo
        for i in range(lo, hi + 1):
            out[i] = float(d.width)
    return out


def _is_as_printed(wb) -> bool:
    return bool(getattr(wb, "_t20_as_printed", False))


#: RUN T21 P4 (checker corrections): marks a page prints in order - a number
#: masked but for its last figures (`***-**-4821`), a letter or a sign in
#: brackets (`(B)`, `EY (%)`)
MASKED = re.compile(r"[*•#xX][*•#xX\-. ]{2,}\d{2,}")
BRACKETED = re.compile(r"\((?:\w{1,3}|[$%£€#])\)")


def _junk(s: str, wb_tokens) -> bool:
    """Text not shaped like words or numbers (character classes), or a word
    whose letters differ from another word of the file only by a diacritic."""
    t = s.strip()
    if not t or DASH.match(t):
        return False
    if MASKED.fullmatch(t):
        return False
    t = BRACKETED.sub(" ", t).strip()
    if not t:
        return False
    alnum = sum(ch.isalnum() for ch in t)
    if alnum == 0 and len(t.replace(" ", "")) <= 2:
        return False                  # a mark: "$", "%", ":", "- -" ...
    if alnum / len(t.replace(" ", "")) < 0.5:
        return True
    # ✓ is the symbol a ticked box is written as (RUN T20 P5 rule 5, checkboxes.TICKED)
    if any(unicodedata.category(ch) in ("Sm", "So", "Co", "Cn") and ch not in "|+=<>%°©®±×÷§¶•™✓" for ch in t):
        return True
    for w in _LETTERS.findall(t):
        if any(ord(ch) > 127 for ch in w) and any(ord(ch) < 128 for ch in w):
            plain = "".join(ch for ch in unicodedata.normalize("NFD", w) if not unicodedata.combining(ch))
            if plain != w and plain.casefold() in wb_tokens:
                return True
    return False


def cross(org, ap) -> dict:
    """I17: Organized against As Printed of the same document(s): the same
    multiset of numbers and of words, the same number of amount levels, and
    column counts within a ratio of 2."""
    out = {"breaches": 0, "examples": []}

    def bag(wb):
        nums, words, levels, cols = Counter(), Counter(), 0, 0
        for ws in doc_sheets(wb):
            colnums = Counter()
            cs = used_cells(ws)
            cols = max(cols, len({c.column for c in cs}))
            for c in cs:
                if _num(c.value):
                    nums[key(c.value)] += 1
                    colnums[c.column] += 1
                elif isinstance(c.value, str):
                    words.update(t.casefold() for t in _LETTERS.findall(c.value))
                    if is_amount_text(c.value.strip()):
                        nums[key(amount_value(c.value.strip()))] += 1
            levels = max(levels, sum(1 for n in colnums.values() if n >= 2))
        return nums, words, levels, cols
    a, b = bag(org), bag(ap)
    dn = (a[0] - b[0]) + (b[0] - a[0])
    for k, n in list(dn.items())[:4]:
        out["examples"].append(f"number {k} x{n} in one download only")
    out["breaches"] += sum(dn.values())
    dw = (a[1] - b[1]) + (b[1] - a[1])
    out["breaches"] += sum(dw.values())
    out["examples"] += [f"word {k!r} x{n} in one download only" for k, n in list(dw.items())[:3]]
    if a[2] != b[2]:
        out["breaches"] += 1
        out["examples"].append(f"amount levels: Organized {a[2]}, As Printed {b[2]}")
    if min(a[3], b[3]) and max(a[3], b[3]) / min(a[3], b[3]) > 2:
        out["breaches"] += 1
        out["examples"].append(f"columns: Organized {a[3]}, As Printed {b[3]}")
    return out
