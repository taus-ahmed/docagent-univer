#: A column gutter is derived from the PAGE, not fixed and not per line.
#:
#: A fixed threshold cannot work: INV-2024-0031's two note columns sit 122pt
#: apart, while the Closing Disclosure's five-party contact matrix packs its
#: columns 10-26pt apart. A constant of 24pt read that matrix as one
#: continuous line, so an email in the third column ran on into the fourth
#: column's and matched nothing.
#:
#: Per LINE does not work either, and the way it fails is instructive: on a
#: line that is nothing but one-word cells — a row of five email addresses —
#: EVERY gap is a gutter, so the line's median gap is itself a gutter and the
#: threshold lands above all of them.
#:
#: The page is the right scale. The ordinary gap between two words of the same
#: phrase is a property of the font and is remarkably stable (1.5-2.6pt on both
#: documents), and most gaps on a page are of that kind, so the page's median
#: gap measures word spacing while the line's may not.
GUTTER_MULTIPLE = 4.0

#: Never call a gap this small a gutter, however tight the spacing.
GUTTER_FLOOR = 6.0

#: Below this many gaps there is no reliable median; fall back.
_MIN_GAPS_FOR_MEDIAN = 8

#: The fallback, and the value used before this was derived.
GUTTER = 24.0


def gutter_for_page(lines):
    """The gap width that separates COLUMNS on this page."""
    gaps = []
    for line in lines:
        xs = sorted(line, key=lambda w: float(w["x0"]))
        gaps += [float(b["x0"]) - float(a["x1"]) for a, b in zip(xs, xs[1:])]
    gaps = sorted(g for g in gaps if g >= 0)
    if len(gaps) < _MIN_GAPS_FOR_MEDIAN:
        return GUTTER
    mid = len(gaps) // 2
    median = gaps[mid] if len(gaps) % 2 else (gaps[mid - 1] + gaps[mid]) / 2.0
    return max(GUTTER_FLOOR, median * GUTTER_MULTIPLE)


"""
DocAgent — Text Layer (positional evidence)
===========================================

Until now the pipeline read a PDF with `page.extract_text()` and kept a flat
string per page. Everything downstream — the prompt, the grounding check, the
confidence vocabulary — saw text with no geometry in it at all. Two whole
classes of defect follow directly from that, and neither is visible to a
reader of the output:

WRAPPED VALUES. A PDF that renders a number inside a narrow table cell wraps
it like any other text, so the page really does print

        Box 2 - Federal income tax   $1,268.7
        withheld                            5

`extract_text` returns those as two lines, and `extract_words` agrees — the
split is in the FILE, not in the reader. The model is handed `$1,268.7`,
answers `5` for the next slot, and both halves ground perfectly, because both
halves are genuinely printed on the page. On FORM-W2-2023 this produced 11
wrong values out of 12, every one of them marked HIGH, while the single
correct value was the only one marked LOW — the confidence signal exactly
inverted. The fragments are recoverable because they share a right edge with
their parent to within a rounding error and sit on the next line down.

PLACEMENT. Grounding asks "does this value appear in the document". It cannot
ask "does this value belong in THIS column", because a flattened line carries
no column information: a Debit moved into the Credit column is quoted from the
same source line and passes every check. In a multi-column financial table
placement is most of the meaning — which column an amount sits in decides who
owes it. Column bands read off the document's own heading line answer that
question directly.

Both come from one signal, which pdfplumber has had all along and nothing
asked it for: `extract_words()`, with x0/x1/top per word. It costs ~70 ms on a
typical page.

WHAT THIS MODULE DELIBERATELY DOES NOT DO
-----------------------------------------
It does not rebuild the text of pages it did not have to touch. Rebuilding
word lists into text is NOT byte-identical to `extract_text()` — measured
across the 60-document corpus, 30 pages of 77 differ in whitespace — and the
document text is part of the prompt, so rewriting every page would invalidate
the recorded LLM cache wholesale and change what the model is asked on
documents that had nothing wrong with them. A page with no repair is returned
exactly as `extract_text` produced it. Only the 4 pages in that corpus which
genuinely need repair are rebuilt.
"""

import re
try:                                    # RUN T6 D: a dingbat's code is the mark it prints
    import glyphs as _glyphs
    _glyphs.install()
except ImportError:                     # engine imported without its folder on the path
    pass

# Currency marks a number may carry. Stripped only to inspect the digits; the
# value keeps its notation everywhere else.
_CURRENCY = "$£€₹¥"

#: Two words are on the same line if their tops differ by less than this.
LINE_TOL = 3.0

#: A continuation fragment must share its parent's right edge this closely.
#: Measured on FORM-W2-2023, every genuine fragment matched to 0.0pt; the
#: tolerance is for rounding, not for guessing.
EDGE_TOL = 1.0

#: How far apart a value's right edge may sit from its column's before the
#: placement is called wrong. A right-aligned money column holds to well under
#: a point; a point of slack costs nothing and avoids arguing with rounding.
COLUMN_TOL = 2.0


def _bare(token: str) -> str:
    return str(token or "").lstrip(_CURRENCY).strip()


# ── wrapped values ───────────────────────────────────────────────────────────

def _shortfall(parent: str):
    """(kind, digits_missing) if `parent` is an INCOMPLETE number, else None.

    The whole safety of the repair rests here. A complete number is never
    repaired, so two right-aligned figures stacked in the same column — a
    Balance of 199,320.55 above one of 180,870.55, sharing a right edge to the
    point — cannot be fused into each other. Only these three shapes are
    incomplete, and each says exactly how many digits it is missing:

        "14,210."   a bare decimal point, missing its 2 cents
        "1,268.7"   one decimal digit, missing the second
        "144,58"    a final comma group of 1-2 digits, missing the rest

    A bare integer is never incomplete: without a comma or a decimal point
    there is nothing in the token that says it was cut short, so "18" followed
    by "000" is left alone. That is deliberately conservative — a false repair
    invents a number, which is the worst thing this codebase can do.
    """
    b = _bare(parent)
    if re.fullmatch(r"[\d,]+\.", b):
        return ("decimal", 2)
    if re.fullmatch(r"[\d,]+\.\d", b):
        return ("decimal", 1)
    m = re.fullmatch(r"\d{1,3}(?:,\d{3})*,(\d{1,2})", b)
    if m:
        return ("group", 3 - len(m.group(1)))
    return None


def _completes(kind: str, missing: int, cont: str) -> bool:
    """Does `cont` supply exactly the digits `parent` was missing?

    Exactly — not "at least". A fragment that is the wrong length is not this
    value's tail, and fusing it would produce a plausible wrong number.
    """
    c = str(cont or "").strip()
    if kind == "decimal":
        return bool(re.fullmatch(rf"\d{{{missing}}}", c))
    # A cut comma group may be completed by its digits alone ("144,58" + "3")
    # or by its digits and the cents that followed them ("144,58" + "3.00").
    return bool(re.fullmatch(rf"\d{{{missing}}}(?:\.\d{{2}})?", c))


def group_lines(words, tol: float = LINE_TOL, by_reader_line: bool = False):
    """Words grouped into visual lines, each sorted left to right.

    Clustered on the GAP between successive tops, not by bucketing `top / tol`.
    Bucketing splits any line that happens to straddle a bucket edge — two
    words 0.7pt apart landing either side of a boundary become two lines — and
    on FORM-W2-2023 that broke one printed line into two, which put a value's
    continuation fragment two lines below its parent instead of one and lost
    four of the twelve repairs.

    `by_reader_line` — for a reader that DECLARES its own line identity
    (`PageSource.reader_lines`): lines are the reader's, in the reader's order,
    keyed on each word's `line_id`. Vertical distance is the wrong question for
    a scan: a page skewed by a few degrees climbs ~8pt across one printed line,
    so a 3pt tolerance cut every line of a cheque into fragments in the wrong
    order, while the reader's text — what the model is prompted with and what
    grounding checks — had the line whole. Geometry and text then described
    two different pages and D9 flagged 21.9% of values OCR had read correctly
    (tests/harness/ocr_line_geometry.py). The pdfplumber reader declares no
    line identity, so native pages take the tolerance branch, unchanged.
    """
    if by_reader_line:
        rows, order = {}, []
        for w in words:
            key = w["line_id"]
            if key not in rows:
                rows[key] = []
                order.append(key)
            rows[key].append(w)
        return [sorted(rows[k], key=lambda x: float(x["x0"]))
                for k in sorted(order)]
    out, cur, top = [], [], None
    for w in sorted(words, key=lambda x: (float(x["top"]), float(x["x0"]))):
        t = float(w["top"])
        if top is None or abs(t - top) <= tol:
            cur.append(w)
            top = t if top is None else top
        else:
            out.append(sorted(cur, key=lambda x: float(x["x0"])))
            cur, top = [w], t
    if cur:
        out.append(sorted(cur, key=lambda x: float(x["x0"])))
    return out


def repair_wrapped(words, reader_lines: bool = False):
    """(repaired_lines, repairs) — fuse values the PDF wrapped inside a cell.

    `reader_lines`: group by the reader's own line ids (see `group_lines`).

    A fragment qualifies only if it is on the IMMEDIATELY following line, sits
    within its parent's horizontal span, shares the parent's right edge to
    within `EDGE_TOL`, and completes the parent exactly. Each fragment is
    consumed once.

    `repairs` is [(parent, fragment, fused)] so the caller can report what it
    changed — a silent rewrite of a number is not something this pipeline is
    allowed to do.
    """
    lines = group_lines(words, by_reader_line=reader_lines)
    repairs = []
    fused_ids, fragment_ids = set(), set()

    for i, line in enumerate(lines[:-1]):
        for w in line:
            if id(w) in fused_ids or id(w) in fragment_ids:
                continue
            need = _shortfall(w["text"])
            if not need:
                continue
            for c in lines[i + 1]:
                if id(c) in fragment_ids or id(c) in fused_ids:
                    continue
                # inside the parent's span, flush with its right edge
                if abs(float(c["x1"]) - float(w["x1"])) > EDGE_TOL:
                    continue
                if float(c["x0"]) < float(w["x0"]) - 0.5:
                    continue
                if not _completes(need[0], need[1], c["text"]):
                    continue
                fused = str(w["text"]) + str(c["text"]).strip()
                repairs.append((str(w["text"]), str(c["text"]), fused))
                w["text"] = fused
                w["x0"] = min(float(w["x0"]), float(c["x0"]))
                fused_ids.add(id(w))
                fragment_ids.add(id(c))
                break

    if fragment_ids:
        # The fragment is now part of its parent; leaving it on its own line
        # would put a stray "5" in the document text for the model to answer
        # some other slot with.
        lines = [[w for w in ln if id(w) not in fragment_ids] for ln in lines]
    return lines, repairs


def text_from_lines(lines) -> str:
    return "\n".join(" ".join(str(w["text"]) for w in ln) for ln in lines if ln)




# ── text that keeps its columns (I5, mode 1) ───────────────────────
#
# `text_from_lines` joins every word of a line with one space, so two blocks
# printed SIDE BY SIDE arrive as one sentence. On INV-2024-0047 that turns
#
#     Payment Instructions            Notes
#     Wire: First National Bank ...   Balance due March 4, 2024. Late ...
#
# into two flat lines, and shape inference — which is asked to prefix a block's
# heading onto each field under it — then has to guess which of the two
# headings owns "Balance due". It produced `Notes Balance Due` (right, here)
# and the round-2 report records the same mechanism producing `Oncor Customer
# Charge` from a sidebar callout (wrong, there). The model is not choosing
# badly; it is choosing without the evidence, because the columns were thrown
# away before it saw the page.
#
# This is deliberately NOT a change to the document text. `doc_text_pages` is
# what `verify_span` grounds against and what slot extraction is prompted with,
# and rewriting it would change every span check and every cached answer in the
# project. This builds a SECOND rendering, for inference only.
#
# The gutter is the page's own (`gutter_for_page`), never a constant: a fixed
# 24pt threshold reading a five-party contact matrix as one line is already
# recorded as a failure in this file. A line with no gutter comes back
# byte-identical to `text_from_lines`, so a document with no side-by-side
# blocks is asked exactly what it was asked before.

#: What a column break looks like in the inference prompt. Visible, because an
#: invisible one (a run of spaces) is what the model already fails to notice.
COLUMN_MARK = "   |   "


