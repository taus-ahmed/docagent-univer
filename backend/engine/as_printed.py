"""As Printed (RUN T7, AP1-AP9): the document as printed, in one sheet.

Reads the PageModel (perception v6: words, lines, boxes, edges) and nothing
else; writes a LayoutDoc (`layout_doc.py`) that `app/services/
excel_as_printed.py` renders. Same words, nothing added: every kept page word
is in exactly one cell, and every word left out is listed with its reason.

THE STEPS (docs/HOW_LAYOUT_ENGINE_WORKS.md has the full table)

  document pass (first)
    D1 furniture   - lines repeated at one place on >= 3 pages (the T5 rule,
                     `structure_engine.page_furniture`) and a page's watermark;
                     left out, listed with the reason
    D2 roles       - the geometry plan of each page (`structure_geometry.
                     fallback_plan`, with the previous page's table carried)
                     names each line's block: table, kv, title, note, ...; a
                     line the plan calls markup is left out and listed
  per page
    P1 cells       - each line cut at gaps wider than the page's gutter and at
                     drawn box edges; AP3 splits a label from its value
                     (`structure_engine.split_pairs`: colon, label + one
                     value-shaped figure; never `Suite 4`, `PO Box 220`, a
                     city and ZIP, a name)
    P2 boxes       - a drawn box holding one column of text lines is ONE cell
                     (rowspan over its lines, AP4); paragraphs (AP6,
                     `structure_geometry.paragraph_run`) are one wrapped cell
    P3 alignment   - in a box: by where the text sits in it; without one: a
                     figure is right-aligned, text left-aligned, and a cell
                     sharing its right edge (not its left) with the cells
                     above/below it is right-aligned (AP2)
    P4 rows        - text baselines; a gap over 1.5 line heights is ONE blank
                     row (AP4); one blank row between pages (AP8)
  document grid
    G1 columns     - `grid_solver.solve` over every cell of every page: one
                     column set for the document, so a table continued on the
                     next page keeps its columns (AP1, AP8)
    G2 bars        - a filled box with text, at least 3x as wide as tall and
                     not white, is a bar: its cells cover the bar, the fill and
                     bold are kept; table header fills likewise (AP5)
"""
from __future__ import annotations

import re
import statistics

import grid_solver as GS
import layout_doc as LD
import page_model as PM
import printed_rows as PR

#: AP1 starting tolerance: 1.5 average character widths (a character is
#: about half the font size wide)
EDGE_TOL_CHARS = 1.5
#: AP4: a vertical gap over this many line heights is one blank row
BLANK_ROW_GAP = 1.5
#: RUN T22 D2: a white gap that holds at least one more line of the type
#: below it (the gap less the page's ORDINARY line gap - the median gap
#: between its printed rows - is this many type sizes or more) is a section
#: break: one blank row. Relative to the page's own leading, so a tightly
#: set statement whose sections sit 1.4 sizes apart (ordinary gap 0.3) gets
#: its blank rows, and a double-spaced page does not get one per line.
#: RUN T23 R1 (run 2): measured in BASELINE PITCH, not in white over type
#: size. A row is a section break when its pitch from the row above exceeds
#: the page's ordinary pitch (median pitch between consecutive rows) by at
#: least SECTION_GAP_PITCH ordinary pitches - room for about one more
#: ordinary line. Baselines do not depend on how a line box is drawn (em
#: box on a text layer, ink box on OCR) nor on a noisy OCR size, so the
#: two twins of one print measure the same thing; the white-over-size rule
#: read the same heading as 1.17 sizes on the digital and 0.94 on the scan.
SECTION_GAP = False
SECTION_GAP_PITCH = 0.9
#: AP4 (RUN T21 P4): cap height as a fraction of the type size; an OCR
#: line's measured height is its ink, about this much of its em box
OCR_CAP_HEIGHT = 0.7


def _ocr_line(ln, words_by_id) -> bool:
    """A line most of whose words were read by OCR (a scan, a photo, a
    picture's text) - its box is ink, not type."""
    ws = [words_by_id[i] for i in ln.get("word_ids") or [] if i in words_by_id]
    return bool(ws) and sum(w.get("origin") == "ocr" for w in ws) > len(ws) / 2


#: RUN T21 7B (run 93): a TALL piece standing level with another printed
#: row than its line's body takes that row. ON since run 94: the full DEV
#: build (dev123) changed 4 documents; the by-eye check found 3 of them
#: wrong or a tie, and the ink and field guards below leave only the one the
#: rule is for (every other DEV document was already identical)
TALL_CELL_ROW = True
#: run 94: the tall piece's ink must overlap the other row this many times
#: as much as its own line's body (a tie stands across both: it stays)
INK_LEVEL_MARGIN = 1.25


def _word_size(w) -> float:
    """A word's type size; its box height when the size is not known."""
    return float(w.get("size") or (w["bottom"] - w["top"]))


def _tall_cell_rows(cells, bodies, row_band, words_by_id) -> None:
    """A line's row is decided by its BODY (the median box of its words), so a
    piece of the line set in much larger type - a big figure beside small
    captions - follows the captions' row even when it stands level with the
    row above (its centre outside the body, inside that row's band). Such a
    piece alone in its cell (one printed line, text layer, at least twice the
    body's height) takes the ONE other row of the page whose band holds its
    centre, whose whole band it covers, and whose cells leave its place
    across free. Nothing is dropped:
    only the cell's row changes.

    Run 94: a word's box is its type's full height, but its INK stands from
    the baseline up one cap height; the piece moves only when its ink stands
    clearly (a quarter) more level with that row than with its own line's
    body - a piece set on its own line's baseline whose type box merely
    reaches the row above stays. A fillable field's box is the field, not
    ink, so its words are never moved (as OCR words)."""
    by_row = {}
    for c in cells:
        by_row.setdefault(c["row"], []).append(c)
    for c in cells:
        ws = c.get("words") or []
        b = bodies.get(c["line"])
        if not ws or b is None or c.get("last_line", c["line"]) != c["line"] \
                or any(w.get("origin") in ("ocr", "widget") for w in ws):
            continue
        top = min(w["top"] for w in ws)
        bot = max(w["bottom"] for w in ws)
        bh = b["bottom"] - b["top"]
        mid = (top + bot) / 2
        if bh <= 0 or bot - top < 2 * bh or b["top"] <= mid <= b["bottom"]:
            continue
        x0 = min(w["x0"] for w in ws)
        x1 = max(w["x1"] for w in ws)
        to = [r for r, (t, bb) in row_band.items()
              if r != c["row"] and t <= mid <= bb and top <= t and bb <= bot]
        if len(to) != 1:
            continue
        ink_bot = max(float(w.get("baseline", w["bottom"])) for w in ws)
        ink_top = min(float(w.get("baseline", w["bottom"])) - OCR_CAP_HEIGHT * _word_size(w) for w in ws)

        def _ink_over(t, bb):
            return max(0.0, min(ink_bot, bb) - max(ink_top, t))
        if _ink_over(*row_band[to[0]]) < INK_LEVEL_MARGIN * _ink_over(b["top"], b["bottom"]):
            continue
        if any(min(w["x0"] for w in o["words"]) < x1 and max(w["x1"] for w in o["words"]) > x0
               for o in by_row.get(to[0], []) if o.get("words")):
            continue
        by_row[c["row"]].remove(c)
        c["row"] = to[0]
        by_row.setdefault(to[0], []).append(c)


def _type_size(seg) -> float:
    """RUN T21 P4: a piece's size in TYPE terms. A piece most of whose words
    OCR read measures its ink (cap height), so its em is that over
    `OCR_CAP_HEIGHT`; a text-layer piece's size already is its em."""
    size = max(float(seg.get("size") or 0.0), 1.0)
    ws = seg.get("words") or []
    if ws and sum(w.get("origin") == "ocr" for w in ws) > len(ws) / 2:
        return size / OCR_CAP_HEIGHT
    return size
#: AP5: a bar is at least this many times as wide as it is tall
BAR_RATIO = 3.0
#: a fill lighter than this (every channel) is white paper, never copied
WHITE = 0.99            # RUN T12 (A2): very light banding (#F8FAFC) is drawn too
#: AP8: a document grid wider than this is reported
MAX_COLUMNS = 60


def _rgb(col):
    if not col:
        return None
    if len(col) == 1:
        return (col[0],) * 3
    if len(col) == 3:
        return tuple(col)
    if len(col) == 4:
        c, m, y, k = col
        return ((1 - c) * (1 - k), (1 - m) * (1 - k), (1 - y) * (1 - k))
    return None


def hex_fill(col):
    rgb = _rgb(col)
    if rgb is None or min(rgb) >= WHITE:
        return None
    return "".join(f"{max(0, min(255, round(v * 255))):02X}" for v in rgb)


def dark(col) -> bool:
    rgb = _rgb(col)
    return bool(rgb) and (0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]) < 0.45


_FIGURE = re.compile(r"^[(+\-−]?[$€£¥₹]?\d[\d,.]*\)?-?%?$")


_SERIF = re.compile(r"times|georgia|garamond|cambria|palatino|minion|bookman|"
                    r"baskerville|caslon|\bserif", re.IGNORECASE)


_MONO = re.compile(r"courier|consol|lucida ?console|lucidatypewriter|mono|"
                   r"typewriter|fixedsys|letter ?gothic|ocr-?[ab]\b|andale ?mono|menlo",
                   re.IGNORECASE)


def font_family(ws) -> str:
    """"mono" when most of the words' PDF font names are a fixed-pitch face
    (Courier, Consolas, Lucida Console - RUN T12 A7), "serif" when most say
    serif; any other page (sans, unknown, OCR) is "sans" - never a serif
    default."""
    names = [str(w.get("font") or "") for w in ws if str(w.get("text") or "").strip()]
    mono = sum(1 for n in names if _MONO.search(n))
    if names and mono * 2 > len(names):
        return "mono"
    serif = sum(1 for n in names if _SERIF.search(n) and "sans" not in n.lower())
    return "serif" if names and serif * 2 > len(names) else "sans"


def _mostly_bold(ws) -> bool:
    """RUN T20 P4: a cell is bold when most of its printed words are (style
    known); a plain bullet or mark does not unbold a bold line, one bold word
    does not embolden a plain one. No style known: the old all-words rule."""
    words = [w for w in ws if str(w.get("text") or "").strip()]
    known = [w for w in words if not w.get("style_unknown")]
    if not known:
        return bool(words) and all(w.get("bold") for w in words)
    return sum(1 for w in known if w.get("bold")) * 2 > len(known)


def text_colour(ws):
    """The words' common printed colour as hex when it is a colour or a
    dark grey that is not black (red/green amounts, blue links); None for
    black, white and mixed colours.

    RUN T22 (D5): the colour is decided by the words that carry a letter or a
    digit; a word of marks only (`$`, `*`, a bullet) does not split it - a
    form's printed `$` in black beside a figure entered in blue is a blue
    figure. A cell of marks only is judged by its marks."""
    cols = set()
    ws = [w for w in ws if str(w.get("text") or "").strip()]
    alnum = [w for w in ws if any(ch.isalnum() for ch in str(w.get("text")))]
    for w in alnum or ws:
        rgb = _rgb(w.get("color"))
        cols.add(tuple(round(v, 2) for v in rgb) if rgb else (0.0, 0.0, 0.0))
    if len(cols) != 1:
        return None
    rgb = cols.pop()
    if max(rgb) < 0.2 or min(rgb) >= 0.9:
        return None
    if max(rgb) - min(rgb) < 0.08 and max(rgb) < 0.45:
        return None                          # a near-black grey reads as black
    return "".join(f"{max(0, min(255, round(v * 255))):02X}" for v in rgb)


_IDENT_TEXT = re.compile(r"^[#A-Za-z]{0,4}[-#]?\d[\dA-Za-z\-/]*$")

# RUN T21 P7 (run 71): the decimal point the document's figures fix, used to
# type three-decimal figures only after placement (see `build`)
from contextvars import ContextVar  # noqa: E402
LATE_POINT: ContextVar = ContextVar("as_printed_late_point", default=None)


def is_figure(text) -> bool:
    t = str(text or "").replace(" ", "")
    return bool(_FIGURE.match(t)) and any(ch.isdigit() for ch in t)


def printed_format(text, value, fmt, order=None):
    """AP9: the Excel format that SHOWS a typed value the way the page
    prints it - a date in its printed notation (`14 Mar 2031` stays
    `dd mmm yyyy`, `03/01/31` stays two-digit), an explicit plus kept."""
    t = str(text or "").strip()
    if hasattr(value, "year"):
        m = re.fullmatch(r"(\d{1,2})([/.\-])(\d{1,2})[/.\-](\d{2}|\d{4})", t)
        if m:
            sep, yy = m.group(2), "yy" if len(m.group(4)) == 2 else "yyyy"
            dm = str(order or "").lower().startswith("d")
            # RUN T20 P5 (I2): a part printed without its leading zero
            # (`4/15/2013`) is shown without it
            a = "dd" if dm else "mm"
            b = "mm" if dm else "dd"
            a = a if len(m.group(1)) == 2 else a[0]
            b = b if len(m.group(3)) == 2 else b[0]
            return f"{a}{sep}{b}{sep}{yy}"
        # RUN T20 P5 attempt 2 (I2): the day keeps the digits it printed
        # (`Sep 09, 2024` -> dd, `9 Oct 2026` -> d)
        m = re.fullmatch(r"(\d{1,2}) [A-Za-z]{3}\.? \d{4}", t)
        if m:
            return ("dd" if len(m.group(1)) == 2 else "d") + " mmm yyyy"
        m = re.fullmatch(r"(\d{1,2}) [A-Za-z]{4,} \d{4}", t)
        if m:
            return ("dd" if len(m.group(1)) == 2 else "d") + " mmmm yyyy"
        m = re.fullmatch(r"[A-Za-z]{3}\.? (\d{1,2}), \d{4}", t)
        if m:
            return "mmm " + ("dd" if len(m.group(1)) == 2 else "d") + ", yyyy"
        m = re.fullmatch(r"[A-Za-z]{4,} (\d{1,2}), \d{4}", t)
        if m:
            return "mmmm " + ("dd" if len(m.group(1)) == 2 else "d") + ", yyyy"
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", t):
            return "yyyy-mm-dd"
        return fmt
    if isinstance(value, (int, float)) and fmt and "," in fmt and "," not in t:
        # RUN T7b: printed without thousands separators (an invoice or
        # cheque number, `1050.00`): shown without them, as printed
        fmt = fmt.replace("#,##0", "0")
    if isinstance(value, (int, float)) and fmt and t.startswith("+") and ";" not in fmt:
        return '"+"' + fmt + ";-" + fmt
    # RUN T20 P10 (I2): a negative printed with a typographic minus or dash
    # (U+2212, en dash) is shown with that sign; Excel's own sign is "-".
    # A property of the printed token; the stored value is unchanged.
    if isinstance(value, (int, float)) and value < 0 and fmt and ";" not in fmt:
        if t[:1] in "−–":
            return f"{fmt};\\{t[0]}{fmt}"
        if t[-1:] in "−–":
            return f"{fmt};{fmt}\\{t[-1]}"
    return fmt


# ── document pass ────────────────────────────────────────────────────────────

def _excluded_lines(perc):
    """{page: {line_id: reason}} - furniture, watermarks and markup."""
    import structure_engine as S
    import structure_geometry as G
    import picture_text as PX
    furn = S.page_furniture(perc)
    out, plans, prev = {}, {}, None
    for page in perc.get("pages") or []:
        if not page.get("lines"):
            continue
        ex = {}
        for ln in page["lines"]:
            if ln["id"] in furn:
                ex[ln["id"]] = furn[ln["id"]]
        ex.update(S._watermark_lines(page))
        pic = PX.is_one(page)           # RUN T21 P4: no table runs on into a picture or out of it
        fb = G.fallback_plan(page, None if pic else prev, known_furniture=set(furn))
        for ig in fb.get("ignored") or []:
            why = str(ig.get("reason") or "")
            if ig.get("line_id") and ("markup" in why or "furniture" in why or "page number" in why):
                ex.setdefault(ig["line_id"], why)
        plans[page["page"]] = fb
        tabs = [r for r in fb["regions"] if r["kind"] == "table"]
        prev = tabs[-1] if tabs and not pic else prev
        out[page["page"]] = ex
    _repeated_table_headings(perc, plans, out)
    return out, plans


REPEATED_HEADING = ("a table heading printed again on a continuation page "
                    "(kept once, where the table starts)")


def _repeated_table_headings(perc, plans, excluded):
    """RUN T8 (stage 2): a table heading line printed again at the top of a
    continuation page is kept once - where the table starts. TRIGGER: a
    page's table heading reads (words, case aside) exactly like the LAST
    table heading of the pages before, and nothing else of the page stands
    above it. A different heading in between - a new table the document
    marks - keeps it."""
    def key(ln):
        return " ".join(str(ln.get("text") or "").split()).casefold()
    last = None
    for page in perc.get("pages") or []:
        plan = plans.get(page["page"])
        if not plan or page.get("picture"):
            continue
        by = {ln["id"]: ln for ln in page.get("lines") or []}
        for r in sorted((r for r in plan.get("regions") or [] if r.get("kind") == "table"),
                        key=lambda r: min((by[i]["top"] for i in r.get("header_line_ids") or []
                                           + r.get("line_ids") or [] if i in by), default=0)):
            heads = [by[i] for i in r.get("header_line_ids") or [] if i in by]
            if not heads:
                continue
            k = tuple(key(h) for h in heads)
            # RUN T21 (P1, E5): kept when this page prints something of its own
            # above it - the rows then do not run on under the page before's,
            # and the figures would stand there with no heading over them
            gone = excluded.get(page["page"]) or {}
            top = min(h["top"] for h in heads)
            between = any(ln["bottom"] <= top + 1 and ln["id"] not in gone and key(ln)
                          for ln in by.values())
            if k == last and last is not None and not between:
                for h in heads:
                    excluded.setdefault(page["page"], {}).setdefault(h["id"], REPEATED_HEADING)
            last = k


def _table_columns(plan):
    """{line_id: the table's columns} for the header and body lines of every
    table the page plan found (not its group heading lines, which span)."""
    out = {}
    for r in (plan or {}).get("regions") or []:
        if r["kind"] != "table" or not r.get("columns") or len(r["columns"]) < 2:
            continue
        groups = set(r.get("group_header_line_ids") or [])
        heads = set(r.get("header_line_ids") or [])
        for lid in list(r.get("line_ids") or []) + list(heads):
            if lid not in groups:
                out[lid] = (r["columns"], r.get("labels") if lid in heads
                            and len(heads) == 1 else None, lid not in heads)
    return out


#: a block kind in plain words (the reason a LayoutDoc block carries)
BLOCK_REASONS = {
    "table": "a table: lines whose words line up in the same columns",
    "kv": "label and value pairs",
    "form": "a form: labels in drawn boxes with their values",
    "title": "a title line",
    "heading": "a heading line",
    "note": "a note or footnote",
    "paragraph": "running sentences (a paragraph)",
    "text": "printed text with no other structure",
}


def _regions(plan):
    """{line_id: (region id, kind)} from a page plan."""
    out = {}
    for r in _positional(plan):
        for lid in list(r.get("line_ids") or []) + list(r.get("header_line_ids") or []):
            out[lid] = (r["id"], r["kind"])
    return out


def _positional(plan):
    """The plan's regions As Printed uses. A `form` region (a boxed form's
    label/value units, RUN T7b) is a Regular reading: As Printed places the
    same words where they are printed, so it is not used here."""
    return [r for r in (plan or {}).get("regions") or [] if r.get("kind") != "form"]


def _notes(plan):
    """{line_id: what it is} for the lines a page plan calls running text
    (`note`: a paragraph, a bullet, a disclosure) or a fill-in worksheet."""
    out = {}
    for r in _positional(plan):
        if r.get("kind") == "note":
            why = str(r.get("reason") or "note text")
            why = why.replace(" (not copied)", "").replace(", not copied", "")
            for lid in r.get("line_ids") or []:
                out[lid] = why
    return out


def _roles(plan):
    """{line_id: block kind} from a page plan."""
    out = {}
    for r in _positional(plan):
        for lid in r.get("line_ids") or []:
            out[lid] = r["kind"]
        for lid in r.get("header_line_ids") or []:
            out[lid] = "table_header"
        for lid in r.get("group_header_line_ids") or []:
            out[lid] = "group_heading"
    return out


# ── per page: cells ──────────────────────────────────────────────────────────

def _label_cuts(ws, labels):
    """A table's heading line cut at its own column labels: the word
    indexes where a label starts, when the words spell the labels in order
    (`UNIT PRICE` is one heading); None when they do not."""
    import re as _re

    def k(t):
        return _re.sub(r"[^0-9a-z]", "", str(t).casefold())
    want = [k(x) for x in labels if k(x)]
    cuts, i, acc, start = set(), 0, "", 0
    for j, w in enumerate(ws):
        if i >= len(want):
            return None
        if not acc:
            start = j
        acc += k(w["text"])
        if acc == want[i]:
            cuts.add(start)
            acc, i = "", i + 1
        elif not want[i].startswith(acc):
            return None
    return cuts if i == len(want) and not acc else None


def _in_label(ws, k) -> bool:
    """Word k continues a label that ends in a colon (`DUE DATE:`): every
    word from the one before it up to the colon word is letters only."""
    if k == 0:
        return False
    for j in range(k, min(len(ws), k + 4)):
        t = ws[j]["text"]
        if not re.fullmatch(r"[A-Za-z][A-Za-z.'/&-]*:?", t):
            return False
        if t.endswith(":"):
            return bool(re.fullmatch(r"[A-Za-z][A-Za-z.'/&-]*", ws[k - 1]["text"]))
    return False


_BOX_CODE = re.compile(r"^(?:[A-Z]{1,2}|\d{1,2}[A-Za-z]{0,2})$")


def _code_then_amount(cur, w) -> bool:
    """RUN T9 (4.8): a boxed form's entry `E  4,107.00` / `14H  52.00` is a
    CODE and an AMOUNT - two cells, cut where the page leaves a space of at
    least half the size between a short code (1-2 capitals, or a box number
    with a letter) and a figure."""
    if not cur or not is_figure(w["text"]) or not _BOX_CODE.match(cur[-1]["text"]):
        return False
    if len(cur) > 1 and not _BOX_CODE.match(cur[-2]["text"]):
        return False
    import structure_geometry as G
    if len(cur) > 1 and G.is_furniture(" ".join(x["text"] for x in cur[-2:] + [w])):
        # RUN T14 (V2): `1 OF 1` is a counter (`SHEET 1 OF 1`), not a code
        # `OF` and an amount - a monospaced page spaces it as wide
        return False
    size = max(float(w.get("size") or 10), 1.0)
    return w["x0"] - cur[-1]["x1"] >= 0.5 * size


def _word_box(boxes, w):
    """The drawn box a word is in: the 1.5 pt containment test, else by
    its middle (`_box_by_middle`). RUN T12: a FILLED box (a chip, a code
    square) inside the box found, holding the word by its middle, wins -
    a glyph box hangs 2-3 pt past its square, and the word is the square's,
    not the panel's around it."""
    b = PM.box_at(boxes, w["x0"], w["top"], w["x1"], w["bottom"], tol=1.5)
    m = _box_by_middle(boxes, w)
    if b is None:
        return m
    if m is not None and m is not b and m.get("fill") and             b["x0"] - 0.5 <= m["x0"] and m["x1"] <= b["x1"] + 0.5 and             b["top"] - 0.5 <= m["top"] and m["bottom"] <= b["bottom"] + 0.5 and             (m["x1"] - m["x0"]) * (m["bottom"] - m["top"]) < (b["x1"] - b["x0"]) * (b["bottom"] - b["top"]):
        return m
    return b


def _box_by_middle(boxes, w):
    """RUN T12 (A1): a value printed ON its box's bottom line (`706.68`
    drawn 2 pt through the rule of box 6) is in that box: the smallest box
    holding the word's whole width (1.5 pt slack) and its vertical middle,
    with at least 70% of the word's height inside."""
    h = max(w["bottom"] - w["top"], 0.1)
    mid = (w["top"] + w["bottom"]) / 2
    hits = [b for b in boxes if b["x0"] - 1.5 <= w["x0"] and w["x1"] <= b["x1"] + 1.5
            and b["top"] <= mid <= b["bottom"]
            and min(b["bottom"], w["bottom"]) - max(b["top"], w["top"]) >= 0.7 * h]
    if not hits:
        return None
    return min(hits, key=lambda b: (b["x1"] - b["x0"]) * (b["bottom"] - b["top"]))


_BOX_NUMBER = re.compile(r"^(?:\d{1,2}[a-z]?|[a-z])$")


def _colour_key(w):
    col = w.get("color")
    if isinstance(col, (list, tuple)):
        return tuple(round(float(x), 2) for x in col)
    return round(float(col), 2) if isinstance(col, (int, float)) else col


