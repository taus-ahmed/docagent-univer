"""Organized layout writer (Run R, Part 2, v1) - docs/ORGANIZED_LAYOUT_SPEC.md.

Writes `engine/organized_layout.layout()` onto a worksheet: each cell at the
row and column the page puts it, with the page's bold / italic / size,
headers centred, money and dates typed, no fills. OFF by default: reached
only through `GET /api/jobs/{id}/export?layout=organized` and
tools/organized_export.py; the default export never calls it.
"""
from __future__ import annotations

import datetime as _dt

import re

import app.services.paths  # noqa: F401  (engine on sys.path)


def write_layout(ws, lay, filename=None, start_row=1, written=None):
    """Writes every page of `lay` from `start_row` (1-based); one blank row
    between pages. Returns the next free row. `written`, when given, gets one
    (page index, layout cell, sheet cell) per cell written.

    RUN T7: `lay` (the structure engine's layout) goes through the LayoutDoc
    (engine/layout_doc.py) and the Regular renderer below reads only that."""
    import layout_doc as LD
    return render_regular(ws, LD.from_structure(lay), filename, start_row, written)


def _continues_rows(prev_row, cells) -> bool:
    """The first row of `cells` continues `prev_row` (the last row of the
    page before): both are record rows of at least three cells, neither
    bold, sharing at least two of their columns including the first one."""
    if not cells or not prev_row:
        return False
    first = min(c["row"] for c in cells)
    row = [c for c in cells if c["row"] == first]
    bold_a = {(c["col"], str(c.get("value"))) for c in prev_row if c.get("bold")}
    bold_b = {(c["col"], str(c.get("value"))) for c in row if c.get("bold")}
    # RUN T10 (5.3): a group heading printed at the foot of a page (only
    # its bold key cells) whose group carries on at the top of the next
    # page (the first row starts with the same key): one table, no blank row
    if bold_a and len(bold_a) == len(prev_row) and bold_a <= bold_b and len(row) > len(bold_b):
        return True
    if len(row) < 3 or len(prev_row) < 3:
        return False
    if bold_a or bold_b:
        # RUN T10 (5.3): bold cells are allowed only as a group KEY carried on
        # every record (the same bold columns in both rows, each row holding
        # plain cells too); a bold heading or total row is never a continuation
        if {k for k, _v in bold_a} != {k for k, _v in bold_b}                 or len(bold_a) == len(prev_row) or len(bold_b) == len(row):
            return False
    a, b = {c["col"] for c in prev_row}, {c["col"] for c in row}
    return min(a) == min(b) and len(a & b) >= 2


def _heading_align(c, cells):
    """RUN T9 (4.5): a heading is aligned like the data under it - a text
    cell with at least two figures directly below it in its column (the
    next rows, before any text) is right-aligned; with text below it keeps
    its own alignment. Computed per block; nothing moves."""
    v = c.get("value")
    if not isinstance(v, str) or not v.strip() or any(ch.isdigit() for ch in v):
        return None
    # RUN T14 (AUD): the figures must be DIRECTLY below - the next row, or
    # after one row left wholly blank; a row printing something else in
    # another column ends the search (a label of the list below, `Water`
    # over a blank row and the next section's amounts, is no heading)
    by_row = {}
    for o in cells:
        if o["row"] > c["row"]:
            by_row.setdefault(o["row"], []).append(o)
    figs, r, blank = 0, c["row"] + 1, 0
    while figs < 6 and r <= max(by_row, default=c["row"]):
        row = by_row.get(r, [])
        o = next((x for x in row if x["col"] == c["col"]), None)
        if o is None:
            if row or blank or figs:
                break
            blank += 1
        elif isinstance(o.get("value"), (int, float)) and not isinstance(o.get("value"), bool):
            figs += 1
        else:
            break
        r += 1
    return "right" if figs >= 2 else None


def regular_table_borders() -> bool:
    """REGULAR_TABLE_BORDERS (RUN T12 A10, default off)."""
    try:
        import llm_contract as C
        return bool(C.setting("REGULAR_TABLE_BORDERS", False))
    except Exception:
        return False


def _table_borders(ws, cells, r0) -> None:
    """RUN T12 (A10): with REGULAR_TABLE_BORDERS on, every detected table
    (cells of one table region) gets a thin border on each cell of its
    range, its heading row (header cells) a medium bottom line; every
    label/value pair outside a table (a label and the values right of it on
    its row) a thin box. Borders only - no value, position or size moves."""
    from openpyxl.styles import Border, Side
    thin, medium = Side(style="thin"), Side(style="medium")
    regions = {}
    for c in cells:
        if c.get("_rk") == "table" and c.get("_rid") is not None:
            regions.setdefault(c["_rid"], []).append(c)
    in_table = set()
    for cs in regions.values():
        r_lo, r_hi = min(c["row"] for c in cs), max(c["row"] + c.get("rowspan", 1) - 1 for c in cs)
        c_lo, c_hi = min(c["col"] for c in cs), max(c["col"] + c.get("colspan", 1) - 1 for c in cs)
        heads = {c["row"] for c in cs if c.get("kind") == "header"}
        head_row = max(heads) if heads and min(heads) == r_lo else None
        for r in range(r_lo, r_hi + 1):
            for k in range(c_lo, c_hi + 1):
                in_table.add((r, k))
                ws.cell(row=r0 + r, column=k + 1).border = Border(
                    left=thin, right=thin, top=thin,
                    bottom=medium if r == head_row else thin)
    by_row = {}
    for c in cells:
        if (c["row"], c["col"]) not in in_table:
            by_row.setdefault(c["row"], []).append(c)
    for r, cs in by_row.items():
        cs.sort(key=lambda c: c["col"])
        for i, c in enumerate(cs):
            if c.get("kind") != "label":
                continue
            vals = []
            for o in cs[i + 1:]:
                if o.get("kind") != "value":
                    break
                vals.append(o)
            if not vals:
                continue
            k0, k1 = c["col"], max(o["col"] + o.get("colspan", 1) - 1 for o in vals)
            for k in range(k0, k1 + 1):
                ws.cell(row=r0 + r, column=k + 1).border = Border(
                    top=thin, bottom=thin, left=thin if k == k0 else None,
                    right=thin if k == k1 else None)


#: RUN T16: the fill of a table's heading row (no review mark uses it)
HEADING_FILL = "FFE8ECF4"