def split_at_gutters(line, gutter):
    """[[word, ...], ...] — one segment per column this line spans."""
    xs = sorted(line or (), key=lambda w: float(w["x0"]))
    if not xs:
        return []
    segs, cur = [], [xs[0]]
    for a, b in zip(xs, xs[1:]):
        if float(b["x0"]) - float(a["x1"]) >= gutter:
            segs.append(cur)
            cur = [b]
        else:
            cur.append(b)
    segs.append(cur)
    return segs


#: A segment that is only digits and punctuation is a VALUE, not a block.
_NOT_PROSE = re.compile(r"^[\s\d.,:;$£€¥%()+\-/*#]*$")


def _is_prose(seg) -> bool:
    t = " ".join(str(w["text"]) for w in seg)
    return bool(re.search(r"[A-Za-z]{2}", t)) and not _NOT_PROSE.match(t)


def column_text(lines, prose_only=True) -> str:
    """One page's text with its BLOCK breaks kept, for inference only.

    Not every gutter is a block boundary, and marking all of them was measured
    and rejected: it marked 63% of the corpus's lines, including the gap
    between a label and its own amount, and the no-template harness fell
    96.7% -> 95.2% with 10 misfilings where there had been none. STMT-2024-01
    is the clearest instance — marking `Opening Balance | $184,320.55` as two
    columns made inference model the summary box as a TABLE, and three fields
    gold expects went missing.

    A break is a block boundary when the text on BOTH sides of it is prose. A
    label beside its amount is one thing in two columns; two runs of words side
    by side are two blocks. That drops the marked share to 34% and leaves the
    label/value case exactly as it was.
    """
    if not lines:
        return ""
    gutter = gutter_for_page(lines)
    out = []
    for ln in lines:
        if not ln:
            continue
        segs = split_at_gutters(ln, gutter)
        if prose_only and sum(1 for sg in segs if _is_prose(sg)) < 2:
            segs = [[w for sg in segs for w in sg]]
        out.append(COLUMN_MARK.join(
            " ".join(str(w["text"]) for w in seg) for seg in segs))
    return "\n".join(out)


def column_text_pages(page_lines, fallback_pages=()):
    """(texts, pages_carrying_a_column_break).

    A page with no geometry — an image, a hand-built fixture — falls back to
    the flat text it already had, so a caller never loses a page by asking for
    columns.
    """
    fallback = list(fallback_pages or [])
    texts, marked = [], 0
    for i, lines in enumerate(page_lines or []):
        if not lines:
            texts.append(str(fallback[i]) if i < len(fallback) else "")
            continue
        t = column_text(lines)
        if COLUMN_MARK in t:
            marked += 1
        texts.append(t)
    if not texts:
        return [str(t or "") for t in fallback], 0
    return texts, marked


# ── multi-line values ───────────────────────────────────────────────────────

#: A column gutter is derived PER LINE, not fixed. A single threshold cannot
#: work: INV-2024-0031's two note columns are 122pt apart, while the Closing
#: Disclosure's five-party contact matrix packs its columns 10-26pt apart. A
#: constant of 24pt read that matrix as one continuous line, so an email in
#: the third column ran on into the fourth column's and matched nothing.
#:
#: Within a line the ordinary word gap is remarkably stable (1.5-2.6pt on both
#: documents) and a gutter is a large multiple of it, so the line's own median
#: gap is the scale to measure against.
GUTTER_MULTIPLE = 4.0

#: Never call a gap this small a gutter, however tight the line's spacing.
GUTTER_FLOOR = 6.0

#: A line with fewer gaps than this has no reliable median; fall back.
_MIN_GAPS_FOR_MEDIAN = 3

#: The fallback, and the value used before this was derived per line.
GUTTER = 24.0



#: How far a value may run. A field value is a phrase, not a page.
MAX_VALUE_WORDS = 60


#: Characters that end a fragment mid-token, so a line break after one is a
#: WRAP rather than a space. `joesmith@` + `ficusbank.com` is one address.
_MID_TOKEN_END = "@/-\\_"


def _joiner(prev_word, next_word, same_line):
    """The character between two words of one value: " " or nothing.

    Joining everything with a space is right within a line and wrong across
    one. A PDF wraps `joesmith@ficusbank.com` into `joesmith@` and
    `ficusbank.com`, and gluing those with a space produces
    `sarah@ epsilontitle.com` — an address that looks perfectly ordinary in a
    spreadsheet and bounces when anyone uses it. That is exactly the failure
    this module exists to remove, reintroduced by its own repair.

    Within a line the PDF really did put whitespace there, so a space is
    always right. Across a line break it depends on the characters at the
    seam, and only these say "mid-token":

        the fragment ends with @ / - \\ _       joesmith@ + ficusbank.com
        the next fragment starts with @          joesmith + @ficusbank.com
        it ends with "." and the next is lower   ficusbank. + com

    A "." before a capital is a sentence or an abbreviation and keeps its
    space, so `123 Commerce Pl.` + `Somecity, ST` does not become
    `Pl.Somecity`. Everything else is ordinary wrapped prose:
    `Omega Real Estate` + `Broker Inc.` keeps its space.
    """
    if same_line:
        return " "
    prev, nxt = str(prev_word or ""), str(next_word or "")
    p, n = prev[-1:], nxt[:1]
    if p and p in _MID_TOKEN_END:
        return ""
    if n == "@":
        return ""
    if p == "." and n.islower():
        return ""
    return " "


def _walk(flat, target, cross_gutters, gutter):
    """(joined text, crossed) for the first run of words spelling `target`.

    Run TWICE by the caller. The first pass stays inside the value's own
    column: a same-line word beyond a gutter belongs to a different column and
    is stepped over, which is what lets an email in the third column of a
    contact matrix find its own continuation on the next line rather than
    swallowing the fourth column's address.

    The second pass allows the crossing, and is how a value that really did
    merge two side-by-side blocks is still detected and reported. Trying the
    in-column reading first means the merge flag now means what it says
    instead of firing on any multi-column page.
    """
    for i in range(len(flat)):
        acc, crossed, taken = "", False, []
        lo = hi = None
        prev_line, prev_x1 = None, None
        for j in range(i, min(i + MAX_VALUE_WORDS * 3, len(flat))):
            w, li = flat[j]
            x0, x1 = float(w["x0"]), float(w["x1"])
            if lo is not None and li != prev_line:
                # A NEW LINE continues this value only inside its own column
                # block. Reading order interleaves side-by-side columns, so a
                # value's own continuation is never simply the next word.
                if x1 < lo - 2.0 or x0 > hi + 2.0:
                    continue
            gutter_here = False
            if lo is not None and li == prev_line and prev_x1 is not None:
                gutter_here = (x0 - prev_x1) > gutter
                # Run Q Phase 3, Q4 (f): a money box prints `$` at its left
                # edge and the amount at its right ("$ 21,000"). The gap after
                # a LONE currency symbol is the box's width, not a gutter.
                if gutter_here and taken and re.fullmatch(r"[$€£¥]", str(taken[-1]["text"]).strip()) \
                        and re.match(r"[\d(]", str(w["text"])):
                    gutter_here = False
                if gutter_here and not cross_gutters:
                    continue
            acc += re.sub(r"\s+", "", str(w["text"])).casefold()
            taken.append(w)
            crossed = crossed or gutter_here
            lo = x0 if lo is None else min(lo, x0)
            hi = x1 if hi is None else max(hi, x1)
            prev_line, prev_x1 = li, x1
            if len(acc) > len(target):
                break
            if acc == target:
                return _join(taken, flat), crossed
    return None


def _join(taken, flat):
    """The words as the document would read them, joined by one rule."""
    line_of = {id(w): li for w, li in flat}
    out = str(taken[0]["text"])
    for prev, w in zip(taken, taken[1:]):
        out += _joiner(prev["text"], w["text"],
                       same_line=line_of.get(id(prev)) == line_of.get(id(w)))
        out += str(w["text"])
    return out


def canonical_value(value, lines):
    """(the document's own text for `value`, crossed_a_gutter), or None.

    THE RULE: a field's value is the document's own words, in reading order,
    joined the way the page joins them — a space within a line, and across a
    line break a space unless the seam is mid-token.

    The join was previously whatever the model returned, and it returned three
    different things for one field on one document — `INV-2024-0031`'s Notes
    came back truncated at the first line, joined with a literal newline, and
    joined with a space, across cached runs of the same document. Adjacent
    fields in one run disagreed too. There is no reason for that to be a model
    decision: the words are at known positions, so the join can be re-derived.

    Nothing is added and nothing is dropped — the run of words has to spell
    exactly what the model claimed, ignoring whitespace. A value that matches
    no run of words is returned unchanged rather than guessed at, which is what
    happens to anything the model normalised or derived (a MICR field, a
    reformatted number).

    `crossed_a_gutter` says the run had to jump a column boundary to spell the
    value, which means two side-by-side blocks were merged into one answer.
    The in-column reading is tried first, so this now fires only when there is
    no in-column reading at all.
    """
    target = re.sub(r"\s+", "", str(value or "")).casefold()
    if len(target) < 4:
        return None
    flat = [(w, li) for li, ln in enumerate(lines) for w in ln]
    if not flat:
        return None
    # Run Q (found by Q3): a value the page prints as ONE word is that word.
    # The walk matches characters ignoring whitespace, so `130.00` printed
    # whole on the Subtotal line also "spelled" the run `1` `30.00` (a Qty and
    # an Amount on a line above it), and the Subtotal came back as "1 30.00".
    exact = [w for w, _li in flat
             if re.sub(r"\s+", "", str(w.get("text", ""))).casefold() == target]
    if exact:
        return _join([exact[0]], flat), False
    gutter = gutter_for_page(lines)
    return _walk(flat, target, False, gutter) or \
        _walk(flat, target, True, gutter)


# ── two texts printed over one another ──────────────────────────────────────

# A fraction of the NARROWER character's width. Adjacent characters in ordinary
# text are contiguous or gapped; kerning can make a pair overlap slightly, so
# the threshold is half a character rather than any overlap at all.
OVERPRINT_FRAC = 0.5
# An ISOLATED overlap is kerning — "'s" set tight in a serif face. A RUN of
# them is two texts printed over one another, because the second text's
# characters interleave with the first's all the way along.
OVERPRINT_MIN_RUN = 3
# Two characters printed over one another sit on the SAME BASELINE, give or
# take the two texts' own offset — the round-2 bill's two account numbers are 0.267pt
# apart. Two characters a whole printed line apart are not over one another
# however the char clustering grouped them; the audit letters' spurious span was
# tops 81.556 and 83.656. 1.0pt is comfortably above the first and below the
# second, and below the tightest line spacing in the corpus (2.4pt).
OVERPRINT_TOP_TOL = 1.0


def overprinted_spans(page):
    """[(x0, x1, top)] for every region where two texts are printed over each other.

    THE DEFECT. A round-2 utility bill's page 4 prints its account number twice, in two
    font sizes, at the same place:

        size 11.00, top 100.183   0 0 0 0 4 4 1 1 2 2   ->  0000441122
        size 10.21, top  99.916   0 0 0 0 3 3 7 7 8 8   ->  0000337788

    The two runs overlap in x by about 2.7pt per character. Every reader that
    orders characters left to right — pdfplumber's `extract_text` AND its
    `extract_words` — interleaves them (in this invented example, into `00000000434317172828`), and
    `extract_words` returns that as ONE word. So the contamination is in the
    word box itself, below everything built on top of it: the flattened text,
    `canonical_value`'s re-derivation, and `verify_span`'s grounding all agree
    the string is on the page, because by the time they look, it is.

    That is why this is measured on CHARACTERS. It is the only level at which
    the two texts are still separable, and the geometry says plainly what
    happened even though neither string can be recovered from it.

    Measured over all 70 PDFs in the repo: 9 documents carry overprinted
    regions and every one of them is genuine — including five gold-corpus
    audit letters whose letterhead has been interleaving
    (`NSou:i tAe U2D20-200`) since the day they were committed, unnoticed
    because no slot ever asked for that line.

    NOTHING IS REPAIRED. Which of the two texts was wanted is not recoverable
    from the page — both are printed, in full, in the same place. A caller is
    told the region is contaminated and keeps the value; the alternative is
    inventing one of the two readings.
    """
    try:
        raw_chars = page.chars
    except Exception:
        return []
    return overprinted_spans_from_chars(raw_chars)