def _box_number_label(cur, w, b, cur_box) -> bool:
    """RUN T12 (A1): a form box's NUMBER and its label (`3  Social security
    wages`, `12a  See instructions`) are one label cell: the line so far is
    one box number (1-2 digits, an optional lower-case letter), the next
    word opens with a letter, both in the SAME drawn box, at most 1.6 sizes
    apart. Outside a drawn box (a quantity before a description in a table
    stays its own cell) only a BOLD number before a plain label of the same
    size: the last box of a form's row is often open on its right side.
    RUN T21: a box letter (`b  Employer number`) is such a mark too."""
    if b is not cur_box or len(cur) != 1 or not _BOX_NUMBER.match(cur[0]["text"]):
        return False
    if not re.match(r"[A-Za-z]|\d{1,2}(?:st|nd|rd|th)$", w["text"]):
        return False
    if b is None and not (cur[0].get("bold") and not cur[0].get("bold_measured") and not w.get("bold")
                          and abs(float(cur[0].get("size") or 0) - float(w.get("size") or 0)) <= 0.75):
        return False
    # a box number is printed in its label's colour; a numbered CALLOUT (a
    # light figure on a dark mark beside an explainer's heading) is not
    if _colour_key(w) != _colour_key(cur[0]):
        return False
    size = max(float(w.get("size") or 10), float(cur[0].get("size") or 10), 1.0)
    return 0 <= w["x0"] - cur[0]["x1"] <= 1.6 * size


def _one_graphic(cur, w) -> bool:
    """RUN T13 (W2): w continues the run `cur` of one header graphic - both
    read by OCR from the page-1 letterhead (`unverified_header`), sizes
    within 45%, tops within a quarter size, w starting within four letter
    heights of the run's end. A letter-spaced logo leaves word gaps wider than the gutter."""
    if not (w.get("unverified_header") and all(x.get("unverified_header") for x in cur)):
        return False
    s0 = max(float(x.get("size") or 0) for x in cur)
    s1 = float(w.get("size") or 0)
    # OCR boxes of one logo differ in height (one word's box takes in a
    # descender or the tagline under it: one word 17 pt, the next 24 pt) - the
    # letters' TOPS line up
    if not s0 or not s1 or abs(s0 - s1) > 0.45 * max(s0, s1):
        return False
    if abs(float(w["top"]) - float(cur[-1]["top"])) > 0.25 * min(s0, s1):
        return False
    return 0 <= w["x0"] - cur[-1]["x1"] <= 4.0 * min(s0, s1)


_LIST_MARKS = {"*", "•", "▪", "●", "◦", "‣", "⁃"}


def _list_mark(page, a, w, gut) -> bool:
    """RUN T21 (P1): the mark `a` that opens a piece of a line and the text
    `w` it introduces are one cell, whatever their ink or weight: the mark
    is no value and no separator - nothing stands before it. TRIGGER: a
    lone list mark, then a word opening with a letter within the gutter,
    no drawn rule between them."""
    return (a["text"] in _LIST_MARKS and w["text"][:1].isalpha()
            and 0 <= w["x0"] - a["x1"] <= gut and not _rule_between(page, a, w))


#: RUN T21: two words of one text stand at most this far apart, in text heights
RUN_GAP_SIZES = 0.45


def _wide_gap(a, b) -> bool:
    return b["x0"] - a["x1"] > RUN_GAP_SIZES * max(float(b.get("size") or 10), 1.0)


def _column_starts(page, lines, table_cols) -> dict:
    """RUN T21: {id(columns): x} where a word of a table's body line stands
    after a wide gap: the places the page itself starts a cell at."""
    import structure_geometry as G
    out = {}
    for ln in lines:
        cols, _labels, body = table_cols.get(ln["id"]) or (None, None, False)
        if not body:
            continue
        ws = G._words_of(page, ln)
        out.setdefault(id(cols), []).extend(
            b["x0"] for a, b in zip(ws, ws[1:]) if _wide_gap(a, b))
    return out


def _runs_on(a, b, starts) -> bool:
    """RUN T21: word `b` continues the text `a` ends, although a table column
    begins between them: both are plain words one ordinary space apart, and no
    other line of the table starts a cell where `b` stands. A long label that
    runs over the edge of a column (the columns other rows need) is one text;
    cutting it there left its words in three cells. A report whose columns are
    one space apart keeps its cut: its other lines start cells at that x."""
    if _wide_gap(a, b) or a["text"].endswith(":")             or not all(re.search(r"[^\W\d_]", w["text"]) and not re.search(r"\d", w["text"])
                       for w in (a, b)):
        return False
    near = 0.2 * max(float(b.get("size") or 10), 1.0)
    return not any(abs(x - b["x0"]) <= near for x in starts)


def _inside_dates(ws) -> set:
    """RUN T21: the indexes of the words that continue a date printed in words
    (`May 1, 2031`), its words one ordinary space apart. A date is one value:
    no table column begins inside it."""
    out = set()
    for i in range(len(ws) - 1):
        for n in (3, 2):
            run = ws[i:i + n]
            if len(run) == n and _is_date_words(run) \
                     and not any(_wide_gap(a, b) for a, b in zip(run, run[1:])):
                out.update(range(i + 1, i + n))
                break
    return out


def _segments(page, line, boxes, gut, cols=None, labels=None, starts=None):
    """The line cut at gaps wider than the gutter, where the next word lies
    in another drawn box, and - on a line of a table the geometry found -
    where the next word is in another of the table's columns (a fixed-width
    report separates its columns by ONE space). `starts` (a body line): the
    x where the table's other lines start a cell (`_runs_on`)."""
    import structure_geometry as G
    ws = G._words_of(page, line)
    cuts = _label_cuts(ws, labels) if labels else None
    out, cur, cur_box, cur_col = [], [], None, None
    whole = G.total_label(ws, cols) if cols else []        # RUN T17
    dated = _inside_dates(ws) if cols else set()
    for k, w in enumerate(ws):
        b = _word_box(boxes, w)
        col = G.column_of(whole[0] if w in whole else w, cols) if cols else None
        if cuts is not None:
            by_col = k in cuts and k not in dated
        else:
            by_col = bool(cols) and col != cur_col and k not in dated \
                 and not _in_label(ws, k) and not (starts is not None and k and _runs_on(ws[k - 1], w, starts))
        if cur and w.get("cell_start"):
            # RUN T15 (L3): a box number / label / value of a leader line
            # (engine/leaders.py) are three cells
            out.append((cur, cur_box))
            cur, cur_box, cur_col = [w], b, col
            continue
        if cur and not (cols and col != cur_col) and _box_number_label(cur, w, b, cur_box):
            cur_col = col
            cur.append(w)
            continue
        if cur and _one_graphic(cur, w):
            # RUN T13 (W2): the words of ONE letter-spaced header graphic
            # (`C A R S O N   B A N K` read by OCR) are one run of the same
            # line - one cell, as in Regular
            cur.append(w)
            continue
        if len(cur) == 1 and b is cur_box and not by_col and _list_mark(page, cur[0], w, gut) \
                and (k == 1 or cur[0]["x0"] - ws[k - 2]["x1"] > gut):
            cur_col = col
            cur.append(w)
            continue
        if cur and (w["x0"] - cur[-1]["x1"] > gut or b is not cur_box or by_col
                    or (not cols and (w["text"] in PAIR_MARKS or cur[-1]["text"] in PAIR_MARKS))
                    or _code_then_amount(cur, w)
                    or _rule_between(page, cur[-1], w) or _unit_break(page, cur[-1], w)):
            out.append((cur, cur_box))
            cur = []
        cur_col = col
        if not cur:
            cur_box = b
        cur.append(w)
    if cur:
        out.append((cur, cur_box))
    return out


#: RUN T8 (stage 3): beside a figure or date, a gap this many times the
#: page's word gap separates two printed units (`P.O. 4471   03/02/31`)
FIGURE_GAP_WORDS = 2.5
_DATE_TOKEN = re.compile(r"^\d{1,2}[/.\-]\d{1,2}[/.\-]\d{2,4}$")


def _style(w):
    col = w.get("color")
    col = tuple(round(float(x), 2) for x in col) if isinstance(col, (list, tuple)) else col
    # RUN T16: bold measured from the ink shows, it does not cut a cell in two
    bold = bool(w.get("bold")) and not w.get("bold_measured")
    if w.get("origin") == "ocr":
        return (bold, 0, col)                       # RUN T16: OCR guesses a word's size
    return (bold, round(float(w.get("size") or 0) / 1.5), col)


def _unit_break(page, a, b) -> bool:
    """RUN T8 (stage 3): word `b` starts another printed unit than word `a`
    on one line - so they are two cells, never one glued cell. TRIGGER:
    (i) the two are set apart (not touching) and differ in style - bold,
    size (beyond about 1.5 pt) or ink colour; or (ii) one of them is a
    figure or a date and the gap between them is over FIGURE_GAP_WORDS word
    gaps of the page (wider than a space, narrower than the gutter).
    WRONG FIRE: a bold word inside a sentence (sentences are paragraph
    text, left out by default); `Total  $5.00` printed with a wide space
    (label and value - the split the page means)."""
    import structure_geometry as G
    gap = b["x0"] - a["x1"]
    if G.tag_beside(a, b, page):
        return True                       # text drawn in white beside printed text
    if gap <= 0.5:
        return False
    if re.fullmatch(r"[%)\]*.,;:]+", b["text"]):
        return False                      # a unit or closing mark belongs to its figure
    if _style(a) != _style(b) and a["text"] not in SEPARATORS and b["text"] not in SEPARATORS \
            and not re.fullmatch(r"[$€£¥₹(+\-−]", a["text"]):
        return True
    fig = lambda t: is_figure(t) or bool(_DATE_TOKEN.match(t))   # noqa: E731
    if fig(a["text"]) or fig(b["text"]):
        if re.fullmatch(r"[$€£¥₹#]", a["text"]):
            return False
        wg = page.setdefault("_word_gap", G.word_gap(page))
        return gap > FIGURE_GAP_WORDS * max(wg, 1.0)
    return False


def _rules_clear_of_words(page) -> list:
    """RUN T21 P4: the page's vertical rules, less every line found on a scan
    that runs THROUGH the text of two scanned lines or more (at a line's
    middle height it passes inside a word's box, or inside one ordinary word
    space) - one word the reader ran over a rule is not enough. A printed rule never
    runs through printed text; what does is the scan's line finder reading
    the dark ground between the letters of light text set on a dark panel
    (a callout) as thin vertical lines - and those cut one sentence into a
    cell per word. Only scan-read words count, so a text-layer page keeps
    every rule it draws."""
    by_id = {w["id"]: w for w in page.get("words") or []}
    rows = []
    for ln in page.get("lines") or []:
        ws = sorted((by_id[i] for i in ln.get("word_ids") or [] if i in by_id),
                    key=lambda w: w["x0"])
        if ws and all(w.get("origin") == "ocr" for w in ws):
            rows.append(ws)

    def through(ws, x, lo, hi):
        if not lo <= (ws[0]["top"] + ws[0]["bottom"]) / 2 <= hi:
            return False
        for w in ws:
            m = 0.15 * max(float(w.get("size") or 0), 1.0)
            if w["x0"] + m < x < w["x1"] - m:
                return True                    # through a word
        for a, b in zip(ws, ws[1:]):
            # a scanned word's size is its ink: the space in type terms
            space = RUN_GAP_SIZES * max(float(b.get("size") or 10), 1.0) / OCR_CAP_HEIGHT
            if a["x1"] <= x <= b["x0"] and b["x0"] - a["x1"] <= space:
                return True                    # through one ordinary space
        return False
    out = []
    for e in (page.get("edges") or {}).get("v") or []:
        y0, y1, x = e[0], e[1], e[2]
        lo, hi = min(y0, y1), max(y0, y1)
        if sum(1 for ws in rows if through(ws, x, lo, hi)) < 2:
            out.append((y0, y1, x))
    return out


def _boxes_clear_of_words(page, boxes) -> list:
    """RUN T21 P4: the page's boxes less every RULED box a side of which is
    a line `_rules_clear_of_words` refuses (a scan's line through text): a
    cell drawn by lines that are not there is no cell. A filled box, and
    every box of a page with no such line, is kept."""
    if "_cut_rules" not in page:
        page["_cut_rules"] = _rules_clear_of_words(page)
    kept = {(round(e[0], 1), round(e[1], 1), round(e[2], 1)) for e in page["_cut_rules"]}
    false = [e for e in (page.get("edges") or {}).get("v") or []
             if (round(e[0], 1), round(e[1], 1), round(e[2], 1)) not in kept]
    if not false:
        return boxes

    def on_false(b):
        # sides within the ruling's snap (3 pt), over most of the box's height
        h = max(b["bottom"] - b["top"], 0.1)
        return any(min(abs(b["x0"] - e[2]), abs(b["x1"] - e[2])) <= 3.0
                   and min(b["bottom"], max(e[0], e[1])) - max(b["top"], min(e[0], e[1])) > 0.5 * h
                   for e in false)
    return [b for b in boxes if b.get("source") != "ruled" or not on_false(b)]


def _rule_between(page, a, b) -> bool:
    """RUN T7b: a drawn vertical rule passes between word `a` and the next
    word `b` on their line (a heading bar filled as ONE box but ruled into
    cells): two words a rule separates are never one cell."""
    lo, hi = a["x1"], b["x0"]
    if hi - lo < 0.5:
        return False
    mid = (max(a["top"], b["top"]) + min(a["bottom"], b["bottom"])) / 2
    if "_cut_rules" not in page:
        page["_cut_rules"] = _rules_clear_of_words(page)
    xs = [x for y0, y1, x in page["_cut_rules"]
          if lo - 0.5 <= x <= hi + 0.5 and min(y0, y1) - 0.5 <= mid <= max(y0, y1) + 0.5]
    if not xs:
        return False
    return not (RULE_ACROSS_TEXT and _drawn_across(a, b, min(xs), max(xs)))


#: RUN T21 7B: switch for `_drawn_across` (off = every rule between two
#: words cuts them, as before). Run 75 measured one document; run 76 turns
#: it ON for the full DEV As Printed build that measures it
RULE_ACROSS_TEXT = True


def _drawn_across(a, b, s0, s1) -> bool:
    """RUN T21 7B: the ONE stroke (edges s0..s1, at most 1 pt apart) between
    text-layer words `a` and `b` is drawn ACROSS their line, not between two
    cells: its ink overlaps a word's box, or comes within 0.5 pt of one while
    the two words stand no further apart than one ordinary word space (0.35 em,
    the cap of `word_gap`). A cell's border leaves room on both sides of it;
    a line drawn over printed text (a callout's pointer from a marker to the
    part of a form it names) does not, and cutting there broke one label into
    two cells (`Issuer | Name:`). Scan-read words keep `_rules_clear_of_words`."""
    if s1 - s0 > 1.0 or a.get("origin") == "ocr" or b.get("origin") == "ocr":
        return False
    size = min(float(a.get("size") or 0), float(b.get("size") or 0))
    gap = b["x0"] - a["x1"]
    if size <= 0:
        return False
    if s0 < a["x1"] - 0.1 or s1 > b["x0"] + 0.1:
        # the ink is over a word, and the gap is no wider than one letter
        # (the stroke covers a glyph the text layer does not hold)
        return gap <= 0.5 * size
    near = min(s0 - a["x1"], b["x0"] - s1)
    return near <= 0.5 and gap <= 0.35 * size


_RANGE_MARK = {"-", "\u2013", "\u2014", "to", "through", "thru", "until"}
RANGE_REASON = "the mark between the two dates of a range (each date is its own cell)"
_DATE_WORDS = [
    re.compile(r"^\d{1,2}[/.\-]\d{1,2}[/.\-]\d{2,4}$"),
    re.compile(r"^\d{4}-\d{2}-\d{2}$"),
    re.compile(r"^[A-Za-z]{3,9}\.? \d{1,2},? \d{4}$"),
    re.compile(r"^\d{1,2} [A-Za-z]{3,9}\.?,? \d{4}$"),
]


def _is_date_words(ws) -> bool:
    t = " ".join(w["text"] for w in ws)
    return 1 <= len(ws) <= 3 and any(p.match(t) for p in _DATE_WORDS)


def date_range(ws):
    """RUN T8 (stage 3): (label words, first date, mark words, second date)
    when a piece of a line ENDS in a date range (`Period 01/03/31 - 31/03/31`,
    `for May 1, 2031 to May 31, 2031`); else None."""
    for k in range(1, len(ws) - 1):
        if ws[k]["text"].casefold() not in _RANGE_MARK:
            continue
        right = ws[k + 1:]
        if not _is_date_words(right):
            continue
        for m in range(max(0, k - 3), k):
            if _is_date_words(ws[m:k]):
                return ws[:m], ws[m:k], [ws[k]], right
    return None


def _split_label_value(seg, in_row=False):
    """AP3: [(words, role)] - the label/value split of one segment."""
    import structure_engine as S
    try:
        parts = S.split_pairs(seg, in_row)
    except Exception:
        parts = [(seg, "text")]
    out = []
    for ws, role in parts:
        if not ws:
            continue
        if role == "sep":
            # a separator mark printed between pairs is a printed word: it
            # stays, as its own small cell
            out.append((ws, "text"))
        else:
            out.append((ws, role))
    return out


def _box_is_cell(box, segs_in_box):
    """A drawn box holding ONE column of text (every piece starting at about
    one left edge, one piece per printed line) is one cell."""
    if box is None or not segs_in_box:
        return False
    lines = {}
    for s in segs_in_box:
        lines.setdefault(s["line"], []).append(s)
    if any(len(v) > 1 for v in lines.values()):
        return False
    if len(lines) < 2:
        return False
    # RUN T8 (stage 3b): one cell only when the lines are ONE label or
    # sentence wrapped inside the box - each line continuing the one above
    # (`_continues`) at one print size; separate printed lines (a title and
    # the line under it) are separate cells
    order = sorted(segs_in_box, key=lambda s: s["line"])
    if any(abs(a["size"] - b["size"]) > 0.5 or not _continues(a["text"], b["text"])
           for a, b in zip(order, order[1:])):
        return False
    x0s = [s["x0"] for s in segs_in_box]
    return max(x0s) - min(x0s) <= 6.0 or all(abs(
        (s["x0"] + s["x1"]) / 2 - (box["x0"] + box["x1"]) / 2) <= 6.0 for s in segs_in_box)


def _align_in_box(seg, box):
    lg = seg["x0"] - box["x0"]
    rg = box["x1"] - seg["x1"]
    if lg > 3 and rg > 3 and abs(lg - rg) <= max(3.0, 0.15 * (box["x1"] - box["x0"])):
        return "center"
    return "right" if rg < lg else "left"


#: RUN T8 (stage 2): why paragraph text is not in a cell
PARAGRAPH_REASON = "paragraph text not copied"
#: a mark printed only to separate pairs on a line (`·`, `|`, a dash)
SEPARATORS = {"\u00b7", "|", "\u2014", "\u2013", "\u2022", "\u00a6", "\u2016", "\u2219"}
SEPARATOR_REASON = "a separator mark between printed pairs (not a value)"
#: RUN T9 (3.4): marks that only ever SEPARATE printed pairs (`<number> ·
#: <label>`): a line is cut before and after them. A dash is not one - it is
#: punctuation inside a description (`ACH DEBIT — BLUE RIVER`)
PAIR_MARKS = {"·", "|", "•", "¦", "‖", "∙"}


def include_paragraphs() -> bool:
    """INCLUDE_PARAGRAPHS (default off): paragraph text is copied, one
    merged, wrapped cell across the document per paragraph."""
    try:
        import llm_contract as C
        return bool(C.setting("INCLUDE_PARAGRAPHS", False))
    except Exception:
        return False


def _where(page, ln) -> str:
    h = float(page.get("height") or 792) or 792.0
    y = ln["top"] / h
    return "top" if y < 0.33 else "middle" if y < 0.67 else "bottom"


def _side_paragraphs(page, lines, feats, excluded) -> dict:
    """RUN T12 (A6): running text in a SIDE ZONE (`perception.side_zone`, a
    narrow column beside the main content - a form's instruction column) is
    a paragraph. Its lines interleave with the main content's in page order,
    so the paragraph rule never saw two of them in a row; here they are read
    on their own, top to bottom. Centred or ragged lines are allowed (a side
    column sets them so); every line must be plain running text (no date,
    amount, pair, widget - `structure_geometry._plain`), set one under
    another (at most 1.8 sizes apart), 3+ lines, 12+ words, ending a
    sentence. {line id: paragraph id}"""
    import structure_geometry as G
    x = page.get("side_split")
    if not x:
        return {}
    # the side zone is the NARROW side of the line (perception keeps it
    # under 35% of the width) - never decided by counting lines, as a dense
    # instruction column has more lines than the form beside it
    if not lines:
        return {}
    right = max(ln["x1"] for ln in lines) - x <= x - min(ln["x0"] for ln in lines)
    side = [ln for ln in lines if ln["id"] not in excluded
            and ((ln["x0"] >= x) if right else (ln["x1"] <= x))]
    side.sort(key=lambda ln: ln["baseline"])
    out, i = {}, 0
    while i < len(side):
        j = i
        while j < len(side) and G._plain(feats[side[j]["id"]]) and (
                j == i or side[j]["baseline"] - side[j - 1]["baseline"]
                <= 1.8 * float(side[j].get("size") or 10)):
            j += 1
        run = side[i:j]
        text = " ".join(ln["text"] for ln in run).rstrip()
        if len(run) >= 3 and len(text.split()) >= 12 and text.endswith((".", "?", "!")):
            for ln in run:
                out[ln["id"]] = run[0]["id"]
            i = j
        else:
            i = max(j, i + 1)
    return out


def _whole_paragraphs(lines, feats, para_of, excluded) -> None:
    """RUN T21: a paragraph is left out whole, or not at all. Its lines were
    looked for one after another in page order, so a line of other text
    printed level with them (a large title beside a side note) cut the run and
    the sheet kept the first half of a sentence. A line joins the paragraph it
    runs into when it stands one line over or under it (the paragraph's own
    pitch), on its left edge, in its type size, reads as running text, and the
    lower of the two lines goes on in lower case after an upper one that ends
    no sentence and no label. The paragraph is completed up to the line it
    BEGINS on or not at all: cut anywhere else, the sheet would still show a
    part of the sentence. When a line it begins on holds a figure (`You used
    640 units` / `in 30 days, or ...`), that line stays on the sheet, so the
    whole paragraph stays with it. `para_of` is completed in place."""
    import structure_geometry as G
    groups = {}
    for ln in lines:
        if ln["id"] in para_of:
            groups.setdefault(para_of[ln["id"]], []).append(ln)
    for pid, run in groups.items():
        run.sort(key=lambda ln: ln["baseline"])
        if len(run) < 2:
            continue
        pitch = statistics.median(b["baseline"] - a["baseline"] for a, b in zip(run, run[1:]))
        size = float(run[-1].get("size") or 10)
        was = {ln["id"] for ln in run}
        grew = True
        while grew:
            grew = False
            for ln in lines:
                if ln["id"] in para_of or ln["id"] in excluded or not G._plain(feats[ln["id"]]):
                    continue
                for up, low, side in ((ln, run[0], 0), (run[-1], ln, len(run))):
                    if (abs(low["baseline"] - up["baseline"] - pitch) <= 0.2 * size
                            and abs(float(ln.get("size") or 10) - size) <= 0.5
                            and abs(ln["x0"] - run[-1]["x0"]) <= 0.25 * size
                            and low["text"].strip()[:1].islower()
                            and not up["text"].rstrip().endswith((".", "!", "?", ":", ";"))):
                        para_of[ln["id"]] = pid
                        run.insert(side, ln)
                        grew = True
                        break
                if grew:
                    break
        first = next(i for i, ln in enumerate(run) if ln["id"] in was)
        if any(ch.isdigit() for ln in run[:first] for ch in ln["text"]):
            stays = run
        elif run[0]["text"].strip()[:1].islower():
            stays = run[:first]
        else:
            stays = []
        for ln in stays:
            del para_of[ln["id"]]