def _figure(v):
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _total_rows(cells) -> set:
    """RUN T20 P2 (rule 5): rows that are a subtotal or total, recognised by
    POSITION and ARITHMETIC, never by words (T16 matched a label word list):
    a row SEGMENT (a label and the figures after it, up to the next label:
    two tables printed side by side are two segments) is a total when every
    one of its figures equals the sum of the run of figures directly above it
    in its own column - or in the nearest figure column left of it (the inner
    level a total sums) - over at least two rows, or the sum of the column's
    earlier totals (a grand total). A run starts after the column's last
    total, or where a row without a figure in that column interrupts it. A
    segment with any figure that is not such a sum is no total (a quantity 2
    under 1 and 1 sits beside a price that sums nothing). When totals are more
    than a third of the figure segments, nothing is marked (a running column).
    Returns the (row, col) of each total's label and figures."""
    rows = {}
    for c in cells:
        rows.setdefault(c["row"], []).append(c)
    run, last, done = {}, {}, {}        # col -> values of the run, its last row, totals
    out, n_seg, n_hit, fig_rows = set(), 0, 0, set()

    def is_label(c):
        return isinstance(c.get("value"), str) and any(ch.isalpha() for ch in c["value"])
    for r in sorted(rows):
        segs, cur = [], []
        for c in sorted(rows[r], key=lambda c: c["col"]):
            if is_label(c) and cur:
                segs.append(cur)
                cur = []
            cur.append(c)
        if cur:
            segs.append(cur)
        for seg in segs:
            figs = [(c["col"], _figure(c.get("value"))) for c in seg
                    if _figure(c.get("value")) is not None and c.get("role") != "header"]
            if not figs:
                continue
            n_seg += 1
            fig_rows.add(r)

            def above(k):
                return run.get(k, []) if last.get(k) == r - 1 else []
            ok, used = True, set()
            for k, v in figs:
                inner = max((j for j in last if j < k and last[j] == r - 1), default=None)
                hit_src = None
                for src in (k, inner):
                    a = above(src) if src is not None else []
                    if len(a) >= 2 and sum(1 for x in a if x) >= 2 and v != 0 \
                            and abs(sum(a) - v) < 0.005:
                        hit_src = src
                        break
                if hit_src is None and len(done.get(k, [])) >= 2 and v != 0 \
                        and abs(sum(done[k]) - v) < 0.005:
                    hit_src = k
                if hit_src is None:
                    ok = False
                    break
                used.add(hit_src)
            if ok:
                n_hit += 1
                out.update((r, c["col"]) for c in seg)
                for k, v in figs:
                    done.setdefault(k, []).append(v)
                    run[k], last[k] = [], r
                for k in used:
                    run[k], last[k] = [], r
            else:
                for k, v in figs:
                    run[k] = above(k) + [v]
                    last[k] = r
    if len(fig_rows) < 4 or 3 * n_hit > n_seg:
        return set()
    return out


def render_regular(ws, ldoc, filename=None, start_row=1, written=None):
    """The Regular renderer: each block (one page) from its first free row,
    one blank row between blocks, every cell as laid out."""
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from copy import copy
    r0 = start_row
    left_for_indent = []
    max_col = 0
    blocks = ldoc["sheets"][0]["blocks"] if ldoc.get("sheets") else []
    prev_last = None
    printed = {}
    import checkboxes
    import organized_layout as _OL
    notes = ldoc.setdefault("notes", [])
    for pi, cells in enumerate(b["cells"] for b in blocks):
        last = 0
        cells = checkboxes.tidy_cells(cells, notes)      # RUN T16
        totals = _total_rows(cells)
        # RUN T9 (4.4): a page whose first row carries on the previous page's
        # last table row follows it with NO blank row (one table, one block)
        if prev_last is not None and _continues_rows(prev_last, cells):
            r0 -= 1
        for c in cells:
            cell = ws.cell(row=r0 + c["row"], column=c["col"] + 1, value=c["value"])
            if written is not None:
                written.append((pi, c, cell))
            if c.get("printed_chars"):
                printed[(cell.row, cell.column)] = c["printed_chars"]
            if isinstance(c["value"], str) and (c.get("as_text") or c["value"][:1] in ("=", "+", "-", "@")):
                # Run T1, 3e: printed text beginning = + - @ is TEXT, never a
                # formula (stored as a string, with Excel's quote prefix)
                cell.data_type = "s"
                cell.quotePrefix = True
            heading = c.get("role") == "header" and c.get("_rk") == "table"
            if heading:             # RUN T16: every table's headings look alike
                cell.fill = PatternFill(fill_type="solid", fgColor=HEADING_FILL)
            # RUN T20 P4: bold, size and colour follow the page's font flags
            # where the reading knows them (`page_bold`, `pt`, `font_color`);
            # a heading keeps its fill and a total its top border as the
            # distinct style. Cells made without words keep the old rule.
            if "page_bold" in c:
                bold = bool(c["page_bold"])
            else:
                bold = bool(c.get("bold") or heading or (c["row"], c["col"]) in totals)
            cell.font = Font(name="Arial", bold=bold,
                             italic=bool(c.get("italic")),
                             underline="single" if c.get("underline") else None,
                             size=_OL.font_pt(c), color=c.get("font_color"))
            if (c["row"], c["col"]) in totals and _figure(c.get("value")) is not None \
                    and not c.get("border_bottom"):
                # RUN T20 P2 (rule 5): a total's figure carries a top border
                cell.border = Border(top=Side(style="thin"))
            if c.get("border_bottom"):
                cell.border = Border(bottom=Side(style=c["border_bottom"]))
            if c.get("number_format"):
                cell.number_format = c["number_format"]
            al = c.get("align") or _heading_align(c, cells)   # printed alignment first
            if not al and isinstance(c.get("value"), (_dt.date, _dt.datetime)):
                # RUN T13 (R6): a date with no printed alignment is written
                # LEFT - Excel right-aligns a date it is not told about, flush
                # against the text of the next column (`2024-02-02Valid
                # Through:`); a date column printed right carries "right"
                al = "left"
            if c.get("indent"):
                # RUN T23 R4 (D1): a deeper label kept in its level's column
                # (`structure_engine._indent_fold`) shows its printed step
                cell.alignment = Alignment(horizontal=al or "left", indent=c["indent"])
                if not al:
                    left_for_indent.append(cell)
            elif al:
                cell.alignment = Alignment(horizontal=al)
            last = max(last, c["row"])
            max_col = max(max_col, c["col"] + c.get("colspan", 1))
            if c.get("colspan", 1) > 1:
                # RUN T15 L10: a heading over several columns (a panel title
                # over its labels and their values) is one merged cell
                ws.merge_cells(start_row=r0 + c["row"], start_column=c["col"] + 1,
                               end_row=r0 + c["row"], end_column=c["col"] + c["colspan"])
        # RUN T8 (INCLUDE_PARAGRAPHS): a paragraph is one merged, wrapped
        # cell across the block's columns
        width = max([c["col"] + 1 for c in cells] + [4])
        for c in cells:
            if c.get("paragraph"):
                r = r0 + c["row"]
                ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=width)
                ws.cell(row=r, column=1).alignment = Alignment(wrap_text=True, vertical="top")
                ws.row_dimensions[r].height = round(15.0 * max(1, len(str(c["value"])) // (
                    width * 12) + 1), 1)
        if regular_table_borders():
            _table_borders(ws, cells, r0)
        prev_last = [c for c in cells if c["row"] == last]
        r0 += last + 2
    # RUN T9 (4.5): the file name is NOT written next to the page's data
    # (`09/30/2026 statement.pdf`); the sheet tab carries the name
    _ = filename
    # RUN T20 Phase 3: alignment and indent per column of each block (before
    # the touching rule: its one-level gap is a separation, not an offset)
    from app.services import excel_align
    excel_align.normalise(ws, as_printed=False)
    # RUN T23 R4: "left" was written only to carry an indent; an indent the
    # column rule reset to 0 (no other cell shares it) leaves no alignment
    for cell in left_for_indent:
        a = cell.alignment
        if a is not None and a.horizontal == "left" and not a.indent:
            a = copy(a)
            a.horizontal = None
            cell.alignment = a
    _separate_touching(ws)
    _fit(ws, printed)
    # RUN T7b: no number or date shows ###, print setup, readable text on fills
    from app.services import excel_fit
    excel_fit.finish(ws)
    return r0