def overprinted_spans_from_chars(raw_chars):
    """`overprinted_spans` against characters already obtained.

    Split out for the reader seam: `read_page` asks its source for characters
    and passes them here, while `overprinted_spans(page)` above keeps taking a
    pdfplumber page so its five existing call sites need no edit. The detection
    itself is unchanged and lives here.
    """
    try:
        chars = [c for c in raw_chars if str(c.get("text", "")).strip()]
    except Exception:
        return []
    if not chars:
        return []
    out = []
    for ln in group_lines(chars):
        # ⚠ WITHIN ONE FONT SIZE (I10). Two characters that overlap but are set
        # at DIFFERENT SIZES are two separable texts, not an interleaving: the
        # size-aware grouping in `read_page` now pulls them apart and recovers
        # both. On this page's own example it recovers both account
        # numbers, so the docstring above — "which of the two was wanted is
        # not recoverable" — is true of the size-BLIND reading and false now.
        #
        # Comparing across sizes made the detector fire on the repaired values:
        # 910 words on `round2/HTR-043235.pdf` and 13 on the round-2 utility bill,
        # including both correct account numbers, every one of them demoted to
        # `low` and flagged. A detector that condemns the value the fix just
        # rescued is worse than no detector.
        #
        # What survives is the case that is still genuinely unrecoverable: two
        # texts overlapping AT THE SAME SIZE, which nothing separates.
        by_size = {}
        for c in ln:
            try:
                by_size.setdefault(round(float(c.get("size", 0)), 1),
                                   []).append(c)
            except (TypeError, ValueError):
                continue
        for run in by_size.values():
            hits = []
            for a, b in zip(run, run[1:]):
                try:
                    narrow = min(float(a["x1"]) - float(a["x0"]),
                                 float(b["x1"]) - float(b["x0"]))
                    if narrow <= 0:
                        continue
                    # ...AND IN THE SAME PLACE. `group_lines` clusters on
                    # LINE_TOL=3.0, so on a densely set page two characters from
                    # DIFFERENT printed lines land in one cluster, and once the
                    # cluster is sorted by x they sit next to each other and
                    # their boxes trivially overlap. That is two lines, not two
                    # texts over one another. The five audit letters are the
                    # case: tops 81.556 and 83.656, both at 8.0pt, which
                    # condemned the very words the size-aware reading had just
                    # recovered — `AUD-2024-001`, `Suite`, `New`, `York,`.
                    if abs(float(a["top"]) - float(b["top"])) > OVERPRINT_TOP_TOL:
                        continue
                    if float(a["x1"]) - float(b["x0"]) > OVERPRINT_FRAC * narrow:
                        hits.append((a, b))
                except (KeyError, TypeError, ValueError):
                    continue
            if len(hits) >= OVERPRINT_MIN_RUN:
                out.append((min(float(a["x0"]) for a, _ in hits),
                            max(float(b["x1"]) for _, b in hits),
                            float(run[0]["top"])))
    return out


def mark_overprints(lines, spans):
    """Tag every word sitting in an overprinted region. Returns how many."""
    if not spans:
        return 0
    n = 0
    for ln in lines:
        for w in ln:
            try:
                wx0, wx1, wt = float(w["x0"]), float(w["x1"]), float(w["top"])
            except (KeyError, TypeError, ValueError):
                continue
            for x0, x1, top in spans:
                if wx0 < x1 and x0 < wx1 and abs(wt - top) <= LINE_TOL:
                    w["overprinted"] = True
                    n += 1
                    break
    return n


def matches_loosely(value, lines):
    """True when some run of words spells `value` once punctuation is ignored.

    `canonical_value` demands an exact spelling, which is right for the join it
    re-derives and too strict for deciding whether the page witnesses a value
    at all. A number the model renotated (`$7,750.00` against a printed
    `7,750.00`) is still read off the page; a string assembled from words that
    are not adjacent is not, and that is the distinction this draws.
    """
    target = re.sub(r"[^0-9a-z]+", "", str(value or "").casefold())
    if len(target) < 4:
        return True                      # too short to conclude anything
    for ln in lines:
        toks = [re.sub(r"[^0-9a-z]+", "", str(w.get("text", "")).casefold())
                for w in ln]
        for i in range(len(toks)):
            if not toks[i]:
                continue
            run = ""
            for j in range(i, min(i + MAX_VALUE_WORDS, len(toks))):
                run += toks[j]
                if run == target:
                    return True
                if len(run) > len(target):
                    break
    return False


def unprinted_headers(lines, headers):
    """The template headings this document does not print anywhere.

    `column_bands` answers a narrower question — where on the page a heading
    sits — and returns nothing at all when it cannot find two of them on one
    line. That "nothing" was read downstream as "no verdict", which is right
    for a placement check and wrong as a report to the user: a template whose
    column means `Variance` against a document that never says `Variance` is
    not an unchecked template, it is a template describing something the
    document does not contain, and its columns can only have been filled
    positionally.

    A heading counts as printed when EVERY significant word of it appears
    somewhere on the page. Neither a per-line match nor a reading-order match
    survives contact with a real column heading: a Closing Disclosure
    sets `Paid by Others` stacked in a narrow column, and prints `Paid by` on
    one line with `Others` at the far END of the next, after `Before Closing`.
    Both stricter rules called it missing.

    Erring loose is deliberate. This warning exists to be read, and one that
    fires on a heading the document plainly does print is one the user learns
    to scroll past — the same reason rule G was rejected from the save gate.
    Words shorter than three characters (`of`, `by`, `at`) carry no evidence
    either way and are not required.
    """
    hay = " ".join(re.sub(r"[^0-9a-z]+", " ", str(w.get("text", "")).casefold())
                   for ln in lines for w in ln)
    out = []
    for h in dict.fromkeys(headers):
        words = [w for w in re.split(r"[^0-9a-z]+", str(h or "").casefold())
                 if len(w) >= 3]
        if words and not all(w in hay for w in words):
            out.append(h)
    return out


def overprinted_value(value, lines):
    """True when `value` is spelled by a word carrying overprinted characters.

    Matched both ways round — the word may be the whole value, or the value
    may be one word of a longer overprinted run.
    """
    flat = _flat(value).replace(" ", "")
    if len(flat) < 4:
        return False
    for ln in lines:
        for w in ln:
            if not w.get("overprinted"):
                continue
            t = _flat(w.get("text", "")).replace(" ", "")
            if len(t) >= 4 and (t in flat or flat in t):
                return True
    return False


# ── selection state that is not in the text at all ──────────────────────────

def acroform_widgets(path):
    """{page index: [{x0, x1, top, bottom, on}]} for every checkbox widget.

    A real fillable form's checkbox is a WIDGET ANNOTATION, not a printed
    character. It carries no text, so the text layer shows every option and no
    marker, and the selection state — which is the entire content of the field
    — is invisible to anything reading text. Measured on a fixture modelling
    FORM CT-3: four option fields, all four filled from thin air at HIGH
    confidence with `needs_review` false, and "Services" answered where the
    form says "Wholesale trade". Every option string is printed on the page, so
    grounding confirms whichever one was picked.

    The state is in the file the whole time, in `/AS` (the widget's appearance
    state) falling back to `/V` (the field value). Anything that is not `/Off`
    is on.

    Rects are PDF user space, origin bottom-left; pdfplumber measures `top`
    from the top of the page, so y is flipped here and nowhere else.
    """
    try:
        from pypdf import PdfReader
    except ImportError:
        return {}
    try:
        reader = PdfReader(str(path))
    except Exception:
        return {}

    out = {}
    for i, page in enumerate(reader.pages):
        try:
            height = float(page.mediabox.height)
        except Exception:
            continue
        items = []
        for ref in (page.get("/Annots") or []):
            try:
                obj = ref.get_object()
                if str(obj.get("/Subtype")) != "/Widget":
                    continue
                ft = obj.get("/FT")
                if ft is None and obj.get("/Parent") is not None:
                    ft = obj.get("/Parent").get_object().get("/FT")
                if str(ft) != "/Btn":
                    continue
                rect = [float(v) for v in obj.get("/Rect")]
                state = obj.get("/AS")
                if state is None:
                    state = obj.get("/V")
                flags = obj.get("/Ff")
                if flags is None and obj.get("/Parent") is not None:
                    flags = obj.get("/Parent").get_object().get("/Ff")
            except Exception:
                continue
            x0, x1 = min(rect[0], rect[2]), max(rect[0], rect[2])
            y0, y1 = min(rect[1], rect[3]), max(rect[1], rect[3])
            items.append({"x0": x0, "x1": x1,
                          "top": height - y1, "bottom": height - y0,
                          "on": str(state) not in ("/Off", "None", ""),
                          # RUN T21: a PUSH button (field flag 17) has no state
                          "push": bool(int(flags or 0) & 1 << 16)})
        if items:
            out[i] = items
    return out


def acroform_field_values(path):
    """{page index: [{x0, x1, top, bottom, value}]} for every FILLED text or
    choice widget (`/FT /Tx` or `/Ch` with a non-empty `/V`).

    Run A, A1: a fillable form's typed-in values are widget annotations, not
    page text. pdfplumber's `extract_text()` does not return them, so the
    text the model was asked to quote from carried every label and no value:
    `irs_w2_mod11.pdf` gave 21 of 22 slots back empty and
    a sample 1099-NEC's answer quoted `PAYER'S TIN` as the source of an empty
    answer. The values are in the file the whole time — pypdf reads `/V` —
    and in the rendered page image. Writing them into the text where the
    widget sits makes the model, `verify_span` and the source inventory all
    read the same page a person sees.

    A value's own line breaks (`\\r`, `\\n`) become separate lines inside the
    widget's rectangle. Rects are PDF user space; y is flipped here, as in
    `acroform_widgets`.
    """
    try:
        from pypdf import PdfReader
    except ImportError:
        return {}
    try:
        reader = PdfReader(str(path))
    except Exception:
        return {}
    out = {}
    for i, page in enumerate(reader.pages):
        try:
            height = float(page.mediabox.height)
        except Exception:
            continue
        items = []
        for ref in (page.get("/Annots") or []):
            try:
                obj = ref.get_object()
                if str(obj.get("/Subtype")) != "/Widget":
                    continue
                parent = obj.get("/Parent").get_object() \
                    if obj.get("/Parent") is not None else None
                ft = obj.get("/FT") or (parent.get("/FT") if parent else None)
                if str(ft) not in ("/Tx", "/Ch"):
                    continue
                value = obj.get("/V")
                if value is None and parent is not None:
                    value = parent.get("/V")
                if isinstance(value, (list, tuple)):
                    value = " ".join(str(v) for v in value)
                value = str(value or "").strip()
                if not value or value in ("None", "/Off"):
                    continue
                if str(obj.get("/F", 0)).isdigit() and int(obj.get("/F", 0)) & 2:
                    continue                      # hidden widget
                rect = [float(v) for v in obj.get("/Rect")]
                # Run B, B1: the field's own name and tooltip, kept as
                # matching text for `form_fields` (never written to the page).
                name = obj.get("/T") if obj.get("/T") is not None else                     (parent.get("/T") if parent is not None else None)
                tip = obj.get("/TU") if obj.get("/TU") is not None else                     (parent.get("/TU") if parent is not None else None)
                # RUN T12 (A6): the field's text size from its default
                # appearance (`/Helv 9 Tf`); 0 means auto-size
                da = obj.get("/DA") or (parent.get("/DA") if parent is not None else None)
                m = re.search(r"([\d.]+)\s+Tf", str(da or ""))
                da_size = float(m.group(1)) if m else None
            except Exception:
                continue
            x0, x1 = min(rect[0], rect[2]), max(rect[0], rect[2])
            y0, y1 = min(rect[1], rect[3]), max(rect[1], rect[3])
            items.append({"x0": x0, "x1": x1, "top": height - y1,
                          "bottom": height - y0, "value": value,
                          "name": str(name or ""), "tooltip": str(tip or ""),
                          "da_size": da_size})
        if items:
            out[i] = items
    return out


