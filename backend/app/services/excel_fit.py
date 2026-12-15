"""RUN T7b (stage 1): what a cell needs to be READ in Excel or LibreOffice.

Three rules for the Organized sheets (As Printed and Regular), one module so
the writers and the fidelity check use the same arithmetic:

  * width   - a number or date cell whose columns are narrower than its
              formatted text shows `###` instead of the value. `needed_width`
              is the width (Excel character units) the formatted text needs:
              the text as the number format shows it (thousands separators,
              currency sign, decimals, negative brackets or trailing minus),
              scaled by font size, a little more for bold, plus padding.
              `fit_numbers` widens the NARROWEST columns a short cell spans
              until the span is wide enough - never the whole sheet.
  * print   - landscape when the sheet is wider than it is tall, fitted to
              one page wide, no repeated rows, modest margins.
  * contrast - text on a fill is readable: when the font colour on the fill
              has a contrast ratio under 4.5 (WCAG), it becomes black or white,
              whichever reads better on that fill.

Text cells never show `###`: Excel lets text run into empty cells on its
right or wraps it; `text_overflow` reports a text cell that is cut (it is too
wide, does not wrap, and the cell on its right holds something).
"""
from __future__ import annotations

import datetime as _dt
import re

#: Excel's default column width (characters) when none is set
DEFAULT_WIDTH = 8.43
#: room Excel keeps around a value inside its cell, in characters
PADDING = 2.0
#: bold digits are a little wider than regular ones
BOLD = 1.1
#: WCAG AA contrast for normal text
MIN_CONTRAST = 4.5


# ── the text a number format shows ─────────────────────────────────────────

def _sections(fmt):
    out, cur, q = [], "", False
    for ch in fmt:
        if ch == '"':
            q = not q
        if ch == ";" and not q:
            out.append(cur)
            cur = ""
            continue
        cur += ch
    out.append(cur)
    return out


def _literal(part) -> str:
    """The characters a format section prints around the number: quoted
    text, `\\x` escapes, `_x` (the width of x, as a space) and plain
    literals such as `(`, `)`, `-`, `$`."""
    out, i = "", 0
    while i < len(part):
        ch = part[i]
        if ch == '"':
            j = part.find('"', i + 1)
            j = len(part) if j < 0 else j
            out += part[i + 1:j]
            i = j + 1
            continue
        if ch in "\\_" and i + 1 < len(part):
            out += part[i + 1] if ch == "\\" else " "
            i += 2
            continue
        if ch in "[":
            j = part.find("]", i)
            i = (j + 1) if j >= 0 else len(part)
            continue
        if ch not in "#0?,.%":
            out += ch
        i += 1
    return out


def shown_text(value, number_format=None) -> str:
    """The text Excel shows for `value` under `number_format` (an
    approximation good enough to size a column: every character counted)."""
    if value is None:
        return ""
    if isinstance(value, (_dt.datetime, _dt.date)):
        fmt = (number_format or "mm/dd/yyyy").lower()
        if fmt in ("general", ""):
            fmt = "mm/dd/yyyy"
        # every date part prints at most as many characters as its code,
        # except a month name (mmm / mmmm), counted at 9
        n = len(re.sub(r'"[^"]*"', "", fmt))
        if "mmmm" in fmt:
            n += 5
        return "0" * n
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return str(value)
    fmt = number_format or "General"
    if fmt == "General":
        s = repr(value) if isinstance(value, float) else str(value)
        return s[:11]
    secs = _sections(fmt)
    sec = secs[1] if value < 0 and len(secs) > 1 else secs[0]
    body = re.sub(r'"[^"]*"|\\.|_.|\[[^\]]*\]', "", sec)
    dec = 0
    if "." in body:
        dec = len(re.findall(r"[0#?]", body.split(".", 1)[1]))
    thousands = "," in body.split(".", 1)[0]
    num = abs(value) * (100 if "%" in body else 1)
    digits = f"{num:,.{dec}f}" if thousands else f"{num:.{dec}f}"
    # the literals before the first digit placeholder print before the
    # number, the rest after it (quotes and escapes skipped while looking)
    first = last = None
    i, q = 0, False
    while i < len(sec):
        ch = sec[i]
        if ch == '"':
            q = not q
        elif not q and ch in "\\_" :
            i += 2
            continue
        elif not q and ch in "0#?":
            first = i if first is None else first
            last = i
        i += 1
    pre = _literal(sec[:first]) if first is not None else _literal(sec)
    post = _literal(sec[last + 1:]) if last is not None else ""
    if value < 0 and len(secs) < 2:
        pre = "-" + pre
    return pre + digits + post + ("%" if "%" in body else "")