def _edge(c):
    """Which edge of its cell `c` shows its text against: 'right' (right-
    aligned, or a number / date Excel right-aligns by itself), 'left' (left-
    aligned, or text with no alignment) or None (centred, wrapped across,
    or already indented away from the edge)."""
    v = c.value
    if v is None or (isinstance(v, str) and not v.strip()):
        return None
    al = c.alignment
    h = (al.horizontal if al is not None else None) or "general"
    if al is not None and al.indent:
        return None
    if h == "general":
        num = isinstance(v, (int, float, _dt.date, _dt.datetime)) and not isinstance(v, bool)
        h = "right" if num and c.data_type != "s" else "left"
    return h if h in ("left", "right") else None


def _separate_touching(ws):
    """RUN T14 (N1): two neighbouring cells on one row where the left one
    shows its text against its right edge and the right one against its
    left edge read as one (`180$5,760`, `0 01/01/17`): on the page they are
    separate items with a gap between them (each cell is its own printed
    item), on the sheet only the cell border is between them. The LEFT
    (right-aligned) cell gets one indent level from its right edge (RUN T20
    Phase 3; before, the right cell was indented) - a small gap, nothing
    moves, no value changes. Merged cells are left alone."""
    from copy import copy
    from openpyxl.styles import Alignment
    import as_printed as _AP
    merged = set()
    for rng in ws.merged_cells.ranges:
        for r in range(rng.min_row, rng.max_row + 1):
            for k in range(rng.min_col, rng.max_col + 1):
                merged.add((r, k))
    occupied = sorted({c.row for row in ws.iter_rows() for c in row
                       if c.value is not None and str(c.value).strip()})
    blk, b_, prev = {}, 0, None
    for r in occupied:
        if prev is not None and r > prev + 1:
            b_ += 1
        blk[r], prev = b_, r

    def key(cell):
        return (blk.get(cell.row), cell.column)
    right, need = [], set()
    for row in ws.iter_rows():
        for a in row:
            if (a.row, a.column) in merged or _edge(a) != "right":
                continue
            right.append(a)
            b = ws._cells.get((a.row, a.column + 1))     # never creates a cell
            if b is None or (b.row, b.column) in merged or _edge(b) != "left":
                continue
            # RUN T20 Phase 3: the gap goes to the RIGHT-aligned cell (an
            # indent from its right edge), so a column of labels keeps indent
            # 0 at its shallowest level (rule 2, I13)
            if _AP.FIGURE_GAP_PER_COLUMN:
                need.add(key(a))
                continue
            al = copy(a.alignment) if a.alignment is not None else Alignment()
            al.horizontal, al.indent = "right", 1
            a.alignment = al
    # RUN T22 (D4): one decision per block-column (a run of occupied rows,
    # one column): every right-edge cell of a column that needs the gap gets
    # it, so a printed column of figures keeps one right edge (checker I30)
    for a in right:
        if key(a) in need:
            al = copy(a.alignment) if a.alignment is not None else Alignment()
            al.horizontal, al.indent = "right", 1
            a.alignment = al


#: RUN T15 L8: the widest an Organized column gets, in characters; text that
#: needs more wraps inside its cell or merge (row height follows)
MAX_COLUMN_CHARS = 40


def _fit(ws, printed=None):
    """Column widths for the Regular sheet. RUN T11 R1: a column is sized by
    the cells that must FIT in it - numbers, dates, text whose right-hand
    neighbour holds something, centred or right-aligned text. A left-aligned
    text cell with empty cells to its right runs on into them (Excel and
    LibreOffice both show it so), so it widens its own column only by what
    those empty cells, up to the next full cell or the sheet's last used
    column, cannot hold. Before, one long label on page 1 widened its column
    for every page below it: boxes printed side by side on page 2 ended up
    far apart."""
    from copy import copy
    from openpyxl.styles import Alignment
    from openpyxl.utils import get_column_letter
    last_col = ws.max_column or 1
    full = {}
    for row in ws.iter_rows():
        for c in row:
            if c.value is not None and str(c.value).strip():
                full.setdefault(c.row, set()).add(c.column)
    merged = set()
    for rng in ws.merged_cells.ranges:
        for r in range(rng.min_row, rng.max_row + 1):
            for k in range(rng.min_col, rng.max_col + 1):
                merged.add((r, k))

    def need(c, fit=True):
        from app.services import excel_fit as _xf0
        # RUN T15 L8: a date is as wide as its own format shows it
        n = len(_xf0.shown_text(c.value, c.number_format)) if hasattr(c.value, "strftime") \
            else len(f"{c.value:,.2f}") if isinstance(c.value, float) else len(str(c.value))
        size = (c.font.sz or 11) if c.font else 11
        ind = float((c.alignment.indent if c.alignment is not None else 0) or 0)
        if fit and isinstance(c.value, str):
            # RUN T14 (AUD D-e): text is measured as excel_fit measures it
            # when it decides a cell is cut (printed width: capitals and
            # digits are wider than the average character) - sized by the
            # character count, `CARD 4412 GROCER MARKET` was then judged
            # too wide for its own column and shrunk to a smaller font
            from app.services import excel_fit as _xf
            longest = max(c.value.split(chr(10)), key=len)
            return max(n * size / 11 + 2 + ind, _xf.text_need(
                longest, size, bool(c.font and c.font.b), c.font, ind))
        return n * size / 11 + 2 + ind

    def runs_on(c):
        if not isinstance(c.value, str) or (c.row, c.column) in merged:
            return False
        al = c.alignment
        if al is not None and (al.wrap_text or (al.horizontal or "left") not in ("left", "general")):
            return False
        nxt = c.column + 1
        return nxt <= last_col and nxt not in full.get(c.row, ()) and (c.row, nxt) not in merged

    widths, later = {}, []
    for row in ws.iter_rows():
        for c in row:
            if c.value is None or (isinstance(c.value, str) and not c.value.strip()):
                continue
            if runs_on(c):
                later.append(c)
                continue
            n = need(c)
            pc = (printed or {}).get((c.row, c.column))
            if pc and isinstance(c.value, str) and (c.row, c.column) not in merged                     and len(c.value) > pc and not (c.alignment is not None and c.alignment.wrap_text):
                # RUN T14 (D1): text the page prints wrapped over several
                # lines, with a full cell right of it, wraps as printed: its
                # column is sized to its longest printed line, not to the
                # whole joined text (rows grow in excel_fit.fit_heights)
                al = copy(c.alignment) if c.alignment is not None else Alignment()
                al.wrap_text, al.vertical = True, al.vertical or "top"
                c.alignment = al
                size = (c.font.sz or 11) if c.font else 11
                n = pc * size / 11 + 2 + float(al.indent or 0)
            widths[c.column] = max(widths.get(c.column, 0), n)

    def width(k):
        # RUN T15 L8: a column is as wide as its content, at most
        # MAX_COLUMN_CHARS; longer text wraps (excel_fit.finish)
        return max(8, min(MAX_COLUMN_CHARS, widths.get(k, 8)))
    for c in later:
        k, room = c.column + 1, 0.0
        while k <= last_col and k not in full.get(c.row, ()) and (c.row, k) not in merged:
            room += width(k)
            k += 1
        short = need(c, fit=False) - room     # runs on: counted as before
        if short > width(c.column):
            widths[c.column] = short
    for col in sorted(widths):
        ws.column_dimensions[get_column_letter(col)].width = width(col)