def _field_value_lines(w):
    """The words of one filled widget, laid out inside its rectangle: one
    visual line per line of the value, words spread left to right."""
    parts = [p.strip() for p in re.split(r"[\r\n]+", str(w["value"])) if p.strip()]
    if not parts:
        return []
    h = max(1.0, (float(w["bottom"]) - float(w["top"])) / len(parts))
    size = max(4.0, min(h * 0.8, 10.0))
    out = []
    for k, part in enumerate(parts):
        top = float(w["top"]) + k * h
        x = float(w["x0"]) + 1.0
        line = []
        for tok in part.split():
            width = max(size * 0.5 * len(tok), 1.0)
            line.append({"text": tok, "x0": x, "x1": x + width, "top": top,
                         "bottom": top + size, "widget": True})
            x += width + size * 0.3
        out.append(line)
    return out


def inject_markers(lines, widgets):
    """Put a `[X]` / `[ ]` word where each checkbox actually sits.

    Written into the text at the widget's own x, so it lands immediately
    before the option it belongs to once the line is sorted left to right —
    the same thing a form that PRINTS its boxes would have given us, and a
    shape the model already reads correctly (9 of 9 on the printed-marker
    fixture).
    """
    if not widgets:
        return lines, 0
    out = [list(ln) for ln in lines]
    placed = 0
    for w in widgets:
        if "value" in w:
            # A filled text/choice field (`acroform_field_values`): its
            # words, placed on the visual line each sits on.
            for vline in _field_value_lines(w):
                mid = (vline[0]["top"] + vline[0]["bottom"]) / 2.0
                target = None
                for ln in out:
                    if not ln:
                        continue
                    top = min(float(x["top"]) for x in ln)
                    bottom = max(float(x.get("bottom", x["top"] + 10)) for x in ln)
                    if top - LINE_TOL <= mid <= bottom + LINE_TOL:
                        target = ln
                        break
                vx0 = float(vline[0]["x0"])
                vx1 = float(vline[-1]["x1"])
                if target is not None and any(
                        float(x["x0"]) < vx1 and float(x["x1"]) > vx0
                        for x in target):
                    # The widget's box shares its band of y with printed
                    # words over the same x (a label printed INSIDE the box,
                    # as on every IRS form). Merging would interleave them —
                    # "Pat RECIPIENT'S Example name" — so the value becomes
                    # its own line, just below the line it overlaps.
                    shift = max(float(x.get("bottom", x["top"] + 10))
                                for x in target) + 0.5 - float(vline[0]["top"])
                    if shift > 0:
                        for x in vline:
                            x["top"] = float(x["top"]) + shift
                            x["bottom"] = float(x["bottom"]) + shift
                    target = None
                if target is None:
                    out.append(list(vline))
                else:
                    target.extend(vline)
                    target.sort(key=lambda x: float(x["x0"]))
            placed += 1
            continue
        mid = (w["top"] + w["bottom"]) / 2.0
        word = {"text": "[X]" if w["on"] else "[ ]",
                "x0": w["x0"], "x1": w["x1"],
                "top": w["top"], "bottom": w["bottom"]}
        target = None
        for ln in out:
            if not ln:
                continue
            top = min(float(x["top"]) for x in ln)
            bottom = max(float(x.get("bottom", x["top"] + 10)) for x in ln)
            if top - LINE_TOL <= mid <= bottom + LINE_TOL:
                target = ln
                break
        if target is None:
            out.append([word])
        else:
            target.append(word)
            target.sort(key=lambda x: float(x["x0"]))
        placed += 1
    out.sort(key=lambda ln: min(float(x["top"]) for x in ln) if ln else 0.0)
    return out, placed


#: Attributes a word may not span. A word is a run of characters printed in one
#: go; two characters at DIFFERENT FONT SIZES were printed by different runs,
#: whatever their boxes do.
#:
#: I10 — SIZE-AWARE WORD GROUPING. `extract_words()` groups characters on
#: horizontal adjacency alone. Where a page prints several texts at different
#: scales over the same band of y — a statement at 5.5pt with a 2.4pt legal
#: layer and callouts over it — their characters interleave in x, and the
#: size-blind grouping SHATTERS every one of them into shards. One 12pt-tall
#: band of `round2/HTR-043235.pdf` page 3 holds 718 characters at five sizes:
#:
#:     extract_words()                 265 words: 'A' 'AM' 'n' 'T' 'on' 'M' 'nu'
#:     extract_words(extra_attrs=size) 116 words: 'For' 'consumer' 'accounts'
#:
#: Across that file it is 5 date-shaped words against 133, and the PROMPT —
#: `extract_text()`, which groups the same way — carried 3 transaction lines out
#: of about 130. Round 2 run 12 returned two rows that summed correctly and hid
#: 128; the model never had the others to return. The text layer was never
#: degraded. It was read by something that could not see a font change.
#:
#: ⚠ THIS IS THE SAME ROOT AS I7, from the other axis. Both are the text layer
#: handing the pipeline characters in an order the page does not print them in —
#: I7 stacks two texts vertically and clusters them into one line, I10 lays them
#: side by side and groups them into one word. Neither is a model defect, and
#: neither is visible in the model's answer.
_WORD_ATTRS = ["size"]

#: How far the size-blind reading must run above the size-aware one before this
#: page's TEXT is rebuilt rather than returned verbatim. Measured per page over
#: all 98 pages of `tests/test_pdfs/` carrying ≥40 words:
#:
#:     HTR-043235 p3   2.513      the shredded page
#:     HTR-043235 p2   1.140      the same damage, milder
#:     ---------------------      every other page in the corpus is below here
#:     disclosure p1   1.013      the highest clean page
#:
#: 1.05 sits in that gap. It is not tuned to a document: it says "the two
#: readings disagree about more than one word in twenty", and one in twenty is
#: already far outside anything a well-formed page produces.
SHARD_SHRED = 1.05


# ── THE READER SEAM ─────────────────────────────────────────────────────────
#
# `read_page` used to BE the pdfplumber reader: it called `extract_text()`,
# `extract_words(extra_attrs=…)`, `page.chars` and `page.page_number` directly,
# so "the same word-list contract" had nothing to attach to — there was no
# interface a second reader could implement. See docs/investigations/OCR-CONTRACT-SCOPING.md
# and docs/OCR-READER-SEAM-DESIGN.md.
#
# What is pluggable is OBTAINING a page's words and text. What is not is the
# policy above them — repair, markers, page stamping, overprint marking, the
# rebuild decision. The seam therefore sits BELOW `read_page`, which keeps its
# orchestration and its signature.
#
# TWO DECLARATIONS, because assuming either one is how a second reader fails
# silently rather than loudly:
#
#   a COORDINATE SPACE  so that pixels are never mistaken for points and a
#                       bottom-left origin is never mistaken for a top-left one
#   a CAPABILITY SET    so that "this reader cannot check" is never recorded as
#                       "this page is clean"


class Capability:
    """What a reader can do. A claim about the READER, not about the document.

    `overprinted` absent has meant two different things — "checked, clean" and
    "never checked" — and nothing could tell them apart. A capability is how
    the difference gets recorded.
    """

    #: Per-character boxes and per-character font size, i.e. `page.chars`.
    #: Without it `overprinted_spans` has no input and the overprint check does
    #: not run. NOT a claim that the page is clean — see
    #: `unchecked_overprint_pages`.
    CHARACTER_GEOMETRY = "character_geometry"

    #: The reader can tokenise the SAME page twice, once respecting font size
    #: and once blind to it. `shard_ratio` is the ratio between those two
    #: readings, so a reader that segments once cannot produce it at all — this
    #: is a mechanism, not a field (OCR-CONTRACT-SCOPING §2.5).
    SIZE_AWARE_TOKENISATION = "size_aware_tokenisation"

    #: `size` on a word is a real font size rather than a surrogate. Reserved:
    #: nothing reads `w["size"]` today, and a bbox-height stand-in would agree
    #: 97% of the time and disagree on exactly the pages that matter.
    TRUE_FONT_SIZE = "true_font_size"


#: The space everything downstream of the seam is expressed in. Every tolerance
#: in this module — LINE_TOL, EDGE_TOL, COLUMN_TOL, OVERPRINT_TOP_TOL — is in
#: POINTS measured from the TOP of the page, and each of them is a bare
#: inequality, so a reader in another space misaligns quietly instead of
#: raising.
ENGINE_UNIT = "pt"
ENGINE_ORIGIN = "top-left"


class CoordinateSpace:
    """What space a reader's coordinates are in. Declared, never inferred.

    A pixel coordinate and a point coordinate are both plausible floats and
    nothing about a value distinguishes them, which is exactly why the existing
    failure mode is silent. Only a declaration makes it detectable.

    THREE AXES ARE COVERED, and they fail independently:

      unit      points vs pixels — a scale error. Coordinates come out wrong by
                a constant factor, so things land far away.
      origin    top-left/y-down vs bottom-left/y-up — a MIRROR. A checkbox near
                the top of the page lands near the bottom, on a line that
                genuinely exists, at a plausible x. Worse than the scale error
                because the output looks more reasonable.
      height    needed to perform the origin flip at all; a flip against a
                disagreeing height is off by a constant and equally quiet.

    ⚠ ROTATION AND SKEW ARE OUT OF SCOPE (design §10.7). A `/Rotate 90` page
    and a scan fed in at an angle are two further ways two sources can disagree.
    All 114 pages of `tests/test_pdfs/` are unrotated, so nothing here would
    catch a regression in that, and deskew is a property of scanning equipment
    this repo has never seen. Declaring it handled would be the same kind of
    false assurance the shredded-layer warning refuses to give about scans.
    """

    __slots__ = ("unit", "origin", "height", "width", "dpi")

    def __init__(self, unit=ENGINE_UNIT, origin=ENGINE_ORIGIN, height=0.0,
                 width=0.0, dpi=None):
        self.unit = str(unit)
        self.origin = str(origin)
        self.height = float(height or 0.0)
        self.width = float(width or 0.0)
        self.dpi = float(dpi) if dpi else None

    def __repr__(self):
        return (f"CoordinateSpace(unit={self.unit!r}, origin={self.origin!r}, "
                f"height={self.height!r}, width={self.width!r}, "
                f"dpi={self.dpi!r})")

    @property
    def is_engine_space(self):
        return self.unit == ENGINE_UNIT and self.origin == ENGINE_ORIGIN

    def scale_to_points(self):
        if self.unit == "pt":
            return 1.0
        if self.unit == "px":
            return 72.0 / self.dpi
        raise CoordinateSpaceError(f"unit {self.unit!r} cannot be converted")

    def validate(self):
        """Refuse a declaration the seam cannot convert. Loudly.

        A failure here is a failure — it does not fall back to "assume points",
        because assuming is the bug. Same rule as the engine's refusal to wrap
        extraction in a bare `except`.
        """
        if self.unit not in ("pt", "px"):
            raise CoordinateSpaceError(
                f"unknown unit {self.unit!r}; expected 'pt' or 'px'")
        if self.unit == "px" and not self.dpi:
            raise CoordinateSpaceError(
                "a reader declaring pixels must declare its dpi, or its "
                "coordinates cannot be converted to points")
        if self.origin not in ("top-left", "bottom-left"):
            raise CoordinateSpaceError(
                f"unknown origin {self.origin!r}; expected 'top-left' or "
                f"'bottom-left'")
        if self.origin == "bottom-left" and self.height <= 0:
            raise CoordinateSpaceError(
                "a reader declaring a bottom-left origin must declare the page "
                "height, or the flip to top-down cannot be performed")
        return self


class CoordinateSpaceError(ValueError):
    """A reader declared a space the seam cannot convert to the engine's."""


_XY_KEYS = ("x0", "x1")
_Y_KEYS = ("top", "bottom", "doctop")


def normalise_words(words, space):
    """Words in `space` -> words in the engine's space (points, top-left).

    Converts IN PLACE and returns the list: a reader hands its words over, and
    nothing downstream ever sees a coordinate in any other space. That is the
    whole point — `LINE_TOL <= 3.0` means three points from the top of the page
    everywhere, for every reader, without a single call site knowing which
    reader ran.

    A source already in the engine's space is returned untouched, so the
    pdfplumber path costs nothing and its floats are bit-identical to before.
    """
    space.validate()
    if space.is_engine_space:
        return words
    scale = space.scale_to_points()
    height_pt = space.height * scale
    flip = space.origin == "bottom-left"
    for w in words or ():
        for k in _XY_KEYS:
            if k in w:
                w[k] = float(w[k]) * scale
        for k in _Y_KEYS:
            if k in w:
                y = float(w[k]) * scale
                w[k] = (height_pt - y) if flip else y
        if flip and "top" in w and "bottom" in w and w["top"] > w["bottom"]:
            # The flip reverses which edge is nearer the top of the page.
            w["top"], w["bottom"] = w["bottom"], w["top"]
        for k in ("height", "width", "size"):
            if k in w:
                try:
                    w[k] = float(w[k]) * scale
                except (TypeError, ValueError):
                    pass
    return words