def page_cells(page, excluded, roles, gut=None, table_cols=None, regions=None,
               notes=None, paragraphs=None):
    """The cells of one page (before the document grid): each with its
    words, extent, box, alignment, line and role; plus the left-out words.
    `notes` ({line id: why}) are the lines the plan calls running text or a
    fill-in worksheet; with paragraphs off (INCLUDE_PARAGRAPHS) they and
    every paragraph run are left out, said, never a cell."""
    import structure_geometry as G
    paragraphs = include_paragraphs() if paragraphs is None else paragraphs
    notes = notes or {}
    gut = G.gutter(page) if gut is None else gut
    boxes = _boxes_clear_of_words(page, PM.boxes_of(page))
    # RUN T12 (A9): a rounded outline (a card) is a box like a ruled one
    boxes = boxes + [o for o in ((page.get("strokes") or {}).get("outlines") or [])
                     if not any(abs(o["x0"] - b["x0"]) <= 2 and abs(o["x1"] - b["x1"]) <= 2
                                and abs(o["top"] - b["top"]) <= 2
                                and abs(o["bottom"] - b["bottom"]) <= 2 for b in boxes)]
    lines = sorted(page.get("lines") or [], key=lambda ln: (ln["top"], ln["x0"]))
    by_id = {w["id"]: w for w in page.get("words") or []}
    page.setdefault("_by_id", by_id)
    left_out, segs = [], []
    range_first = set()
    feats = {ln["id"]: G.features(page, ln, gut) for ln in lines}
    para_of = {}
    i = 0
    while i < len(lines):
        j = G.paragraph_run(lines, [feats[ln["id"]] for ln in lines], i) \
            if lines[i]["id"] not in excluded else i
        if j > i + 0:
            if j - i >= 2:
                for k in range(i, j):
                    para_of[lines[k]["id"]] = lines[i]["id"]
            i = j
        else:
            i += 1
    for lid, pid in _side_paragraphs(page, lines, feats, excluded).items():
        para_of.setdefault(lid, pid)
    _whole_paragraphs(lines, feats, para_of, excluded)
    starts = _column_starts(page, lines, table_cols or {})
    for li, ln in enumerate(lines):
        why = excluded.get(ln["id"])
        if why is None and not paragraphs and (ln["id"] in para_of or ln["id"] in notes):
            kind = notes.get(ln["id"]) or "paragraph"
            why = (f"{PARAGRAPH_REASON} ({kind}; {_where(page, ln)} of the page; "
                   f"INCLUDE_PARAGRAPHS copies it)")
        if why is not None:
            for wid in ln["word_ids"]:
                if wid in by_id:
                    left_out.append({"page": page["page"], "id": wid, "text": by_id[wid]["text"],
                                     "reason": why, "line": ln["id"]})
            continue
        if ln["id"] in notes and ln["id"] not in para_of:
            # paragraphs on: a note line is part of its region's paragraph
            para_of[ln["id"]] = "n" + str((regions or {}).get(ln["id"], (ln["id"], ""))[0])
        role = roles.get(ln["id"], "text")
        region = (regions or {}).get(ln["id"], ("", role))[0]
        if ln["id"] in para_of:
            ws = [by_id[w] for w in ln["word_ids"] if w in by_id]
            segs.append({"words": ws, "line": li, "box": None, "role": "paragraph",
                         "para": para_of[ln["id"]], "region": "para:" + para_of[ln["id"]]})
            continue
        cols, labels, body = (table_cols or {}).get(ln["id"]) or (None, None, False)
        cut_line = _segments(page, ln, boxes, gut, cols, labels,
                             starts.get(id(cols), []) if body else None)
        for ws, box in cut_line:
            pieces = _split_label_value(ws, len(cut_line) >= 4) if box is None or len(ws) > 1 else [(ws, "text")]
            if box is None or len(ws) > 1:
                # RUN T21 7B: `Less: <words>  <figure>` is one label
                import structure_engine as S
                pieces = S.colon_prefix(pieces, [c[0] for c in cut_line], ws,
                                        S.line_starts(page, lines))
            if (cols or feats[ln["id"]]["n_amounts"] >= 3) and not any(w["text"].endswith(":") for w in ws):
                pieces = [(ws, "text")]   # RUN T16: a table's columns cut its cells
            if not cols:
                cut = []
                for pws, prole in pieces:
                    dr = date_range(pws)
                    if dr is None:
                        cut.append((pws, prole))
                        continue
                    label, d1, mark, d2 = dr
                    if label:
                        cut.append((label, "label"))
                    cut += [(d1, "value"), (d2, "value")]
                    range_first.add(id(d1[0]))
                    left_out += [{"page": page["page"], "id": w["id"], "text": w["text"],
                                  "reason": RANGE_REASON, "line": ln["id"]} for w in mark]
                pieces = cut
            for pws, prole in pieces:
                if all(w["text"] in (SEPARATORS if not cols else PAIR_MARKS) for w in pws):
                    # RUN T8 (stage 2): a separator is never its own cell
                    left_out += [{"page": page["page"], "id": w["id"], "text": w["text"],
                                  "reason": SEPARATOR_REASON, "line": ln["id"]} for w in pws]
                    continue
                segs.append({"words": pws, "line": li, "box": box, "region": region,
                             "role": role if prole == "text" else f"{role}:{prole}",
                             "tcols": cols if cols and box is None else None})
    for s in segs:
        s["x0"] = min(w["x0"] for w in s["words"])
        if len(s["words"]) > 1 and s["words"][0]["text"] in _LIST_MARKS:
            # RUN T21: the mark hangs left of its text - the cell starts where
            # the text does, as the item's next printed line does
            s["x0"] = s["words"][1]["x0"]
        s["x1"] = max(w["x1"] for w in s["words"])
        s["top"] = min(w["top"] for w in s["words"])
        s["bottom"] = max(w["bottom"] for w in s["words"])
        s["text"] = " ".join(w["text"] for w in s["words"])
        s["size"] = statistics.median([float(w.get("size") or 10) for w in s["words"]])
        s["baseline"] = lines[s["line"]]["baseline"]
        s["page"] = page["page"]
        if id(s["words"][0]) in range_first:
            s["range_first"] = True
    segs = _wrapped_headings(_wrapped_in_boxes(_wrapped_cells(_wrapped_figures(_small_beside_big(segs, gut)))))
    # P2: a box holding one column of lines is one cell; a paragraph is one
    by_box = {}
    for s in segs:
        if s["box"] is not None:
            by_box.setdefault(id(s["box"]), []).append(s)
    merged = []
    gone = set()
    for k, group in by_box.items():
        box = group[0]["box"]
        inside = [b for b in boxes if b is not box and b["x0"] >= box["x0"] - 0.5
                  and b["x1"] <= box["x1"] + 0.5 and b["top"] >= box["top"] - 0.5
                  and b["bottom"] <= box["bottom"] + 0.5]
        ids = {id(s) for s in group}
        intruders = [s for s in segs if id(s) not in ids
                     and box["x0"] <= (s["x0"] + s["x1"]) / 2 <= box["x1"]
                     and box["top"] <= (s["top"] + s["bottom"]) / 2 <= box["bottom"]]
        if not inside and not intruders and _box_is_cell(box, group):
            group.sort(key=lambda s: s["line"])
            merged.append(_join(group, "\n", box=box))
            gone.update(id(s) for s in group)
    paras = {}
    for s in segs:
        if s.get("para"):
            paras.setdefault(s["para"], []).append(s)
    for pid, group in paras.items():
        group.sort(key=lambda s: s["line"])
        c = _join(group, " ", box=None)
        c["role"] = "paragraph"
        c["full_width"] = True                # wrap: _join (lines > 1)
        merged.append(c)
        gone.update(id(s) for s in group)
    out = [s for s in segs if id(s) not in gone] + merged
    out.sort(key=lambda s: (s["line"], s["x0"]))
    return out, left_out


def _wrapped_cells(segs):
    """AP4: a cell's text wrapped onto the next printed line is ONE cell
    merged down. TRIGGER: a line holding exactly one piece, of words with no
    figure, starting at the left edge (within 2 pt) of a text piece on the
    line just above (at most 1.3 line heights), which shares its region and
    holds other pieces too (a record whose description wrapped:
    `... SERVICE CHARGE` over `REF 77`). WRONG FIRE: a one-piece line
    printed tight under a record's first column that is its own row."""
    by_line = {}
    for s in segs:
        by_line.setdefault(s["line"], []).append(s)
    gone = set()
    for li in sorted(by_line):
        cur = by_line[li]
        prev = by_line.get(li - 1)
        if len(cur) != 1 or not prev or len(prev) < 2:
            continue
        s = cur[0]
        if not re.search(r"[A-Za-z]{2,}", s["text"]):
            continue                     # marks and codes (`[ ]`) are not wrapped words
        if s.get("box") is not None or s.get("role") == "paragraph" or is_figure(s["text"]) \
                or any(ch.isdigit() for ch in s["text"]) and len(s["words"]) == 1:
            continue
        above = next((p for p in prev if abs(p["x0"] - s["x0"]) <= 2.0
                      and not is_figure(p["text"]) and p.get("box") is None
                      and p.get("region") == s.get("region")), None)
        if above is None:
            continue
        drop = s["baseline"] - above["baseline"]
        if drop > 1.3 * _type_size(s):
            continue                     # RUN T21 P4: in type terms, so a scan joins as its twin does
        if drop > 1.3 * max(s["size"], 1.0) and any(
                abs(n["x0"] - s["x0"]) <= 2.0 for n in by_line.get(li + 1) or [] if len(by_line[li + 1]) == 1):
            # RUN T21 P4: joined only in type terms (an OCR piece), and the
            # next line is again one piece at the same left edge: a LIST of
            # items (one deduction under another), not a wrapped text
            continue
        if above is min(prev, key=lambda p: p["x0"]) and not _continues(above["text"], s["text"]):
            # RUN T8 (stage 3b): under the line's FIRST piece (a list of
            # labels, nothing keyed to their left) a capitalised line is a
            # new label - its own row; under a record's description (a
            # date or a number to its left) it is the description wrapped
            continue
        if not _continues(above["text"], s["text"]) \
                and not any(p["x1"] <= above["x0"] and any(ch.isdigit() for ch in p["text"]) for p in prev):
            # RUN T21 (P1): no date or number to the left: the second column
            # of a list of labels (`EMAIL` over `PHONE`), not a record
            continue
        above["words"] = above["words"] + s["words"]
        above["text"] = above["text"] + "\n" + s["text"]
        above["x1"] = max(above["x1"], s["x1"])
        above["bottom"] = max(above["bottom"], s["bottom"])
        above["last_line"] = s["line"]
        above["wrap"] = True
        gone.add(id(s))
    return [s for s in segs if id(s) not in gone]


#: RUN T21 (P1): type this many times larger than a piece beside it
BIG_TYPE = 1.6


def _spans_both(o, a, s) -> bool:
    """RUN T21 (P1): the piece `o` is one mark in large type standing beside
    BOTH lines `a` and `s` of a smaller two-line title: it takes no line of
    its own from them."""
    slack = 0.3 * s["size"]
    return (o["size"] >= BIG_TYPE * max(a["size"], s["size"])
            and o["top"] <= a["top"] + slack and o["bottom"] >= s["bottom"] - slack)


def _small_beside_big(segs, gut):
    """RUN T21 (P1): a short word in small type printed right before a mark in
    large type and wholly within its height is read as one text with it: one
    cell, the small word first. CAUSE: lines are made from baselines, and
    the small word's line held the second line of a title further right, so
    it stood a row below its own mark. TRIGGER: one word without a digit,
    the large piece (`BIG_TYPE` times its size) the next thing printed to
    its right, within the gutter, in the same box, with letters in it, read
    on another line. A currency sign before its figure is not a word."""
    gone = set()
    for s in segs:
        if len(s["words"]) != 1 or not s["text"].isalpha() or len(s["text"]) < 2                 or s["role"] == "paragraph" or s["words"][0].get("origin") == "ocr":
            continue                         # OCR guesses a word's size
        for o in segs:
            if o is s or o["line"] == s["line"] or o.get("box") is not s.get("box")                     or o["role"] == "paragraph" or o["size"] < BIG_TYPE * s["size"]                     or not re.search(r"[A-Za-z]", o["text"]):
                continue
            if not (0 <= o["x0"] - s["x1"] <= gut and o["top"] <= s["top"]
                    and s["bottom"] <= o["bottom"] + 0.1 * o["size"]):
                continue
            o["words"] = s["words"] + o["words"]
            o["text"] = s["text"] + " " + o["text"]
            o["x0"] = s["x0"]
            gone.add(id(s))
            break
    return [s for s in segs if id(s) not in gone]


def _own_baseline(s) -> float:
    """RUN T21 (P1): the height a piece is itself printed at. A printed line's
    baseline is the median of everything level with it, so a text of another
    panel beside it moves it by a point or two."""
    ws = s["words"]
    if any(w.get("origin") == "ocr" or w.get("baseline") is None for w in ws):
        return s["baseline"]
    return statistics.median(float(w["baseline"]) for w in ws)


def _two_entries(a, s, base_a, segs) -> bool:
    """RUN T21 (P1): the pieces `a` and `s` below it are two ENTRIES of a list
    or a table, not one wrapped text. CAUSE: the names of the payees of a fee
    table all open in lower case (`to ...`), so eight rows' names were read as
    one wrapped label and stood in the first row's cell. TRUE when
      * a figure, a date or a row number stands on each of the two printed
        lines, the two on one left or right edge, in the pieces' own box and type size,
        and the lower line holds at least half as many figures as the upper
        one: each line is a record (a security's name wrapped beside a yield
        printed under its income is one record on two lines); or
      * the two lines open with row numbers that follow each other; or
      * both end in a colon: two labels; or
      * the same text is printed again on the same edge within three lines
        (`YES` over `YES` over `NO`): the answers of a list. A wrapped text
        does not repeat a line of itself."""
    base_s = _own_baseline(s)
    tol = 0.3 * max(s["size"], 1.0)

    def figures(base):
        return [o for o in segs if o is not a and o is not s and o.get("role") != "paragraph"
                and abs(_own_baseline(o) - base) <= 0.3 * s["size"]
                and o.get("box") is s.get("box") and abs(o["size"] - s["size"]) <= 0.1 * s["size"]
                and (is_figure(o["text"]) or re.fullmatch(r"\d{1,3}[.)]?", o["text"]))]
    upper, lower = figures(base_a), figures(base_s)
    if any(p["text"].strip(".)").isdigit() and q["text"].strip(".)").isdigit()
           and int(q["text"].strip(".)")) == int(p["text"].strip(".)")) + 1
           and abs(p["x0"] - q["x0"]) <= tol and p["x0"] < a["x0"] for p in upper for q in lower):
        return True                          # numbered rows: `01` over `02`
    for p in upper if 2 * len(lower) >= len(upper) else ():
        for q in lower:
            if p is not q and (abs(p["x0"] - q["x0"]) <= tol or abs(p["x1"] - q["x1"]) <= tol):
                return True
    here = {a["text"].split(chr(10))[-1], s["text"]}
    if len(here) == 1 or all(t.rstrip().endswith(":") for t in here):
        return True                          # one text twice, or two labels
    return any(o is not a and o is not s and o["text"] in here and abs(o["x0"] - s["x0"]) <= tol
               and abs(_own_baseline(o) - base_s) <= 3.9 * s["size"]
               for o in segs)


def _block_of_lines(a, s, base_a, segs) -> bool:
    """RUN T21 (P1): two capitalised lines in large or bold type are an
    address or a list, not a title, when the next line printed at the same
    pitch, on the same edge and in the same size carries a digit (a company's
    two names over its street and number): the names would be one cell and the
    street another. So are the lines of one stack of which two open or end
    with the same word (`Order Number` over `Invoice Number`): a list."""
    base_s = _own_baseline(s)
    pitch = base_s - base_a
    stack = sorted((o for o in segs if abs(o["x0"] - s["x0"]) <= 0.3 * s["size"]
                    and abs(o["size"] - s["size"]) <= 0.5 and o.get("box") is s.get("box")
                    and _style(o["words"][0])[0] == _style(s["words"][0])[0]), key=_own_baseline)
    if s in stack and a in stack:
        k = stack.index(s)
        lo = hi = k
        while lo and _own_baseline(stack[lo]) - stack[lo - 1].get("last_own", _own_baseline(stack[lo - 1])) \
                <= 1.45 * s["size"]:
            lo -= 1
        while hi + 1 < len(stack) and _own_baseline(stack[hi + 1]) - _own_baseline(stack[hi]) <= 1.45 * s["size"]:
            hi += 1
        texts = [t.casefold().split() for o in stack[lo:hi + 1] for t in o["text"].split(chr(10))]
        texts = [t for t in texts if len(t) >= 2]
        if any(p[0] == q[0] and len(p[0]) > 3 or p[-1] == q[-1] and len(p[-1]) > 3
               for i, p in enumerate(texts) for q in texts[i + 1:]):
            return True
    # (a figure under a two-line column heading is no street: it has no word)
    return any(o is not a and o is not s and abs(o["x0"] - s["x0"]) <= 0.3 * s["size"]
               and abs(a["x0"] - s["x0"]) <= 0.3 * s["size"] and re.search(r"[A-Za-z]{2,}", o["text"])
               and abs(o["size"] - s["size"]) <= 0.5 and any(ch.isdigit() for ch in o["text"])
               and _style(o["words"][0])[0] == _style(s["words"][0])[0]
               and abs(_own_baseline(o) - base_s - pitch) <= 0.1 * s["size"]
               for o in segs)


def _heading_over_record(a, s, segs) -> bool:
    """RUN T21 (P1): `s` is a word cell of a RECORD and `a` the column heading
    over it, not two lines of one title. CAUSE: on a page whose headings and
    names are set alike, `Security Name` took the first security's name into
    its cell, and the record had none. TRUE when the lower line holds two or
    more figures or dates in the pieces' own box and type size, one of them
    within eight text sizes of `s` (a table of another panel may stand level
    with a heading's second line), the upper line none."""
    def values(base):
        return [max(o["x0"] - s["x1"], s["x0"] - o["x1"]) for o in segs
                if o is not a and o is not s and o.get("role") != "paragraph"
                   and o.get("box") is s.get("box") and abs(o["size"] - s["size"]) <= 0.15 * s["size"]
                   and abs(_own_baseline(o) - base) <= 0.3 * s["size"]
                   and re.search(r"\d", o["text"]) and not re.search(r"[^\W\d_]", o["text"])]
    lower = values(_own_baseline(s))
    return len(lower) >= 2 and min(lower) <= 8 * s["size"] and not values(a.get("last_own", _own_baseline(a)))


def _rest_of_sentence(a, s, pieces):
    """RUN T21 (P1): the piece `v` printed right after the label `a` when the
    three are ONE sentence: `Note:` | `send two copies of this` over `form to
    the office`. A sentence may open with a word and a colon; its first line
    was cut there like a label and its value, and its next line then stood
    under the label. TRIGGER: `a` ends in a colon, `s` (below, on a's left
    edge, opening in lower case) runs on under `v`, and `v` is words that
    follow the colon at an ordinary space."""
    if not a["text"].rstrip().endswith(":") or not s["text"][:1].islower():
        return None
    for v in pieces:
        if v is a or v is s or v.get("box") is not a.get("box") or is_figure(v["text"]) \
                 or abs(v["size"] - a["size"]) > 0.5 or len(v["words"]) < 2 \
                 or abs(_own_baseline(v) - _own_baseline(a)) > 0.3 * a["size"]:
            continue
        if 0 <= v["x0"] - a["x1"] <= 0.8 * a["size"] and s["x1"] > v["x0"] + a["size"]:
            return v
    return None


def _wrapped_in_boxes(segs):
    """RUN T9 (3.6 / 4.7): text wrapped over printed lines is ONE cell,
    merged down, also inside a drawn box and also when the line above holds
    only that piece:
      * a LABEL wrapped: the piece below starts on the same left edge, same
        size, box and style, no figure, and continues the text above (opens
        in lower case, or the text above breaks off on a joining word/mark);
      * a TITLE printed over lines: pieces of one size and style that are
        bold or larger than the page's body text, each alone where it stands
        (no other piece of its box within two sizes), stacked tight on one
        left edge, one right edge or one centre (`Nonemployee` over
        `Compensation`).
    Never a figure, never across a box edge, at most 1.3 line heights apart
    (RUN T21: measured between the two pieces, not between their lines), never
    two entries of a list or a table (`_two_entries`, `_block_of_lines`)."""
    import statistics as _st
    if not segs:
        return segs
    body = _st.median([s["size"] for s in segs])
    order = sorted(segs, key=lambda s: (s["baseline"], s["x0"]))
    gone = set()
    for s in order:
        if s.get("role") == "paragraph" or is_figure(s["text"])                 or not re.search(r"[A-Za-z]{2,}", s["text"])                 or any(ch.isdigit() for ch in s["text"]):
            continue
        tol = 0.3 * max(s["size"], 1.0)
        near = 2.0 * max(s["size"], 1.0)
        ws_s = [w for w in s["words"] if w["text"].strip()]
        cands = []
        for a in order:
            if a is s or id(a) in gone or a.get("box") is not s.get("box")                     or is_figure(a["text"]) or abs(a["size"] - s["size"]) > 0.5:
                continue
            base_a = a.get("last_own", _own_baseline(a))
            own = _own_baseline(s) - base_a
            gap = s["baseline"] - a.get("last_baseline", a["baseline"])
            # the pieces' own gap decides; a pitch printed right on the limit
            # stays joined when the lines' gap is within it (a wrapped text
            # must not come apart in the middle)
            most = 1.3 * max(s["size"], 1.0)
            if own <= 0.4 * s["size"] or own > most + 0.05 * s["size"] \
                    and not (gap <= most and own <= 1.45 * s["size"]):
                continue
            if not (a["x0"] - tol <= s["x1"] and s["x0"] <= a["x1"] + tol):
                continue
            cands.append(a)
        for a in sorted(cands, key=lambda a: -a.get("last_baseline", a["baseline"])):
            ws_a = [w for w in a["words"] if w["text"].strip()]
            same_style = (bool(ws_a) and bool(ws_s) and all(w.get("bold") for w in ws_a)
                          == all(w.get("bold") for w in ws_s))
            left = abs(a["x0"] - s["x0"]) <= tol
            label = left and same_style and a.get("region") == s.get("region")                 and _continues(a["text"], s["text"])

            def alone(p):
                return not any(o is not p and id(o) not in gone and o.get("box") is p.get("box")
                               and not _spans_both(o, a, s)
                               and abs(o["baseline"] - p.get("last_baseline", p["baseline"]))
                               <= 0.4 * p["size"]
                               and o["x0"] - p["x1"] < near and p["x0"] - o["x1"] < near
                               for o in order)
            big = all(w.get("bold") for w in ws_s) or s["size"] >= 1.15 * body
            title = (same_style and big and not s["text"][:1].islower()
                     and (left or abs(a["x1"] - s["x1"]) <= tol
                          or abs((a["x0"] + a["x1"]) / 2 - (s["x0"] + s["x1"]) / 2) <= tol)
                     and alone(s) and alone(a))
            if not (label or title):
                continue
            base_a = a.get("last_own", _own_baseline(a))
            standing = [o for o in order if id(o) not in gone]
            if _two_entries(a, s, base_a, standing) \
                    or not label and (_block_of_lines(a, s, base_a, standing)
                                      or _heading_over_record(a, s, standing)):
                continue
            rest = _rest_of_sentence(a, s, standing)
            if rest is not None:
                a["words"] = a["words"] + rest["words"]
                a["text"] = a["text"] + " " + rest["text"]
                a["x1"] = max(a["x1"], rest["x1"])
                a["role"] = str(a.get("role") or "text").split(":")[0]
                gone.add(id(rest))
            a["words"] = a["words"] + s["words"]
            a["text"] = a["text"] + chr(10) + s["text"]
            a["x0"] = min(a["x0"], s["x0"])
            a["x1"] = max(a["x1"], s["x1"])
            a["bottom"] = max(a["bottom"], s["bottom"])
            a["last_line"] = s.get("last_line", s["line"])
            a["last_baseline"], a["last_own"] = s["baseline"], _own_baseline(s)
            a["wrap"] = True
            gone.add(id(s))
            break
    return [s for s in segs if id(s) not in gone]


def _wrapped_figures(segs):
    """RUN T21 (P2): an amount too wide for its drawn box breaks over two
    printed lines (`$87,500.` over `00`, `$144,58` over `3.00`): ONE figure,
    one cell, as Organized reads it (`_join_wrapped_figure`). It stood on two
    rows as two numbers. TRIGGER: the two are the only figures of one drawn
    box, the lower one printed right under the upper and within its width;
    the upper alone is no whole amount and the two together are. Never
    outside a box: in a column, `12.5` over `0` is two entries."""
    import structure_engine as S
    by_box = {}
    for s in segs:
        if s.get("box") is not None and is_figure(s["text"]):
            by_box.setdefault(id(s["box"]), []).append(s)
    gone = set()
    for pair in by_box.values():
        if len(pair) != 2:
            continue
        a, s = sorted(pair, key=lambda p: p["top"])
        joined = S._join_wrapped_figure(a["text"] + " " + s["text"])
        tol = 0.3 * max(s["size"], 1.0)
        if " " in joined or abs(a["size"] - s["size"]) > 0.5                 or not 0.4 * s["size"] < _own_baseline(s) - _own_baseline(a) <= 1.6 * s["size"]                 or s["x0"] < a["x0"] - tol or s["x1"] > a["x1"] + tol:
            continue
        a["words"] = a["words"] + s["words"]
        a["text"] = joined
        a["x1"], a["bottom"] = max(a["x1"], s["x1"]), max(a["bottom"], s["bottom"])
        mates = [o for o in segs if o is not a and o is not s and o.get("box") is a["box"]]
        low = [o for o in mates if abs(o["baseline"] - s["baseline"]) < abs(o["baseline"] - a["baseline"])]
        if low and len(low) == len(mates):
            # its label is printed level with the second line: one row
            o = min(low, key=lambda o: abs(o["baseline"] - s["baseline"]))
            a["line"], a["baseline"] = o["line"], o["baseline"]
        gone.add(id(s))
    return [s for s in segs if id(s) not in gone]