def organized_workbook(sources):
    """sources: [(display name, pdf path or None)]. One sheet per document
    the layout can read; the rest are listed on a 'Not organized' sheet with
    the reason (a scan, a missing file), never silently dropped."""
    return organized_result(sources)[0]


# Why a document was not laid out, as a code the UI can name in words.
SOURCE_MISSING, NO_TEXT_LAYER, UNREADABLE = "source_missing", "no_text_layer", "unreadable"


def organized_result(sources):
    """`organized_workbook`, plus what the route needs to answer honestly:
    (workbook, documents laid out, [(name, code, reason)] not laid out)."""
    import openpyxl
    from organized_layout import layout
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    missed, laid_out = [], 0
    for name, path in sources:
        if path is None:
            missed.append((name, SOURCE_MISSING, "the source file is no longer stored"))
            continue
        if not str(path).lower().endswith(".pdf"):
            missed.append((name, NO_TEXT_LAYER, "not a PDF: an image has no text layer to lay out"))
            continue
        try:
            lay = layout(path)
        except Exception as e:                    # one document, never the file
            missed.append((name, UNREADABLE, f"could not be read ({type(e).__name__})"))
            continue
        if not lay["pages"]:
            missed.append((name, NO_TEXT_LAYER, "; ".join(lay["skipped"]) or "no text layer"))
            continue
        title = (str(name).rsplit(".", 1)[0] or "Document")[:31]
        base, k = title, 2
        while title in wb.sheetnames:
            title = f"{base[:28]} {k}"
            k += 1
        ws = wb.create_sheet(title)
        write_layout(ws, lay, filename=name)
        laid_out += 1
        for why in lay["skipped"]:
            missed.append((name, NO_TEXT_LAYER, why))
    if missed:
        ws = wb.create_sheet("Not organized")
        ws.cell(row=1, column=1, value="Not laid out from the page").font =             openpyxl.styles.Font(bold=True)
        for i, (name, _code, why) in enumerate(missed, 2):
            ws.cell(row=i, column=1, value=name)
            ws.cell(row=i, column=2, value=why)
    if not wb.sheetnames:
        wb.create_sheet("Not organized")
    # RUN T7b: the review marks are fills too - text on every fill readable
    from app.services import excel_fit
    for ws in wb.worksheets:
        excel_fit.fix_contrast(ws)
    return wb, laid_out, missed


# ── Run T1, 3h: the structure layout behind ?layout=organized ────────────────

NO_PERCEPTION = "no_perception"


def combine_sheets(wb, laid) -> tuple:
    """`sheets=combined` (RUN T9 stage 8, rewritten in RUN T19 phase 2):
    every document's sheet copied, one under another, onto ONE sheet `All
    documents` as its own BLOCK - its cells with their styles, comments,
    merges and row heights, nothing added above it, exactly one empty row
    after every block (the last too); each column as wide as its widest
    block. The per-document sheets are then removed (Layout check and the
    other sheets stay). `laid`: [(document name, its worksheet)]. Returns
    (placements, notes) for the Layout check (excel_blocks)."""
    from app.services.excel_blocks import stack
    srcs = [(n, ws) for n, ws in laid if ws.title in wb.sheetnames]
    if not srcs:
        return [], []
    return stack(wb, [ws for _n, ws in srcs], [n for n, _ws in srcs])