#: RUN T12 (A7): a fixed-pitch face (Courier New, Consolas) is wider per
#: character than the default font the column unit is measured in
MONO = 1.25
_MONO_NAMES = ("courier", "consolas", "lucida console", "mono")


def font_factor(font) -> float:
    """Width per character of the cell's font against the column unit."""
    name = str(getattr(font, "name", None) or "").lower()
    return MONO if any(m in name for m in _MONO_NAMES) else 1.0


def _indent(c) -> float:
    al = c.alignment
    return float((al.indent if al is not None else 0) or 0)


def needed_width(value, number_format=None, size=11, bold=False, factor=1.0,
                 indent=0) -> float:
    """Excel column width (characters of the default 11 pt font) the cell
    needs to show its value whole (`factor`: the font's width per
    character, `indent`: the cell's indent levels, one character each)."""
    n = len(shown_text(value, number_format))
    if n == 0:
        return 0.0
    return (n * (float(size or 11) / 11.0) * (BOLD if bold else 1.0) * float(factor or 1.0)
            + PADDING + float(indent or 0))


def text_need(text, size=11, bold=False, font=None, indent=0) -> float:
    """RUN T13 (W1): column units a line of TEXT needs - the larger of the
    character count (`needed_width`) and its printed width in the cell's
    font plus the cell's inset. Capitals and wide letters (`PAYER'S/
    BORROWER'S TIN`) print wider than the column unit's average character,
    and were reported to fit while LibreOffice cut them at the next cell."""
    n = needed_width(text, None, size, bold, font_factor(font), indent)
    if not n:
        return n
    pts = text_points(str(text), float(size or 11), bold, font) + 2 * CELL_INSET
    return max(n, points_units(pts) + float(indent or 0))


def is_number_or_date(value) -> bool:
    return (isinstance(value, (int, float, _dt.date, _dt.datetime))
            and not isinstance(value, bool))


# ── the sheet ───────────────────────────────────────────────────────────────

def col_width(ws, col) -> float:
    from openpyxl.utils import get_column_letter
    d = ws.column_dimensions.get(get_column_letter(col))
    if d is None:
        # a saved workbook groups equal neighbouring columns as one entry
        # (min..max), keyed by the first
        d = next((x for x in ws.column_dimensions.values()
                  if x.min is not None and x.max is not None and x.min <= col <= x.max), None)
    if d is None or not d.customWidth or d.width is None:
        return DEFAULT_WIDTH
    return float(d.width)


def _set_width(ws, col, w):
    from openpyxl.utils import get_column_letter
    ws.column_dimensions[get_column_letter(col)].width = round(w, 2)


def _spans(ws):
    """{(row, col): (cols spanned)} for the top-left cell of every merge."""
    out = {}
    for m in ws.merged_cells.ranges:
        out[(m.min_row, m.min_col)] = (m.min_col, m.max_col)
    return out


def number_cells(ws):
    """(cell, first col, last col, needed width) for every number or date
    cell of the sheet (a merged cell spans its merge)."""
    spans = _spans(ws)
    out = []
    for row in ws.iter_rows():
        for c in row:
            if not is_number_or_date(c.value):
                continue
            c0, c1 = spans.get((c.row, c.column), (c.column, c.column))
            f = c.font
            al = c.alignment
            need = needed_width(c.value, c.number_format, (f.sz if f else None) or 11,
                                bool(f and f.b), font_factor(f),
                                (al.indent if al is not None else 0) or 0)
            out.append((c, c0, c1, need))
    return out


def short_numbers(ws) -> list:
    """The fidelity rule: every number / date cell whose spanned width is
    less than it needs - [(coordinate, shown text, needed, spanned)]."""
    out = []
    for c, c0, c1, need in number_cells(ws):
        have = sum(col_width(ws, k) for k in range(c0, c1 + 1))
        if need > have + 1e-6:
            out.append((c.coordinate, shown_text(c.value, c.number_format),
                        round(need, 2), round(have, 2)))
    return out