def _wrapped_headings(segs):
    """RUN T12 (A5): a table column heading printed over two lines
    (`Document` over `Type`, `Account` over `Type`) is ONE cell, wrapped and
    merged down. Both pieces are table headings of one region, same box,
    size and weight, no figure, at most 1.3 line heights apart; the lower
    piece lies under the upper one (inside its extent, a quarter size of
    slack) on the same left edge, right edge or centre, and is the ONLY
    piece of its line under it - a group heading over several sub-columns
    (`Earnings` over `Current` `YTD`) stays its own row."""
    heads = [s for s in segs if str(s.get("role") or "").startswith("table_header")
             and not is_figure(s["text"]) and re.search(r"[A-Za-z]{2,}", s["text"])]
    gone = set()
    for s in sorted(heads, key=lambda s: (s["baseline"], s["x0"])):
        tol = 0.3 * max(s["size"], 1.0)
        best = None
        for a in heads:
            if a is s or id(a) in gone or a.get("region") != s.get("region")                     or a.get("box") is not s.get("box") or abs(a["size"] - s["size"]) > 0.5:
                continue
            gap = s["baseline"] - a.get("last_baseline", a["baseline"])
            if not (0.4 * s["size"] < gap <= 1.3 * max(s["size"], 1.0)):
                continue
            if not (a["x0"] - tol <= s["x0"] and s["x1"] <= a["x1"] + tol):
                continue
            if not (abs(a["x0"] - s["x0"]) <= tol or abs(a["x1"] - s["x1"]) <= tol
                    or abs((a["x0"] + a["x1"]) / 2 - (s["x0"] + s["x1"]) / 2) <= tol):
                continue
            bold_a = all(w.get("bold") for w in a["words"] if w["text"].strip())
            bold_s = all(w.get("bold") for w in s["words"] if w["text"].strip())
            if bold_a != bold_s:
                continue
            under = [o for o in heads if o is not s and o["line"] == s["line"]
                     and min(o["x1"], a["x1"]) - max(o["x0"], a["x0"]) > 0]
            if under:
                continue
            best = a
            break
        if best is None:
            continue
        a = best
        a["words"] = a["words"] + s["words"]
        a["text"] = a["text"] + chr(10) + s["text"]
        a["x0"], a["x1"] = min(a["x0"], s["x0"]), max(a["x1"], s["x1"])
        a["bottom"] = max(a["bottom"], s["bottom"])
        a["last_line"] = s.get("last_line", s["line"])
        a["last_baseline"] = s["baseline"]
        a["wrap"] = True
        gone.add(id(s))
    return [s for s in segs if id(s) not in gone]


_CONNECTOR = re.compile(r"(?:[,\-/&(]|\b(?:and|or|of|the|for|to|in|on|at|with|by|a|an))$",
                        re.I)


def _continues(above, below) -> bool:
    """RUN T8 (stage 3b): the line below CONTINUES the text above (one
    label or sentence wrapped inside its column) only when it opens in
    lower case or the text above breaks off on a joining word or mark
    (`Fees and`, `Charges,`). Two capitalised labels printed one under the
    other (`Customers` over `Other Operations`) are two cells."""
    b = str(below).strip()
    return bool(b) and (b[0].islower() or bool(_CONNECTOR.search(str(above).strip())))


def _join(group, sep, box):
    ws = [w for s in group for w in s["words"]]
    by_line = {}
    for s in group:
        by_line.setdefault(s["line"], []).append(s)
    text = sep.join(" ".join(s["text"] for s in sorted(v, key=lambda s: s["x0"]))
                    for _l, v in sorted(by_line.items()))
    return {"words": ws, "line": group[0]["line"], "last_line": group[-1]["line"],
            "box": box, "role": group[0]["role"], "text": text,
            "region": group[0].get("region", ""),
            "x0": min(s["x0"] for s in group), "x1": max(s["x1"] for s in group),
            "top": min(s["top"] for s in group), "bottom": max(s["bottom"] for s in group),
            "size": statistics.median([s["size"] for s in group]),
            "baseline": group[0]["baseline"], "page": group[0]["page"],
            # RUN T20 P3 (resumed, I14): wrap only where the page shows the
            # text on more than one line - a box or paragraph holding ONE
            # printed line (a title in a drawn box) stays one line
            "wrap": len(by_line) > 1 or "\n" in text}


# ── alignment (AP2) ──────────────────────────────────────────────────────────

_LIST_MARK = re.compile(r"^\d{1,2}[.)]$")


def _one_figure(text) -> bool:
    """one figure token (`80.00`), never digit groups (`0000 9999 9999`)"""
    t = str(text or "").strip()
    return bool(t) and " " not in t and is_figure(t)


def _starts_with_figure(text) -> bool:
    """A quantity printed with its unit: a figure, then words (`618 kWh`)."""
    toks = str(text or "").split()
    return len(toks) > 1 and is_figure(toks[0])


def _ordinary_pitch(baselines):
    """RUN T23 R1: a page's ordinary baseline pitch - the median distance
    from one printed row's baseline to the next (`baselines` in print
    order). None with fewer than three pitches or a non-positive median."""
    pitches = [b - a for a, b in zip(baselines, baselines[1:])]
    if len(pitches) < 3:
        return None
    med = statistics.median(pitches)
    return med if med > 0 else None


def _blank_row_before(gap, size, pitch=None, ordinary_pitch=None) -> bool:
    """AP4: one blank row before a printed row when the white above it is
    wide: over BLANK_ROW_GAP type sizes, or (`SECTION_GAP`) its baseline
    pitch from the row above is at least SECTION_GAP_PITCH ordinary pitches
    MORE than the page's ordinary pitch - room for one more ordinary line
    between two sections."""
    if gap > BLANK_ROW_GAP * size:
        return True
    return _section_gap(pitch, ordinary_pitch)


def _section_gap(pitch, ordinary_pitch) -> bool:
    """RUN T22 D2 / T23 R1: the relative half of `_blank_row_before` alone,
    in baseline pitch (see SECTION_GAP)."""
    return (bool(SECTION_GAP) and pitch is not None and ordinary_pitch is not None
            and pitch - ordinary_pitch >= SECTION_GAP_PITCH * ordinary_pitch)


def _same_box(above, below) -> bool:
    """RUN T22 D2 (run 2): two printed rows hold cells of ONE drawn box - the
    white between them is inside that box (a caption over its label), never
    a gap between sections."""
    ids = set(id(c["box"]) for c in above if c.get("box") is not None)
    return any(c.get("box") is not None and id(c["box"]) in ids for c in below)


def _open_section_gaps(out_cells) -> None:
    """RUN T22 D2 (run 2): the section-gap blank rows are opened only AFTER
    every pass that reads runs of occupied rows as blocks (columns, folds,
    indents), so a blank row a section gap adds never cuts a block and moves
    no cell sideways. The row after the gap is the row of the cells marked
    `_gap_before`; no row is opened where the row above is already empty or
    a cell spans across the gap."""
    starts = sorted({c["row"] for c in out_cells if c.pop("_gap_before", False)}, reverse=True)
    for r in starts:
        if not any(c["row"] <= r - 1 < c["row"] + c.get("rowspan", 1) for c in out_cells):
            continue
        if any(c["row"] < r < c["row"] + c.get("rowspan", 1) for c in out_cells):
            continue
        _shift_rows_below(out_cells, r - 1, 1)


def _alignments(cells):
    # RUN T12 (A8): a box holding several cells of one line side by side
    # (a strip of `From` / `To` / `Date` columns) says nothing about where
    # one of them sits - those cells are aligned as free text
    per = {}
    for c in cells:
        if c.get("box") is not None:
            per.setdefault((c.get("page"), c.get("line"), id(c["box"])), []).append(c)
    shared = {id(c) for cs in per.values() if len(cs) > 1 for c in cs}

    def boxed(c):
        return c.get("box") is not None
    for c in cells:
        # RUN T14 (AUD D-b): a FIGURE sharing its box with other cells of its
        # line (a panel holding a table: `Basic pay  80.00  21.50 ...`) that
        # shares its right edge with another figure of the box on another
        # line is a right-aligned column; its margins inside the panel say
        # nothing (`80.00` came out left, `6.50` centred). Every other boxed
        # cell keeps its box alignment (all shared cells as free text moved
        # columns on 40 of the 140 - the page check count 530 -> 539)
        if boxed(c) and id(c) in shared and _one_figure(c["text"]) and any(
                o is not c and o.get("box") is c["box"] and o.get("line") != c.get("line")
                and _one_figure(o["text"])
                and abs(o["x1"] - c["x1"]) <= 0.25 * max(float(c.get("size") or 10), 1.0)
                for o in cells):
            c["align"] = "right"
        elif boxed(c):
            c["align"] = _align_in_box(c, c["box"])
        elif c.get("role") == "paragraph":
            c["align"] = "left"
        elif is_figure(c["text"]):
            c["align"] = "right"
        else:
            c["align"] = "left"
    # RUN T13 (W4): a cell its box calls CENTRED (it nearly fills a card,
    # its two margins alike) that starts on the left edge of the cell
    # printed directly under or over it in the same box - and does not end
    # on its right edge - is left-aligned: the page sets the two on one
    # left edge (`Beginning balance` over `$18,240.12` in a card)
    for c in cells:
        if not boxed(c) or c["align"] != "center":
            continue
        sz = max(float(c.get("size") or 10), 1.0)
        near = [o for o in cells if o is not c and o.get("box") is c["box"]
                and o.get("line") != c.get("line")
                and (0 <= o["top"] - c["bottom"] <= 1.6 * sz or 0 <= c["top"] - o["bottom"] <= 1.6 * sz)]
        if any(abs(o["x0"] - c["x0"]) <= 0.25 * sz and abs(o["x1"] - c["x1"]) > 0.25 * sz
               for o in near):
            c["align"] = "left"
    # RUN T21 (P1): a label standing in the right part of a panel it shares
    # with other cells was called right-aligned by its box, so a row with no
    # value before it wrote the label into the value's column (one label as
    # the value of another). When it starts on one left edge with two or more
    # other texts of the box, and fewer of them end where it ends, the page
    # sets that column from the left
    for c in cells:
        if not boxed(c) or c["align"] == "left" or is_figure(c["text"]):
            continue
        sz = max(float(c.get("size") or 10), 1.0)
        col = [o for o in cells if o is not c and o.get("box") is c["box"] and o.get("line") != c.get("line")
               and not is_figure(o["text"]) and abs(o["top"] - c["top"]) < 200]
        same_l = sum(1 for o in col if abs(o["x0"] - c["x0"]) <= 0.1 * sz)
        same_r = sum(1 for o in col if abs(o["x1"] - c["x1"]) <= 0.1 * sz)
        if same_l >= 2 and same_r < same_l:
            c["align"] = "left"
    # a text cell that shares its RIGHT edge with >= 2 cells of other lines
    # nearby, and its left edge with none, is right-aligned
    free = [c for c in cells if not boxed(c) and c.get("role") != "paragraph"]
    for c in free:
        if c["align"] != "left":
            continue
        same_r = [o for o in free if o is not c and o["line"] != c["line"]
                  and abs(o["x1"] - c["x1"]) <= 1.0 and abs(o["top"] - c["top"]) < 200]
        same_l = [o for o in free if o is not c and o["line"] != c["line"]
                  and abs(o["x0"] - c["x0"]) <= 1.0 and abs(o["top"] - c["top"]) < 200]
        if len(same_r) >= 2 and not same_l:
            c["align"] = "right"
        elif _starts_with_figure(c["text"]) and any(
                _starts_with_figure(o["text"]) and abs(o["x0"] - c["x0"]) > 1.0
                for o in same_r):
            # RUN T14 (V2): quantities with their unit (`618 kWh` over
            # `39 m3`) ending on one x and starting on different ones are a
            # right-aligned column even when only two are printed; written
            # left they sit against the figure column before them. The
            # evidence is the column's own entries (a total elsewhere that
            # happens to start on the same x says nothing about them)
            c["align"] = "right"
    # RUN T9 (3.2): a figure printed directly UNDER a text cell and starting
    # at its left edge (not ending at its right edge) is left-aligned, as
    # printed - a card's `Beginning balance` over `$18,240.12`
    for c in free:
        if c["align"] != "right" or not is_figure(c["text"]):
            continue
        tol0 = 0.25 * max(float(c.get("size") or 10), 1.0)
        col_below = [o for o in free if o is not c and is_figure(o["text"]) and o["top"] > c["top"]
                     and o["top"] - c["top"] < 200 and abs(o["x1"] - c["x1"]) <= tol0]
        # RUN T12 (A8): list markers (`1.`, `2.`) sharing BOTH edges say
        # nothing about alignment - the column exemption needs a marker
        # below that starts elsewhere (`10.` reaching further left)
        if col_below and _LIST_MARK.match(c["text"].strip()) and all(
                _LIST_MARK.match(o["text"].strip()) and abs(o["x0"] - c["x0"]) <= tol0
                for o in col_below):
            col_below = []
        if col_below:
            continue                     # a column of figures (`01`, `02`, ...) stays right
        above = [o for o in free if o is not c and o["line"] != c["line"]
                 and o["bottom"] <= c["top"] + 1.0
                 and c["top"] - o["bottom"] <= 1.6 * max(float(c.get("size") or 10), 1.0)
                 and o["x0"] < c["x1"] and c["x0"] < o["x1"]]
        if not above:
            continue
        o = max(above, key=lambda o: o["bottom"])
        tol = 0.25 * max(float(c.get("size") or 10), 1.0)
        if (abs(o["x0"] - c["x0"]) <= tol and abs(o["x1"] - c["x1"]) > tol
                and not is_figure(o["text"])):
            c["align"] = "left"
    # RUN T12 (A8): a value in a box shared with other cells of its line,
    # printed directly under a text label on the label's left edge (and not
    # on its right edge), is left-aligned as printed
    for c in cells:
        if id(c) not in shared or c["align"] == "left" or not (
                is_figure(c["text"]) or _DATE_TOKEN.match(c["text"].strip())):
            continue
        sz = max(float(c.get("size") or 10), 1.0)
        # RUN T14 (AUD D-b): as for free text (T9 3.2) - figures below on
        # its RIGHT edge make it a right-aligned column whatever its first
        # value's left edge happens to share with the heading
        if is_figure(c["text"]) and any(
                o is not c and o.get("line") != c.get("line") and is_figure(o["text"])
                and 0 < o["top"] - c["top"] < 200 and abs(o["x1"] - c["x1"]) <= 0.25 * sz
                for o in cells):
            continue
        bk = tuple(round(c["box"][k], 1) for k in ("x0", "top", "x1", "bottom"))
        above = [o for o in cells if o is not c and o.get("box") is not None
                 and tuple(round(o["box"][k], 1) for k in ("x0", "top", "x1", "bottom")) == bk
                 and o.get("line") != c.get("line") and not is_figure(o["text"])
                 and o["bottom"] <= c["top"] + 1.0 and c["top"] - o["bottom"] <= 1.6 * sz
                 and o["x0"] < c["x1"] and c["x0"] < o["x1"]]
        if above:
            o = max(above, key=lambda o: o["bottom"])
            if abs(o["x0"] - c["x0"]) <= 0.25 * sz and abs(o["x1"] - c["x1"]) > 0.25 * sz:
                c["align"] = "left"
    # RUN T12 (A2): the first date of a printed range (`09/01/2026 -
    # 09/30/2026`) ends where the second begins - right-aligned, so the two
    # dates stay together on the sheet as on the page
    for c in cells:
        if c.get("range_first") and not boxed(c):
            c["align"] = "right"


# ── the document ─────────────────────────────────────────────────────────────

def header_ocr_flags(perc) -> list:
    """RUN T9 (4.10): a page-1 letterhead graphic read by OCR is said, with
    its words, as unverified (machine-read) header text."""
    out = []
    for p in perc.get("pages") or []:
        ws = [w["text"] for w in p.get("words") or [] if w.get("unverified_header")]
        if ws:
            out.append(f"page {p['page']}: header graphic read by OCR - unverified "
                       f"(machine-read, not the text layer): {' '.join(ws)[:120]}")
    return out


def build(perc: dict, name: str = "") -> dict:
    """The As Printed LayoutDoc of a perception."""
    import organized_layout as OL
    # RUN T21 P7 (run 70): typed as numbers during placement, three-decimal
    # figures are placed by their RIGHT edge and took a new column on a
    # receipt (6 -> 7, the ladder forbids it). So placement runs with no
    # decimal point (None also shields this build from a value set by a
    # caller), and run 71: such a figure takes its number only AFTER every
    # column is set, in the cell its text stood in (`LATE_POINT`)
    token = OL.DECIMAL_POINT.set(None)
    late = LATE_POINT.set(OL.decimal_point_of(perc))
    try:
        return _build(perc, name)
    finally:
        LATE_POINT.reset(late)
        OL.DECIMAL_POINT.reset(token)