def structure_result(sources, renderer="regular", sheets="per_document"):
    """sources: [(display name, DocumentResult or None, pdf path or None)].
    (workbook, documents laid out, [(name, code, reason)] not laid out).

    RUN T19: `sheets=combined` with two or more documents in the job puts
    every laid-out document on one sheet as its own block (`combine_sheets`);
    one document is written as before whatever `sheets` says. The Layout
    check lists where each document is (sheet, first row, last row).

    Each document's page is read from its STORED perception (2f) - the
    uploaded file is only a fallback for records stored before Run T1 -
    and laid out by engine/structure_engine: compact per-region grids,
    one header row per table, from the stored model plan when there is
    one, else from geometry. A `Layout check` sheet says, per page, which
    plan was used, every flag verification raised, and every printed line
    left out with its reason."""
    import openpyxl
    from openpyxl.styles import Font
    import structure_engine as S
    from app.services import perception_store as PS
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    missed, laid_out, checks = [], 0, []
    marks = {}
    laid_names = []                      # RUN T19: the documents laid out, in sheet order
    read_docs = []                       # RUN T20 P6: (name, perception) laid out
    wb._organized_marks = marks          # read by excel_cells._add_review_legend
    for name, doc, path in sources:
        perc = PS.stored(doc) if doc is not None else None
        if perc is None:
            if path is None:
                missed.append((name, SOURCE_MISSING,
                               "the source file is no longer stored"))
                continue
            try:
                import perception as P
                if not str(path).lower().endswith(".pdf"):
                    path = _image_as_pdf(path)       # RUN T16: a photo is a page too
                    if path is None:
                        missed.append((name, NO_TEXT_LAYER, "not a PDF or a picture"))
                        continue
                perc = P.read_document(path)
            except Exception as e:
                missed.append((name, UNREADABLE, f"could not be read ({type(e).__name__})"))
                continue
        if path is not None and any(p.get("needs_ocr") or p.get("pictures")
                                    for p in perc.get("pages") or []):
            # pages a scan holds, not read by OCR when the job ran: read them
            # now from the stored file (local Tesseract, no model call)
            try:
                import perception as P
                P.ocr_pages(perc, path)
            except Exception as e:                # the page is then skipped, with why
                print(f"[ORGANIZED] OCR not run ({type(e).__name__})", flush=True)
        ed = doc.get_extracted_data() if doc is not None else None
        doubt = _second_reading(perc, path, ed)
        # RUN T20 P6 rule 2 (F23): a letter-spaced word is ONE word in both
        # layouts (the same perception object when the page has none)
        import letter_spacing
        perc = letter_spacing.join(perc)
        # RUN T21 P1: the value of a field several lines high (an address
        # block) reads from the field's first line, not from its last
        import tall_fields
        perc = tall_fields.raise_blocks(perc)
        # RUN T20 P6 rule 5 (F23): a confusable sign / a stray diacritic in an
        # OCR reading fixed by the reading itself (digital pages: same object)
        import scan_noise
        perc = scan_noise.clean(perc)
        # RUN T21 P2: a ruled row of a drawn text table is one record, however
        # many lines its sentences take
        import ruled_rows
        perc = ruled_rows.level_rows(perc)
        # RUN T19: the Layout check says in one line which pages the user
        # left unticked when the job ran (they are in no download)
        from app.services.uploads import pages_not_selected_note
        unticked = pages_not_selected_note(ed)
        if renderer == "as_printed":
            if _write_as_printed_doc(wb, name, doc, perc, missed, checks, marks, doubt,
                                     notes=[unticked] if unticked else ()):
                laid_out += 1
                laid_names.append(name)
                read_docs.append((name, perc))
            continue
        try:
            lay = S.layout_document(perc, plans=S.stored_plans(perc))
        except Exception as e:                    # one document, never the file
            missed.append((name, UNREADABLE, f"could not be laid out ({type(e).__name__})"))
            continue
        if not lay["pages"]:
            missed.append((name, NO_TEXT_LAYER, "; ".join(lay["skipped"]) or "no text layer"))
            continue
        ws = wb.create_sheet(_sheet_title(wb, name))
        written = []
        write_layout(ws, lay, filename=name, written=written)
        laid_out += 1
        laid_names.append(name)
        read_docs.append((name, perc))
        for why in lay["skipped"]:
            missed.append((name, NO_TEXT_LAYER, why))
        if unticked:
            lay.setdefault("notes", []).append(unticked)
        checks.append((name, lay))
        marks[id(doc) if doc is not None else name] = mark_review_cells(
            written, lay, ed, doubt, perc)
    # RUN T19: the documents' own sheets are every sheet so far, in order
    laid = list(zip(laid_names, wb.worksheets))
    placements, where_notes = [], []
    if sheets == "combined" and len(sources) >= 2:
        placements, where_notes = combine_sheets(wb, laid)
    elif len(sources) >= 2:
        placements = [{"name": n, "sheet": s.title, "first": 1, "last": max(1, s.max_row or 1)}
                      for n, s in laid]
    if checks and renderer == "as_printed":
        from app.services.excel_as_printed import write_layout_check
        write_layout_check(wb.create_sheet("Layout check"), checks)
    elif checks:
        from picture_text import said
        ws = wb.create_sheet("Layout check")
        ws.cell(row=1, column=1, value="Document").font = Font(bold=True)
        ws.cell(row=1, column=2, value="What").font = Font(bold=True)
        ws.cell(row=1, column=3, value="Detail").font = Font(bold=True)
        r = 2
        for name, lay in checks:
            for pg, src in sorted(lay["plan_source"].items()):
                if src != "model":
                    continue            # RUN T16: the ordinary way needs no note
                ws.cell(row=r, column=1, value=name)
                ws.cell(row=r, column=2, value=said(f"page {pg}"))
                ws.cell(row=r, column=3, value="Laid out with the model's help, checked against the page.")
                r += 1
            for f in dict.fromkeys(lay.get("notes") or []):
                ws.cell(row=r, column=1, value=name)
                ws.cell(row=r, column=2, value="note")
                ws.cell(row=r, column=3, value=f)
                r += 1
            for f in lay["flags"]:
                ws.cell(row=r, column=1, value=name)
                ws.cell(row=r, column=2, value="check")
                ws.cell(row=r, column=3, value=said(f))
                r += 1
            for e in grouped_exclusions(lay["excluded"]):
                ws.cell(row=r, column=1, value=name)
                ws.cell(row=r, column=2, value=said(f"left out (page {e.get('page')})"))
                c = ws.cell(row=r, column=3, value=f"{e['text']} - {e['reason']}")
                if str(e["text"])[:1] in ("=", "+", "-", "@"):
                    c.data_type = "s"
                r += 1
        from app.services.excel_as_printed import fit_check_sheet
        fit_check_sheet(ws)
    if placements:
        from app.services.excel_blocks import where_table
        where_table(wb["Layout check"] if "Layout check" in wb.sheetnames
                    else wb.create_sheet("Layout check"), placements, where_notes)
    # RUN T20 Phase 6: every printed value and page the sheets do not hold is
    # named on the Layout check (no model; the page words just laid out)
    from app.services import excel_completeness as XC
    XC.note(wb, [(n, (p or {}).get("pages") or []) for n, p in read_docs])
    if missed:
        ws = wb.create_sheet("Not organized")
        ws.cell(row=1, column=1, value="Not laid out from the page").font = Font(bold=True)
        for i, (name, _code, why) in enumerate(missed, 2):
            ws.cell(row=i, column=1, value=name)
            ws.cell(row=i, column=2, value=why)
    if not wb.sheetnames:
        wb.create_sheet("Not organized")
    # RUN T7b: the review marks are fills too - text on every fill readable
    from app.services import excel_fit
    for ws in wb.worksheets:
        excel_fit.fix_contrast(ws)
    return wb, laid_out, missed


#: RUN T7 (R10): reasons whose lines are listed as ONE Layout check entry
#: per page (a paragraph is one entry, not one per printed line)
GROUPED_REASONS = ("paragraph", "note text", "bullet text", "currency sign", "chart")


#: RUN T16: why something was left out, in a few plain words
_PLAIN = (
    (r"prints only paragraphs", "a page of only paragraphs, not copied"),
    (r"page (?:furniture|footer|number)|page counter", "page number or footer"),
    (r"repeated page header|continued marker|heading printed again", "heading repeated on a later page, written once"),
    (r"paragraph|note text|bullet|instruction|fill-in", "running text, not copied"),
    (r"chart", "part of a chart"),
    (r"watermark", "watermark"),
)


def plain_reason(why) -> str:
    why = str(why or "")
    for pat, said in _PLAIN:
        if re.search(pat, why):
            return said
    return why