def fit_numbers(ws) -> int:
    """Widens the narrowest spanned columns of every number / date cell that
    is too narrow until its span is wide enough. Cells spanning ONE column
    first (their column must hold them), then the wider spans. Returns the
    number of columns widened."""
    widened = set()
    cells = sorted(number_cells(ws), key=lambda t: (t[2] - t[1], t[0].row, t[0].column))
    for _c, c0, c1, need in cells:
        widened |= widen(ws, c0, c1, need)
    return len(widened)


def widen(ws, c0, c1, need) -> set:
    """Raises the narrowest of columns c0..c1 (together, step by step) until
    they sum to `need`; returns the columns changed."""
    widened = set()
    cols = list(range(c0, c1 + 1))
    have = sum(col_width(ws, k) for k in cols)
    guard = 0
    while need > have + 1e-6 and guard < 200:
        guard += 1
        ws_ = sorted(cols, key=lambda k: (col_width(ws, k), k))
        low = col_width(ws, ws_[0])
        # raise the narrowest column(s) together to the next width up,
        # or by just what is missing when that is enough
        same = [k for k in ws_ if abs(col_width(ws, k) - low) < 1e-6]
        nxt = next((col_width(ws, k) for k in ws_ if col_width(ws, k) > low + 1e-6), None)
        step = (need - have) / len(same)
        if nxt is not None:
            step = min(step, nxt - low)
        for k in same:
            _set_width(ws, k, col_width(ws, k) + step + 0.005)
            widened.add(k)
        have = sum(col_width(ws, k) for k in cols)
    return widened


def _merged_positions(ws):
    out = set()
    for m in ws.merged_cells.ranges:
        for r in range(m.min_row, m.max_row + 1):
            for k in range(m.min_col, m.max_col + 1):
                out.add((r, k))
    return out


def room(ws, c, c0, c1, merged=None) -> float:
    """RUN T8: the width an UNMERGED text cell can show: its own column and
    the empty, unmerged cells it runs on into (right of a left-aligned
    cell, left of a right-aligned one, both ways when centred), up to the
    first cell holding a value. A merged cell never overflows: its span."""
    have = sum(col_width(ws, k) for k in range(c0, c1 + 1))
    if c1 > c0:
        return have
    merged = _merged_positions(ws) if merged is None else merged
    h = (c.alignment.horizontal if c.alignment is not None else None) or "left"
    if h == "centerContinuous":
        # RUN T20 Phase 3: centre-across-selection - the text is centred over
        # its own cell and the EMPTY cells right of it marked the same way
        k = c0 + 1
        while True:
            got = ws._cells.get((c.row, k))
            if (got is None or (got.value is not None and str(got.value).strip())
                    or (c.row, k) in merged or got.alignment is None
                    or got.alignment.horizontal != "centerContinuous"):
                break
            have += col_width(ws, k)
            k += 1
        return have
    steps = {"right": [-1], "center": [-1, 1], "centerContinuous": [-1, 1]}.get(h, [1])
    extra = []
    last = ws.max_column or 1                 # read once: never create cells here
    for d in steps:
        w, k = 0.0, c0 + d
        while 1 <= k <= last:
            got = ws._cells.get((c.row, k))
            # RUN T15 L8: a cell holding the number 0 is full (`got.value or ""`
            # read it as empty, so a label beside a zero value was cut)
            if (c.row, k) in merged or (got is not None and got.value is not None
                                        and str(got.value).strip()):
                break
            w += col_width(ws, k)
            k += d
        # RUN T15 (L6): the sheet's last column is the table's right edge -
        # text never runs on past it (before, the empty sheet beyond counted
        # as unlimited room, so prose in the last columns spilled off the
        # table); a text needing more is merged over its room and wrapped
        extra.append(w)
    if len(extra) == 2:                       # centred: the narrower side, twice
        return have + 2 * min(extra)
    return have + extra[0]