def _build(perc: dict, name: str = "") -> dict:
    import organized_layout as OL
    import structure_engine as S
    ldoc = {"kind": "as_printed", "sheets": [], "excluded": [], "flags": []}
    import page_types as PT
    import column_starts
    import leaders
    perc = leaders.split_leaders(perc)  # RUN T15 L3: dot leaders dropped, label | value
    import write_on_lines
    perc = write_on_lines.drop(perc)    # RUN T21 P4: a line to write on is no value
    import overset
    perc = overset.split_overset(perc)  # RUN T21 P2: a text set over the end of another
    perc = column_starts.mark_column_starts(perc)  # RUN T15 L10: fixed-width fields
    if perc:
        PT.mark(perc)                  # RUN T14 R4: identifiers read from the page
    if not perc or not perc.get("pages"):
        ldoc["flags"].append("nothing to lay out: the document has no read pages")
        return ldoc
    excluded, plans = _excluded_lines(perc)
    ldoc["flags"] += header_ocr_flags(perc)
    order = S._order(perc)
    all_cells, page_rows = [], []
    sizes = [float(ln["size"]) for p in perc["pages"] for ln in p.get("lines") or []
             if ln.get("size")]
    body = statistics.median(sizes) if sizes else 10.0
    for page in perc["pages"]:
        ldoc["excluded"] += [{"page": page["page"], "text": r.get("text"),
                              "reason": "; ".join(r.get("reasons") or []) or "background"}
                             for r in page.get("removed") or []]
        if page.get("needs_ocr"):
            ldoc["flags"].append(f"page {page['page']}: no text layer and not read by OCR - "
                                 f"not laid out")
            continue
        if not page.get("lines"):
            continue
        if page.get("boxes") is None:
            ldoc["flags"].append(f"page {page['page']}: stored before drawn boxes were read; "
                                 f"filled boxes are not known (ruled cells rebuilt)")
        cells, left = page_cells(page, excluded.get(page["page"], {}),
                                 _roles(plans.get(page["page"])),
                                 table_cols=_table_columns(plans.get(page["page"])),
                                 regions=_regions(plans.get(page["page"])),
                                 notes=_notes(plans.get(page["page"])))
        ldoc["excluded"] += [{"page": x["page"], "text": x["text"], "reason": x["reason"],
                              "line": x.get("line"),
                              **({"id": x["id"]} if x.get("id") is not None else {})}
                             for x in left]
        _alignments(cells)
        page_rows.append((page, cells))
        all_cells += cells
    if not all_cells:
        ldoc["flags"].append("nothing to lay out: no printed text kept")
        return ldoc
    # P4 rows: per page, from baselines; one blank row for a wide gap; one
    # blank row between pages
    row0 = 0
    prev_cells = None
    for page, cells in page_rows:
        if not cells:
            continue
        if prev_cells is not None and not page.get("picture") and _continues_table(prev_cells, cells):
            row0 -= 1          # RUN T8 (stage 3): no blank row inside a table's records
        prev_cells = None if page.get("picture") else cells
        lines = sorted({c["line"] for c in cells} | {c.get("last_line", c["line"]) for c in cells})
        ln_by = {}
        for c in cells:
            ln_by.setdefault(c["line"], []).append(c)
        page_lines = sorted(page["lines"], key=lambda ln: (ln["top"], ln["x0"]))
        # rows: RUN T20 P2 (F2) - printed lines that overlap VERTICALLY share
        # a row (`printed_rows`): font size and baseline offset never split
        # a printed line (a 7-pt label beside a 14-pt title was a row above
        # it when rows were cut by baseline distance)
        rows, cur, last_bottom = {}, row0 - 1, None
        # a line is judged by its BODY text: the median top and bottom of its
        # words (a tall marker glyph bundled into a line - a circled callout
        # number - stretches its box over the line above)
        pw = {w["id"]: w for w in page.get("words") or []}

        def _body(ln):
            ws = [pw[i] for i in ln["word_ids"] if i in pw]
            if not ws:
                return ln
            return {"top": statistics.median(w["top"] for w in ws),
                    "bottom": statistics.median(w["bottom"] for w in ws), "x0": ln["x0"]}
        bodies = {i: _body(page_lines[i]) for i in lines}
        row_band = {}                            # sheet row -> its lines' body band
        measured = []
        for grp in PR.group_rows([bodies[i] for i in lines]):
            lis = [lines[k] for k in grp]
            top = min(page_lines[i]["top"] for i in lis)
            first = min(lis, key=lambda i: page_lines[i]["baseline"])
            size = float(page_lines[first].get("size") or body)
            bottom = max(page_lines[i]["bottom"] for i in lis)
            if _ocr_line(page_lines[first], pw):
                # RUN T21 P4: an OCR line's size and box are its INK (cap
                # height to baseline); a text-layer line's are its TYPE size
                # (the em box). Put the OCR line in type terms first, so a
                # scan leaves a blank row where its digital twin does.
                pad = (size / OCR_CAP_HEIGHT - size) / 2
                top, bottom, size = top - pad, bottom + pad, size / OCR_CAP_HEIGHT
            measured.append((lis, top, bottom, size))
        # RUN T23 R1: a row's baseline is that of its first line (as `size`)
        baselines = [min(page_lines[i]["baseline"] for i in m[0]) for m in measured]
        ordinary = _ordinary_pitch(baselines)
        last_lis = None
        for k, (lis, top, bottom, size) in enumerate(measured):
            if last_bottom is not None and top - last_bottom > BLANK_ROW_GAP * size:
                cur += 1                         # ONE blank row, never more
            elif (last_bottom is not None
                  and _section_gap(baselines[k] - baselines[k - 1], ordinary)
                  and not _same_box([c for i in last_lis for c in ln_by.get(i, [])],
                                    [c for i in lis for c in ln_by.get(i, [])])):
                # RUN T22 D2 (run 2): opened after the block passes
                for i in lis:
                    for c in ln_by.get(i, []):
                        c["_gap_before"] = True
            last_lis = lis
            cur += 1
            for li in lis:
                rows[li] = cur
            row_band[cur] = (min(bodies[i]["top"] for i in lis), max(bodies[i]["bottom"] for i in lis))
            last_bottom = bottom
        for c in cells:
            c["row"] = rows[c["line"]]
            c["rowspan"] = rows[c.get("last_line", c["line"])] - c["row"] + 1
        if TALL_CELL_ROW:
            _tall_cell_rows(cells, bodies, row_band, pw)
        row0 = cur + 2                           # one blank row between pages
    # G1: one grid for the document
    tol = EDGE_TOL_CHARS * 0.5 * body
    micro = 0.5 * body
    # a box holding several pieces on one line gives its LEFT edge to the
    # first piece and its RIGHT edge to the last; the pieces between are
    # anchored by their own text like unboxed text
    in_box = {}
    for c in all_cells:
        if c.get("box") is not None:
            in_box.setdefault((c["page"], c["row"], id(c["box"])), []).append(c)
    for group in in_box.values():
        group.sort(key=lambda c: c["x0"])
        for k, c in enumerate(group):
            c["box_part"] = "whole" if len(group) == 1 else "first" if k == 0 else \
                "last" if k == len(group) - 1 else "middle"
            if len(group) > 1 and c["align"] == "center":
                c["align"] = "right" if is_figure(c["text"]) else "left"
    # RUN T8 (stage 1): one grid per DOCUMENT of the file (a file holding
    # several documents gives each its own columns; the sheet is as wide as
    # the widest), and within a document the grid comes from its tables
    spans = [None] * len(all_cells)
    grids = []
    page_grids = {}
    doc_pages = []
    for pages in _documents(perc, page_rows):
        idx = [i for i, c in enumerate(all_cells) if c["page"] in pages]
        if not idx:
            continue
        doc_pages.append(set(pages))
        lx, sp = _solve_document([all_cells[i] for i in idx], tol, micro, body)
        for i, s_ in zip(idx, sp):
            spans[i] = s_
        grids.append(lx)
        for pg_ in pages:              # RUN T13 (A9b): each page's own grid, for checks
            page_grids[str(pg_)] = lx      # the list itself: rounded after the empty-column drop
        if len(lx) - 1 > MAX_COLUMNS:
            ldoc["flags"].append(f"the document grid needs {len(lx) - 1} columns "
                                 f"(over {MAX_COLUMNS})")
    lines_x = max(grids, key=len)
    out_cells, fills = [], []
    # R8: the label printed just before a value on its row says whether the
    # value is an identifier (`Policy No: 7788` stays text)
    before = {}
    by_row = {}
    for c in all_cells:
        by_row.setdefault((c["page"], c["row"]), []).append(c)
    for cs in by_row.values():
        cs.sort(key=lambda c: c["x0"])
        for a, b in zip(cs, cs[1:]):
            if not any(ch.isdigit() for ch in a["text"]):
                before[id(b)] = a["text"]
    heads = _column_headers(all_cells)
    filled = {p["page"]: [b for b in PM.boxes_of(p) if b.get("fill")]
              for p in perc["pages"]}
    for c, (col, span) in zip(all_cells, spans):
        # RUN T9 (3.2): a table cell is typed under its COLUMN heading (a
        # P.O. / CHECK / INVOICE column keeps every number as text)
        label = heads.get(id(c)) or before.get(id(c))
        if c["words"] and all(w.get("_ident") for w in c["words"]):
            label = "ID"               # RUN T14 R4: the page labels it an identifier
        val, fmt = OL.typed(re.sub(r"(^|\s)([$€£¥₹]) (?=[\d.,(-]*\d)", r"\1\2", c["text"]),
                            order, label) if "\n" not in c["text"] else (c["text"], None)
        if c.get("role") == "paragraph":
            val, fmt = c["text"], None
        late = None
        if isinstance(val, str) and LATE_POINT.get() and "\n" not in c["text"] and c.get("role") != "paragraph":
            # RUN T21 P7 (run 71): a three-decimal figure is placed as the text
            # it is here, and only takes its number once every column is set
            tok = OL.DECIMAL_POINT.set(LATE_POINT.get())
            try:
                v2, f2 = OL.typed(re.sub(r"(^|\s)([$€£¥₹]) (?=[\d.,(-]*\d)", r"\1\2", c["text"]), order, label)
            finally:
                OL.DECIMAL_POINT.reset(tok)
            if isinstance(v2, (int, float)) and not isinstance(v2, bool):
                late = (v2, printed_format(c["text"], v2, f2, order))
        val, as_text, _cut = S.safe_text(val)
        ws = c["words"]
        cell = {"row": c["row"], "col": col, "rowspan": c.get("rowspan", 1), "colspan": span,
                "value": val, "text": c["text"], "word_ids": [w["id"] for w in ws],
                # RUN T20 P4: bold as most of the cell's words print it
                "bold": _mostly_bold(ws),
                "italic": bool(ws) and all(w.get("italic") for w in ws),
                "size": OL.sheet_size(c["size"], body), "align": c["align"],
                "pt": OL.printed_pt(c["size"]),        # RUN T20 P4: the printed size
                "font": font_family(ws), "font_color": text_colour(ws),
                "role": c.get("role", "text"), "page": c["page"],
                "region": c.get("region", ""),
                "x0": round(c["x0"], 1), "x1": round(c["x1"], 1)}
        if ws and all(w.get("unverified_header") for w in ws):
            # RUN T12 (A7): logo / title graphic text read by OCR - kept as
            # header text, marked Unverified (machine-read, no text layer)
            cell["unverified"] = True
        if ws and all(w.get("origin") == "widget" for w in ws):
            # RUN T12 (A6): a filled-in form field is entry text, never a
            # heading - at most one step over body text on the sheet
            cell["size"] = min(cell["size"], 12)
        fmt = printed_format(c["text"], val, fmt, order)
        if fmt:
            cell["number_format"] = fmt
        if as_text:
            cell["as_text"] = True
        if late is not None:
            cell["_late"] = late
        if c.get("_gap_before"):
            cell["_gap_before"] = True
        if c.get("wrap") or "\n" in c["text"]:
            cell["wrap"] = True
        box = c.get("box")
        if box is None or not box.get("fill"):
            # RUN T9 (3.1): a ruled cell inside a filled band or panel - the
            # fill is the smallest FILLED box holding the cell
            fb = PM.box_at(filled.get(c["page"]) or [], c["x0"], c["top"], c["x1"],
                           c["bottom"], tol=1.5)                 or _box_by_middle(filled.get(c["page"]) or [], c)
            box = fb if fb is not None else box
        if box is not None and box.get("fill"):
            hx = hex_fill(box["fill"])
            wide = (box["x1"] - box["x0"]) >= BAR_RATIO * (box["bottom"] - box["top"])
            header = c.get("role") in ("table_header",) or cell["bold"]
            # RUN T9 (3.1): every filled box the page draws behind a cell is
            # copied (row banding, cards, panels), not only bars and headings
            if hx:
                cell["fill"] = hx
                cell["reason"] = ("a filled bar on the page" if wide else
                                  "a filled table heading on the page" if header else
                                  "a filled box on the page")
                if dark(box["fill"]):
                    cell["font_color"] = "FFFFFF"
                elif cell["font_color"]:
                    # RUN T22 (D5): the glyphs' own colour on the page's own
                    # fill - a pair the page SHOWS, so the writer's contrast
                    # repair (made for colours the writer chose) keeps it
                    cell["colour_on_fill_printed"] = True
        out_cells.append(cell)
    _column_types(out_cells)
    _unify_columns(out_cells, body)
    _headings_over_columns(out_cells)
    _one_column_figures(out_cells, grids, doc_pages)    # RUN T20 (P1)
    _headings_follow_figures(out_cells)                 # RUN T21 (P1, E1)
    import drawn_table as DT
    DT.hold_columns(out_cells, all_cells, perc["pages"])  # RUN T21 (P1): the page's own column rules
    _drop_empty_columns(out_cells, grids, doc_pages)
    folded = _fold_unsupported_columns(out_cells, grids, doc_pages, perc, all_cells)   # RUN T20 (P1)
    _lone_pair_is_one_text(out_cells, all_cells, grids, doc_pages)
    import column_ladder as CL
    CL.stand_with_caption(out_cells)                        # RUN T21 (P2)
    CL.end_with_neighbours(out_cells)                       # RUN T21 (P4)
    CL.totals_run_on(out_cells)
    CL.one_edge_one_column(out_cells)
    CL.years_over_figures(out_cells)
    CL.headings_over_years(out_cells)
    _drop_empty_columns(out_cells, grids, doc_pages)
    CL.drop_unprinted_columns(out_cells, grids, doc_pages)  # RUN T21 (P2): the column ladder
    import column_squeeze as CS
    CS.squeeze(out_cells, grids, doc_pages)                 # RUN T21 (P2): its rung, by chains of moves
    import ruled_heading as RH
    RH.stand(out_cells, {p["page"]: p for p in perc["pages"]},   # RUN T21 (P2)
             lambda c: is_figure_value(c.get("value")), span=True)
    _head_foot_lines(out_cells, all_cells, grids, doc_pages,        # RUN T21 7B (runs 77-79)
                     ldoc["excluded"], perc)
    _indent_columns(out_cells, grids, doc_pages, body, folded)
    _open_section_gaps(out_cells)                       # RUN T22 D2 (run 2)
    lines_x = max(grids, key=len)
    page_grids = dict((k_, [round(x, 1) for x in lx]) for k_, lx in page_grids.items())
    _page_fills(out_cells, all_cells, grids, perc, fills)
    _bars(out_cells, all_cells, grids, fills)
    _settle(out_cells, ldoc["flags"])
    for c in out_cells:                    # RUN T21 P7 (run 71): numbers in the cell their text took
        if "_late" in c:
            c["value"], f2 = c.pop("_late")
            c.pop("as_text", None)
            # RUN T21 P7 (run 72): the span was the TEXT's overflow; a figure is
            # never merged (I11), so it keeps the first cell it stood in
            c["colspan"] = c["rowspan"] = 1
            if f2:
                c["number_format"] = f2
    widths = _widths(grids, out_cells, body)
    sheet = {"name": name, "blocks": [], "col_widths": widths, "fills": fills,
             "row_heights": {}, "grid_x": [round(x, 1) for x in lines_x],
             "page_grids": page_grids,
             "borders": _borders(out_cells, all_cells, grids, perc)
             + _stroke_borders(out_cells, all_cells, grids, perc)}
    for c in out_cells:
        h = OL.font_pt(c) * 1.35           # RUN T20 P4: the printed line's height
        sheet["row_heights"][c["row"]] = max(sheet["row_heights"].get(c["row"], 0), h)
    # blocks: one per page region the geometry found, in sheet order
    by_block = {}
    for c in out_cells:
        by_block.setdefault((c["page"], c.get("region") or ""), []).append(c)
    for (pg, rid), cs in sorted(by_block.items(),
                                key=lambda kv: (kv[0][0], min((c["row"], c["col"]) for c in kv[1]))):
        kind = (cs[0].get("role") or "text").split(":")[0]
        kind = {"table_header": "table", "group_heading": "table"}.get(kind, kind)
        sheet["blocks"].append({"kind": kind, "page": pg, "region": rid,
                                "reason": BLOCK_REASONS.get(kind, BLOCK_REASONS["text"]),
                                "cells": cs})
    ldoc["sheets"].append(sheet)
    return ldoc


# ── RUN T8 (stage 1): compact grids ─────────────────────────────────────────

#: a table column edge within this many average character widths of another
#: table's edge is the same grid line (the tables of one document share edges)
TABLE_SNAP_CHARS = 3.0
#: no grid column narrower than this many average character widths
MIN_COL_CHARS = 2.0
#: a text edge outside the tables makes a grid line only when at least this
#: many cells (on different lines) start or end there
FREE_EDGE_SUPPORT = 3
MIN_TABLE_FILL = 2       # RUN T15 (L1): cells per column a table needs to be a page's main table
INDENT_MAX_CHARS = 12    # RUN T15 (L2): label columns at most this far apart are indent levels of one
# RUN T22 (D1): a folded column's indent counts from its own block's edge.
# ON since run 16 (D1 reopened): the rise that kept it OFF was the writer's
# gutter (excel_as_printed._gutters) putting a one-character gap on the
# LEFT-aligned cell beside a figure, which excel_align then read as an
# indent level; with this switch the gap goes to the figure's cell only.
# DEV: 0 value changes; every indent rise listed in T22_PROGRESS run 16.
INDENT_OWN_BLOCK = True
# RUN T22 (D4): a right-aligned cell's inset is the gap the page prints
# between its text and the shared right edge of its own block-column
# (excel_as_printed._gutters), never "a left-aligned cell is beside it":
# the neighbour rule inset some figures of a column and not others, so a
# printed column of figures lost its one right edge.
FIGURE_EDGE_INSET = False
# RUN T22 (D4 run 2): the separation gap beside a figure (T12 A7 / T14 N1:
# a figure and the left-aligned item after it must not read as one) is
# decided per BLOCK-COLUMN, not per cell: when any right-aligned cell of a
# block-column (a run of occupied rows, one grid column; As Printed: one
# page) has a left-aligned neighbour, every right-aligned cell of it gets
# the one-character gap; otherwise none does. Per cell, one printed column
# of figures was part inset, part flush (checker I30). The measured-edge
# rule FIGURE_EDGE_INSET (rejected in run 19) still wins when set.
FIGURE_GAP_PER_COLUMN = True
# RUN T23 R5 (ii), checker I30: the per-column gap decision is made once
# for a printed column that runs on to the next page (one block across the
# page break, or the same printed right edge on consecutive pages), not
# once per page (excel_as_printed._join_across_pages). ON in T23 run 12:
# DEV (39 multi-page documents) changes one cell (I30 1 -> 0; listed in
# docs/T23_PROGRESS.md run 12), frozen twins unchanged.
FIGURE_GAP_ACROSS_PAGES = True


def _page_text(p) -> str:
    by = {w["id"]: w["text"] for w in p.get("words") or []}
    return "\n".join(" ".join(by.get(w, "") for w in ln["word_ids"])
                     for ln in sorted(p.get("lines") or [], key=lambda ln: (ln["top"], ln["x0"])))


_TABLE_ROLES = ("table", "group_heading")


def _continues_table(prev_cells, cells) -> bool:
    """RUN T8 (stage 3): the next page carries on the table the page before
    ended with - the previous page's LAST printed line and the next page's
    FIRST kept line are both table rows or group headings (its heading
    printed again was left out as repeated) - so no page-break blank row is
    put between a record and its next line or a group heading and its
    first row."""
    last = max(prev_cells, key=lambda c: (c.get("last_line", c["line"]), c["x0"]))
    first = min(cells, key=lambda c: (c["line"], c["x0"]))
    role = lambda c: str(c.get("role") or "").split(":")[0]   # noqa: E731
    return role(last) in _TABLE_ROLES and role(first) in _TABLE_ROLES


def _documents(perc, page_rows):
    """The page sets of the documents one file holds
    (`doc_boundaries.find_starts`, deterministic, never splits on a guess;
    one set when it finds no second start)."""
    import doc_boundaries as DB
    pages = [p for p, _c in page_rows if not p.get("picture")]
    # RUN T21 P4: a picture on a page has columns of its own
    alone = [{p["page"]} for p, _c in page_rows if p.get("picture")]
    if len(pages) < 2:
        return ([{p["page"] for p in pages}] if pages else []) + alone
    try:
        starts, _why = DB.find_starts([_page_text(p) for p in pages])
    except Exception:                     # the split is a refinement, never the run
        starts = [0]
    starts = sorted(set(starts) | {0})
    out = []
    for k, st in enumerate(starts):
        e = starts[k + 1] if k + 1 < len(starts) else len(pages)
        out.append({pages[i]["page"] for i in range(st, e)})
    return out + alone


def _table_lines(cells, snap, tol=None):
    """(fixed grid lines, {id(table columns): grid x per column edge}, pages
    with a main table): the tables of one document, FINEST first (most
    columns, then most rows); each column edge snaps to a line already made
    within `snap`, keeping the edges strictly in order, else makes a new
    line.

    RUN T15 (L1): a table with one row, or fewer than MIN_TABLE_FILL cells
    per column, is too small to set columns (a page with no other table
    keeps its free lines and box edges; on a page that has one it is
    packed). The document's finest table fixes its edges. Every other
    table is tried against the lines made so far: when each of its rows
    PACKS CLEANLY into those columns (grid_solver `_pack_rows` - cells moved
    into the next free column, never past the last) it is placed by what
    its text covers and fixes nothing; a table whose rows do not fit fixes
    its own edges. So a summary strip packs into the statement's columns
    and a key/value panel keeps its own when the columns cannot hold it."""
    tol = snap / 4.0 if tol is None else tol
    tables = {}
    for c in cells:
        tc = c.get("tcols")
        if tc:
            t = tables.setdefault(id(tc), (tc, set(), []))
            t[1].add((c["page"], c["line"]))
            t[2].append(c)

    def _rows(t):
        return len(set(c["row"] for c in t[2]))
    order = sorted(tables.values(), key=lambda t: (-len(t[0]), -_rows(t), -len(t[1])))
    page_of = dict((id(t[0]), min(t[1])[0]) for t in order)
    big = [t for t in order if _rows(t) >= 2 and len(t[2]) >= MIN_TABLE_FILL * len(t[0])]
    mains = {}
    for t in big:
        mains.setdefault(page_of[id(t[0])], t)
    big_ids = set(id(t[0]) for t in big)

    def _packs(t, lines):
        """The table's rows all fit the columns `lines` make, and every
        column of the table lands in ONE host column: a left-aligned cell
        starts, a right-aligned cell ends, where the other cells of its
        table column do (a heading over its figures, a label over its
        labels). A table that fits only by splitting a column keeps its
        own lines."""
        if len(lines) < 2:
            return False
        lo = min(c["x0"] for c in t[2])
        hi = max(c["x1"] for c in t[2])
        lines = list(lines)
        if lines[0] > lo + tol:
            lines.insert(0, lo)
        if lines[-1] < hi - tol:
            lines.append(hi)
        sim = []
        for c in t[2]:
            d = dict(x0=c["x0"], x1=c["x1"], row=c["row"], align=c["align"])
            if c["align"] == "right":
                d["right"] = c["x1"]
            elif c["align"] == "left":
                d["left"] = c["x0"]
            sim.append(d)
        nat = [GS._natural(lines, d, tol, snap) for d in sim]
        text = [GS._natural(lines, dict(x0=d["x0"], x1=d["x1"]), tol) for d in sim]
        se, over = GS._pack_rows(sim, nat, len(lines) - 1, text=text, lines=lines)
        if over:
            return False
        host = {}
        for c, (s_, e_) in zip(t[2], se):
            a_, b_ = _table_span(c, t[0])
            right = c["align"] == "right"
            key = (b_ if right else a_, right)
            host.setdefault(key, set()).add(e_ if right else s_)
        return all(len(v) == 1 for v in host.values())
    fixed, mapped = [], {}
    first = True
    for t in order:
        cols = t[0]
        bounds = [cols[0]["x0"]] + [k["x1"] for k in cols]
        out, last, new = [], None, []
        for x in bounds:
            cand = [f for f in fixed + new if abs(f - x) <= snap and (last is None or f > last + 0.01)]
            if cand:
                f = min(cand, key=lambda f: abs(f - x))
            else:
                f = x if last is None or x > last + 0.01 else last + 1.0
                new.append(f)
            out.append(f)
            last = f
        first_big = first and id(cols) in big_ids
        if new and not first_big and page_of[id(cols)] in mains:
            if id(cols) not in big_ids or _packs(t, fixed):
                continue
        if id(cols) in big_ids:
            first = False
        fixed.extend(new)
        fixed.sort()
        mapped[id(cols)] = out
    return fixed, mapped, set(mains)


#: RUN T23 (R1): `_outside_table` cells are placed by their own text. ON
#: since T23 run 4 (digital DEV gate: 5 workbooks, column moves only, 0
#: values changed; twins: isu scan As Printed 124 -> 97, no pair rises).
OUTSIDE_TABLE_OWN_TEXT = True

#: RUN T23 (R2 carry-over): the white between the cell's text and the
#: table's end column, in body sizes, that makes the cell outside the table.
#: A column gutter is wider than a word space (about a third of a size); a
#: figure set a little past the end column's measured edge (the column's
#: x1 taken from a narrower heading) is still IN that column.
OUTSIDE_TABLE_GUTTER = 1.0


def _outside_table(c, cols, body=None):
    """RUN T23 (R1): the cell's text lies wholly outside its table's
    columns - ending before the first column's left edge, or starting after
    the last column's right edge, by more than a column gutter
    (`OUTSIDE_TABLE_GUTTER` body sizes). `_table_span` would clamp it
    into the end column and give it that column's edges, putting a stub
    label printed at x 79 under a line at x 240; which of two near-equal
    lines that is then flips on a 1 pt move of either (a twin's reading
    noise). Such a cell is placed by its own text instead."""
    g = OUTSIDE_TABLE_GUTTER * (body or 0.0)
    return c["x1"] < cols[0]["x0"] - g or c["x0"] > cols[-1]["x1"] + g


def _table_span(c, cols):
    """(first, last) table column the cell's words lie in."""
    import structure_geometry as G

    def col(w):
        k = G.column_of(w, cols)
        # RUN T12 (A8): a right-aligned column claims a word by its right
        # edge alone (`column_of`); a label ending 2 pt into it (`CHECK
        # DATE:` over the P.O. column) is not in it - only when at least
        # half the word lies in that column
        ww = max(w["x1"] - w["x0"], 0.1)
        ov = min(w["x1"], cols[k]["x1"]) - max(w["x0"], cols[k]["x0"])
        if ov < 0.5 * ww:
            k = max(range(len(cols)), key=lambda i: min(w["x1"], cols[i]["x1"]) - max(w["x0"], cols[i]["x0"]))
        return k
    ks = [col(w) for w in c["words"]]
    return min(ks), max(ks)


#: RUN T13 (W5): texts that must repeat, at one offset, to call a page's
#: content side-by-side copies of one form
COPY_MIN_TEXTS = 6
#: ... each copy at least this wide (points), and the repeated texts at
#: least this share of the first copy's texts in their own area
COPY_MIN_WIDTH = 120.0
COPY_MIN_SHARE = 0.7


def _side_by_side_copies(cells):
    """RUN T13 (W5): (offsets, left edge of the first copy, copy width) when
    a page prints one form two or more times SIDE BY SIDE: at least
    COPY_MIN_TEXTS cell texts each printed k >= 2 times at one height
    (within 2 pt), and their x offsets from the leftmost the same for all of
    them (within 3 pt). None otherwise (one form per page, or copies stacked
    down the page, which share columns already)."""
    import collections
    best = None
    by_page = collections.defaultdict(list)
    for c in cells:
        t = str(c.get("text") or "").strip()
        # table cells are never evidence: two columns of one table print the
        # same figure on a row (gross and net alike) without being copies
        if len(t) >= 3 and not c.get("full_width") and not str(c.get("role") or "").startswith("table"):
            by_page[c["page"]].append(c)
    for cs in by_page.values():
        groups = collections.defaultdict(list)
        for c in cs:
            groups[(c["text"].strip(), round(c["top"] / 2.0))].append(c)
        votes = collections.Counter()
        anchors = collections.defaultdict(list)
        for (t, _y), g in groups.items():
            if len(g) < 2:
                continue
            g = sorted(g, key=lambda c: c["x0"])
            offs = tuple(round((c["x0"] - g[0]["x0"]) / 3.0) for c in g)
            if len(set(offs)) != len(offs):
                continue
            votes[offs] += 1
            anchors[offs].append(g)
        if not votes:
            continue
        offs, n = votes.most_common(1)[0]
        if n < COPY_MIN_TEXTS or len(offs) < 2:
            continue
        gs = anchors[offs]
        real = [statistics.median(g[k]["x0"] - g[0]["x0"] for g in gs) for k in range(len(offs))]
        x_lo = min(g[0]["x0"] for g in gs)
        width = min(real[k + 1] - real[k] for k in range(len(real) - 1))
        if width < COPY_MIN_WIDTH:
            continue                   # repeated column headings, not copies of a form
        # texts printed once in every copy at their height are most of what
        # the first copy prints in its own area (W-2 copies 85%; the two
        # halves of one closing-disclosure page share 50%)
        t0, t1 = min(g[0]["top"] for g in gs), max(g[0]["top"] for g in gs)
        area = [c for c in cs if x_lo - 1 <= c["x0"] < x_lo + width - 1 and t0 - 1 <= c["top"] <= t1 + 1]
        rep = sum(1 for c in area if len(groups.get((c["text"].strip(), round(c["top"] / 2.0)), ())) >= len(offs))
        if rep < COPY_MIN_SHARE * max(1, len(area)):
            continue
        if best is None or n > best[0]:
            best = (n, (real, x_lo, width))
    return best[1] if best else None