def grouped_exclusions(excluded) -> list:
    """RUN T7 (R10): paragraphs, notes, bullets, chart labels and lone
    currency signs are not copied (R10) - and are listed on the Layout check
    once per page and reason, with the first words and how many printed lines
    (or signs) it covers, instead of one row per line. Every other reason is
    listed line by line as before."""
    out, at = [], {}
    for e in excluded or []:
        why = str(e.get("reason") or "")
        if not any(k in why for k in GROUPED_REASONS):
            out.append(e)
            continue
        k = (e.get("page"), why)
        if k in at:
            g = at[k]
            g["_n"] += 1
            g["_texts"].append(str(e.get("text") or ""))
            continue
        g = dict(e, _n=1, _texts=[str(e.get("text") or "")])
        at[k] = g
        out.append(g)
    for g in out:
        if g.get("_n", 1) > 1:
            # every line in full (RUN T9 value identity: a figure in left-out
            # text stays readable here), within one Excel cell's limit
            words = all(" " not in t for t in g["_texts"])
            g["text"] = ((" " if words else " / ").join(g["_texts"])[:32000] + f" ({g['_n']} lines)")
        g.pop("_texts", None)
        g["reason"] = plain_reason(g.get("reason"))
    # RUN T9 (4.1 / 4.3): one row per printed LINE, not per word - entries
    # next to each other with the same page, reason and line (or, for words
    # read without a line such as a watermark's, the same page and reason)
    # are one row with their words in order
    merged = []
    for e in out:
        p = merged[-1] if merged else None
        if (p is not None and p.get("_n", 1) == 1 and e.get("_n", 1) == 1
                and p.get("page") == e.get("page")
                and str(p.get("reason")) == str(e.get("reason"))
                and p.get("line") == e.get("line")):
            p["text"] = f"{p.get('text')} {e.get('text')}"
            continue
        merged.append(dict(e))
    return merged


_FORBIDDEN_SHEET = re.compile(r"[\[\]:*?/\\]")


def _sheet_title(wb, name):
    """RUN T9 (stage 8): the file name, without its extension and without
    the characters Excel refuses in a sheet name, at most 31 characters,
    unique in the workbook (RUN T19: one rule, in excel_blocks)."""
    from app.services.excel_blocks import sheet_name
    return sheet_name(wb, name)


def _image_as_pdf(path):
    """RUN T16: an uploaded picture as a one-page-per-frame PDF, so it goes
    through the same page reading as a scan (None when it is not a picture)."""
    import os
    import tempfile
    try:
        from PIL import ImageOps, ImageSequence
        from core.preprocessor import open_image_bounded
        img = open_image_bounded(path)
        frames = [ImageOps.exif_transpose(f).convert("RGB") for f in ImageSequence.Iterator(img)][:50]
        fd, out = tempfile.mkstemp(suffix=".pdf", prefix="docagent-")
        os.close(fd)
        dpi = max(72, round(frames[0].width / 8.27))         # as wide as a sheet of paper
        frames[0].save(out, "PDF", resolution=dpi, save_all=True, append_images=frames[1:])
        import atexit
        atexit.register(lambda: os.path.exists(out) and os.remove(out))
        return out
    except Exception:
        return None


def _second_reading(perc, path, ed) -> dict:
    """RUN T16: {page: [{"text", "other"}]} - figures of scanned pages that a
    second reading does not confirm (engine/two_readers). Never fatal."""
    try:
        import two_readers
        return two_readers.reconcile_perception(perc, path, ed)
    except Exception as e:
        # RUN T17: not asked is not confirmed - every figure read by OCR is
        # one reading only, and says so
        print(f"[ORGANIZED] no second reading ({type(e).__name__})", flush=True)
        out = {p["page"]: [{"id": w["id"], "text": w["text"], "other": ""} for w in p.get("words") or []
                           if w.get("origin") == "ocr" and any(ch.isdigit() for ch in str(w["text"]))]
               for p in (perc or {}).get("pages") or []}
        return {n: ws for n, ws in out.items() if ws}


def _write_as_printed_doc(wb, name, doc, perc, missed, checks, marks, doubt=None,
                          notes=()) -> bool:
    """RUN T7: one document's As Printed sheet (engine/as_printed.py), its
    Layout check entries and its review marks. False when nothing could be
    laid out (the reason is in `missed`). `notes` (RUN T19): lines for the
    Layout check that are the job's, not the page's (pages not selected)."""
    import as_printed as AP
    from app.services.excel_as_printed import write_as_printed
    try:
        ld = AP.build(perc, str(name))
    except Exception as e:                        # one document, never the file
        missed.append((name, UNREADABLE, f"could not be laid out ({type(e).__name__})"))
        return False
    if not ld.get("sheets"):
        missed.append((name, NO_TEXT_LAYER, "; ".join(ld.get("flags") or []) or "no text layer"))
        return False
    if notes:
        ld.setdefault("notes", []).extend(notes)
    ws = wb.create_sheet(_sheet_title(wb, name))
    written = []
    write_as_printed(ws, ld, written=written)
    pages = sorted({c.get("page") for _b, c, _cell in written if c.get("page") is not None})
    index = {p: i for i, p in enumerate(pages)}
    written = [(index.get(c.get("page"), 0), c, cell) for _b, c, cell in written]
    checks.append((name, ld))
    marks[id(doc) if doc is not None else name] = mark_review_cells(
        written, {"plan_source": {p: "as_printed" for p in pages}, "flags": ld.setdefault("flags", [])},
        doc.get_extracted_data() if doc is not None else None, doubt, perc)
    return True


# ── RUN T6 C: every value the Legend counts is a marked cell ─────────────────

def _norm_text(v) -> str:
    return " ".join(str(v or "").replace("−", "-").split()).casefold()


def _same_value(want, cell) -> bool:
    """Does the layout cell show the extraction's value? Numbers by value,
    dates by date, text exactly (white space and case aside)."""
    import organized_layout as OL
    if want is None or str(want).strip() == "":
        return False
    wv, _f = OL.typed(str(want))
    cv = cell.get("value")
    if isinstance(wv, (int, float)) and not isinstance(wv, bool):
        return isinstance(cv, (int, float)) and not isinstance(cv, bool) and abs(cv - wv) < 0.005
    if hasattr(wv, "year"):
        return hasattr(cv, "year") and cv == wv
    return _norm_text(want) == _norm_text(cell.get("text"))


_MONEY_LOOK = re.compile(r"[-+($£€]*\d[\d.,\- ]*\d[)%-]*")
_DATE_LABEL = re.compile(r"\b(?:date|dated|due|day|on|as of|period|from|to|until|begin|end|issued|expir\w*)\b", re.I)


_MARKED = re.compile(r"[$£€]?\(?-?\d[\d,]*\.\d\d\)? ?\(\w{1,2}\)|\(\w{1,2}\) ?[$£€]?\(?-?\d[\d,]*\.\d\d\)?")