class PageSource:
    """One page, from some reader. The interface `read_page` talks to.

    Implementations supply:

        page_number             1-based FILE page, or None
        space                   CoordinateSpace, declared not inferred
        capabilities            frozenset of Capability values
        raw_text()              the page's text as the reader flattens it
        words(size_aware=bool)  word dicts in `space`
        chars()                 character dicts, only with CHARACTER_GEOMETRY

    A word must carry `text`, `x0`, `x1`, `top` and `bottom`. `page` and
    `overprinted` are ANNOTATIONS the engine adds and a reader must not set;
    `size` is optional and gated on TRUE_FONT_SIZE; `doctop`, `height`,
    `width`, `upright` and `direction` are pdfplumber passthroughs that nothing
    reads and no reader is required to supply.

    `reader_lines` — True when the reader knows which LINE each word belongs
    to and says so with an orderable `line_id` on every word, in reading order.
    Lines are then the reader's own (`group_lines(by_reader_line=True)`)
    instead of being re-derived from vertical distance. Not a Capability: a
    capability gates a CHECK and records its absence; this decides how words
    are grouped, and a reader without it loses nothing it had before.
    """

    page_number = None
    space = None
    capabilities = frozenset()
    reader_lines = False

    def raw_text(self):
        raise NotImplementedError

    def words(self, size_aware=True):
        raise NotImplementedError

    def chars(self):
        return []

    def can(self, capability):
        return capability in (self.capabilities or frozenset())


def _light(color) -> bool:
    """A fill colour so pale it is decoration: every channel of a grey or RGB
    colour >= 0.85, or every CMYK ink <= 0.15. Unknown or absent: not light."""
    try:
        vals = [float(x) for x in (color if isinstance(color, (list, tuple)) else [color])]
    except (TypeError, ValueError):
        return False
    if not vals:
        return False
    if len(vals) == 4:
        return all(v <= 0.15 for v in vals)
    return all(v >= 0.85 for v in vals)


def watermark_runs(page) -> list:
    """[(text, [chars])] — the rotated runs of a page that are DECORATION.

    Run D, D3. A DIAGONAL run of characters (10-80 degrees; a quarter turn is
    never a candidate) is a watermark only when it is clearly decoration:
      oversized   at least twice the page's median font size (`SAMPLE` at 48pt
                  over 8pt body text), or
      repeated    the same text drawn rotated twice or more on the page (tiled),
                  or
      faint       a very pale fill colour.
    A body-size `PAID` stamp at 35 degrees is none of those and stays: it is
    information. And a run containing a DIGIT is never removed, whatever it
    looks like — a rotated amount or date is a value, not decoration.

    Measured before this rule (Run B): 14 of 164 local PDF pages hit, 12 of
    them a generator's `SAMPLE` stamp; the audit test pins that on the
    acceptance documents only `SAMPLE` goes.
    """
    import math
    import statistics
    chars = list(getattr(page, "chars", None) or [])
    if not chars:
        return []
    med = statistics.median(float(c.get("size") or 0) for c in chars)
    runs, cur, cur_key = [], [], None
    for c in chars:
        m = c.get("matrix") or (1, 0, 0, 1)
        a, b, cc = float(m[0]), float(m[1]), float(m[2])
        ang = abs(math.degrees(math.atan2(b, a))) % 90
        # DIAGONAL only. Text turned a quarter turn is a form's sideways
        # caption or margin note (the IRS 1099-R prints `DRAFT — DO NOT
        # FILE` up both margins at 13pt over 5.7pt body text), and is kept.
        rotated = 10 < ang < 80
        key = (round(a, 2), round(b, 2)) if rotated else None
        if key is not None and key == cur_key:
            cur.append(c)
            continue
        if cur:
            runs.append(cur)
        cur, cur_key = ([c], key) if key is not None else ([], None)
    if cur:
        runs.append(cur)
    texts = ["".join(str(c.get("text", "")) for c in r) for r in runs]
    counts = {}
    for t in texts:
        k = t.strip().casefold()
        counts[k] = counts.get(k, 0) + 1
    out = []
    for t, r in zip(texts, runs):
        if re.search(r"\d", t):
            continue                      # a rotated value is kept, always
        size = max(float(c.get("size") or 0) for c in r)
        oversized = med > 0 and size >= 2 * med
        repeated = bool(t.strip()) and counts.get(t.strip().casefold(), 0) >= 2
        faint = all(_light(c.get("non_stroking_color")) for c in r)
        if oversized or repeated or faint:
            out.append((t, r))
    return out


def watermark_chars(page) -> list:
    """The characters of every decoration run (`watermark_runs`)."""
    return [c for _t, run in watermark_runs(page) for c in run]


class PdfplumberSource(PageSource):
    """The default reader: today's behaviour, unchanged, behind the seam.

    Every number this produces is the number `read_page` produced before the
    seam existed, because it makes the same three calls in the same order. The
    only thing that is new is that it SAYS what it can do.

    ⚠ `SIZE_AWARE_TOKENISATION` is discovered, not assumed. A pdfplumber old
    enough to reject `extra_attrs` used to fall into a `TypeError` branch that
    silently produced a shard ratio of 1.0 — a clean reading, from a reader that
    could not perform the comparison. That branch is now what DROPS the
    capability, so the same reader reports "not checked" instead.
    """

    def __init__(self, page):
        # Run B, B4: a watermark drawn across the page is removed before any
        # reading, so its letters cannot land inside the words it crosses
        # (`SAMPLE` read as "ETravel", "M Subscriptions", "A Office") - not in
        # the prompt, not in the word boxes grounding checks against. A page
        # with no such characters is the same page object, so its text is
        # byte-identical to what it was.
        self.watermark = []
        #: Run D, D3: the text of each removed run, said on the page's facts
        self.watermark_words = []
        # RUN T21 (owner decision N2): text the page holds but does not show
        # (painted over, clipped away, white on white) is not extracted by any
        # download. The same test of the page's own drawing order the layout
        # downloads use (hidden_text); every page that shows all its text is
        # still the same page object, so its prompt is byte-identical.
        self.hidden_glyphs = 0
        try:
            import hidden_text
            why = hidden_text.hidden_chars(page) if getattr(page, "pdf", None) is not None else {}
            if why:
                unseen = {id(page.chars[i]) for i in why}
                self.hidden_glyphs = len(unseen)
                page = page.filter(lambda o: id(o) not in unseen)
        except Exception as e:               # evidence only: the text stays
            print(f"[HIDDEN TEXT] not judged ({type(e).__name__})", flush=True)
        try:
            runs = watermark_runs(page)
            marks = [c for _t, run in runs for c in run]
            if marks:
                ids = {id(c) for c in marks}
                self.watermark = marks
                self.watermark_words = [t for t, _r in runs]
                page = page.filter(lambda o: id(o) not in ids)
        except Exception:
            pass
        self._page = page
        self._size_aware = None          # unknown until first asked
        self._caps = None

    @property
    def page_number(self):
        return getattr(self._page, "page_number", None)

    @property
    def space(self):
        # pdfplumber reports x0/top in POINTS from the TOP-LEFT of the page.
        # `height`/`width` are declared even though no conversion needs them
        # here, because the declaration is what a second source is checked
        # against.
        return CoordinateSpace(
            unit="pt", origin="top-left",
            height=float(getattr(self._page, "height", 0.0) or 0.0),
            width=float(getattr(self._page, "width", 0.0) or 0.0))

    @property
    def capabilities(self):
        if self._caps is None:
            caps = set()
            if self._probe_size_aware():
                caps.add(Capability.SIZE_AWARE_TOKENISATION)
                caps.add(Capability.TRUE_FONT_SIZE)
            try:
                if getattr(self._page, "chars", None) is not None:
                    caps.add(Capability.CHARACTER_GEOMETRY)
            except Exception:
                pass
            self._caps = frozenset(caps)
        return self._caps

    def _probe_size_aware(self):
        if self._size_aware is None:
            try:
                self._page.extract_words(extra_attrs=_WORD_ATTRS)
                self._size_aware = True
            except TypeError:
                self._size_aware = False
            except Exception:
                self._size_aware = False
        return self._size_aware

    def raw_text(self):
        return self._page.extract_text() or ""

    def words(self, size_aware=True):
        if size_aware and self._probe_size_aware():
            try:
                ws = self._page.extract_words(extra_attrs=_WORD_ATTRS, return_chars=True)
            except TypeError:
                return self._page.extract_words(extra_attrs=_WORD_ATTRS)
            for w in ws:
                sp = spaced_reading(w.pop("chars", None) or [])
                if sp and sp != w.get("text"):
                    w["spaced"] = sp
            return ws
        return self._page.extract_words()

    def chars(self):
        try:
            return self._page.chars
        except Exception:
            return []


def as_page_source(page_or_source):
    """The backward-compatibility hinge.

    All 31 existing `read_page(...)` call sites pass a pdfplumber page
    positionally. They keep working, unedited, because anything that is not
    already a `PageSource` is wrapped in the default one. Rewriting thirty test
    call sites in the same change as a structural refactor would have destroyed
    the evidence that tells us the refactor was safe.
    """
    if isinstance(page_or_source, PageSource):
        return page_or_source
    return PdfplumberSource(page_or_source)