def _solve_document(cells, tol, micro, body):
    """The grid of one document. Its tables' column edges are fixed lines
    (snapped across its tables); a cell of a table covers exactly its table
    columns, so a header strip and the values under it share edges. Any
    other cell anchors as in T7 (box edges, its own text edge); its edge is
    a table line when within the table tolerance of one, and a text edge
    that no other cell shares makes no line of its own (the conflict pass
    still adds one when two cells of a row would share a column)."""
    snap = TABLE_SNAP_CHARS * 0.5 * body
    fixed, mapped, table_pages = _table_lines(cells, snap, tol)
    # RUN T15 (L1): a page WITH a table takes its columns from that table -
    # no line is minted on it for a free cluster of aligned text edges or
    # for a box drawn round a single cell; every other cell of the page is
    # placed by what its text covers and packed (grid_solver `pack`), and a
    # line is added only where a row cannot otherwise hold all its cells.
    # A page without a table (a form) keeps its box edges and free lines.
    solver_in = []
    by_page = {}
    for c in cells:
        by_page.setdefault(c["page"], []).append(c)

    def _shared(c, side):
        """RUN T12 (A8): another cell inside c's box lies beyond c on that
        side - on its row (letter squares inside the panel a value is
        printed in) or on another row (a table in a drawn frame: the frame's
        left edge is the first column's, not a heading's 160 pt to the
        right): the box edge is then not c's edge. Its span would cover
        them (the conflict could never clear: cells pushed past the grid) or
        start far left of its text."""
        b = c["box"]
        for o in by_page[c["page"]]:
            if o is c or o["x1"] <= b["x0"] - 1 or o["x0"] >= b["x1"] + 1:
                continue
            if o["top"] < b["top"] - 1 or o["bottom"] > b["bottom"] + 1:
                continue
            if (side == "right" and o["x0"] >= c["x1"] - 0.5) or                     (side == "left" and o["x1"] <= c["x0"] + 0.5):
                return True
        return False
    def _paired_outside(c, side):
        """RUN T13 (A8b): a cell printed directly under or over c, OUTSIDE
        c's box, shares c's printed LEFT edge (a label above a panel
        and its value printed inside the panel, one left edge): the box
        edge is not c's edge, or the value starts columns left of its
        label (pair `under` broken, a heading's column split)."""
        b = c["box"]
        h = max(c["bottom"] - c["top"], 4.0)

        def overlap(p, q):
            w = min(p["x1"], q["x1"]) - max(p["x0"], q["x0"])
            t = min(p["bottom"], q["bottom"]) - max(p["top"], q["top"])
            return w > 0 and t > 0.5 * min(p["bottom"] - p["top"], q["bottom"] - q["top"])
        for o in by_page[c["page"]]:
            if o is c:
                continue
            mx, my = (o["x0"] + o["x1"]) / 2, (o["top"] + o["bottom"]) / 2
            if b["x0"] - 1 <= mx <= b["x1"] + 1 and b["top"] - 1 <= my <= b["bottom"] + 1:
                continue                                  # inside the same box
            gap = c["top"] - o["bottom"] if o["bottom"] <= c["top"] + 1 else                 o["top"] - c["bottom"] if o["top"] >= c["bottom"] - 1 else None
            if gap is None or gap > 2.5 * h:
                continue
            if side == "left" and o["align"] != "right" and abs(o["x0"] - c["x0"]) <= 2.0:
                # a cell printed ON other text (overlaid hidden layers) is
                # no evidence of a left edge
                if any(q is not o and overlap(q, o) for q in by_page[c["page"]]):
                    continue
                return True
        return False
    for c in cells:
        d = {"row": c["row"], "x0": c["x0"], "x1": c["x1"], "align": c["align"]}
        part = c.get("box_part")
        if part in ("first", "last", "whole") and c.get("box") is not None:
            sl = _shared(c, "left") or _paired_outside(c, "left")
            sr = _shared(c, "right")
            if part == "whole" and (sl or sr):
                part = "first" if not sl else "last" if not sr else None
            elif (part == "first" and sl) or (part == "last" and sr):
                part = None
        tc = c.get("tcols")
        if c.get("full_width"):
            d.update(left=min(x["x0"] for x in cells), right=max(x["x1"] for x in cells),
                     boxed=True)
        elif tc and id(tc) in mapped and not (OUTSIDE_TABLE_OWN_TEXT and _outside_table(c, tc, body)):
            a, b = _table_span(c, tc)
            m = mapped[id(tc)]
            d.update(left=m[a], right=m[b + 1], boxed=True)
        elif part == "whole" and c["page"] not in table_pages:
            d.update(left=c["box"]["x0"], right=c["box"]["x1"], boxed=True)
        else:
            if c["align"] == "right":
                d["right"] = c["x1"]
            elif c["align"] == "left":
                d["left"] = c["x0"]
            if part == "first":
                d["left"] = c["box"]["x0"]
            elif part == "last":
                d["right"] = c["box"]["x1"]
        if c["page"] in table_pages and not d.get("boxed"):
            d["loose"] = False           # RUN T15 (L1): its edges make no free line
        if not d.get("boxed") and LONE_SIGN.match(str(c.get("text") or "")):
            d["loose"] = False           # RUN T15 (L11): a sign with no figure makes no line
        if is_figure(str(c.get("text") or "")):
            d["figure"] = True           # RUN T21 (P4): never `torn` (grid_solver)
        solver_in.append(d)
    # RUN T15 (L1): a row conflict packs the cell into the next column
    # instead of cutting a column at its edge (grid_solver `pack`)
    lines_x, spans = GS.solve(solver_in, tol=tol, micro=max(micro, MIN_COL_CHARS * 0.5 * body),
                              fixed=fixed, snap=snap, min_support=FREE_EDGE_SUPPORT, pack=True)
    # never more columns than the T7 common refinement of the same cells
    # (tables whose edges interleave can cost a compact grid more lines)
    plain = []
    for c, d in zip(cells, solver_in):
        if d.get("boxed") and c.get("box_part") != "whole" and not c.get("full_width"):
            d = {k: v for k, v in d.items() if k not in ("left", "right", "boxed")}
            if c["align"] == "right":
                d["right"] = c["x1"]
            else:
                d["left"] = c["x0"]
        plain.append(d)
    old_x, old_spans = GS.solve(plain, tol=tol, micro=micro)
    # RUN T9 (3.5): never for a document WITH tables - the plain grid does
    # not know their columns, and a figure column then ends on different
    # lines row by row (ragged right edges, a heading beside its figures)
    if not fixed and len(old_x) < len(lines_x):
        lines_x, spans = old_x, old_spans
    # RUN T13 (W5): one form printed several times side by side (W-2 copies)
    # gets the same columns in every copy - each copy's lines, taken
    # relative to its own left edge, are given to all copies as fixed
    # lines, and the grid is solved again
    copies = _side_by_side_copies(cells)
    if copies:
        offs, x_lo, width = copies
        rel = sorted({round(L - x_lo - o, 1) for o in offs for L in lines_x
                      if x_lo + o - 1 <= L < x_lo + o + width - 1})
        merged = []
        for u in rel:                      # one relative line per cluster
            if merged and u - merged[-1][-1] <= tol:
                merged[-1].append(u)
            else:
                merged.append([u])
        extra = sorted({round(x_lo + o + sum(m) / len(m), 1) for o in offs for m in merged})
        lx2, sp2 = GS.solve(solver_in, tol=tol, micro=max(micro, MIN_COL_CHARS * 0.5 * body),
                            fixed=sorted(set(fixed or []) | set(extra)), snap=snap,
                            min_support=FREE_EDGE_SUPPORT, pack=True)
        lines_x, spans = lx2, sp2
        # a copy's text never runs on into the gap before the next copy:
        # the copies' cells end on their own copy's last line alike
        for i, c in enumerate(cells):
            if spans[i] is None:
                continue
            s, n = spans[i]
            for o in offs:
                lo, hi = x_lo + o - 1, x_lo + o + width - 1
                if lo <= c["x0"] < hi:
                    last = max((k for k, L in enumerate(lines_x) if L < hi - tol), default=None)
                    if last is not None and s < last < s + n:
                        spans[i] = (s, last - s)
                    break
        # a text printed once in every copy, at one height, takes ONE
        # place relative to its copy's first line: the one most copies have
        import collections
        base = [min(range(len(lines_x)), key=lambda k: abs(lines_x[k] - (x_lo + o))) for o in offs]
        groups = collections.defaultdict(list)
        for i, c in enumerate(cells):
            if spans[i] is None:
                continue
            for k, o in enumerate(offs):
                if x_lo + o - 1 <= c["x0"] < x_lo + o + width - 1:
                    groups[(str(c.get("text") or "").strip(), round(c["top"] / 2.0))].append((k, i))
                    break
        n_lines = len(lines_x)
        for g in groups.values():
            if len(g) != len(offs) or len({k for k, _ in g}) != len(offs):
                continue
            rel = collections.Counter((spans[i][0] - base[k], spans[i][1]) for k, i in g)

            def fits(rs, rn):          # inside every copy's own lines
                return rs >= 0 and all(
                    base[k] + rs + rn <= (base[k + 1] if k + 1 < len(base) else n_lines - 1)
                    for k in range(len(base)))
            pick = next(((rs, rn) for (rs, rn), _v in rel.most_common() if fits(rs, rn)), None)
            if pick is None:
                continue
            for k, i in g:
                spans[i] = (base[k] + pick[0], pick[1])
    for c in cells:
        c["_grid"] = lines_x
    return lines_x, spans


#: RUN T15 (L11): a cell that is only a currency sign (`$` printed in a box
#: whose amount is blank) says nothing about the columns: it is placed in the
#: column it falls in and never makes a grid line of its own
LONE_SIGN = re.compile(r"^\s*[$£€¥]\s*$")


def _value_shaped(text) -> bool:
    """RUN T20 (P11b): a text that reads as a value rather than a label -
    it starts with a digit, a sign, a bracket or a currency sign (an amount,
    a date, a count with its unit). Character classes only."""
    t = str(text or "").strip()
    return bool(t) and (bool(re.match(r"[\d+\-−(\[$£€¥.,]", t))
                        or any(p.match(t) for p in _DATE_WORDS))   # a date, month word first


def _indent_columns(out_cells, grids, doc_pages, body, folded=None) -> None:
    """RUN T15 (L2): indent levels are cell indent, not columns. Two
    adjacent grid columns whose anchored cells are all left-aligned text
    and never share a row (a label printed deeper than the one above it,
    a page whose label column starts further left than another page's)
    are ONE column: the right one's line is dropped, its cells move left
    and every cell of the merged column carries `indent` = the characters
    its text starts right of the column's edge. Columns further apart
    than INDENT_MAX_CHARS are two columns (a notes column beside a label
    column, not an indent). Repeats until no pair merges."""
    ch = 0.5 * body
    for gi, (g, pages) in enumerate(zip(grids, doc_pages)):
        mine = [c for c in out_cells if c["page"] in pages]
        # columns the P1 fold made are indent columns too (their left text
        # started at different printed edges that never shared a row)
        merged = set(folded[gi]) if folded and gi < len(folded) else set()
        own = set()            # merges made here (indent steps proper)
        k = 0
        while k + 1 < len(g) - 1:
            a = [c for c in mine if c["col"] == k]
            b = [c for c in mine if c["col"] == k + 1]
            # a title centred over several columns is anchored in its first
            # one and says nothing about that column; the indent is the
            # step from the deepest text edge of the left column to the
            # shallowest of the right one
            def _plain(cs):
                return [c for c in cs if not (c.get("align") == "center" and c.get("colspan", 1) >= 2)]
            a1, b1 = _plain(a), _plain(b)
            gap = (min(c["x0"] for c in b1) - max(c["x0"] for c in a1)) if a1 and b1 else None
            ok = (gap is not None and gap <= INDENT_MAX_CHARS * ch
                  and all(c.get("align") == "left" for c in a1 + b1)
                  and not (set(c["row"] for c in a) & set(c["row"] for c in b)))
            if not ok:
                k += 1
                continue
            for c in mine:
                if c["col"] == k + 1:
                    c["col"] = k
                elif c["col"] > k + 1:
                    c["col"] -= 1
                elif c["col"] + c.get("colspan", 1) > k + 1:
                    c["colspan"] = max(1, c.get("colspan", 1) - 1)
            del g[k + 1]
            merged = set(m if m <= k else m - 1 for m in merged)
            own = set(m if m <= k else m - 1 for m in own)
            merged.add(k)
            own.add(k)
        # the indent counts from the shallowest left-aligned text of the
        # column (Phase 3 rule 2: the shallowest level has indent 0) - a
        # folded column's grid line can come from a figure or a margin
        seeded = merged - own
        # RUN T22 (D1): the base is the left edge of the cell's OWN block
        # (its page, its column, its run of occupied rows), never the
        # shallowest text of the column over the whole document: a label
        # printed further left on another page made every level of this
        # block deeper by that distance, pushed the deeper level past
        # INDENT_MAX_CHARS (no indent at all) and left the shallow level
        # indented - the levels came out inverted
        own_block = _row_blocks(mine) if INDENT_OWN_BLOCK else {}
        base = {}

        def _bkey(c):
            if not INDENT_OWN_BLOCK:
                return c["col"]
            return (c["page"], c["col"], own_block[c["row"]])
        for c in mine:
            if c["col"] in merged and c.get("align") == "left":
                base[_bkey(c)] = min(base.get(_bkey(c), 1e9), c["x0"])
        for c in mine:
            if c["col"] in merged and c.get("align") == "left":
                step = (c["x0"] - max(g[c["col"]], base[_bkey(c)])) / ch
                ind = max(0, int(round(step)))
                if INDENT_OWN_BLOCK and step < 1.0:
                    # an edge less than one character right of its block's
                    # edge is the same edge (the jitter rule of the pass
                    # below), never an indent
                    ind = 0
                # a fold can join text that is further apart than an indent
                # step (a label and a text that never meet): no indent then
                # a column the P1 fold made indents its LABELS only (a value
                # or a figure-bearing text keeps the column's edge)
                # RUN T20 (P11b): "figure-bearing" is a character-shape test
                # of the text's START (a digit, sign or currency sign), not
                # any digit - a label carrying a number ("Line 12a", "Note 3")
                # is still a label and keeps its printed step
                if c["col"] in seeded and c["col"] not in own \
                        and _value_shaped(c.get("text")):
                    continue
                if ind <= INDENT_MAX_CHARS:
                    c["indent"] = ind
        # RUN T20 (P11b, Phase 3 rule 2): a column the grid never split at
        # its indent steps (a level of two labels is below the solver's
        # support) keeps the page's own steps too: its single-line labels
        # count from the column's shallowest label, and a step is written
        # only when at least two labels share it (the writer's block pass
        # then makes each block's shallowest label 0)
        # Counted per block (a run of occupied rows), and a step is whole
        # characters (floor): an edge less than one character deeper is the
        # same edge (scan jitter), never an indent.
        import collections
        rows_ = sorted(set(c["row"] for c in mine))
        blk, b_, prev = {}, 0, None
        for r in rows_:
            if prev is not None and r > prev + 1:
                b_ += 1
            blk[r], prev = b_, r
        plain = collections.defaultdict(list)
        for c in mine:
            t = str(c.get("text") or "")
            if c["col"] not in merged and c.get("align") == "left" \
                    and c.get("colspan", 1) == 1 and t.strip() and "\n" not in t \
                    and isinstance(c.get("value", t), str) \
                    and not _value_shaped(t) and "indent" not in c:
                plain[(c["col"], blk[c["row"]])].append(c)
        for _key, cs in plain.items():
            lo = min(c["x0"] for c in cs)
            steps = {id(c): int((c["x0"] - lo) / ch) for c in cs}
            shared = collections.Counter(steps.values())
            for c in cs:
                k_ = steps[id(c)]
                if 0 < k_ <= INDENT_MAX_CHARS and shared[k_] >= 2:
                    c["indent"] = k_
        # per BLOCK (a run of occupied rows; an empty row ends it) the
        # shallowest label of a merged column has indent 0: a block printed
        # deeper than the column's edge keeps only its own steps
        occupied = sorted(set(c["row"] for c in mine))
        block_of, b_id, last = {}, 0, None
        for r in occupied:
            if last is not None and r > last + 1:
                b_id += 1
            block_of[r], last = b_id, r
        low = {}
        for c in mine:
            if c["col"] in merged and isinstance(c.get("value"), str) \
                    and not _value_shaped(c["value"]):
                key = (c["col"], block_of[c["row"]])
                low[key] = min(low.get(key, 99), c.get("indent") or 0)
        for c in mine:
            key = (c["col"], block_of[c["row"]])
            if c.get("indent") and low.get(key, 0) > 0:
                c["indent"] = max(0, c["indent"] - low[key])


def _row_blocks(cells) -> dict:
    """Row -> block number: a block is a run of occupied rows; an empty row
    ends it (the same blocks the indent passes below count steps in)."""
    out, b, last = {}, 0, None
    for r in sorted(set(c["row"] for c in cells)):
        if last is not None and r > last + 1:
            b += 1
        out[r], last = b, r
    return out


def _drop_empty_columns(out_cells, grids, doc_pages) -> None:
    """RUN T15 (L1): a grid column no cell is anchored in (a gutter between
    two blocks, a column only merges cover) is removed from its document's
    grid IN PLACE - its line is dropped so the column before it widens over
    it (the first column folds into the second); the document's cells right
    of it move one column left and a span over it shrinks by one."""
    for g, pages in zip(grids, doc_pages):
        mine = [c for c in out_cells if c["page"] in pages]
        anchored = set(c["col"] for c in mine)
        for k in sorted((k for k in range(len(g) - 1) if k not in anchored), reverse=True):
            for c in mine:
                if c["col"] > k:
                    c["col"] -= 1
                elif c["col"] + c.get("colspan", 1) > k:
                    c["colspan"] = max(1, c.get("colspan", 1) - 1)
            del g[k if k > 0 else 1]


def _lone_pair_is_one_text(out_cells, src_cells, grids, doc_pages) -> None:
    """RUN T21 (the column ladder): one printed text never costs the document
    a column of its own. In an address block (`Account No. 111-222`, `Tax ID:
    40-200`) every line is one text but the one that has a colon: its value
    was cut off and stood alone in a last column no other cell uses.

    Rule: the LAST column holds one cell, a text (never a number or a date,
    which stay values of their own), printed one ordinary space after a label
    ending in a colon, and the label stands on the left edge of two or more
    other texts of its block (the lines next to it). The two are then one
    cell, as printed. Nothing is lost; both lists stay in step."""
    for g, pages in zip(grids, doc_pages):
        mine = [i for i, c in enumerate(out_cells) if c["page"] in pages]
        last = len(g) - 2
        held = [i for i in mine if out_cells[i]["col"] == last]
        if last < 1 or len(held) != 1:
            continue
        v, vs = out_cells[held[0]], src_cells[held[0]]
        if is_figure_value(v.get("value")) or v.get("rowspan", 1) > 1 or "\n" in v["text"]:
            continue
        row = [i for i in mine if out_cells[i]["row"] == v["row"] and out_cells[i]["col"] < last]
        if not row:
            continue
        k = max(row, key=lambda i: out_cells[i]["col"])
        lab, ls = out_cells[k], src_cells[k]
        size = float(vs.get("size") or 10)
        if not lab["text"].rstrip().endswith(":") or "\n" in lab["text"]                 or not 0 <= vs["x0"] - ls["x1"] <= RUN_GAP_SIZES * size:
            continue
        mates = [src_cells[i] for i in mine if i != k and abs(src_cells[i]["x0"] - ls["x0"]) <= 0.25 * size
                 and src_cells[i]["page"] == ls["page"] and not is_figure(src_cells[i]["text"])
                 and 0 < abs(src_cells[i]["top"] - ls["top"]) <= 4.0 * size]
        if len(mates) < 2:
            continue
        for a, b in ((lab, v), (ls, vs)):
            a["text"] = f"{a['text']} {b['text']}"
            a["x1"] = b["x1"]
        ls["words"] = ls["words"] + vs["words"]
        ls["bottom"] = max(ls["bottom"], vs["bottom"])
        lab["value"] = lab["text"]
        lab["word_ids"] = lab["word_ids"] + v["word_ids"]
        lab["bold"] = _mostly_bold(ls["words"])
        del out_cells[held[0]], src_cells[held[0]]
        _drop_empty_columns(out_cells, [g], [pages])


CENTRED_HEAD = False     # RUN T21 7B (run 77): centred head lines centred across
#                          (OFF from run 79: joining the pieces with their printed mark makes
#                          one cell of two facts - I22 As Printed 0 -> 8 on DEV; the
#                          column it frees ranks below that. To rework: pieces apart.)
CENTRED_TOL = 0.02       # a line's middle within this share of the text width of the page's


def _centred_head_lines(out_cells, src_cells, grids, doc_pages, excluded, perc) -> None:
    """RUN T21 7B (owner addition 2, run 77): a letterhead line the page
    CENTRES never costs the sheet columns of its own.

    Cause: a centred head line (`142 West ... | EIN: 47-3821654`, `As of June
    30, 2024 | Doc No: BS-2024-Q2`) is cut into pieces at its separator marks
    and colons, and each piece stands at its own x - columns no body row
    uses, between the label column and the figures.

    Rule, on the document's first page, in the rows above its first figure or
    table cell: a printed line (cells on one baseline) whose middle is the
    middle of the page's text (within CENTRED_TOL of its width) and which
    keeps clear of both text edges (two type sizes) is ONE cell, its pieces
    joined as printed (the separator mark printed between two pieces comes
    back, a plain space otherwise), centred across every column of the sheet
    (the writer's centre-across-selection: no merge). Two such lines that
    share a sheet row (printed overlapping) take a row each, in print order.
    Applied only when it frees a column no other cell uses; a row holding a
    figure, a wrapped text, a fill or a line that is not centred is left as
    it is. Nothing is dropped: every word stays, in print order."""
    if not CENTRED_HEAD:
        return
    words_of = {}
    for p in perc.get("pages") or []:
        for w in p.get("words") or []:
            words_of[(p["page"], w["id"])] = w
    seps = {}
    for k, x in enumerate(excluded):
        if x.get("reason") == SEPARATOR_REASON and (x["page"], x.get("id")) in words_of:
            seps[(x["page"], x["id"])] = k
    for g, pages in zip(grids, doc_pages):
        ncols = len(g) - 1
        if ncols < 3:
            continue
        first = min(pages)
        idx = [i for i, c in enumerate(out_cells) if c["page"] == first]
        if not idx:
            continue
        stop = min((out_cells[i]["row"] for i in idx
                    if is_figure_value(out_cells[i].get("value"))
                    or str(out_cells[i].get("role") or "").startswith("table")), default=None)
        if stop is None:
            continue
        x0b = min(src_cells[i]["x0"] for i in idx)
        x1b = max(src_cells[i]["x1"] for i in idx)
        mid, width = (x0b + x1b) / 2, x1b - x0b
        plan = []
        for r in sorted({out_cells[i]["row"] for i in idx if out_cells[i]["row"] < stop}):
            row = [i for i in idx if out_cells[i]["row"] == r]
            if any(out_cells[i].get("rowspan", 1) > 1 or "\n" in out_cells[i]["text"]
                   or not isinstance(out_cells[i].get("value"), str) or out_cells[i].get("fill")
                   or out_cells[i].get("role") == "paragraph" for i in row):
                continue
            lines = []
            for i in sorted(row, key=lambda i: (src_cells[i]["bottom"], src_cells[i]["x0"])):
                s = src_cells[i]
                if lines and abs(src_cells[lines[-1][0]]["bottom"] - s["bottom"]) \
                        <= 0.25 * float(s.get("size") or 10):
                    lines[-1].append(i)
                else:
                    lines.append([i])
            ok = True
            for ln in lines:
                a = min(src_cells[i]["x0"] for i in ln)
                b = max(src_cells[i]["x1"] for i in ln)
                size = max(float(src_cells[i].get("size") or 10) for i in ln)
                ok = ok and abs((a + b) / 2 - mid) <= CENTRED_TOL * width \
                    and a - x0b >= 2 * size and x1b - b >= 2 * size
                # the gap rule: neighbouring pieces are one printed text only
                # when a separator mark stands between them or they are at
                # most one type size apart (a centred table heading row, its
                # headings far apart, stays apart)
                ln_x = sorted(ln, key=lambda i: src_cells[i]["x0"])
                for p_, n_ in zip(ln_x, ln_x[1:]):
                    sp, sn = src_cells[p_], src_cells[n_]
                    marked = any(key[0] == sp["page"] and sp["x1"] - 0.5 <= words_of[key]["x0"]
                                 and words_of[key]["x1"] <= sn["x0"] + 0.5 for key in seps)
                    ok = ok and (marked or sn["x0"] - sp["x1"] <= size)
            if ok:
                plan.append((r, lines))
        if not plan:
            continue
        planned = {i for _r, lines in plan for ln in lines for i in ln}
        used_else = set()
        for i, c in enumerate(out_cells):
            if c["page"] in pages and i not in planned:
                used_else.add(c["col"])      # a span is overflow; an anchor holds a column
        if all(out_cells[i]["col"] in used_else for i in planned):
            continue                      # frees nothing: left as printed
        drop, back = [], []
        if STACK_FACTS:
            # run 80: each FACT of a centred line (pieces between printed marks)
            # on a row of its own: one piece centred across every column; a
            # label and its value (no mark between them) label first column,
            # value the next. The marks stay on the Layout check list.
            plan = [(r, lines) for r, lines in plan
                    if all(len(s) <= ncols for ln in lines
                           for s in _fact_segments(ln, src_cells, seps, words_of))]
            for r, lines in reversed(plan):
                segs = [s for ln in lines for s in _fact_segments(ln, src_cells, seps, words_of)]
                _shift_rows_below(out_cells, r, len(segs) - 1)
                for k, seg in enumerate(segs):
                    if len(seg) == 1:
                        out_cells[seg[0]].update(row=r + k, col=0, colspan=ncols,
                                                 align="center", indent=0)
                    else:
                        for j, i in enumerate(seg):
                            out_cells[i].update(row=r + k, col=min(j, ncols - 1), colspan=1,
                                                align="left", indent=0)
            _drop_empty_columns(out_cells, [g], [pages])
            continue
        for r, lines in reversed(plan):
            if len(lines) > 1:
                for c in out_cells:
                    if c["row"] > r:
                        c["row"] += len(lines) - 1
            for k, ln in enumerate(lines):
                keep = _join_printed_line(ln, out_cells, src_cells, seps, words_of, back, drop)
                keep.update(row=r + k, col=0, colspan=ncols, align="center", indent=0)
        for i in sorted(drop, reverse=True):
            del out_cells[i], src_cells[i]
        for k in sorted(set(back), reverse=True):
            del excluded[k]
        seps = {}
        for k, x in enumerate(excluded):
            if x.get("reason") == SEPARATOR_REASON and (x["page"], x.get("id")) in words_of:
                seps[(x["page"], x["id"])] = k
        _drop_empty_columns(out_cells, [g], [pages])


def _marks_between(sp, sn, seps, words_of) -> list:
    """The separator marks printed between two pieces of one line, in x order."""
    return sorted((words_of[key] for key in seps
                   if key[0] == sp["page"] and sp["x1"] - 0.5 <= words_of[key]["x0"]
                   and words_of[key]["x1"] <= sn["x0"] + 0.5
                   and abs(words_of[key].get("bottom", sp["bottom"]) - sp["bottom"])
                   <= 0.25 * float(sp.get("size") or 10)), key=lambda w: w["x0"])