def scan_rules(written, perc) -> list:
    """RUN T18, hard rules for the figures of a page read by OCR, whatever the
    readers say: [(sheet cell, why)] to be flagged.

      * a date standing between amounts is an amount misread, unless the words
        on its row name a date: it goes back to the text as read;
      * money written as text (`1.006.50`, `097`) in a column of amounts;
      * a figure with a mark beside it in one cell (`120.50 (b)`): text."""
    ocr = {w["id"] for p in (perc or {}).get("pages") or [] for w in p.get("words") or [] if w.get("origin") == "ocr"}
    if not ocr:
        return []
    col, row, out = {}, {}, []
    for pi, c, cell in written:
        col.setdefault((pi, cell.column), []).append((cell.row, c, cell))
        row.setdefault((pi, cell.row), []).append((c, cell))

    def amount(c):
        return isinstance(c.get("value"), (int, float)) and not isinstance(c.get("value"), bool) \
            and bool(re.search(r"\d\.\d\d\D*$", str(c.get("text") or "")))
    for (pi, _k), items in col.items():
        items.sort(key=lambda x: x[0])
        for i, (r, c, cell) in enumerate(items):
            ids = c.get("word_ids") or ()
            if not ids or not all(w in ocr for w in ids) or c.get("role") == "header":
                continue
            if isinstance(c.get("value"), str) and _MARKED.fullmatch(c["value"].strip()):
                out.append((cell, f'"{c["value"].strip()}" is a figure and a mark in one cell, so it is text'))
                continue
            near = [x for x in items[max(0, i - 2):i] + items[i + 1:i + 3] if abs(x[0] - r) <= 3]
            if sum(amount(x[1]) for x in near) < max(2, len(near) - 1):
                continue
            v, t = c.get("value"), str(c.get("text") or "").strip()
            left = " ".join(str(x.get("text") or "") for x, y in row[(pi, r)] if y.column < cell.column)
            if hasattr(v, "year") and not _DATE_LABEL.search(left):
                c["value"] = cell.value = t
                cell.data_type, cell.number_format = "s", "General"
                # RUN T20 P9 (I12): this runs after the alignment pass; the
                # text keeps the text rule (left), not the date's alignment
                if cell.alignment is not None and cell.alignment.horizontal not in (None, "general", "left"):
                    from copy import copy as _copy
                    al = _copy(cell.alignment)
                    al.horizontal = "left"
                    cell.alignment = al
                out.append((cell, f'"{t}" stands in a column of amounts and is not a date'))
            elif isinstance(v, str) and _MONEY_LOOK.fullmatch(t) and sum(ch.isdigit() for ch in t) >= 3 \
                    and len(t) < 16 and not re.search(r"\d[/]\d", t) and (re.search(r"[.,]", t) or "-" not in t.strip("-")):
                out.append((cell, f'"{t}" stands in a column of amounts and could not be read as one'))
    return out


#: RUN T20 P7: reason codes that say an ARITHMETIC check failed (a sum, a
#: balance, an identity) - not that the value itself was misread
_ARITH_REASONS = {"totals_mismatch", "balance_mismatch", "payslip_mismatch", "receipt_mismatch",
                  "assets_not_equal_liabilities_plus_equity", "total_row_mismatch"}


def _arith_only(v) -> bool:
    """Every doubt about this value is a failed arithmetic check."""
    why = {str(r).partition(":")[0].strip() for r in v.get("reasons") or ()}
    return bool(why) and why <= _ARITH_REASONS


#: RUN T22 D6: the reason code that says the value's quoted words were not
#: found on the page - a doubt the page's own words in the cell can settle
_GROUNDING_REASONS = {"grounding_failed"}


def _page_settles(v, c, cell, ocr_ids) -> int:
    """RUN T22 D6: the extraction's every doubt about this value is one the
    layout cell disproves. A grounding doubt ("not found on the page as
    quoted") is disproved when the cell is made of the page's own TEXT-LAYER
    words and holds the value (a scan's words are a reading, not the page, so
    they never settle it); an arithmetic doubt is disproved when the figure
    is the sum of the figures above it in its own column. Returns how many
    figures it adds up from (0 when no arithmetic doubt), -1 when a doubt
    stays open."""
    import fidelity_invariants as FI
    why = {str(r).partition(":")[0].strip() for r in v.get("reasons") or ()}
    if not why or not why <= (_GROUNDING_REASONS | _ARITH_REASONS) \
            or not why & _GROUNDING_REASONS:
        return -1
    ids = set(c.get("word_ids") or ())
    if not ids or ids & set(ocr_ids or ()):
        return -1
    if why & _ARITH_REASONS:
        k = FI.adds_up(cell.parent, cell)
        return k if k else -1
    return 0


def _only_readings(v) -> bool:
    """The only doubt about this value is that one reader alone saw it, or that
    the EXTRACTION put it on another line (the layout reads the lines itself)."""
    why = {str(r).partition(":")[0] for r in v.get("reasons") or ()}
    return bool(why) and why <= {"readings_disagree", "one_reading_only", "other_row"}


def _readings(d) -> str:
    """What the readers of one spot of a scanned page say, in words."""
    first = f'"{d["text"]}"' if d.get("text") else "nothing"
    other = f'the second reading says "{d["other"]}"' if d.get("other") else \
        "a stamp or a pen mark runs over it" if d.get("why") == "ink" else ""
    why = d.get("why")
    if why == "confirmed":
        return f'{first}; "{d["now"]}" is confirmed by the extraction'
    if why == "reread":
        return f'{first}; the spot was read again enlarged, {d["k"]} readings say "{d["now"]}"'
    if why == "proved":
        return f'{first}; "{d["now"]}" passes the check that number carries, or adds up'
    if why == "adds_up":
        return f'{first}; it is the sum of the {d["k"]} figures above it in its column'
    if why == "extraction":
        return f'{first}, {other + ", " if other else ""}the extraction says "{d["now"]}", written here'
    if why == "same":                    # RUN T22 step 8 (S1.4)
        return f'{first}, {other + ", " if other else ""}the same figure is printed elsewhere on the page ' \
               f'and adds up there: "{d["now"]}", written here'
    if why == "ordered":                 # RUN T23 R6 (S1.3)
        return f'{first}, {other + ", " if other else ""}which breaks the order of the dates around it; ' \
               f'"{d["now"]}" is one digit from it and in order, written here'
    if why == "best":
        return f'{first}, {other + ", " if other else ""}and most readings of the spot enlarged say ' \
               f'"{d["now"]}", written here'
    # what the spot read again enlarged says, when it did not settle the cell
    voted = f'; read again enlarged, {d.get("k")} readings say "{d["voted"]}"' if d.get("voted") else ""
    if d.get("says"):
        if d.get("other") == d.get("text"):
            other = "and so does the second reading"
        return f'{first}, {other + ", " if other else ""}the extraction says "{d["says"]}"{voted}'
    return f'{first}, {other or "the second reading could not read it"}{voted}'