def text_overflow(ws) -> list:
    """Text cells that are cut: too wide for their span, not wrapped, and
    (RUN T8) running past the empty cells beside them into a cell that holds
    a value - right of a left-aligned cell, left of a right-aligned one (a
    merged cell never overflows). [(coordinate, text)]."""
    spans = _spans(ws)
    merged = _merged_positions(ws)
    out = []
    for row in ws.iter_rows():
        for c in row:
            if not isinstance(c.value, str) or not c.value.strip():
                continue
            if c.alignment is not None and c.alignment.wrap_text:
                continue
            c0, c1 = spans.get((c.row, c.column), (c.column, c.column))
            f = c.font
            longest = max(str(c.value).split("\n"), key=len)
            need = text_need(longest, (f.sz if f else None) or 11, bool(f and f.b), f,
                             _indent(c))
            have = sum(col_width(ws, k) for k in range(c0, c1 + 1))
            if need <= have + 1e-6:
                continue
            # text runs on to the RIGHT when left-aligned, to the LEFT when
            # right-aligned, both ways when centred; a full cell there cuts it
            if need > room(ws, c, c0, c1, merged) + 1e-6:
                out.append((c.coordinate, str(c.value)[:60]))
    return out


# ── print setup ─────────────────────────────────────────────────────────────

def sheet_size_points(ws):
    """(width, height) of the used sheet, in points."""
    w = sum(col_width(ws, k) for k in range(1, (ws.max_column or 1) + 1)) * 7.0 * 0.75
    h = 0.0
    for r in range(1, (ws.max_row or 1) + 1):
        d = ws.row_dimensions.get(r)
        h += float(d.height) if d is not None and d.height else 15.0
    return w, h


#: printable area of a Letter page with the margins below, points (w, h)
PRINTABLE = {"portrait": (554.0, 720.0), "landscape": (734.0, 540.0)}
#: a sheet this much wider than a portrait page prints landscape: in
#: portrait it would be shrunk below ~80%
WIDE = 1.25


def print_setup(ws):
    """Landscape when the sheet is wider than tall (or too wide to print
    portrait without shrinking it below ~80%), one page wide, as many pages
    tall as that scale needs, no repeated rows, modest margins.

    The page count tall is stated: `fitToHeight = 0` ("automatic") is read by
    LibreOffice as ONE page, which shrank a long sheet onto a single page."""
    import math
    from openpyxl.worksheet.page import PageMargins
    w, h = sheet_size_points(ws)
    o = "landscape" if (w > h or w > WIDE * PRINTABLE["portrait"][0]) else "portrait"
    ws.page_setup.orientation = o
    pw, ph = PRINTABLE[o]
    scale = min(1.0, pw / w) if w else 1.0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = max(1, math.ceil(h * scale / ph))
    ws.print_title_rows = None
    ws.print_title_cols = None
    ws.page_margins = PageMargins(left=0.4, right=0.4, top=0.5, bottom=0.5,
                                  header=0.3, footer=0.3)
    keep_merges_on_page(ws, scale, ph)


def keep_merges_on_page(ws, scale, page_h) -> int:
    """RUN T13 (W1): a cell merged down over several rows that would cross a
    printed page break is moved to the next page whole (a manual break
    before its first row): LibreOffice breaks pages between rows, and the
    line of a tall merged cell that lies on the break is cut on both pages.
    The page height is the printable height at the sheet's print scale;
    a merge taller than a page is left alone. Returns the breaks added."""
    from openpyxl.worksheet.pagebreak import Break
    tall = {}
    for m in ws.merged_cells.ranges:
        if m.max_row > m.min_row:
            tall[m.min_row] = max(tall.get(m.min_row, 0), m.max_row)
    if not tall:
        return 0

    def h(r):
        d = ws.row_dimensions[r] if r in ws.row_dimensions else None
        return float((d.height if d is not None else None) or 15.0) * scale
    used, n, r, last = 0.0, 0, 1, ws.max_row or 1
    while r <= last:
        if r in tall:
            block = sum(h(k) for k in range(r, tall[r] + 1))
            if used + block > page_h and used > 0 and block <= page_h:
                ws.row_breaks.append(Break(id=r - 1))
                n += 1
                used = 0.0
        hr = h(r)
        if used + hr > page_h:
            used = 0.0
        used += hr
        r += 1
    if n:
        ws.page_setup.fitToHeight = int(ws.page_setup.fitToHeight or 1) + n
    return n


# ── contrast ────────────────────────────────────────────────────────────────

def _rgb(hexs):
    if not hexs or not isinstance(hexs, str):
        return None
    h = hexs[-6:]
    if not re.fullmatch(r"[0-9A-Fa-f]{6}", h):
        return None
    return tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