def _fact_segments(ln, src_cells, seps, words_of) -> list:
    """RUN T21 7B (run 80): the pieces `ln` of ONE printed line cut into its
    FACTS - a printed separator mark between two pieces ends a fact; pieces
    with no mark between them (a label and its value) are one fact. Returns
    lists of indexes, each in x order, the facts in print order."""
    ln = sorted(ln, key=lambda i: src_cells[i]["x0"])
    segs = [[ln[0]]]
    for prev, nxt in zip(ln, ln[1:]):
        if _marks_between(src_cells[prev], src_cells[nxt], seps, words_of):
            segs.append([nxt])
        else:
            segs[-1].append(nxt)
    return segs


def _shift_rows_below(out_cells, r, n) -> None:
    """Open `n` empty sheet rows under row `r` (every later cell moves down)."""
    if n:
        for c in out_cells:
            if c["row"] > r:
                c["row"] += n


STACK_FACTS = True   # RUN T21 7B (run 80): the line rules STACK a run's facts, one per row,
#                      instead of joining them with their mark (run 79: a join is I22).
#                      Measured with both line rules + refold ON on the 14 documents they
#                      touch: I22 0, no character lost or added, 1-2 columns fewer each,
#                      but every stacked fact is off its printed line's row: I5 0 -> 28
#                      under the frozen I5 definition. The line rules stay OFF until the
#                      owner decides (T21_PROGRESS NEEDS OWNER N8).


def _join_printed_line(ln, out_cells, src_cells, seps, words_of, back, drop) -> dict:
    """RUN T21 7B: the pieces `ln` of ONE printed line become its first
    piece's cell, joined as printed (a separator mark printed between two
    pieces comes back, a plain space otherwise). The other pieces' indexes go
    to `drop`, the marks' Layout-check entries to `back`. Returns the cell."""
    ln = sorted(ln, key=lambda i: src_cells[i]["x0"])
    keep, ks = out_cells[ln[0]], src_cells[ln[0]]
    text = keep["text"]
    for prev, nxt in zip(ln, ln[1:]):
        sp, sn = src_cells[prev], src_cells[nxt]
        mark = _marks_between(sp, sn, seps, words_of)
        join = " ".join(w["text"] for w in mark)
        back += [seps[(sp["page"], w["id"])] for w in mark]
        text = f"{text} {join} {out_cells[nxt]['text']}" if join else \
            f"{text} {out_cells[nxt]['text']}"
        keep["word_ids"] = keep["word_ids"] + out_cells[nxt]["word_ids"]
        ks["words"] = ks["words"] + sn["words"]
        ks["x1"] = max(ks["x1"], sn["x1"])
        ks["bottom"] = max(ks["bottom"], sn["bottom"])
        if out_cells[nxt].get("role") == "title":
            keep["role"] = "title"
        drop.append(nxt)
    ks["text"] = keep["text"] = keep["value"] = text
    keep["x0"], keep["x1"] = round(ks["x0"], 1), round(ks["x1"], 1)
    keep["bold"] = _mostly_bold(ks["words"])
    keep.pop("number_format", None)
    keep.pop("as_text", None)
    keep.pop("_late", None)
    return keep


CENTRED_TITLE = False    # RUN T22 D2: a lone title line the page centres stays centred


def _centred_title_lines(out_cells, src_cells, grids, doc_pages) -> None:
    """RUN T22 D2: a title the page CENTRES over its content stays centred.

    Cause: centring came only from a drawn box (`_align_in_box`); a title
    printed centred over an unboxed statement was written left-aligned in
    the first column. `_centred_head_lines` (OFF) also joins the pieces of
    a cut line, which made one cell of two facts; this rule never joins.

    Rule, per page, in the rows above the page's first figure: a row that
    holds ONE cell - one line of text, not wrapped, not a paragraph, not in
    a box or a fill - whose middle is the middle of the page's text (within
    CENTRED_TOL of its width) and which keeps clear of both text edges (two
    type sizes) is centred across the columns the page's cells use (the
    writer's centre-across-selection: no merge). Only alignment and span
    change; the text, its row and every other cell stay."""
    if not CENTRED_TITLE:
        return
    changed = False
    for g, pages in zip(grids, doc_pages):
        for pg in sorted(pages):
            idx = [i for i, c in enumerate(out_cells) if c["page"] == pg]
            if not idx:
                continue
            stop = min((out_cells[i]["row"] for i in idx
                        if is_figure_value(out_cells[i].get("value"))), default=None)
            if stop is None:
                continue
            c0 = min(out_cells[i]["col"] for i in idx)
            c1 = max(out_cells[i]["col"] + out_cells[i].get("colspan", 1) - 1 for i in idx)
            if c1 - c0 < 1:
                continue
            x0b = min(src_cells[i]["x0"] for i in idx)
            x1b = max(src_cells[i]["x1"] for i in idx)
            mid, width = (x0b + x1b) / 2, x1b - x0b
            by_row = {}
            for i in idx:
                by_row.setdefault(out_cells[i]["row"], []).append(i)
            for r, row in by_row.items():
                if r >= stop or len(row) != 1:
                    continue
                i = row[0]
                c, s = out_cells[i], src_cells[i]
                v = c.get("value")
                if not isinstance(v, str) or "\n" in v or c.get("rowspan", 1) > 1 \
                        or c.get("fill") or c.get("wrap") or c.get("role") == "paragraph" \
                        or s.get("box") is not None or c.get("align") == "center":
                    continue
                size = float(s.get("size") or 10)
                if abs((s["x0"] + s["x1"]) / 2 - mid) <= CENTRED_TOL * width \
                        and s["x0"] - x0b >= 2 * size and x1b - s["x1"] >= 2 * size:
                    c.update(col=c0, colspan=c1 - c0 + 1, align="center", indent=0)
                    changed = True
    if changed:
        _drop_empty_columns(out_cells, grids, doc_pages)


REFOLD_AFTER_LINES = False  # RUN T21 7B (run 79): fold again once a line rule moved a cell
#                             (OFF until a full As Printed DEV build measures it)


def _head_foot_lines(out_cells, src_cells, grids, doc_pages, excluded, perc) -> None:
    """RUN T21 7B (run 79): the centred head lines (run 77) and the marked
    runs flush with the right edge (run 78), then - only when one of them
    changed the layout - the column fold once more. The fold (T20 P1) ran
    before them: a column whose only other row was a piece these rules
    joined now shares no row with its neighbour, and the same fold rule
    (no row starts a cell in both, nothing set apart by `_apart`) folds it.
    Cells move sideways only, never to another row, and no text changes.
    When neither rule moved a cell, nothing runs, so no other document's
    layout can move."""
    def _key():
        return [(c["row"], c["col"], c.get("colspan", 1), c.get("text")) for c in out_cells]
    before = _key()
    _centred_head_lines(out_cells, src_cells, grids, doc_pages, excluded, perc)
    _centred_title_lines(out_cells, src_cells, grids, doc_pages)
    _flush_right_runs(out_cells, src_cells, grids, doc_pages, excluded, perc)
    if not REFOLD_AFTER_LINES or _key() == before:
        return
    _drop_empty_columns(out_cells, grids, doc_pages)
    _fold_unsupported_columns(out_cells, grids, doc_pages, perc, src_cells)
    _drop_empty_columns(out_cells, grids, doc_pages)


FLUSH_RIGHT_RUNS = False  # RUN T21 7B (run 78): marked runs flush with the right edge, one cell
#                           (OFF after run 79's full DEV build dev111: 10 documents one column
#                           narrower, no character lost, but I22 As Printed +15 - every join
#                           is two or three facts in one cell. To rework: pieces apart.)


def _flush_right_runs(out_cells, src_cells, grids, doc_pages, excluded, perc) -> None:
    """RUN T21 7B (owner addition 2, run 78): the right-hand twin of
    `_centred_head_lines`. A letterhead or a footer often prints several
    facts as ONE run set flush against the right edge of the page's text,
    its pieces joined by printed separator marks (`<code> | <badge> |
    <address>`). Cut at the marks and colons, each piece stood at its own x
    and took sheet columns no other row needed.

    Rule, any page: on a printed line (cells of one sheet row on one
    baseline) that ends at the right edge of the page's text (within half a
    type size), the RUN is the pieces from the right end leftwards while
    each gap holds a printed separator mark or is at most one type size.
    A run of at least two pieces with at least one mark, starting clear of
    the text's left edge (two type sizes), of one-line texts only (no
    figure, table cell or paragraph) on ONE ground (the same fill under
    every piece), with nothing else of the row printed right of its start,
    is ONE cell joined as printed, right-aligned, anchored in the first
    column at or right of its start that another cell holds anyway and
    spanning to the sheet's last column (a left neighbour's span reaching
    into it is overflow and is trimmed). Applied only when it frees a
    column. Nothing is dropped: every word stays, in print order."""
    if not FLUSH_RIGHT_RUNS:
        return
    words_of = {}
    for p in perc.get("pages") or []:
        for w in p.get("words") or []:
            words_of[(p["page"], w["id"])] = w
    seps = {}
    for k, x in enumerate(excluded):
        if x.get("reason") == SEPARATOR_REASON and (x["page"], x.get("id")) in words_of:
            seps[(x["page"], x["id"])] = k
    if not seps:
        return
    for g, pages in zip(grids, doc_pages):
        idx_doc = [i for i, c in enumerate(out_cells) if c["page"] in pages]
        if not idx_doc:
            continue
        last = max(out_cells[i]["col"] + out_cells[i].get("colspan", 1) - 1 for i in idx_doc)
        if last < 2:
            continue
        plan, rows_of_run = [], []
        for pg in sorted(pages):
            idx = [i for i in idx_doc if out_cells[i]["page"] == pg]
            if not idx:
                continue
            x0b = min(src_cells[i]["x0"] for i in idx)
            x1b = max(src_cells[i]["x1"] for i in idx)
            for r in sorted({out_cells[i]["row"] for i in idx}):
                row = [i for i in idx if out_cells[i]["row"] == r]
                lines = []
                for i in sorted(row, key=lambda i: (src_cells[i]["bottom"], src_cells[i]["x0"])):
                    s = src_cells[i]
                    if lines and abs(src_cells[lines[-1][0]]["bottom"] - s["bottom"]) \
                            <= 0.25 * float(s.get("size") or 10):
                        lines[-1].append(i)
                    else:
                        lines.append([i])
                for ln in lines:
                    ln_x = sorted(ln, key=lambda i: src_cells[i]["x0"])
                    if len(ln_x) < 2 or x1b - src_cells[ln_x[-1]]["x1"] > \
                            0.5 * float(src_cells[ln_x[-1]].get("size") or 10):
                        continue
                    # the run: from the right end, pieces joined by a printed
                    # mark or at most one type size apart
                    run, marked = [ln_x[-1]], 0
                    for p_ in reversed(ln_x[:-1]):
                        sp, sn = src_cells[p_], src_cells[run[0]]
                        size = max(float(sp.get("size") or 10), float(sn.get("size") or 10))
                        if _marks_between(sp, sn, seps, words_of):
                            marked += 1
                        elif sn["x0"] - sp["x1"] > size:
                            break
                        run.insert(0, p_)
                    if len(run) < 2 or not marked:
                        continue
                    size = max(float(src_cells[i].get("size") or 10) for i in run)
                    if src_cells[run[0]]["x0"] - x0b < 2 * size:
                        continue
                    # a band's ground (one fill under every piece) goes with
                    # the joined cell; pieces on different grounds stay apart
                    if len({out_cells[i].get("fill") for i in run}) > 1:
                        continue
                    if any(out_cells[i].get("rowspan", 1) > 1 or "\n" in out_cells[i]["text"]
                           or not isinstance(out_cells[i].get("value"), str)
                           or out_cells[i].get("role") == "paragraph"
                           or str(out_cells[i].get("role") or "").startswith("table")
                           for i in run):
                        continue
                    # nothing else on the row printed right of the run's start
                    # (a span reaching in from the left is overflow: trimmed)
                    start = min(out_cells[i]["col"] for i in run)
                    if any(i not in run and (src_cells[i]["x1"] > src_cells[run[0]]["x0"]
                                             or out_cells[i]["col"] >= start) for i in row):
                        continue
                    plan.append(run)
                    rows_of_run.append([i for i in row if i not in run])
        if not plan:
            continue
        planned = {i for ln in plan for i in ln}
        used_else = {last}
        for i in idx_doc:
            if i not in planned:
                used_else.add(out_cells[i]["col"])   # a span is overflow; an anchor holds a column
        # each run is anchored in the first column at or right of its start
        # that another cell holds anyway, and spans to the last column
        anchor = [min(k for k in used_else if k >= min(out_cells[i]["col"] for i in ln))
                  for ln in plan]
        if all(out_cells[i]["col"] in used_else or out_cells[i]["col"] in anchor
               for i in planned):
            continue                                  # frees nothing: left as printed
        drop, back = [], []
        if STACK_FACTS:
            # run 80: each FACT of the run (pieces between printed marks) on a
            # row of its own, the first on the run's own row, the others on new
            # rows under it, in print order: one piece right-aligned from the
            # anchor to the last column; a label and its value (no mark between
            # them) in the run's last columns, ending in the last. A run whose
            # fact has more pieces than columns from its anchor stays as
            # printed. The marks stay on the Layout check list.
            jobs = []
            for ln, at, others in zip(plan, anchor, rows_of_run):
                segs = _fact_segments(ln, src_cells, seps, words_of)
                if all(len(s) <= last - at + 1 for s in segs):
                    jobs.append((out_cells[ln[0]]["row"], segs, at, others))
            for r, segs, at, others in sorted(jobs, key=lambda j: -j[0]):
                for i in others:
                    if out_cells[i]["col"] + out_cells[i].get("colspan", 1) > at:
                        out_cells[i]["colspan"] = at - out_cells[i]["col"]
                _shift_rows_below(out_cells, r, len(segs) - 1)
                for k, seg in enumerate(segs):
                    if len(seg) == 1:
                        out_cells[seg[0]].update(row=r + k, col=at, colspan=last - at + 1,
                                                 align="right", indent=0)
                    else:
                        for j, i in enumerate(seg):
                            out_cells[i].update(row=r + k, col=last - len(seg) + 1 + j,
                                                colspan=1, indent=0)
            _drop_empty_columns(out_cells, [g], [pages])
            continue
        for ln, at, others in zip(plan, anchor, rows_of_run):
            for i in others:
                if out_cells[i]["col"] + out_cells[i].get("colspan", 1) > at:
                    out_cells[i]["colspan"] = at - out_cells[i]["col"]
            keep = _join_printed_line(ln, out_cells, src_cells, seps, words_of, back, drop)
            keep.update(col=at, colspan=last - at + 1, align="right", indent=0)
        for i in sorted(drop, reverse=True):
            del out_cells[i], src_cells[i]
        for k in sorted(set(back), reverse=True):
            del excluded[k]
        seps = {}
        for k, x in enumerate(excluded):
            if x.get("reason") == SEPARATOR_REASON and (x["page"], x.get("id")) in words_of:
                seps[(x["page"], x["id"])] = k
        _drop_empty_columns(out_cells, [g], [pages])


def is_figure_value(v) -> bool:
    """RUN T20 (P1): a cell value that is a number or a date (typed)."""
    import datetime as _dt
    return (isinstance(v, (int, float)) and not isinstance(v, bool)) or \
        isinstance(v, (_dt.date, _dt.datetime))


def _one_column_figures(out_cells, grids=None, doc_pages=None) -> None:
    """RUN T20 (P1, F9): a number or a date is ONE cell in ONE column.

    Cause found: a right-aligned figure carried only its RIGHT edge to the
    solver, and AP2 (grid_solver) let it cover back to the previous cell's
    right edge; a table cell covered every table column its text touched.
    Its span then crossed the grid lines that OTHER rows' left edges made,
    the writer merged the span (a number never runs on in Excel), and one
    printed column of amounts became several sheet columns patched by
    merged cells.

    Rule (any page): a figure keeps only the column of its span whose grid
    lines hold the printed edge of its type - right-aligned: its right edge
    x1, left-aligned: its left edge x0, centred: its middle. A span can run
    a column past that edge (seen: an inner column of item amounts spanning
    into the outer column of totals), so the LAST column of the span is not
    the edge's column. Without a grid, or when that column is taken on the
    row, the span end of the edge's side is tried, then the others. Nothing
    is moved to another row and no text is changed; the columns the span
    gave up are then empty for that row, and a column no cell is anchored
    in any more is dropped (`_drop_empty_columns`). The writer's width pass
    keeps the figure readable (no ###).

    RUN T21 (P2): figures of ONE span printed on ONE edge keep ONE column. A
    grid line can stand within a point of that edge: a total printed 0.2 pt
    further right than the figures it sums went to the next column, under
    another heading. The column most of them took wins."""
    grid_of = {}
    for g, pages in zip(grids or [], doc_pages or []):
        for p in pages:
            grid_of[p] = g
    taken = {}
    for c in out_cells:
        taken.setdefault((c["page"], c["row"], c["col"]), c)
    narrowed = {}
    for c in out_cells:
        cs = c.get("colspan", 1)
        if cs <= 1 or c.get("rowspan", 1) > 1 or not is_figure_value(c.get("value")):
            continue
        al = c.get("align") or "left"
        ks = list(range(c["col"], c["col"] + cs))
        if al != "left":
            ks.reverse()
        g = grid_of.get(c["page"])
        if g and len(g) > c["col"] + cs:
            x = c["x1"] if al == "right" else c["x0"] if al == "left" else (c["x0"] + c["x1"]) / 2
            edge = min(ks, key=lambda k: 0.0 if g[k] <= x <= g[k + 1] else
                       min(abs(x - g[k]), abs(x - g[k + 1])))
            ks.remove(edge)
            ks.insert(0, edge)
        k = next((k for k in ks if taken.get((c["page"], c["row"], k), c) is c), None)
        if k is None:
            continue
        taken.pop((c["page"], c["row"], c["col"]), None)
        narrowed.setdefault((c["page"], c["col"], cs, al), []).append(c)
        c["col"], c["colspan"] = k, 1
        taken[(c["page"], c["row"], k)] = c
    for (_p, _c, _n, al), cs_ in narrowed.items():
        side = "x1" if al == "right" else "x0"
        if al == "center" or len({c["col"] for c in cs_}) == 1:
            continue
        for run in _runs_by(cs_, side, 2.0):
            cols = [c["col"] for c in run]
            most = max(sorted(set(cols)), key=cols.count)
            if 2 * cols.count(most) <= len(cols):
                continue
            for c in run:
                if c["col"] != most and (c["page"], c["row"], most) not in taken:
                    taken.pop((c["page"], c["row"], c["col"]), None)
                    c["col"] = most
                    taken[(c["page"], c["row"], most)] = c


def _runs_by(cells, key, tol) -> list:
    """The cells in runs whose `key` differs by `tol` at most from first to last."""
    runs = []
    for c in sorted(cells, key=lambda c: c[key]):
        if runs and c[key] - runs[-1][0][key] <= tol:
            runs[-1].append(c)
        else:
            runs.append([c])
    return runs


def _headings_follow_figures(out_cells) -> int:
    """RUN T21 (P1, E1): a heading starts in the column its figures start in.

    Cause: a heading and the dates or numbers under it are placed on ONE span
    of the table; `_one_column_figures` then narrows each figure to the grid
    column holding its printed edge and leaves the heading on the span's
    first column. A left-aligned heading runs on from its first column, so
    when that column is not folded away later the figures stand one column
    right of their own heading.

    Rule, inside one table region only: a left-aligned heading whose first
    column starts no other cell below it in its table, while every
    left-aligned body cell under its span starts in ONE later column of the
    span and is printed at the heading's own left edge (within one character
    of the heading), starts in that column. The right end of its span, its
    row and its text do not change."""
    tables = {}
    for c in out_cells:
        if c.get("region") and str(c.get("role") or "").startswith("table"):
            tables.setdefault((c["page"], c["region"]), []).append(c)
    moved = 0
    for cs in tables.values():
        for h in cs:
            span, t = h.get("colspan", 1), str(h.get("text") or "")
            if not str(h.get("role")).startswith("table_header") or span <= 1 \
                    or (h.get("align") or "left") not in ("left", "right") or not t or "\n" in t:
                continue
            # RUN T21 (P4): its body ends at the next heading row under its
            # span (a second table of the same region starts there)
            nxt = min((c["row"] for c in cs if c["row"] > h["row"]
                       and str(c.get("role")).startswith("table_header")
                       and c["col"] < h["col"] + span and c["col"] + c.get("colspan", 1) > h["col"]),
                      default=None)
            under = [c for c in cs if c["row"] > h["row"] and (nxt is None or c["row"] < nxt)
                     and h["col"] <= c["col"] < h["col"] + span]
            cols = set(c["col"] for c in under)
            if len(set(c["row"] for c in under)) < 2 or len(cols) != 1 or h["col"] in cols:
                continue
            char = (h["x1"] - h["x0"]) / len(t)
            on_left = (h.get("align") or "left") == "left" and all(
                (c.get("align") or "left") == "left" and abs(c["x0"] - h["x0"]) <= char for c in under)
            # RUN T21 (P4): the same when the page sets heading and body on
            # one RIGHT edge (each body cell ends within one character of
            # the heading's end) and the heading starts no further left than
            # its body does: the heading's text lies over the column its
            # figures took, the columns before it hold none of it
            on_right = all(abs(c["x1"] - h["x1"]) <= char for c in under) and \
                h["x0"] >= min(c["x0"] for c in under) - char
            if not (on_left or on_right):
                continue
            k = cols.pop()
            # a right-aligned heading also ends where its figures end
            right = (h.get("align") or "left") == "right"
            h["colspan"], h["col"] = 1 if right else span - (k - h["col"]), k
            moved += 1
    return moved


#: RUN T20 (P1): a grid column must be the start of cells on at least this
#: many distinct sheet rows (or it folds into a neighbour, when it can)
COLUMN_MIN_SUPPORT = 2