def mark_review_cells(written, lay, ed, doubt=None, perc=None) -> dict:
    """Puts the review mark (fill) and its comment on the cell of this sheet
    that shows each value the Legend counts as needing review - the same
    page first, each cell used once. A counted value no cell shows is
    returned in `unplaced` (the Legend names it). Layout findings on a cell
    (two figures glued, a character that cannot be read) are marked too and
    counted as `layout`.

    Returns {"counted", "marked", "unplaced": [value dicts], "layout"}."""
    from openpyxl.comments import Comment
    from openpyxl.styles import PatternFill
    import fidelity_invariants as FI
    from app.core import review as _review
    from app.services.excel_cells import provenance_note_size
    pages = sorted((lay or {}).get("plan_source") or {})
    out = {"counted": 0, "marked": 0, "unplaced": [], "layout": 0}

    def put(cell, fill, text):
        if fill:
            cell.fill = PatternFill(fill_type="solid", fgColor=fill)
        if text:
            t = text + (f"\n\n{cell.comment.text}" if cell.comment else "")
            w, h = provenance_note_size(t)
            cell.comment = Comment(t, "DocAgent", width=w, height=h)

    for _pi, c, cell in written:
        why = []
        if c.get("glued"):
            why.append("two figures printed apart are in this one cell")
        if c.get("unreadable_glyph"):
            why.append("a character printed in this value cannot be read from the page's "
                       "text layer; the value may be incomplete")
        if why:
            put(cell, _review.EXPORT_FILLS.get("needs_review"),
                "NEEDS REVIEW (layout) - " + "; ".join(why))
            out["layout"] += 1
    taken, said, notes = set(), {}, {}
    ocr_ids = {w["id"] for p in (perc or {}).get("pages") or [] for w in p.get("words") or []
               if w.get("origin") == "ocr"}
    for pno, bad in (doubt or {}).items():       # RUN T16: what one reader alone saw
        for d in bad:
            here = [(c, cell) for pi, c, cell in written if pi < len(pages) and pages[pi] == pno]
            hit = next((cell for c, cell in here if d["id"] in (c.get("word_ids") or ())), None)
            if hit is None:                      # a cell that does not say which words it holds
                hit = next((cell for c, cell in here if not c.get("word_ids") and id(cell) not in taken
                                   and (_norm_text(d["text"]) in _norm_text(c.get("text") or cell.value).split()
                                        or _same_value(d["text"], c))), None)
                if hit is not None:
                    taken.add(id(hit))
            quiet = d.get("why") in ("confirmed", "proved", "reread")
            if hit is not None and not quiet:
                # RUN T20 P7: the page's own column adds up to this figure -
                # the arithmetic settles what the two readers disagree on
                k = FI.adds_up(hit.parent, hit)
                if k:
                    d, quiet = {**d, "why": "adds_up", "k": k}, True
            if hit is None:                      # RUN T17: in no cell: said all the same
                if not quiet:
                    (lay or {}).setdefault("flags", []).append(
                        f"page {pno}: this page is a picture; the first reading says {_readings(d)}")
                continue
            if quiet:
                notes.setdefault(id(hit), (hit, []))[1].append(_readings(d))
                continue
            said.setdefault(id(hit), (hit, []))[1].append(_readings(d))
    # RUN T20 P6 rule 5: OCR text that is not shaped like a word or a number.
    # RUN T21 P4 (owner): it is marked and KEPT, as a figure two readers read
    # differently is: what the page holds is in the file (engine/spot_readings
    # reads a disputed spot again; only what stays open is amber)
    for _pi, c, cell in written:
        ids = c.get("word_ids") or ()
        t = str(cell.value if cell.value is not None else "").strip()
        if ids and ocr_ids and all(w in ocr_ids for w in ids) and isinstance(cell.value, str) \
                and c.get("role") != "header" and FI._junk(t, ()):
            said.setdefault(id(cell), (cell, []))[1].append(
                f'"{t}", which is not shaped like a word or a number')
    for cell, why in scan_rules(written, perc):
        if id(cell) not in said:
            put(cell, _review.EXPORT_FILLS.get("needs_review"), f"NEEDS REVIEW - This page is a picture. {why}. "
                                                                "Compare with the page.")
            said.setdefault(id(cell), (cell, []))
            out["layout"] += 1
    for hit, says in said.values():
        if not says:
            continue
        put(hit, _review.EXPORT_FILLS.get("needs_review"),
            "NEEDS REVIEW - This page is a picture. The first reading says " + "; it says ".join(says[:6])
            + ". Compare with the page.")
        out["layout"] += 1
    for hit, says in notes.values():             # RUN T18: settled by a third reader: said, no colour
        put(hit, None, "This page is a picture. The first reading says " + "; it says ".join(says[:6]) + ".")
    if not isinstance(ed, dict) or not ed:
        return out
    values = [v for v in _review.export_values(ed) if not v["resolved"]]
    out["counted"] = len(values)
    used, settled = set(), 0
    for v in values:
        want = v.get("value")
        m = _review.export_mark(v)
        if m is not None and m[1] is None and _review.document_only(v):
            # RUN T22 D6: a doubt about the whole DOCUMENT (more than one
            # document in the file, a stamp, its date style) is said ONCE per
            # sheet in the Layout check, never as a note on every value cell
            note = f"The whole document: {m[2].removeprefix('NOTE — ')}"
            flags = (lay if lay is not None else {}).setdefault("flags", [])
            if note not in flags:
                flags.append(note)
            out.setdefault("agreed", []).append(v)
            continue
        cands = [(pi, c, cell) for pi, c, cell in written
                 if id(cell) not in used and c.get("role") != "header" and _same_value(want, c)]
        if v.get("page") is not None and pages:
            same = [x for x in cands if x[0] < len(pages) and pages[x[0]] == v.get("page")]
            cands = same or cands
        if not cands and m is not None:
            # RUN T22 D6: "no cell shows it" is checked against the sheet's own
            # cells before it is said - a cell already used by an equal value,
            # or a heading cell, shows it all the same
            cands = [(pi, c, cell) for pi, c, cell in written if _same_value(want, c)]
        if not cands or m is None:
            out["unplaced"].append(v)
            continue
        _pi, _c, cell = cands[0]
        used.add(id(cell))
        if id(cell) not in said and doubt is not None and _only_readings(v) and _c.get("word_ids"):
            # RUN T18: the page's own reading, in this very cell, says what the
            # extraction says: two readers agree
            out.setdefault("agreed", []).append(v)
            continue
        k = FI.adds_up(cell.parent, cell) if _arith_only(v) else 0
        if k and id(cell) not in said:
            # RUN T20 P7 (F14): an arithmetic check failed, but THIS figure is
            # the sum of the figures above it in its own column on the page -
            # the check compared it with something else (another column,
            # another table, a misread figure). The cell is not marked; the
            # Layout check says so in plain words.
            pno = pages[_pi] if _pi < len(pages) else v.get("page")
            (lay or {}).setdefault("flags", []).append(
                f"page {pno}: the check \"{'; '.join(_review.reason_text(r)[0] for r in v.get('reasons') or ())}\" "
                f"failed on {str(want).strip()}, but on the page it is the sum of the {k} figures above it in "
                f"its column, so the cell is not marked; compare the check's other figures with the page")
            out.setdefault("agreed", []).append(v)
            continue
        if id(cell) not in said and m[1] is not None and _page_settles(v, _c, cell, ocr_ids) >= 0:
            # RUN T22 D6: the value is printed on the page in this very cell
            # (the layout read it from the page's own words), so the failed
            # "found as quoted" check is disproved: no Low mark on a right
            # value. Said once per sheet in the Layout check, never silent.
            settled += 1
            out.setdefault("agreed", []).append(v)
            continue
        put(cell, m[1], m[2])
        out["marked"] += 1
    if settled:
        (lay if lay is not None else {}).setdefault("flags", []).append(
            f"{settled} value(s) the extraction could not find as quoted are printed in their own "
            f"cells of this sheet (read from the page's words), so those cells are not marked")
    return out