def _lum(rgb):
    def ch(v):
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (ch(v) for v in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(fg_hex, bg_hex) -> float:
    a, b = _rgb(fg_hex) or (0, 0, 0), _rgb(bg_hex) or (1, 1, 1)
    la, lb = _lum(a), _lum(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def _fill_hex(cell):
    f = cell.fill
    if f is None or f.fill_type != "solid":
        return None
    c = f.fgColor
    if c is None or c.type != "rgb" or not isinstance(c.rgb, str):
        return None
    return c.rgb[-6:]


def _font_hex(cell):
    f = cell.font
    if f is None or f.color is None or f.color.type != "rgb" or not isinstance(f.color.rgb, str):
        return "000000"
    return f.color.rgb[-6:]


def fix_contrast(ws, printed=()) -> int:
    """Every cell with a value on a fill: a font colour that cannot be read
    on it becomes black or white, whichever has the higher contrast. Returns
    the number of cells changed.

    RUN T22 (D5): `printed` - coordinates whose font colour AND fill are both
    the page's own (the glyphs' printed colour on the fill printed behind
    them). The page shows that pair, so it is kept as printed: a red total on
    a grey band stays red. The repair is for colours the WRITER chose. A
    dict {coordinate: fill hex} keeps the pair only while the cell still
    has that fill (a review mark's fill is the writer's: repaired). The
    sheet's own `_printed_colours` (set by the As Printed writer) is used
    when nothing is given, so a later pass over the workbook keeps them too."""
    from copy import copy
    if not printed:
        printed = getattr(ws, "_printed_colours", None) or ()
    if not isinstance(printed, dict):
        printed = {k: None for k in printed}
    n = 0
    for row in ws.iter_rows():
        for c in row:
            if c.value is None or str(c.value).strip() == "":
                continue
            bg = _fill_hex(c)
            if bg is None:
                continue
            if c.coordinate in printed and (printed[c.coordinate] is None
                                            or str(printed[c.coordinate])[-6:].upper() == bg.upper()):
                continue
            fg = _font_hex(c)
            if contrast(fg, bg) >= MIN_CONTRAST:
                continue
            best = "FFFFFF" if contrast("FFFFFF", bg) > contrast("000000", bg) else "000000"
            f = copy(c.font)
            f.color = best
            c.font = f
            n += 1
    return n


def low_contrast(ws) -> list:
    """[(coordinate, font, fill, ratio)] for every value on a fill whose
    contrast is under MIN_CONTRAST (the check)."""
    out = []
    for row in ws.iter_rows():
        for c in row:
            if c.value is None or str(c.value).strip() == "":
                continue
            bg = _fill_hex(c)
            if bg is None:
                continue
            fg = _font_hex(c)
            r = contrast(fg, bg)
            if r < MIN_CONTRAST:
                out.append((c.coordinate, fg, bg, round(r, 2)))
    return out


#: a cut text cell up to this many times too wide is shrunk to fit; wider,
#: it wraps onto more lines in its own cell
SHRINK_MAX = 2.0
#: RUN T15 (L6): a text of several words is shrunk only while it needs at
#: most this much more than its room (11 pt shown at 10 pt); longer, it wraps
#: inside its merge and its row grows, so prose stays at its own size
WRAP_OVER = 1.1
#: RUN T20 Phase 3: a one-line text up to this many column units is widened
#: for, not wrapped (the cap of a column, in characters)
ONE_LINE_CAP = 100.0


def fit_text(ws) -> int:
    """Every text cell that would be CUT (too wide for its cell, not
    wrapped, its right neighbour holding something or the cell merged):
    shrunk to fit when at most SHRINK_MAX too wide, else wrapped, its row
    given the height of its lines. Returns the number of cells changed."""
    import math
    from copy import copy
    spans = _spans(ws)
    merged = _merged_positions(ws)
    n = 0
    for coord, _t in text_overflow(ws):
        c = ws[coord]
        c0, c1 = spans.get((c.row, c.column), (c.column, c.column))
        f = c.font
        size = (f.sz if f else None) or 11
        longest = max(str(c.value).split("\n"), key=len)
        fac = font_factor(f)
        need = text_need(longest, size, bool(f and f.b), f, _indent(c))
        have = room(ws, c, c0, c1, merged)
        # RUN T20 P3 (resumed, I14): the cap is per COLUMN - a one-line text
        # merged over n columns may take n x ONE_LINE_CAP (`widen` raises the
        # narrowest columns first, so no column passes the cap)
        if "\n" not in str(c.value) and need <= ONE_LINE_CAP * (c1 - c0 + 1):
            # RUN T20 Phase 3 (rule 3): a text the page prints on ONE line
            # stays one line at its own size - its columns are widened by
            # what its room lacks (never wrapped, never shrunk); only a text
            # wider than ONE_LINE_CAP wraps or shrinks as before
            own = sum(col_width(ws, k) for k in range(c0, c1 + 1))
            widen(ws, c0, c1, own + (need - have))
            n += 1
            continue
        if "\n" not in str(c.value) and c1 == c0 and (c.row, c.column) not in merged and (
                (c.alignment.horizontal if c.alignment is not None else None) or "left") in ("left", "general"):
            # RUN T20 P3 (resumed, I14): a one-line text longer than one
            # column's cap runs on into the EMPTY cells right of it up to the
            # table's last column (T15 L6 edge kept); when that run, each
            # column capped at ONE_LINE_CAP, can hold it, the run is widened
            # - never merged and wrapped onto lines the page does not print
            last, k = ws.max_column or 1, c0 + 1
            while k <= last and (c.row, k) not in merged:
                got = ws._cells.get((c.row, k))
                if got is not None and got.value is not None and str(got.value).strip():
                    break
                k += 1
            if k - 1 > c0 and need <= ONE_LINE_CAP * (k - c0):
                widen(ws, c0, k - 1, need)
                n += 1
                continue
        al = copy(c.alignment)
        words = str(c.value).split()
        word_fits = len(words) > 1 and max(
            text_need(x, size, bool(f and f.b), f) for x in words) <= have
        # wrapping breaks a word that does not fit its cell into letters:
        # such a cell is shrunk, however much
        # RUN T9: never shrunk below 8 pt (the cell's size / 8 is the most
        # it may shrink)
        limit = min(SHRINK_MAX, size / 8.0)
        if len(words) == 1 and need > limit * have:
            # one token (an account number, a code) shrunk that far cannot
            # be read: its columns are widened like a number's
            widen(ws, c0, c1, need)
            n += 1
            continue
        if c1 == c0 and (need <= limit * have or word_fits) and (
                (c.alignment.horizontal if c.alignment is not None else None) or "left") == "left":
            # RUN T12 (A5/A7): shrink and wrap work inside the CELL, not the
            # empty cells it runs on into - an unmerged cell is first merged
            # over that room, or `City or town, ...` wraps in its one narrow
            # column as `City / or` and a shrunk heading turns tiny. Only a
            # LEFT-aligned cell: it stays the merge's first cell, so review
            # marks placed on it later still land on the value
            c0, c1, c = _merge_room(ws, c, merged, need if need <= limit * have else None)
            have = sum(col_width(ws, k) for k in range(c0, c1 + 1))
        stack = "\n" not in str(c.value) and math.ceil(need / max(have, 1.0)) >= len(words)
        if need <= limit * have and (need <= WRAP_OVER * have or not word_fits or stack):
            al.shrink_to_fit = True
        elif not word_fits:
            widen(ws, c0, c1, need / limit)
            al.shrink_to_fit = True
        elif "\n" not in str(c.value) and math.ceil(need / max(have, 1.0)) >= len(words):
            # RUN T14 (V2): a text printed on ONE line that would wrap one
            # word per line (`TOTAL` / `DEBITS`) is not wrapped but a stack
            # of words: its columns are widened like a one-token cell's
            widen(ws, c0, c1, need)
        else:
            al.wrap_text = True
            lines = sum(max(1, math.ceil(needed_width(part, None, size, factor=fac) / max(have, 1.0)))
                        for part in str(c.value).split("\n"))
            d = ws.row_dimensions[c.row]
            d.height = max(float(d.height or 15.0), round(lines * size * 1.35, 1))
        c.alignment = al
        n += 1
    return n


def _merge_room(ws, c, merged, need=None):
    """Merges an unmerged LEFT-aligned text cell over the empty, unmerged
    cells right of it (the room `room` counts for it) - only as many as it
    needs (`need`, column units), so a right-aligned neighbour further on
    keeps the room it runs back into. Returns (first col, last col, the
    merge's first cell - the cell itself)."""
    last = ws.max_column or 1
    k = c.column + 1
    have = col_width(ws, c.column)
    while k <= last and (need is None or have < need):
        got = ws._cells.get((c.row, k))
        if (c.row, k) in merged or (got is not None and got.value is not None
                                    and str(got.value).strip()):   # 0 is a value
            break
        have += col_width(ws, k)
        k += 1
    c0, c1 = c.column, k - 1
    if c1 > c0:
        ws.merge_cells(start_row=c.row, start_column=c0, end_row=c.row, end_column=c1)
        for x in range(c0, c1 + 1):
            merged.add((c.row, x))
    return c0, c1, c


# RUN T13 (W1): row heights from the wrapped line count. A wrapped cell (or
# a cell whose font is taller than its row) is cut at the bottom when its
# rows are lower than its lines need - LibreOffice and Excel clip a cell's
# text to the cell. The line count is the greedy word wrap of the cell's text
# in the cell's width, measured with the Helvetica/Arial character widths
# (the sheet fonts are Arial or metric twins of it; a fixed-pitch font is
# measured at its own 0.6 em), and a word wider than the cell breaks into
# letters, as both programs do.
_HELV = {}
for _ch, _w in zip(
        " !\"#$%&'()*+,-./0123456789:;<=>?@ABCDEFGHIJKLMNOPQRSTUVWXYZ[\\]^_`"
        "abcdefghijklmnopqrstuvwxyz{|}~",
        (278, 278, 355, 556, 556, 889, 667, 191, 333, 333, 389, 584, 278, 333, 278, 278,
         556, 556, 556, 556, 556, 556, 556, 556, 556, 556, 278, 278, 584, 584, 584, 556,
         1015, 667, 667, 722, 722, 667, 611, 778, 722, 278, 500, 667, 556, 833, 722, 778,
         667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611, 278, 278, 278, 469, 556,
         333, 556, 556, 500, 556, 556, 278, 556, 556, 222, 222, 500, 222, 833, 556, 556,
         556, 556, 333, 500, 278, 556, 500, 722, 500, 500, 500, 334, 260, 334, 584)):
    _HELV[_ch] = _w
#: points a column of one width unit is wide (7 px per unit at 96 dpi); a
#: column is `units * 7 + 5` px wide (`span_points`)
POINTS_PER_UNIT = 7.0 * 0.75


def span_points(units) -> float:
    """Printed width (points) of columns `units` wide together."""
    return (float(units) * 7.0 + 5.0) * 0.75


def points_units(pts) -> float:
    """Column units whose printed width is `pts` points."""
    return max(0.0, (float(pts) / 0.75 - 5.0) / 7.0)
#: room LibreOffice keeps between a cell's edge and its text, points per side
CELL_INSET = 2.5
#: line height against the font size (Arial ascent + descent + leading)
LINE_EM = 1.17
#: points kept above and below a cell's lines
ROW_PAD = 2.0
#: bold Helvetica against regular, on average
BOLD_EM = 1.07


def text_points(s, size=11, bold=False, font=None) -> float:
    """Printed width of `s` in points in the cell's font."""
    if factor_is_mono(font):
        return len(s) * 0.6 * size
    w = sum(_HELV.get(ch, 556) for ch in s) / 1000.0 * size
    return w * (BOLD_EM if bold else 1.0)


def factor_is_mono(font) -> bool:
    return font_factor(font) == MONO


def wrapped_lines(text, width_pt, size=11, bold=False, font=None) -> int:
    """Lines `text` takes when wrapped at `width_pt` (points)."""
    width_pt = max(width_pt, size)
    n = 0
    for part in str(text).split("\n"):
        line = 0.0
        n += 1
        space = text_points(" ", size, bold, font)
        for word in part.split():
            w = text_points(word, size, bold, font)
            if line and line + space + w <= width_pt:
                line += space + w
                continue
            if line:
                n += 1
                line = 0.0
            while w > width_pt:                     # a word wider than the cell
                n += 1
                w -= width_pt
            line = w
    return max(n, 1)


def fit_heights(ws) -> int:
    """Raises the rows of every cell whose text is taller than its rows: a
    wrapped cell by its wrapped line count in its (merged) width, any other
    text cell by one line of its font. The rows of a merge share the extra
    height. Never lowers a row. A wrapped cell narrower than its longest
    word is first widened to it (no word breaks into letters). Returns the
    number of cells that grew."""
    spans = {}
    for rng in ws.merged_cells.ranges:
        spans[(rng.min_row, rng.min_col)] = (rng.max_row, rng.max_col)
    n = 0
    for row in ws.iter_rows():
        for c in row:
            v = c.value
            if v is None or not isinstance(v, str) or not v.strip():
                continue
            al = c.alignment
            if al is not None and al.shrink_to_fit:
                continue
            r1, c1 = spans.get((c.row, c.column), (c.row, c.column))
            if al is not None and al.wrap_text:
                # a word wider than its cell wraps into letters (`Gros s
                # Sale s`): the cell's columns are widened to its longest word
                f = c.font
                longest = max(v.split(), key=lambda t: text_points(
                    t, float((f.sz if f else None) or 11), bool(f and f.b), f))
                need = text_need(longest, (f.sz if f else None) or 11, bool(f and f.b), f,
                                 _indent(c))
                if need > sum(col_width(ws, k) for k in range(c.column, c1 + 1)) + 1e-6:
                    widen(ws, c.column, c1, need)
            f = c.font
            size = float((f.sz if f else None) or 11)
            bold = bool(f and f.b)
            if al is not None and al.wrap_text:
                width = span_points(sum(col_width(ws, k) for k in range(c.column, c1 + 1)))
                width -= 2 * CELL_INSET + _indent(c) * POINTS_PER_UNIT
                lines = wrapped_lines(v, width, size, bold, f)
            else:
                lines = v.count("\n") + 1 if "\n" in v else 1
            need = lines * LINE_EM * size + ROW_PAD
            rows = range(c.row, r1 + 1)
            have = sum(float((ws.row_dimensions[r].height if r in ws.row_dimensions else None)
                             or 15.0) for r in rows)
            if have + 0.5 >= need:
                continue
            extra = need - have
            for r in rows:
                d = ws.row_dimensions[r]
                h = float(d.height or 15.0)
                d.height = round(h + extra * h / have, 1)
            n += 1
    return n


#: RUN T20 Phase 3 (rule 4): the narrowest and widest width a column is given
MIN_WIDTH, MAX_WIDTH = 8.0, 100.0


def width_every_column(ws) -> int:
    """Every used column that has NO width gets one: its longest unmerged,
    unwrapped content (text as `text_need`, a number or date as Excel shows
    it), at least MIN_WIDTH, at most MAX_WIDTH. A column that has a width
    keeps it. Returns the number of columns set."""
    from openpyxl.utils import column_index_from_string, get_column_letter
    covered = _merged_positions(ws)
    have = set()
    for k, d in ws.column_dimensions.items():
        if d.width:
            lo = d.min or column_index_from_string(k)
            have.update(range(lo, (d.max or lo) + 1))
    need = {}
    for row in ws.iter_rows():
        for c in row:
            v = c.value
            if v is None or str(v).strip() == "" or c.column in have:
                continue
            need.setdefault(c.column, 0.0)
            if (c.row, c.column) in covered or (c.alignment is not None and c.alignment.wrap_text):
                continue
            f = c.font
            size = (f.sz if f else None) or 11
            if isinstance(v, str):
                n = text_need(max(v.split("\n"), key=len), size, bool(f and f.b), f, _indent(c))
            else:
                n = needed_width(v, c.number_format, size, bool(f and f.b), font_factor(f), _indent(c))
            need[c.column] = max(need[c.column], n)
    for col, n in need.items():
        ws.column_dimensions[get_column_letter(col)].width = round(
            max(MIN_WIDTH, min(MAX_WIDTH, n)), 2)
    return len(need)


def text_cut(ws) -> list:
    """The check: text cells still cut after `fit_text` (neither shrunk to
    fit nor wrapped)."""
    return [(k, t) for k, t in text_overflow(ws)
            if not (ws[k].alignment is not None and ws[k].alignment.shrink_to_fit)]


def finish(ws, printed_colours=()):
    """The rules, in the order they depend on each other: widths first (the
    print orientation reads them), cut text, then print, then contrast.
    `printed_colours`: see `fix_contrast(printed=...)` (RUN T22 D5)."""
    fit_numbers(ws)
    # RUN T12: a second pass - merging a left cell over its room (A5) can
    # take the room a right-aligned neighbour ran back into
    for _ in range(2):
        if not fit_text(ws):
            break
    # RUN T13 (W1): rows tall enough for their lines, after the widths and
    # the wraps they decide
    fit_heights(ws)
    print_setup(ws)
    fix_contrast(ws, printed_colours)