def _fold_unsupported_columns(out_cells, grids, doc_pages, perc=None, src_cells=None) -> list:
    """RUN T20 (P1, F1/F11/F24): a column must earn its place. A grid column
    in which cells start on fewer than COLUMN_MIN_SUPPORT distinct rows (a
    margin, an indent step, a jittery scan edge) is folded into a
    neighbour column, provided NO row has a cell starting in both; if every
    row is free on both sides the side is chosen by the edge type of its
    cells (right-aligned: the right neighbour, otherwise the left).

    Then the same test for supported columns: two neighbouring columns
    that NO row has cells starting in both are one printed column split by
    an edge (two indent steps, a label and a value that never meet, a scan
    edge that drifted): they fold into one, the pair with the fewest rows
    first, so a chain folds as far as the rows allow and no further.
    Folding drops the grid line between the two columns: cells move
    sideways only, never to another row, and no text changes. Repeats
    until stable."""
    # the rule lives in column_fold.py, shared with Organized (P1 step 6);
    # two figure columns (items and totals) are two amount levels, never one
    import column_fold as CF
    folded = []
    # RUN T20 (P2 resumed, rule 4): a drawn vertical line between two
    # columns separates them (side-by-side form copies, panels): a line
    # whose vertical run passes cells of both columns and lies right of
    # every such cell of the left column and left of every one of the right
    # column - the two are never folded into one
    vlines, vext = {}, {}
    for page in (perc or {}).get("pages") or []:
        vs = [(e[0], e[1], e[2]) for e in ((page.get("strokes") or {}).get("v") or [])
              if e[1] - e[0] >= 6]
        if vs:
            vlines[page["page"]] = vs
    cws = []
    for c, s_ in zip(out_cells, src_cells or []):
        if c["page"] in vlines:
            vext[id(c)] = (s_.get("top"), s_.get("bottom"))
        t = str(c.get("text") or "")
        if t and "\n" not in t and c.get("x1", 0) > c["x0"]:
            cws.append((c["x1"] - c["x0"]) / len(t))
    chw = statistics.median(cws) if cws else 5.0
    # a text may touch the line it stands against: the slack is the page's
    # own edge tolerance (0.6 x the median character width), never points
    slack = 0.6 * chw

    def _within(c, p, y0, y1):
        t, b = vext.get(id(c), (None, None))
        return c["page"] == p and t is not None and y0 - 0.5 <= (t + b) / 2 <= y1 + 0.5

    # a line SEPARATES when no text within its run crosses it (starts more
    # than half the slack left of it and ends more than that right of it)
    # and at least COLUMN_MIN_SUPPORT sheet rows print text on each of its
    # sides (a property of the line and the page, not of the columns being
    # folded)
    seps = {}
    for p, vs in vlines.items():
        here = [c for c in out_cells if c["page"] == p]
        for y0, y1, x in vs:
            inr = [c for c in here if _within(c, p, y0, y1)]
            if any(c["x0"] < x - 0.5 * slack and c["x1"] > x + 0.5 * slack for c in inr):
                continue
            left = set(c["row"] for c in inr if c["x1"] <= x + slack)
            right = set(c["row"] for c in inr if c["x0"] >= x - slack)
            if min(len(left), len(right)) >= COLUMN_MIN_SUPPORT:
                seps.setdefault(p, []).append((y0, y1, x))

    def _text_only(cs):
        return bool(cs) and all((c.get("align") or "left") == "left"
                                and not CF.figure_text(c.get("text")) for c in cs)

    row_cells = {}
    for c in out_cells:
        row_cells.setdefault((c["page"], c["row"]), []).append(c)

    def _under_left_heading(ca, cb):
        # RUN T21 (P1, E1): a column of figures that all END clearly left of
        # where a heading on a heading line ABOVE them (same page, same table
        # region) STARTS belongs to a heading left of it. Folding it into the
        # column that heading starts in moves every figure one heading right.
        # Decided from printed x only (never from solver spans, which move
        # with sub-tolerance jitter).
        figs = [c for c in ca if CF.figure_text(c.get("text")) and "x1" in c]
        if len(figs) < COLUMN_MIN_SUPPORT:
            return False
        fig_rows = set((c["page"], c["row"]) for c in figs)
        for h2 in cb:
            key = (h2["page"], h2["row"])
            if key in fig_rows or CF.figure_text(h2.get("text")):
                continue
            if not (h2.get("region") and str(h2.get("role") or "").startswith("table")):
                continue             # a form's box labels and loose text head no column
            if not any(c is not h2 and c["col"] < h2["col"] and c.get("x1", 0) <= h2["x0"]
                       and not CF.figure_text(c.get("text"))
                       for c in row_cells.get(key, ())):
                continue
            below = [c for c in figs if c["page"] == h2["page"] and c["row"] > h2["row"]
                     and c.get("region") == h2["region"]]
            if len(below) >= COLUMN_MIN_SUPPORT and \
                    all(c["x1"] <= h2["x0"] - slack for c in below):
                return True
        return False

    def _apart(ca, cb):
        if _under_left_heading(ca, cb):
            return True
        # two columns of left-aligned text further apart than an indent step
        # are two blocks (a notes column beside the labels), not one column
        if _text_only(ca) and _text_only(cb) and \
                min(c["x0"] for c in cb) - max(c["x0"] for c in ca) > INDENT_MAX_CHARS * chw:
            return True
        for p in set(c["page"] for c in ca) & set(c["page"] for c in cb):
            for y0, y1, x in seps.get(p, ()):
                la = [c for c in ca if _within(c, p, y0, y1)]
                lb = [c for c in cb if _within(c, p, y0, y1)]
                # the line runs beside the WHOLE of both columns (a frame
                # between form copies), not only a stretch of them
                if la and lb and len(la) == len(ca) and len(lb) == len(cb) \
                        and all(c["x1"] <= x + slack for c in la) \
                        and all(c["x0"] >= x - slack for c in lb):
                    return True
        return False
    for g, pages in zip(grids, doc_pages):
        mine = [c for c in out_cells if c["page"] in pages]
        done = set()

        def _drop(lo, g=g, done=done):
            # RUN T20 (P2 resumed): remember which columns a fold made, so the
            # indent pass gives a folded label its printed step (a label that
            # moved left onto a margin column keeps its offset as indent)
            g.__delitem__(lo + 1)
            moved = set(m if m <= lo else m - 1 for m in done)
            done.clear()
            done.update(moved | {lo})
        CF.fold_columns(mine, lambda g=g: len(g) - 1, _drop,
                        is_figure=lambda c: CF.figure_text(c.get("text")),
                        align=lambda c: c.get("align"), min_support=COLUMN_MIN_SUPPORT,
                        edges=lambda c: (c["x0"], c["x1"]) if "x1" in c else None,
                        apart=_apart)
        folded.append(done)
    return folded


def _widths(grids, out_cells, body):
    """Column widths (points): per column the widest of the documents'
    grids at that column, and never narrower than the shortest text a
    one-column cell holds there (capped at 12 characters), nor than
    MIN_COL_CHARS - no sliver column."""
    n = max(len(g) for g in grids) - 1
    widths = [0.0] * n
    for g in grids:
        for i in range(len(g) - 1):
            widths[i] = max(widths[i], g[i + 1] - g[i])
    # RUN T13 (W6): a cell printed right of a page's last grid line is
    # placed past the grid; the sheet gets real columns for it (sized
    # below like any other: its text, never under MIN_COL_CHARS), never a
    # cell in a column with no width
    n = max([n] + [c["col"] + c.get("colspan", 1) for c in out_cells])
    widths += [0.0] * (n - len(widths))
    need = {}
    for c in out_cells:
        if c.get("colspan", 1) == 1 and c["col"] < n:
            t = max((len(x) for x in str(c.get("text") or "").split("\n")), default=0)
            need[c["col"]] = min(need.get(c["col"], 10 ** 6), t)
    ch = 0.5 * body
    for i in range(n):
        widths[i] = max(widths[i], max(MIN_COL_CHARS, min(12, need.get(i, 0))) * ch)
    return widths


def _bars(out_cells, src_cells, grids, fills):
    """AP5: a bar's fill covers the bar from edge to edge, even where it
    prints no text; its text cells already span it (they are boxed)."""
    seen = set()
    for c, s in zip(out_cells, src_cells):
        box = s.get("box")
        if box is None or not c.get("fill") or id(box) in seen:
            continue
        seen.add(id(box))
        lines_x = s.get("_grid") or grids[0]
        c0 = min(range(len(lines_x)), key=lambda i: abs(lines_x[i] - box["x0"]))
        c1 = min(range(len(lines_x)), key=lambda i: abs(lines_x[i] - box["x1"]))
        if c1 > c0:
            fills.append({"row": c["row"], "col": c0, "rowspan": c.get("rowspan", 1),
                          "colspan": c1 - c0, "fill": c["fill"]})


def _page_fills(out_cells, src_cells, grids, perc, fills) -> None:
    """RUN T12 (A2): a filled box the page draws (row banding, a panel) is
    filled over EVERY sheet row whose printed middle it covers and the grid
    columns of its sides - also where the row prints nothing in it (an
    empty Withdrawals cell of a banded row). Cell fills keep theirs."""
    by_page = {}
    for c, s_ in zip(out_cells, src_cells):
        by_page.setdefault(c["page"], []).append((c, s_))
    for page in perc.get("pages") or []:
        cs = by_page.get(page["page"]) or []
        if not cs:
            continue
        ext = {}
        for c, s_ in cs:
            if c.get("rowspan", 1) == 1:
                t, b = ext.get(c["row"], (1e9, -1e9))
                ext[c["row"]] = (min(t, s_["top"]), max(b, s_["bottom"]))
        lines_x = cs[0][1].get("_grid") or grids[0]
        boxes = [b for b in PM.boxes_of(page) if b.get("fill")]
        if PAINT_ORDER_FILLS and boxes and all("z" in b for b in boxes):
            _fills_on_top(boxes, ext, lines_x, fills)
            continue
        for box in boxes:
            hx = hex_fill(box.get("fill")) if box.get("fill") else None
            if not hx:
                continue
            rows = [r for r, (t, b) in ext.items() if box["top"] - 0.5 <= (t + b) / 2 <= box["bottom"] + 0.5]
            c0, c1 = _col_of(lines_x, box["x0"]), _col_of(lines_x, box["x1"])
            if not rows or c1 <= c0:
                continue
            for r in rows:
                fills.append({"row": r, "col": c0, "rowspan": 1, "colspan": c1 - c0, "fill": hx})


#: RUN T23 R5 (i): the box painted LAST over a sheet position decides its fill
PAINT_ORDER_FILLS = True


def _fills_on_top(boxes, ext, lines_x, fills) -> None:
    """RUN T23 R5 (i): where filled boxes overlap, the page shows the one it
    painted last (largest `z`), so that one decides the sheet position's
    fill - also when it is white: a white panel painted over a black frame
    (a drop shadow) is a white ground, and its text keeps its dark colour.
    A position no non-white box shows gets no fill. Rows and columns of a
    box as `_page_fills` takes them."""
    top = {}
    for box in boxes:
        rows = [r for r, (t, b) in ext.items() if box["top"] - 0.5 <= (t + b) / 2 <= box["bottom"] + 0.5]
        c0, c1 = _col_of(lines_x, box["x0"]), _col_of(lines_x, box["x1"])
        if not rows or c1 <= c0:
            continue
        for r in rows:
            for k in range(c0, c1):
                if (r, k) not in top or box["z"] > top[(r, k)]["z"]:
                    top[(r, k)] = box
    runs = {}
    for (r, k), box in sorted(top.items()):
        hx = hex_fill(box["fill"])
        if not hx:
            continue
        last = runs.get(r)
        if last is not None and last["col"] + last["colspan"] == k and last["fill"] == hx:
            last["colspan"] += 1
            continue
        runs[r] = {"row": r, "col": k, "rowspan": 1, "colspan": 1, "fill": hx}
        fills.append(runs[r])


def _settle(cells, flags):
    """Check c: no two cells on one sheet position. Every cell keeps its
    own first position; a span that would run into another cell's first
    position, or into a span already settled, is shortened (never a cell
    moved). Two cells with ONE first position are flagged (should not
    happen: the grid solver separates the cells of a row)."""
    anchors = {}
    for c in cells:
        k = (c["row"], c["col"])
        if k in anchors:
            flags.append(f"page {c['page']}: `{c['text'][:40]}` shares a sheet position with "
                         f"`{anchors[k]['text'][:40]}`")
        else:
            anchors[k] = c
    taken = {}

    def free(c, p):
        return p not in taken and (p not in anchors or anchors[p] is c)
    for c in sorted(cells, key=lambda c: (c["row"], c["col"])):
        cs = 1
        while cs < c.get("colspan", 1) and free(c, (c["row"], c["col"] + cs)):
            cs += 1
        c["colspan"] = cs
        rs = 1
        while rs < c.get("rowspan", 1) and all(free(c, (c["row"] + rs, c["col"] + k))
                                               for k in range(cs)):
            rs += 1
        c["rowspan"] = rs
        for p in LD.positions(c):
            taken.setdefault(p, c)


# ── RUN T9 (stage 3): types by column, borders from the drawn lines ─────────

def _column_headers(cells) -> dict:
    """{id(cell): heading text} for the body cells of a table region: the
    region's heading cell whose printed extent overlaps the cell most."""
    by_region = {}
    for c in cells:
        if c.get("region"):
            by_region.setdefault((c["page"], c["region"]), []).append(c)
    out = {}
    for cs in by_region.values():
        heads = [c for c in cs if str(c.get("role") or "").startswith("table_header")]
        if not heads:
            continue
        for c in cs:
            if c in heads or not str(c.get("role") or "").startswith("table"):
                continue
            best, ov = None, 0.0
            for h in heads:
                o = min(h["x1"], c["x1"]) - max(h["x0"], c["x0"])
                if o > ov:
                    best, ov = h, o
            if best is not None:
                out[id(c)] = best["text"]
    return out


def _column_types(cells) -> None:
    """One column, one type: in a table column (page region + sheet column)
    holding a digit run kept as text (a zero-padded `0025`), every digit run
    is text. Identifier text is left-aligned (unless centred in its box)."""
    groups = {}
    for c in cells:
        if c.get("region") and str(c.get("role") or "").startswith("table"):
            groups.setdefault((c["page"], c["region"], c["col"]), []).append(c)
    for cs in groups.values():
        digits = [c for c in cs if re.fullmatch(r"\d+", str(c.get("text") or "").strip())]
        if any(isinstance(c["value"], str) for c in digits):
            for c in digits:
                if not isinstance(c["value"], str):
                    c["value"] = str(c["text"]).strip()
                    c["as_text"] = True
                    c.pop("number_format", None)
    idents = {}
    headed = {(c["page"], c["region"], c["col"]) for c in cells
              if c.get("region") and str(c.get("role") or "").startswith("table_header")}
    for key, cs in groups.items():
        n = sum(1 for c in cs if isinstance(c.get("value"), str)
                and _IDENT_TEXT.match(str(c.get("value")).strip()))
        if key not in headed:
            n = 0         # a column with no printed heading keeps the printed alignment
        for c in cs:
            idents[id(c)] = n
    for c in cells:
        v = c.get("value")
        if idents.get(id(c), 0) < 2:
            continue      # outside a column of identifiers the printed alignment stays
        if (isinstance(v, str) and c.get("align") == "right" and chr(10) not in v
                and _IDENT_TEXT.match(v.strip()) and not _DATE_TOKEN.match(v.strip())):
            c["align"] = "left"


def _col_of(lines_x, x) -> int:
    return min(range(len(lines_x)), key=lambda i: abs(lines_x[i] - x))


def _drawn(page) -> bool:
    st = page.get("strokes") or {}
    return bool(st.get("h") or st.get("v"))


def _weight(w) -> str:
    """RUN T12 (A9): the border weight of a drawn line's width (points)."""
    w = float(w or 0)
    return "thick" if w >= 2.0 else "medium" if w >= 1.0 else "thin"


#: RUN T12 (A9): two parallel rules this close (points) are one double rule
DOUBLE_GAP = 3.5


def _markup_inks(page) -> list:
    """RUN T20 P4 (rule 3): the colours the page's MARKUP words are printed
    in (perception's `markup` bit: a saturated colour over the page's own
    text), as rgb tuples. A line drawn in one of them is part of the
    annotation (its box, its callout), not a border of the page."""
    inks = []
    for w in page.get("words") or []:
        if not w.get("markup"):
            continue
        rgb = _rgb(w.get("color"))
        if rgb and max(rgb) - min(rgb) >= 0.25:
            inks.append(tuple(float(v) for v in rgb))
    return inks


def _hex_rgb(h):
    try:
        h = str(h or "").lstrip("#")[-6:]
        return tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)) if len(h) == 6 else None
    except ValueError:
        return None


def _is_markup_stroke(col, inks) -> bool:
    rgb = _hex_rgb(col)
    if not rgb or not inks or max(rgb) - min(rgb) < 0.25:
        return False                     # black, grey, white: the page's own lines
    return any(max(abs(a - b) for a, b in zip(rgb, ink)) <= 0.15 for ink in inks)


def _stroke_borders(out_cells, src_cells, grids, perc) -> list:
    """RUN T12 (A9): borders AS PRINTED - every line the page draws
    (`perception.strokes`: lines, box sides, thin bars, rounded outlines as
    plain boxes) becomes a cell border at the same place, with its weight
    (thin / medium / thick from the drawn width) and colour; nothing where
    nothing is drawn.
      * a horizontal line lies between two sheet rows of its page: it is
        the bottom border of the row above (or the top border of the row
        below when that row is nearer on the page), over the grid columns
        its ends are nearest to (a line shorter than a column: the column
        under its middle); two parallel lines within DOUBLE_GAP points over
        the same span are one double border;
      * a vertical line is the border on the grid line nearest its x, over
        the sheet rows whose printed middle it passes.
    Only pages that carry strokes; the others keep `_borders`."""
    by_page = {}
    for c, s_ in zip(out_cells, src_cells):
        by_page.setdefault(c["page"], []).append((c, s_))
    out = []
    for page in perc.get("pages") or []:
        cs = by_page.get(page["page"]) or []
        if not cs or not _drawn(page):
            continue
        inks = _markup_inks(page)
        st = {k: [e for e in (page["strokes"].get(k) or [])
                  if not _is_markup_stroke(e[4] if len(e) > 4 else None, inks)]
              for k in ("h", "v")}
        ext = {}
        for c, s_ in cs:
            if c.get("rowspan", 1) != 1:
                continue
            t, b = ext.get(c["row"], (1e9, -1e9))
            ext[c["row"]] = (min(t, s_["top"]), max(b, s_["bottom"]))
        for c, s_ in cs:                      # a row holding only merged-down cells
            if c["row"] not in ext:
                ext[c["row"]] = (s_["top"], s_["top"] + float(s_.get("size") or 10))
        rows = sorted(ext)
        mid = {r: (ext[r][0] + ext[r][1]) / 2 for r in rows}
        lines_x = cs[0][1].get("_grid") or grids[0]
        ncol = len(lines_x) - 1
        if ncol < 1:
            continue

        def cols(x0, x1):
            c0, c1 = _col_of(lines_x, x0), _col_of(lines_x, x1)
            if c1 <= c0:
                m = (x0 + x1) / 2
                c0 = max([i for i in range(ncol) if lines_x[i] <= m] or [0])
                c1 = c0 + 1
            return c0, min(c1, ncol)
        hs = sorted(st.get("h") or [], key=lambda e: (e[2], e[0]))
        used = set()
        for i, e in enumerate(hs):
            if i in used:
                continue
            x0, x1, y, w = e[0], e[1], e[2], e[3]
            col = e[4] if len(e) > 4 else None
            if x1 - x0 < 6:
                continue
            style = _weight(w)
            for j in range(i + 1, len(hs)):
                f = hs[j]
                if f[2] - y > DOUBLE_GAP:
                    break
                if j not in used and abs(f[0] - x0) <= 2 and abs(f[1] - x1) <= 2 and f[2] > y + 0.5:
                    used.add(j)
                    style = "double"
                    break
            above = [r for r in rows if mid[r] < y]
            below = [r for r in rows if mid[r] > y]
            if not above and not below:
                continue
            if above and (not below or y - ext[max(above)][1] <= ext[min(below)][0] - y):
                row, side = max(above), "bottom"
            else:
                row, side = min(below), "top"
            c0, c1 = cols(x0, x1)
            out.append({"kind": "h", "row": row, "side": side, "c0": c0, "c1": c1,
                        "style": style, "color": col, "page": page["page"],
                        "at": [round(x0, 1), round(x1, 1), round(y, 1)]})
        for e in st.get("v") or []:
            y0, y1, x, w = e[0], e[1], e[2], e[3]
            col = e[4] if len(e) > 4 else None
            if y1 - y0 < 6:
                continue
            hit = [r for r in rows if y0 - 0.5 <= mid[r] <= y1 + 0.5]
            if not hit:
                continue
            k = _col_of(lines_x, x)
            col_i, side = (k, "left") if k < ncol else (ncol - 1, "right")
            out.append({"kind": "v", "col": col_i, "side": side, "r0": min(hit), "r1": max(hit),
                        "style": _weight(w), "color": col, "page": page["page"],
                        "at": [round(y0, 1), round(y1, 1), round(x, 1)]})
    return out


def _borders(out_cells, src_cells, grids, perc) -> list:
    """Cell borders where the page DRAWS a line, never elsewhere:
      * a ruled box (a closed cell of the page's ruling) is outlined over the
        sheet rows of the cells it holds and the grid columns of its sides;
      * a horizontal rule is the bottom border of the sheet row of the
        printed line just above it, over the grid columns it spans."""
    out, seen = [], set()
    drawn = {p["page"] for p in perc.get("pages") or [] if _drawn(p)}
    for c, s_ in zip(out_cells, src_cells):
        box = s_.get("box")
        if box is None or box.get("source") != "ruled" or id(box) in seen \
                or c["page"] in drawn:
            continue
        seen.add(id(box))
        mates = [(o, so) for o, so in zip(out_cells, src_cells) if so.get("box") is box]
        lines_x = s_.get("_grid") or grids[0]
        c0, c1 = _col_of(lines_x, box["x0"]), _col_of(lines_x, box["x1"])
        if c1 <= c0:
            c0 = min(o["col"] for o, _ in mates)
            c1 = max(o["col"] + o.get("colspan", 1) for o, _ in mates)
        out.append({"kind": "box", "r0": min(o["row"] for o, _ in mates),
                    "r1": max(o["row"] + o.get("rowspan", 1) - 1 for o, _ in mates),
                    "c0": c0, "c1": c1})
    by_page = {}
    for c, s_ in zip(out_cells, src_cells):
        by_page.setdefault(c["page"], []).append((c, s_))
    for page in perc.get("pages") or []:
        cs = by_page.get(page["page"]) or []
        if not cs or page["page"] in drawn:
            continue
        for rule in page.get("rules") or []:
            try:
                x0, x1, y = float(rule[0]), float(rule[1]), float(rule[2])
                th = float(rule[3]) if len(rule) > 3 else 1.0
            except (TypeError, ValueError, IndexError):
                continue
            if x1 - x0 < 12:
                continue
            above = [(c, s_) for c, s_ in cs if s_["bottom"] <= y + 1.5
                     and y - s_["bottom"] <= 1.5 * max(float(s_.get("size") or 10), 1.0)]
            if not above:
                continue
            c, s_ = max(above, key=lambda t: t[1]["bottom"])
            lines_x = s_.get("_grid") or grids[0]
            c0, c1 = _col_of(lines_x, x0), _col_of(lines_x, x1)
            if c1 <= c0:
                continue
            out.append({"kind": "rule", "row": c["row"] + c.get("rowspan", 1) - 1,
                        "c0": c0, "c1": c1, "style": "medium" if th >= 1.2 else "thin"})
    return out


def _headings_over_columns(cells) -> None:
    """RUN T9 (3.5 / 4.5): a table heading sits over its column. The body
    cells printed under a heading (same table region, overlapping it on the
    page) decide: when most are right-aligned the heading is right-aligned
    and ENDS on their sheet column edge; when most are left-aligned it is
    left-aligned and STARTS on their column. Only spans change; `_settle`
    still keeps every cell off another's position."""
    import collections
    by_region = {}
    for c in cells:
        if c.get("region") and str(c.get("role") or "").startswith("table"):
            by_region.setdefault((c["page"], c["region"]), []).append(c)
    for cs in by_region.values():
        heads = [c for c in cs if str(c.get("role") or "").startswith("table_header")]
        body = [c for c in cs if c not in heads and c.get("rowspan", 1) == 1]
        for h in heads:
            under = [b for b in body if b["row"] > h["row"]
                     and min(b["x1"], h["x1"]) - max(b["x0"], h["x0"]) > 0]
            if len(under) < 2 and not (
                    # RUN T13 (A8b): a one-record table - its one figure
                    # printed on the heading's own edge says the same
                    len(under) == 1 and (
                        (under[0]["align"] == "right" and abs(under[0]["x1"] - h["x1"]) <= 1.0)
                        or (under[0]["align"] == "left"
                            and abs(under[0]["x0"] - h["x0"]) <= 1.0))):
                continue
            al = collections.Counter(b["align"] for b in under).most_common(1)[0][0]
            if al == "right":
                end = collections.Counter(b["col"] + b.get("colspan", 1)
                                          for b in under if b["align"] == "right"
                                          ).most_common(1)[0][0]
                starts = {(o["row"], o["col"]) for o in cells if o is not h}
                if end > h["col"] and not any((h["row"], k) in starts
                                              for k in range(h["col"] + 1, end)):
                    h["colspan"] = end - h["col"]
                    h["align"] = "right"
            elif al == "left":
                start = collections.Counter(b["col"] for b in under
                                            if b["align"] == "left").most_common(1)[0][0]
                taken = {(o["row"], o["col"]) for o in cells if o is not h}
                if (start != h["col"] and (h["row"], start) not in taken
                        and abs(start - h["col"]) <= 2):
                    end = h["col"] + h.get("colspan", 1)
                    h["col"] = start
                    h["colspan"] = max(1, end - start)
                if start == h["col"]:
                    h["align"] = "left"


def _unify_columns(cells, body) -> None:
    """RUN T9 (3.5): one printed column, one sheet span. In a table region,
    one-line cells printed on one RIGHT edge (right-aligned) share the
    narrowest span ending on their common column; on one LEFT edge
    (left-aligned) the narrowest span starting on theirs. A boxed (banded)
    row gets its spans from the box parts, which differ row by row."""
    tol = 0.5 * body
    anchors = dict(((c["row"], c["col"]), c) for c in cells)
    by_region = {}
    for c in cells:
        if c.get("region") and str(c.get("role") or "").startswith("table")                 and c.get("rowspan", 1) == 1 and c.get("align") in ("left", "right"):
            by_region.setdefault((c["page"], c["region"], c["align"]), []).append(c)
    for (_p, _r, al), cs in by_region.items():
        key = "x1" if al == "right" else "x0"
        cs.sort(key=lambda c: c[key])
        groups, cur = [], []
        for c in cs:
            if cur and c[key] - cur[-1][key] > tol:
                groups.append(cur)
                cur = []
            cur.append(c)
        if cur:
            groups.append(cur)
        for g in groups:
            if len(g) < 2:
                continue
            if al == "right":
                # RUN T21 (P1, E2): the column ends where MOST of its cells end
                # (the rightmost on a tie). One piece pushed right by a full
                # row (a tick box beside its wrapped label) took a lone figure
                # out of its column, under the next heading
                ends = [c["col"] + c.get("colspan", 1) for c in g]
                end = max(ends, key=lambda e: (ends.count(e), e))
                start = max(c["col"] for c in g if c["col"] < end)
            else:
                start = min(c["col"] for c in g)
                end = min(c["col"] + c.get("colspan", 1) for c in g)
                end = max(end, start + 1)
            for c in g:
                # RUN T15 (L1): a packed row may hold another cell where the
                # shared span would go - that cell keeps its own place
                if any((c["row"], k) in anchors and anchors[(c["row"], k)] is not c
                       for k in range(start, end)):
                    continue
                c["col"], c["colspan"] = start, end - start