def mark_printed_spaces(lines, chars):
    """Overnight A3: a word the reader glued across a printed gap.

    pdfplumber joins characters closer than its x-tolerance (3 pt), so a page
    that positions `0000004410` and `ABC` 1.9 pt apart — a space with no
    space glyph — yields ONE word, `0000004410ABC`. Where a gap inside a word
    is at least 40% of the word's median character width (and 1 pt), the
    word gets `spaced`: its text with a space at each such gap. Geometry
    only — `text` is unchanged, so prompts and cached answers are too."""
    by_row = {}
    for c in chars or ():
        t = c.get("text")
        if not t or not str(t).strip():
            continue
        by_row.setdefault(int(float(c.get("top", 0))), []).append(c)
    for ln in lines:
        for w in ln:
            text = str(w.get("text", ""))
            if len(text) < 4 or " " in text:
                continue
            top, x0, x1 = float(w.get("top", 0)), float(w.get("x0", 0)), float(w.get("x1", 0))
            cs = [c for r in (int(top) - 1, int(top), int(top) + 1) for c in by_row.get(r, ())
                  if x0 - 0.5 <= float(c["x0"]) and float(c["x1"]) <= x1 + 0.5]
            cs.sort(key=lambda c: float(c["x0"]))
            if "".join(str(c["text"]) for c in cs) != text:
                continue
            widths = sorted(float(c["x1"]) - float(c["x0"]) for c in cs)
            med = widths[len(widths) // 2]
            out, gapped = [str(cs[0]["text"])], False
            for a, b in zip(cs, cs[1:]):
                gap = float(b["x0"]) - float(a["x1"])
                if gap >= max(1.0, 0.4 * med):
                    out.append(" ")
                    gapped = True
                out.append(str(b["text"]))
            if gapped:
                w["spaced"] = "".join(out)


def read_page(page, widgets=(), stats=None):
    """(text, lines, repairs) for one pdfplumber page.

    `text` is `extract_text()` VERBATIM when the page needed no repair — see
    the module docstring for why that matters — and rebuilt from the repaired
    words when it did.

    `stats`, when a dict is passed in, is filled with what was measured about
    this page — `shard_ratio` today. An out-parameter rather than a fourth
    return value because a dozen callers unpack the triple.
    """
    source = as_page_source(page)
    if stats is not None and getattr(source, "watermark", None):
        stats["watermark_chars"] = len(source.watermark)
        stats["watermark_removed"] = list(getattr(source, "watermark_words", []) or [])
    if stats is not None and getattr(source, "hidden_glyphs", 0):
        stats["hidden_glyphs"] = source.hidden_glyphs      # RUN T21: how many, never the text
    raw = source.raw_text()
    try:
        words = normalise_words(source.words(size_aware=True), source.space)
    except CoordinateSpaceError:
        raise
    except Exception:
        return raw, [], []

    # THE SHREDDED-LAYER CHECK IS A MECHANISM, NOT A FIELD. `shard_ratio` is
    # the ratio between two tokenisations of ONE page by ONE reader, one
    # respecting font size and one blind to it. A reader that segments a page
    # once cannot produce the second reading, so it cannot produce the ratio —
    # and a surrogate derived from its own segmentation would be a diff against
    # itself, which measures nothing.
    #
    # So the check is CAPABILITY-GATED and its absence is recorded. It is not
    # defaulted to 1.0: that is the value a clean page scores, and reporting a
    # clean score for a check that never ran is the failure this whole seam
    # exists to prevent.
    if source.can(Capability.SIZE_AWARE_TOKENISATION):
        try:
            plain = source.words(size_aware=False)
        except Exception:
            plain = words
        shard = len(plain) / max(len(words), 1)
        if stats is not None:
            stats["shard_ratio"] = shard
    else:
        shard = None
        if stats is not None:
            stats["shard_checked"] = False

    lines, repairs = repair_wrapped(
        words, reader_lines=bool(getattr(source, "reader_lines", False)))
    lines, placed = inject_markers(lines, widgets)
    stamp_page(lines, source.page_number)
    # Marked on the FINAL word list and by geometry, so a fused fragment or an
    # injected marker cannot lose the tag.
    #
    # ⚠ WITHOUT CHARACTER GEOMETRY THIS DOES NOT RUN, and `overprinted` is left
    # absent on every word — which is what it already means for a clean page.
    # The per-word flag stays TWO-VALUED on purpose: `overprinted_value` reads
    # it through `if not w.get("overprinted")`, and `slot_extractor` reads THAT
    # through `if overprinted_value(...)`, so a third per-word value would
    # either be swallowed by the negation or fire the demotion on every value in
    # the document. The fact that the check did not run is carried at DOCUMENT
    # level instead — `stats["overprint_checked"]`, and from there
    # `unchecked_overprint_pages`.
    if source.can(Capability.CHARACTER_GEOMETRY):
        mark_overprints(lines, overprinted_spans_from_chars(source.chars()))
        try:
            mark_printed_spaces(lines, source.chars())
        except Exception:                 # geometry only, never fatal
            pass
    elif stats is not None:
        stats["overprint_checked"] = False
    # THE PROMPT HAS TO BE FIXED TOO, or nothing is. `extract_text()` groups
    # characters exactly as the size-blind `extract_words()` did, so the change
    # above repairs the GEOMETRY and leaves the MODEL reading the shards: on
    # HTR-043235 page 3 the returned text still carried 5 dates and 3
    # transaction lines while `lines` already held 133 and 70.
    #
    # A shredded page is therefore rebuilt from its words — and ONLY a shredded
    # one. Rebuilding is not byte-identical (30 of the corpus's 77 pages differ
    # from `extract_text()` in whitespace alone) and the text is part of the
    # prompt, so rewriting an undamaged page changes what the model is asked and
    # throws away its cached answer for nothing. That is the rule `repairs` and
    # `placed` already follow; this is the third case of it.
    #
    # The test is the RATIO, not a comparison of the two texts. Comparing them
    # was tried: flattened for whitespace it still fired on 36 of 114 pages,
    # including the utility bill and a bank statement, which differ from the size-aware reading
    # by four and one token respectively — rewriting a whole page, and every
    # cached answer for it, over one word.
    # `shard is None` means the ratio could not be MEASURED, not that it came
    # back clean. The two are kept apart deliberately and land in different
    # places: the rebuild decision here takes the conservative branch (return
    # the reader's own text verbatim, exactly as an unshredded page does,
    # because nothing has been shown to be wrong with it), while the fact that
    # the check never ran travels out through `stats` and is reported. Folding
    # the unmeasured case into `shard = 1.0` would have made both decisions at
    # once and reported a clean page.
    not_shredded = shard is None or shard < SHARD_SHRED
    if not repairs and not placed and not_shredded \
            and not _recovered_words_missing(raw, lines):
        return raw, lines, []
    return text_from_lines(lines), lines, repairs


def _recovered_words_missing(raw, lines) -> bool:
    """Did the size-aware reading recover a word the PROMPT does not contain?

    The shard ratio catches a page that is shredded wholesale. It does not catch
    a page with ONE overprinted region, because four words out of four hundred
    do not move a ratio: the utility bill's page 4 sits at 1.00 and prints its
    account number twice, at 11.0pt and 10.2pt, in the same place.

    Leaving it there made the prompt and the geometry disagree — the word boxes
    held both account numbers while `extract_text()`, which is still
    size-blind, still held their interleaving. The model would still be
    offered the interleaving, `verify_span` would still ground it against the
    same text, and the overprint flag that used to catch it is correctly gone,
    because at the word level there is no longer anything wrong. Recovering a
    value and then not telling the model is the worst of the three states.

    So: a word of four characters or more that the page's own flattened text
    does not contain is a word this reading recovered and that reading lost.
    Four, because shorter tokens collide by chance.
    """
    flat = _flat(raw).replace(" ", "")
    if not flat:
        return False
    for ln in lines:
        for w in ln:
            t = _flat(w.get("text", "")).replace(" ", "")
            if len(t) >= 4 and t not in flat:
                return True
    return False


# ── which page a line is on ──────────────────────────────────────────────────
#
# Every consumer of positional evidence flattens the pages into one list of
# lines, and the flattening threw the page away: `top` restarts at zero on each
# page, so nothing downstream could tell the last line of page 1 from the first
# line of page 2. Region binding needs the page (round 2, I1: a band bound a
# table on page 1 AND its lookalike on page 2), and so does every other check
# that must not reach across a page — a record span, a wrapped value, an
# overprint.
#
# The page is stamped on the WORD, at the moment the word is read, as the
# page's number IN THE FILE. It is not derived from a list index later, because
# the lists get sliced — `selected_pages`, and one file split into several
# documents — and an index into a slice names the wrong page in a warning the
# user reads. A word read without a pdfplumber page (a hand-built fixture)
# carries no stamp, and every caller treats that as "no verdict".

def stamp_page(lines, page_number):
    """Record the 1-based file page on every word of `lines`, in place."""
    if page_number is None:
        return
    for ln in lines:
        for w in ln:
            w["page"] = int(page_number)


def line_page(line):
    """The 1-based file page `line` was read from, or None if unstamped."""
    for w in line or ():
        p = w.get("page") if isinstance(w, dict) else None
        if p is not None:
            return int(p)
    return None


def flatten_pages(page_lines):
    """Every line of every page, in reading order — one list, pages stamped."""
    return [ln for pg in (page_lines or []) for ln in (pg or [])]


def page_for_prompt_page(page_lines, n):
    """The file page behind prompt page `n` (1-based position in `page_lines`).

    The model numbers pages by their position in the prompt, which is not the
    file's numbering once pages have been selected or the file split.
    """
    try:
        i = int(n) - 1
    except (TypeError, ValueError):
        return None
    if not (0 <= i < len(page_lines or [])):
        return None
    for ln in page_lines[i] or ():
        p = line_page(ln)
        if p is not None:
            return p
    return None


# ── column bands and placement ───────────────────────────────────────────────

def _flat(s) -> str:
    return re.sub(r"\s+", " ", str(s or "")).strip().casefold()


def find_line(lines, source):
    """The document line a row's quoted `source` was read from, or None.

    Matched on flattened text so spacing and case cannot decide it. A source
    spanning more than one line matches the first line it starts on, which is
    the line the row's values sit on.
    """
    src = _flat(source)
    if not src:
        return None
    best = None
    for ln in lines:
        t = _flat(" ".join(str(w["text"]) for w in ln))
        if not t:
            continue
        if src == t or src in t:
            return ln
        if t in src and (best is None or len(t) > len(_flat(
                " ".join(str(w["text"]) for w in best)))):
            best = ln
    return best


def source_occurrences(lines, source):
    """Indices of every document line the quoted `source` could be read from.

    This is what makes a row's IDENTITY positional rather than textual. Two
    rows quoting the same words are only the same row if the document prints
    those words once; if it prints them twice they are two rows, and dropping
    the second deletes real data. That is not an edge case — in a file holding
    twenty invoices the identifying lines repeat by construction.

    Matching is on the source's FIRST line, because a record spanning several
    printed lines is quoted as several lines and no single line contains the
    whole span. An exact line match wins outright; only if there is none does a
    source that is a FRAGMENT of a line count, so a short quote cannot claim
    half the document.
    """
    first = next((p for p in str(source or "").splitlines() if p.strip()), "")
    src = _flat(first)
    if not src:
        return []
    exact, partial = [], []
    for i, ln in enumerate(lines):
        t = _flat(" ".join(str(w["text"]) for w in ln))
        if not t:
            continue
        if t == src:
            exact.append(i)
        elif src in t:
            partial.append(i)
    return exact or partial


#: A record may span this many printed lines before we stop believing the two
#: belong together. Eight covers a boxed tax form; a runaway span would let a
#: value from further down the page ground a cell it has nothing to do with.
MAX_RECORD_LINES = 8


def record_span(lines, start, stop=None):
    """The text of the lines one record actually occupies.

    A row's cells are verified against the ONE line the model quoted, which is
    right for a table and wrong for a form: FORM-W2-2023 lays each employee out
    across four printed lines, the model quotes the first two, and the values on
    the other two are reported as ungrounded even though they are correct and
    printed inches away. That is not a grounding failure, it is a
    misidentification of what the record IS.

    The span runs from the line this record was read from to the line the NEXT
    record was read from, so it can never reach into a neighbouring record —
    which is what keeps the check meaningful. A record with no successor is
    capped at `MAX_RECORD_LINES`.
    """
    if start is None or not lines:
        return ""
    end = stop if stop is not None else start + MAX_RECORD_LINES
    end = min(max(end, start + 1), start + MAX_RECORD_LINES, len(lines))
    return "\n".join(" ".join(str(w["text"]) for w in ln)
                     for ln in lines[start:end])


def _place_norm(t) -> str:
    return re.sub(r"[\s$,]", "", str(t or "")).casefold()


def place_values(line, values, used=(), strict=False):
    """The word indices of `line` that `values` sit on, taking for each value
    the first run of words spelling it that no earlier row took (`used`) -
    Run R, R2: one printed line can hold several side-by-side records.

    Lenient (`strict=False`, the first row on a line): whatever can be placed
    is returned. Strict (a later row on an already-claimed line): every value
    printed on the line must find a FREE run, and at least two values (or
    the only one) must be placed - otherwise None, and the row is a copy."""
    words = [_place_norm(w.get("text", "")) for w in (line or [])]
    taken = set(used or ())
    placed, tried = 0, 0
    for v in values:
        toks = [_place_norm(t) for t in str(v or "").split()]
        toks = [t for t in toks if t]
        if not toks:
            continue
        tried += 1
        n = len(toks)
        starts = [i for i in range(len(words) - n + 1) if words[i:i + n] == toks]
        if not starts:
            continue                       # not printed here: no evidence
        free = next((i for i in starts
                     if not any(j in taken for j in range(i, i + n))), None)
        if free is None:
            if strict:
                return None                # its only copies are another row's
            continue
        taken.update(range(free, free + n))
        placed += 1
    if strict and (placed == 0 or placed < min(2, tried)):
        return None
    return taken - set(used or ())


def column_bands(lines, headers):
    """{header: (x0, x1)} for the headers this document actually prints.

    Read off the document's OWN heading line, not the template's. A template
    column whose heading the document does not print gets no band and is not
    placement-checked — the check is opportunistic on purpose. Claiming a
    placement is wrong on a guessed band would flag correct values, which is
    worse than not checking.
    """
    want = {_flat(h): h for h in headers if _flat(h)}
    if not want:
        return {}
    best, best_hits, best_score = {}, 0, (0, 0)
    # Run Q, Q4: a heading of several words ("INV DATE", "CHECK #") is matched
    # as a run of consecutive words first; its words are then not matched
    # again as one-word headings
    multi = sorted((h for h in headers if len(str(h or "").split()) > 1 and _flat(h)),
                   key=lambda h: -len(str(h).split()))
    best_index = None
    for li, ln in enumerate(lines):
        hits, used = {}, set()
        for h in multi:
            n = len(str(h).split())
            for i in range(len(ln) - n + 1):
                if used & set(range(i, i + n)):
                    continue
                if "".join(_flat(w["text"]) for w in ln[i:i + n]) == _flat(h).replace(" ", ""):
                    hits.setdefault(h, (float(ln[i]["x0"]), float(ln[i + n - 1]["x1"])))
                    used |= set(range(i, i + n))
                    break
        for i, w in enumerate(ln):
            key = _flat(w["text"])
            if i not in used and key in want:
                hits.setdefault(want[key], (float(w["x0"]), float(w["x1"])))
        # a one-word heading printed only inside a longer one (`Unit` in
        # `UNIT PRICE`) still gets that word, as it did before
        for i, w in enumerate(ln):
            key = _flat(w["text"])
            if i in used and key in want:
                hits.setdefault(want[key], (float(w["x0"]), float(w["x1"])))
        # a heading line for a multi-column band names at least two of them.
        # RUN T10 (stage 4, a real statement): of lines naming as many headings,
        # the one with the fewest OTHER words is this table's own heading
        # (`Date Amount Date Amount` over `Number Date Amount ...`, which is
        # another table's); a tie keeps the first line, as before
        extra = sum(1 for w in ln if _flat(w["text"]) and _flat(w["text"]) not in want
                    and not any(_flat(w["text"]) in _flat(h).split() or
                                _flat(w["text"]) in _flat(h) for h in multi))
        score = (len(hits), -extra)
        if len(hits) >= 2 and (not best or score > best_score):
            best, best_hits, best_line, best_score = hits, len(hits), ln, score
            best_index = li
    if not best:
        return best
    out = Bands(best)
    # Run Q Phase 2 (job 72): every word the heading line prints, so a column
    # whose neighbour heading is not a template column is still bounded by it.
    out.printed = [(float(w["x0"]), float(w["x1"])) for w in best_line]
    out.words = list(best_line)
    # RUN T14 F5: where the heading line is, so a caller can tell a heading
    # printed ABOVE its rows from another table's heading printed after them
    out.line_index = best_index
    # RUN T18: two or more of the headings printed twice and more on the line:
    # tables side by side with the same headings, and no telling whose is whose
    on = [_flat(w["text"]) for w in best_line]
    twice = sum(on.count(_flat(h)) >= 2 for h in best)
    out.repeated = twice >= 2 or (twice == 1 and any(w.get("conf") is not None for w in best_line))
    return out


def _phrases_of(line, gap=8.0):
    out, cur = [], []
    for w in line:
        if cur and float(w["x0"]) - float(cur[-1]["x1"]) > gap:
            out.append(cur)
            cur = []
        cur.append(w)
    if cur:
        out.append(cur)
    return out


def stacked_headings(lines):
    """Run T, 4 - headings printed in TWO LINES over one column ("Tran Date"
    over "Post Date", "Principal" over "Interest"): [{"top", "bottom", "x0",
    "x1", "line"}]. A heading line (two or more phrases, no figure) with a
    figure-free line directly below it whose every phrase sits under one of
    its phrases, and a line of figures after those two. Each such pair is two
    sub-fields, and a record of the table is two lines tall: the top
    sub-field's value on its first line, the bottom one's on its second."""
    out = []

    def figure_free(ln):
        return ln and not any(re.search(r"\d", str(w.get("text", ""))) for w in ln)
    for i in range(len(lines) - 2):
        a, b, c = lines[i], lines[i + 1], lines[i + 2]
        if not (figure_free(a) and figure_free(b)) or line_page(a) != line_page(b):
            continue
        pa, pb = _phrases_of(a), _phrases_of(b)
        if len(pa) < 2 or not pb:
            continue
        h = max(float(w["bottom"]) - float(w["top"]) for w in a)
        if float(b[0]["top"]) - float(a[0]["top"]) > 1.8 * h:
            continue
        if not any(re.search(r"\d", str(w.get("text", ""))) for w in c):
            continue
        pairs = []
        for q in pb:
            cx = (float(q[0]["x0"]) + float(q[-1]["x1"])) / 2
            top = next((p for p in pa if float(p[0]["x0"]) - 3 <= cx <= float(p[-1]["x1"]) + 3),
                       None)
            if top is None:
                pairs = []
                break
            pairs.append((top, q))
        # a heading is short (a wrapped name or title is not one), and the
        # line after the headings prints a figure under the stacked column
        pairs = [(top, q) for top, q in pairs if len(top) <= 3 and len(q) <= 3 and any(
            re.search(r"\d", str(w.get("text", "")))
            and min(max(float(top[-1]["x1"]), float(q[-1]["x1"])), float(w["x1"]))
            - max(min(float(top[0]["x0"]), float(q[0]["x0"])), float(w["x0"])) > -4
            for w in c)]
        for top, q in pairs:
            out.append({"top": " ".join(str(w["text"]) for w in top),
                        "bottom": " ".join(str(w["text"]) for w in q),
                        "x0": min(float(top[0]["x0"]), float(q[0]["x0"])),
                        "x1": max(float(top[-1]["x1"]), float(q[-1]["x1"])), "line": i})
    return out


class Bands(dict):
    """{header: (x0, x1)}, plus `printed`: the (x0, x1) of every word on the
    document's heading line the bands were read from; `words`, those words."""
    printed = ()
    words = ()
    repeated = False


def locate(value, line, after_x=None):
    """(x0, x1) of `value` within `line`, or None.

    Numbers are matched as a single word. A multi-word value is matched as a
    run of consecutive words. `after_x` restricts the search to words starting
    at or after that x, which is how a value appearing twice on one line is
    assigned to the right occurrence.
    """
    val = _flat(value)
    if not val or not line:
        return None
    ws = [w for w in line
          if after_x is None or float(w["x0"]) >= float(after_x) - 0.5]
    for n in range(1, min(len(ws), 12) + 1):
        for i in range(0, len(ws) - n + 1):
            run = ws[i:i + n]
            if _flat(" ".join(str(w["text"]) for w in run)) == val:
                return (float(run[0]["x0"]), float(run[-1]["x1"]))
    # a value printed as part of a larger token (rare, but a bare number
    # inside "Qty:40" should still be locatable)
    for w in ws:
        if val and val in _flat(w["text"]):
            return (float(w["x0"]), float(w["x1"]))
    return None


def set_column_anchors(bands, raw_rows, columns, all_lines):
    """B2 (overnight): a column's left and right edges as its OWN values sit
    in this table. a two-page statement centres `Description` over x 212-278 while
    every description starts at x 100, so a short one (`ATM WITHDRAWAL`,
    ending at 209) overlapped no heading and 28 correct cells went red. An
    edge counts when at least 3 of the column's values that DO overlap their
    heading share it (to 1.5 pt). Recorded beside `bands` (`_ANCHORS`)."""
    from collections import Counter
    anchors = {}
    keys = [(c.get("key") or c.get("header"), c.get("header")) for c in columns]
    lefts, rights = {}, {}
    for r in raw_rows or []:
        if not isinstance(r, dict):
            continue
        cells = r.get("cells") if isinstance(r.get("cells"), dict) else r
        line = find_line(all_lines, r.get("source", "")) if r.get("source") else None
        if not line:
            continue
        for key, head in keys:
            band = bands.get(head) or bands.get(key)
            v = cells.get(key) if isinstance(cells, dict) else None
            if not band or not str(v or "").strip():
                continue
            span = locate(v, line)
            if span is None or not (span[0] < band[1] and band[0] < span[1]):
                continue
            lefts.setdefault(head, Counter())[round(span[0] / 1.5)] += 1
            rights.setdefault(head, Counter())[round(span[1] / 1.5)] += 1
    for head in set(lefts) | set(rights):
        lx, ln_ = (lefts.get(head) or Counter()).most_common(1)[0] if lefts.get(head) else (None, 0)
        rx, rn = (rights.get(head) or Counter()).most_common(1)[0] if rights.get(head) else (None, 0)
        anchors[head] = (lx * 1.5 if ln_ >= 3 else None, rx * 1.5 if rn >= 3 else None)
    if len(_ANCHORS) > 256:
        _ANCHORS.clear()
    _ANCHORS[id(bands)] = (bands, anchors)


#: id(bands) -> (bands, anchors); `column_bands` returns a plain dict, which
#: cannot carry an attribute, so anchors are kept beside it for its lifetime.
_ANCHORS: dict = {}


def _anchors_of(bands):
    hit = _ANCHORS.get(id(bands))
    return hit[1] if hit and hit[0] is bands else {}


#: RUN T14 F5: a nil amount printed as a mark (the same set as format_rules)
_NIL_MARKS = {"-", "–", "—", "--", "nil", "Nil", "NIL"}


def own_column(row, key, columns, line, bands):
    """RUN T16: the OTHER column a misplaced figure is plainly printed under -
    an amount, printed once on the line, its right edge on that column's
    figures or heading and on no other column's, that cell being empty - or None."""
    value = str(row.get(key) or "").strip()
    if not re.fullmatch(r"[-(]?\W{0,2}\d[\d,]*\.?\d*\W{0,2}", value):
        return None
    span = locate(value, line)
    if span is None or locate(value, line, after_x=span[1] + 0.5) is not None:
        return None
    hits = []
    for col in columns:
        k = col.get("key") or col.get("header")
        band = bands.get(col.get("header")) or bands.get(k)
        if not band:
            continue
        own = _anchors_of(bands).get(col.get("header")) or _anchors_of(bands).get(k)
        if abs(span[1] - band[1]) <= COLUMN_TOL or (own and own[1] is not None
                                                     and abs(span[1] - own[1]) <= 1.5):
            hits.append(k)
    if len(hits) != 1 or hits[0] == key or str(row.get(hits[0]) or "").strip():
        return None
    # ...on a line whose other figures stand under their own columns: text set
    # with single spaces has no columns, and nothing is moved by it
    for col in columns:
        k = col.get("key") or col.get("header")
        v = str(row.get(k) or "").strip()
        band = bands.get(col.get("header")) or bands.get(k)
        if k == key or not band or not re.fullmatch(r"[-(]?\W{0,2}\d[\d.,' ]*\d\W{0,2}", v):
            continue
        sp = locate(v, line)
        own = _anchors_of(bands).get(col.get("header")) or _anchors_of(bands).get(k)
        if sp and abs(sp[1] - band[1]) > COLUMN_TOL and not (own and own[1] is not None and abs(sp[1] - own[1]) <= 1.5):
            return None
    return hits[0]


def check_placement(row, columns, line, bands):
    """[(key, reason)] for every cell whose value sits in the wrong column.

    A value is in the right place when its right edge lines up with its
    column's — money columns are right-aligned, and hold to well under a point
    — or, failing that, when its horizontal span overlaps the column's band at
    all. Left-aligned text columns satisfy the second test and not the first,
    which is why both are here and why overlap alone is not enough for a
    number: two money columns never overlap, so a swapped amount fails.

    A cell is only judged when its column has a band AND its value can be
    located on the line. Anything else returns no verdict rather than a
    guess.
    """
    out = []
    if not line or not bands:
        return out
    cursor = None
    taken = []
    keys = [col.get("key") or col.get("header") for col in columns]
    for col in columns:
        key = col.get("key") or col.get("header")
        value = row.get(key, "")
        if str(value or "").strip() == "":
            continue
        if _inside_another_cell(value, key, row, keys):
            # Run E, E10: read out of another cell of the SAME row — the unit
            # `pair` from `Pallet racking beam 2700mm (pair)` — so it sits
            # where that cell sits by construction; no placement verdict.
            continue
        span = locate(value, line, after_x=cursor)
        if span is None:
            span = locate(value, line)
        # RUN T14 F5: a span an earlier cell of this row already took is not
        # this cell's - the same nil `-` printed under two columns is two
        # prints, and the second cell is the second one
        first = span
        while span is not None and span in taken:
            span = locate(value, line, after_x=span[1] + 0.5)
        if span is None:
            span = first              # printed once: judged on that one copy
        if span is None:
            continue
        taken.append(span)
        cursor = span[0]
        band = bands.get(col.get("header")) or bands.get(key)
        if not band:
            continue
        if abs(span[1] - band[1]) <= COLUMN_TOL:
            continue                                   # flush right: correct
        if span[0] < band[1] and band[0] < span[1]:
            continue                                   # overlaps its column
        own = _anchors_of(bands).get(col.get("header")) or _anchors_of(bands).get(key)
        if own and ((own[0] is not None and abs(span[0] - own[0]) <= 1.5)
                    or (own[1] is not None and abs(span[1] - own[1]) <= 1.5)):
            continue      # B2: aligned with its own column's values, by position
        if str(value).strip() in _NIL_MARKS:
            # RUN T14 F5: a nil mark is printed CENTRED in its column, not
            # flush with the figures: it is this column's when it lies after
            # the end of every column to its left (their figures' right
            # edges, else their headings) and before its own figures' end -
            # or, with too few figures to know that end, before the next
            # column's heading (none: the rightmost column)
            me = (col.get("header"), key)
            right = own[1] + 1.5 if own and own[1] is not None else min(
                (b[0] for h, b in bands.items() if h not in me and b[0] > band[1]),
                default=float("inf"))
            lefts = [(_anchors_of(bands).get(h) or (None, None))[1] or b[1]
                     for h, b in bands.items() if h not in me and b[1] < band[0]]
            if span[1] <= right and (not lefts or max(lefts) < span[0]):
                continue
        # Run B: the same word may be printed twice on the line - a card's
        # category `Payment` after the description `PAYMENT RECEIVED`. Before
        # calling the value misplaced, look at its later occurrences; this can
        # only withdraw a verdict, never add one.
        alt, fits = locate(value, line, after_x=span[1] + 0.5), False
        while alt is not None:
            if abs(alt[1] - band[1]) <= COLUMN_TOL or (alt[0] < band[1] and band[0] < alt[1]):
                fits = True
                break
            # RUN T14 F5: a later copy aligned with its OWN column's values
            # (the B2 test the first copy gets) - a nil `-` printed under
            # both year columns, right-aligned with each column's figures
            if own and ((own[0] is not None and abs(alt[0] - own[0]) <= 1.5)
                        or (own[1] is not None and abs(alt[1] - own[1]) <= 1.5)):
                fits = True
                break
            # Run Q Phase 2 (jobs 72, 73): a later copy lying between its
            # neighbours' headings is under its own column (the Q4 rule), as
            # the first copy would be - `0.00` printed under three columns.
            if _between_neighbours(alt, band, bands):
                fits = True
                break
            alt = locate(value, line, after_x=alt[1] + 0.5)
        if fits:
            cursor = alt[0]
            continue
        # Run Q, Q4 (job 72): a heading narrower than its values - `P.O.`
        # at 95-112 over values at 125-158. A value lying wholly between the
        # neighbouring columns' headings is under its own column, even when
        # it sits closer to the next heading. Every heading the line prints bounds
        # it, so a value reaching into the next column still fails.
        if _between_neighbours(span, band, bands):
            continue
        if _under_a_repeat_of_its_heading(span, col.get("header") or key, band, bands):
            continue
        near = _nearest(span, bands)
        why = (f"value sits under the {near!r} column, not {col.get('header')!r}"
               if near and near != col.get("header")
               else f"value does not sit under the {col.get('header')!r} column")
        out.append((key, why))
    return out


def _under_a_repeat_of_its_heading(span, header, band, bands) -> bool:
    """RUN T10 (stage 4, a real statement's check list): a heading line printing the same
    columns several times across (`Number Date Amount Number Date Amount ...`)
    holds records side by side; a value under the 2nd or 3rd copy of its own
    heading is under its own column. Only an exact copy of the heading word
    counts, and the value must line up with that copy as it would with the
    first (flush right, or overlapping it)."""
    words = getattr(bands, "words", None) or []
    want = _flat(header)
    if not want:
        return False
    for w in words:
        if _flat(w.get("text", "")) != want:
            continue
        o = (float(w["x0"]), float(w["x1"]))
        if abs(o[0] - band[0]) < 0.5 and abs(o[1] - band[1]) < 0.5:
            continue                                   # the first copy: already tried
        if abs(span[1] - o[1]) <= COLUMN_TOL or (span[0] < o[1] and o[0] < span[1]):
            return True
    return False


def _inside_another_cell(value, key, row, keys) -> bool:
    """Is `value` a whole word (or bracketed word) INSIDE a longer value of
    another column of this row? `(pair)` in a description is; `120.00`
    standing alone under the wrong amount column is not.

    Run N, N3 (review B2): a FIGURE is never exempted this way. `70.00` inside
    a Description `Service 70.00` is the same printed word the Amount cell
    claims, and whether it belongs to Amount is decided by where that word
    sits — so a figure is judged by its own position like any other value."""
    v = str(value or "").strip().strip("()[]").casefold()
    if not v or re.search(r"\d", v):
        return False
    pat = re.compile(r"(?<![0-9a-z])" + re.escape(v) + r"(?![0-9a-z])")
    for k in keys:
        if k == key:
            continue
        other = str(row.get(k, "") or "").strip().casefold()
        if len(other) > len(v) and pat.search(other):
            return True
    return False


def _between_neighbours(span, band, bands):
    for b in bands.values():
        if b == band:
            continue
        if abs(span[1] - b[1]) <= COLUMN_TOL or (span[0] < b[1] and b[0] < span[1]):
            return False          # it sits under (or flush with) another column
    left = [b for b in bands.values() if b[1] <= band[0]]
    right = [b for b in bands.values() if b[0] >= band[1]]
    lo = max((b[1] for b in left), default=None)
    hi = min((b[0] for b in right), default=None)
    # Run Q Phase 2 (job 72): a side with no banded neighbour is bounded by
    # the nearest word the heading line itself prints there (`INVOICE`, when
    # the template calls that column 'Invoice Number'). Only a missing bound
    # is filled, so this can only add a pass where there was no bound at all.
    printed = getattr(bands, "printed", ()) or ()
    if lo is None:
        lo = max((x1 for _x0, x1 in printed if x1 <= band[0]), default=None)
    if hi is None:
        hi = min((x0 for x0, _x1 in printed if x0 >= band[1]), default=None)
    # RUN T14 F5: the FIRST or LAST column of a table is open on its outer
    # side (a heading centred over a wide column: `Annual Leave` printed left
    # of `Leave Type`, `127.24` right of `Balance`). One bound is enough
    # there; a swapped value still crosses the bound on the inner side.
    if lo is None and hi is not None:
        lo = float("-inf")
    elif hi is None and lo is not None:
        hi = float("inf")
    if lo is None or hi is None:
        return False
    return span[0] > lo + COLUMN_TOL and span[1] < hi - COLUMN_TOL


def _nearest(span, bands):
    if not bands:
        return None
    return min(bands.items(), key=lambda kv: abs(span[1] - kv[1][1]))[0]


def widget_census(path):
    """Run Q, Q12: (form widgets, of them FILLED) over the whole file - text,
    choice and checkbox widgets; a checkbox counts as filled when it is on.
    (0, 0) when the file has no AcroForm or cannot be read. Reads only the
    annotations: no rendering, no OCR, no model."""
    try:
        from pypdf import PdfReader
        reader = PdfReader(str(path))
    except Exception:
        return 0, 0
    total = filled = 0
    for page in reader.pages:
        for ref in (page.get("/Annots") or []):
            try:
                obj = ref.get_object()
                if str(obj.get("/Subtype")) != "/Widget":
                    continue
                parent = obj.get("/Parent").get_object() \
                    if obj.get("/Parent") is not None else None
                ft = str(obj.get("/FT") or (parent.get("/FT") if parent else "") or "")
                if ft not in ("/Tx", "/Ch", "/Btn"):
                    continue
                total += 1
                if ft == "/Btn":
                    state = str(obj.get("/AS") or obj.get("/V") or "/Off")
                    filled += state not in ("/Off", "", "None")
                else:
                    v = obj.get("/V")
                    if v is None and parent is not None:
                        v = parent.get("/V")
                    filled += bool(str(v or "").strip())
            except Exception:
                continue
    return total, filled


def image_only_pages(file_path, min_cover=0.2, max_words=2):
    """Run Q Phase 2: file pages (1-based) printing a PICTURE with no text
    layer over it - one image covering at least `min_cover` of the page with
    at most `max_words` text-layer words centred inside it. Measured over the
    local corpus: the OU check stub's stub image (0.40 of page 1, 0 of the
    page's 131 words inside) and the receipt images embedded in digital
    pages; a scan's own page image under its OCR layer (a pay stub's scan: 190
    words inside) is not one. Pages with no text layer at all are OCR pages
    and are the caller's to exclude by origin."""
    out = set()
    try:
        import pdfplumber
        with __import__("pdf_cache").opened(str(file_path)) as pdf:
            for n, p in enumerate(pdf.pages, 1):
                if not p.images:
                    continue
                area = float(p.width * p.height) or 1.0
                words = None
                for im in p.images:
                    x0, t = max(0.0, float(im["x0"])), max(0.0, float(im["top"]))
                    x1 = min(float(p.width), float(im["x1"]))
                    b = min(float(p.height), float(im["bottom"]))
                    if max(0.0, x1 - x0) * max(0.0, b - t) / area < min_cover:
                        continue
                    if words is None:
                        words = p.extract_words()
                    if not words:
                        break
                    inside = sum(1 for w in words
                                 if x0 <= (w["x0"] + w["x1"]) / 2 <= x1
                                 and t <= (w["top"] + w["bottom"]) / 2 <= b)
                    if inside <= max_words:
                        out.add(n)
                        break
    except Exception:
        return set()
    return out


def outlined_pages(file_path, min_glyphs=300):
    """Run Q, Q4: file pages (1-based) that draw their text as OUTLINES -
    glyph-sized vector paths (2-14 pt square), at least `min_glyphs` of them
    and more than the page has text characters. Measured over the 253 pages
    of the local corpus: the ADP W-2 reads 1.58 paths per character, the
    next page 0.46, every other page under 0.07."""
    out = set()
    try:
        import pdfplumber
        with __import__("pdf_cache").opened(str(file_path)) as pdf:
            for n, p in enumerate(pdf.pages, 1):
                g = sum(1 for c in p.curves if 2 <= c["height"] <= 14 and c["width"] <= 14)
                if g >= min_glyphs and g > len(p.chars):
                    out.add(n)
    except Exception:
        return set()
    return out
# ── Run Q, Q10: the printed spacing of a glued word ─────────────────────────
#
# Some PDFs print a space as GEOMETRY, not as a character: `QUICK BITE` is
# Q-U-I-C-K, a 2.17 pt gap at 8 pt, B-I-T-E, with no space glyph. extract_words
# merges anything within its x tolerance, so the word, the prompt and the
# model's answer all read `QUICKBITE` (job 78: also a glued name and a glued
# street address; job 56 a glued bank code on 16 rows). The page TEXT is left
# exactly as it was (it is part of the prompt and of every cached answer);
# the gap is kept on the word as `spaced`, and `respace_value` restores it in
# a VALUE afterwards. Only between two touching alphanumerics of which at
# least one is a letter, so a number is never split.
SPACE_GAP_EM = 0.2


def spaced_reading(chars):
    """The word with a space wherever the page leaves a word-sized gap
    between two otherwise touching characters; None when there is none."""
    if len(chars) < 2:
        return None
    out, changed = [str(chars[0].get("text", ""))], False
    for a, b in zip(chars, chars[1:]):
        ta, tb = str(a.get("text", "")), str(b.get("text", ""))
        try:
            gap = float(b["x0"]) - float(a["x1"])
            size = max(float(a.get("size") or 0), float(b.get("size") or 0))
        except (KeyError, TypeError, ValueError):
            return None
        if size > 0 and gap >= SPACE_GAP_EM * size and ta[-1:].isalnum() \
                and tb[:1].isalnum() and (ta[-1:].isalpha() or tb[:1].isalpha()):
            out.append(" ")
            changed = True
        out.append(tb)
    return "".join(out) if changed else None


def respace_value(value, lines):
    """`value` with each token that is a glued word of the page replaced by
    the page's spaced reading of it, or None when nothing changes. A token
    matches a word only whole (case-insensitive); nothing else is touched."""
    v = str(value or "")
    if not v.strip():
        return None
    spaced = {}
    for ln in lines or []:
        for w in ln or []:
            sp = w.get("spaced")
            if sp:
                spaced.setdefault(str(w.get("text", "")).casefold(), sp)
    if not spaced:
        return None
    toks = v.split(" ")
    out = [spaced.get(t.casefold(), t) if t else t for t in toks]
    res = " ".join(out)
    return res if res != v else None
