"""As Printed renderer (RUN T7, AP5/AP8/AP9): writes an As Printed LayoutDoc
(`engine/as_printed.py`) onto a worksheet. Reads the LayoutDoc only - never
the PDF.

  * every cell at its row and column; a cell covering several grid columns
    or printed lines is MERGED over them (wherever the page merges, Excel
    merges);
  * column widths follow the grid line distances, scaled so the page is
    about TARGET_CHARS characters wide; row heights follow the printed size;
  * bold, italic and relative size as printed; alignment as the column
    lines up; no colours except bars and table header fills (and white text
    on a dark fill, so it can be read);
  * numbers are numbers, dates are dates, identifiers stay text (the same
    `organized_layout.typed` rules as Regular, R8).
"""
from __future__ import annotations

import app.services.paths  # noqa: F401  (engine on sys.path)

#: AP9: the page fits about this many characters wide (110-130)
TARGET_CHARS = 120
#: RUN T9 (3.1): the sheet font for the page's family - never a serif default
FONT_NAMES = {"sans": "Arial", "serif": "Times New Roman",
              "mono": "Courier New"}   # RUN T12 A7: fixed-pitch page fonts stay fixed-pitch
#: RUN T9 (3.8): no grid column narrower than this many characters
MIN_COL_CHARS = 3.0


def _gutters(ws, sh):
    """RUN T9 (3.5): a right-aligned cell whose next column holds a
    left-aligned cell on the same row gets one character of indent, so a
    figure never touches the date beside it (`75.00 07/22/2026`); RUN T12:
    the left-aligned cell gets one too (a two-character gap)."""
    from copy import copy
    import as_printed as _AP
    starts = {}
    for b in sh.get("blocks") or []:
        for c in b.get("cells") or []:
            starts[(c["row"], c["col"])] = c
    if _AP.FIGURE_EDGE_INSET:
        for (r, k), ind in _edge_insets(starts).items():
            cell = ws.cell(row=r + 1, column=k + 1)
            al = copy(cell.alignment)
            al.indent = max(int(al.indent or 0), ind)
            cell.alignment = al
        return
    if _AP.FIGURE_GAP_PER_COLUMN:
        # RUN T22 (D4): one decision per block-column, made AFTER the
        # alignment pass (column_gaps, called by write_as_printed): a cell
        # the page lays out right but the sheet writes left (text) must not
        # get the gap, or it reads as an indent level
        return
    for (r, k), c in starts.items():
        if (c.get("align") or "left") != "right":
            continue
        nxt = starts.get((r, k + c.get("colspan", 1)))
        if nxt is not None and (nxt.get("align") or "left") == "left":
            # RUN T12 (A7): the gap is two characters, one on each side, so
            # the figure and the date never touch even when one is shrunk
            # RUN T22 (D1): with the own-block indent the gap goes to the
            # RIGHT-aligned cell only (the Organized rule, T20 Phase 3): an
            # indent written on the left-aligned cell is a separation, not a
            # printed level, yet the block pass of excel_align reads it as
            # one - in a column where some labels have a figure beside them
            # and some do not, the gap became a false indent level
            sides = (k,) if _AP.INDENT_OWN_BLOCK else (k, k + c.get("colspan", 1))
            for kk in sides:
                cell = ws.cell(row=r + 1, column=kk + 1)
                al = copy(cell.alignment)
                al.indent = max(int(al.indent or 0), 1)     # RUN T15 (L2): an indent level stays
                cell.alignment = al


def column_gaps(ws, sh):
    """RUN T22 (D4): the separation gap, once the sheet's alignment is final
    (after excel_align.normalise): every cell of `_column_gaps` that the
    sheet shows right-aligned gets one character of indent."""
    from copy import copy
    import as_printed as _AP
    if not _AP.FIGURE_GAP_PER_COLUMN or _AP.FIGURE_EDGE_INSET:
        return
    starts = {}
    for b in sh.get("blocks") or []:
        for c in b.get("cells") or []:
            starts[(c["row"], c["col"])] = c

    def shown(r, k):
        al = ws.cell(row=r + 1, column=k + 1).alignment
        h = (al.horizontal if al is not None else None) or "general"
        return "left" if h == "general" else h
    for r, k in _column_gaps(starts, shown):
        cell = ws.cell(row=r + 1, column=k + 1)
        al = copy(cell.alignment)
        al.indent = max(int(al.indent or 0), 1)
        cell.alignment = al


def _column_gaps(starts, shown=None) -> set:
    """RUN T22 (D4): {(row, col)} of the right-aligned cells that get the
    one-character separation gap. Cells are grouped by block-column: a block
    is a run of occupied rows, the column is the cell's last grid column, and
    the page is the cell's own. A group gets the gap on every right-aligned
    cell when ANY of them has a left-aligned cell starting in the next
    column on its row, and none otherwise, so a printed column of figures
    keeps one right edge. `shown(row, col)` gives the alignment the sheet
    shows (default: the layout's own)."""
    if shown is None:
        def shown(r, k):
            return starts[(r, k)].get("align") or "left"
    rows = sorted(set(r for r, _ in starts))
    blk, b_, prev = {}, 0, None
    for r in rows:
        if prev is not None and r > prev + 1:
            b_ += 1
        blk[r], prev = b_, r
    import as_printed as _AP
    groups, need = {}, set()
    for (r, k), c in starts.items():
        if shown(r, k) != "right":
            continue
        end = k + c.get("colspan", 1)
        key = (blk[r], end - 1, c.get("page"))
        groups.setdefault(key, []).append((r, k))
        if (r, end) in starts and shown(r, end) == "left":
            need.add(key)
    if _AP.FIGURE_GAP_ACROSS_PAGES:
        need = _join_across_pages(starts, groups, need)
    return {rk for key in need for rk in groups[key]}


def _join_across_pages(starts, groups, need) -> set:
    """RUN T23 R5 (ii), checker I30: a printed column that runs on to the
    next page is ONE column and takes one gap decision. Two block-column
    groups of one grid column are the same printed column when
      (a) they lie in one block (the sheet joined the pages with no blank
          row: the table continues), or
      (b) one lies in the LAST block of page p, the other in the FIRST
          block of page p + 1 (the column runs across the break), each
          holds at least two figures (one figure is no column), and their
          figures end on the same printed
          right edge - within one character of their type (half the size,
          the unit every inset of this writer uses).
    Returns the groups that need the gap once joined groups share it.
    Groups whose cells carry no printed box join only by (a)."""
    parent = {k: k for k in groups}

    def find(k):
        while parent[k] != k:
            parent[k] = parent[parent[k]]
            k = parent[k]
        return k

    def union(a, b):
        parent[find(a)] = find(b)
    by_blk = {}
    for key in groups:
        by_blk.setdefault(key[:2], []).append(key)
    for keys in by_blk.values():                               # (a)
        for k in keys[1:]:
            union(keys[0], k)

    def edge(key):
        cs = [starts[rk] for rk in groups[key]]
        xs = [float(c["x1"]) for c in cs if c.get("x1") is not None]
        pts = [float(c.get("pt") or c.get("size") or 0) for c in cs]
        return (max(xs), 0.5 * max(pts)) if xs and max(pts) > 0 else None
    by_cp = {}
    for key in groups:
        blk_, col, page = key
        if isinstance(page, int):
            by_cp.setdefault((col, page), []).append(key)
    # the blocks that end and start each page: a column runs ON only from
    # the page's last block into the next page's first one
    rows = sorted(set(r for r, _ in starts))
    blk, b_, prev = {}, 0, None
    for r in rows:
        if prev is not None and r > prev + 1:
            b_ += 1
        blk[r], prev = b_, r
    first, last = {}, {}
    for (r, k), c in starts.items():
        p = c.get("page")
        first[p] = min(first.get(p, blk[r]), blk[r])
        last[p] = max(last.get(p, blk[r]), blk[r])
    for (col, page), keys in by_cp.items():                    # (b)
        nxt = by_cp.get((col, page + 1))
        if not nxt:
            continue
        a, b = max(keys, key=lambda k: k[0]), min(nxt, key=lambda k: k[0])
        if a[0] != last.get(page) or b[0] != first.get(page + 1):
            continue
        if len(groups[a]) < 2 or len(groups[b]) < 2:
            continue                       # one figure is no column: no edge to share
        ea, eb = edge(a), edge(b)
        if ea and eb and abs(ea[0] - eb[0]) < min(ea[1], eb[1]):
            union(a, b)
    roots = {find(k) for k in need}
    return {k for k in groups if find(k) in roots}


def _edge_insets(starts) -> dict:
    """RUN T22 (D4): {(row, col): indent} for right-aligned cells that the
    page prints left of their column's right edge. A block is a run of
    occupied rows (the block of excel_align); a block-column's right edge
    is the furthest printed right end of its right-aligned cells on one
    page. The inset is that edge less the cell's own right end, in whole
    characters of the cell's printed size (half its type size, the
    character width every indent of the As Printed writer uses): less than
    one character is the same edge (0); further than INDENT_MAX_CHARS is
    another position, not an inset. Cells without a printed box get none."""
    import as_printed as _AP
    rows = sorted(set(r for r, _ in starts))
    blk, b_, prev = {}, 0, None
    for r in rows:
        if prev is not None and r > prev + 1:
            b_ += 1
        blk[r], prev = b_, r
    groups = {}
    for (r, k), c in starts.items():
        if (c.get("align") or "left") != "right" or c.get("x1") is None:
            continue
        key = (blk[r], k + c.get("colspan", 1) - 1, c.get("page"))
        groups.setdefault(key, []).append(((r, k), c))
    out = {}
    for members in groups.values():
        edge = max(float(c["x1"]) for _, c in members)
        for rk, c in members:
            ch = 0.5 * float(c.get("pt") or c.get("size") or 10)
            step = (edge - float(c["x1"])) / ch if ch > 0 else 0.0
            if 1.0 <= step <= _AP.INDENT_MAX_CHARS:
                out[rk] = int(step)
    return out


def _border_colour(hexs):
    """A drawn line's colour for its border; black (or none) stays the
    default."""
    if not hexs or len(str(hexs)) != 6:
        return None
    return None if str(hexs).upper() == "000000" else str(hexs).upper()


def apply_borders(ws, borders):
    """RUN T9 (3.1): the page's drawn lines as cell borders - a ruled box
    outlined over its cells, a rule as the bottom border of its row. Sides
    already set by another line are kept."""
    from copy import copy
    from openpyxl.styles import Border, Side

    rank = {"hair": 0, "thin": 1, "medium": 2, "double": 3, "thick": 4}

    def add(r, k, color=None, **sides):
        cell = ws.cell(row=r + 1, column=k + 1)
        b = copy(cell.border) if cell.border is not None else Border()
        kw = {n: getattr(b, n) for n in ("left", "right", "top", "bottom")}
        for n, st in sides.items():
            cur = kw.get(n)
            # the heavier line wins where two meet (RUN T12)
            if cur is None or cur.style is None or rank.get(st, 1) > rank.get(cur.style, 1):
                kw[n] = Side(style=st, color=color) if color else Side(style=st)
        cell.border = Border(**kw)
    for b in borders:
        if b.get("kind") == "box":
            for r in range(b["r0"], b["r1"] + 1):
                for k in range(b["c0"], b["c1"]):
                    sides = {}
                    if r == b["r0"]:
                        sides["top"] = "thin"
                    if r == b["r1"]:
                        sides["bottom"] = "thin"
                    if k == b["c0"]:
                        sides["left"] = "thin"
                    if k == b["c1"] - 1:
                        sides["right"] = "thin"
                    if sides:
                        add(r, k, **sides)
        elif b.get("kind") == "rule":
            for k in range(b["c0"], b["c1"]):
                add(b["row"], k, bottom=b.get("style") or "thin")
        elif b.get("kind") == "h":
            # RUN T12 (A9): a drawn horizontal line, weight and colour kept
            for k in range(b["c0"], b["c1"]):
                add(b["row"], k, color=_border_colour(b.get("color")),
                    **{b["side"]: b.get("style") or "thin"})
        elif b.get("kind") == "v":
            for r in range(b["r0"], b["r1"] + 1):
                add(r, b["col"], color=_border_colour(b.get("color")),
                    **{b["side"]: b.get("style") or "thin"})


def needs_merge(c) -> bool:
    """RUN T8: a cell covering several grid columns or lines is MERGED only
    when the merge shows something: it covers several printed lines, wraps,
    carries a fill, is centred over its span, is a paragraph, or holds a
    number or date (Excel never lets a number run on into the next cell).
    One line of left- or right-aligned text runs on into the empty cells of
    its span by itself - the span's cells stay empty (AP2 puts the row's
    next cell after them), so it reads the same, without a merge."""
    rs, cs = c.get("rowspan", 1), c.get("colspan", 1)
    if rs <= 1 and cs <= 1:
        return False
    if rs > 1 or c.get("wrap") or c.get("fill") or c.get("role") == "paragraph":
        return True
    if (c.get("align") or "left") != "left":
        # RUN T9 (3.5): right-aligned or centred text over a span is merged,
        # or Excel aligns it inside the span's FIRST column only (a heading
        # then ends columns away from the figures under it)
        return True
    return not isinstance(c.get("value"), str) or "\n" in c.get("value")


def centre_across(c) -> bool:
    """RUN T20 Phase 3: one line of TEXT centred over a span of columns, on
    one row, not wrapped - written with centre-across-selection instead of
    a merge (the owner's decision for a page-centred title)."""
    return (c.get("colspan", 1) > 1 and c.get("rowspan", 1) <= 1
            and (c.get("align") or "left") == "center" and not c.get("wrap")
            and isinstance(c.get("value"), str) and "\n" not in c["value"]
            and c.get("role") != "paragraph")


def _open_centre_spans(ws, across):
    """A span centred across its columns shows no line between its own
    cells, as the merge it replaces did not: the inner left/right border
    sides are cleared (the span's outer edges keep theirs)."""
    from copy import copy
    for r, c0, c1 in across:
        for k in range(c0, c1 + 1):
            x = ws._cells.get((r, k))
            if x is None or not x.has_style:
                continue
            b = copy(x.border)
            if k > c0:
                b.left = None
            if k < c1:
                b.right = None
            x.border = b


def write_as_printed(ws, ldoc, filename=None, written=None):
    """Writes the (single) sheet of `ldoc` onto `ws`; returns the number of
    cells written. `written` gets (page index, cell, sheet cell) per cell."""
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    sheets = ldoc.get("sheets") or []
    if not sheets:
        return 0
    sh = sheets[0]
    widths = sh.get("col_widths") or []
    total = sum(widths) or 1.0
    for i, w in enumerate(widths):
        ws.column_dimensions[get_column_letter(i + 1)].width = max(MIN_COL_CHARS, round(
            w / total * TARGET_CHARS, 2))
    for f in sh.get("fills") or []:
        for r in range(f["row"], f["row"] + f.get("rowspan", 1)):
            for k in range(f["col"], f["col"] + f.get("colspan", 1)):
                ws.cell(row=r + 1, column=k + 1).fill = PatternFill(
                    fill_type="solid", fgColor=f["fill"])
    pages = [b.get("page") for b in sh.get("blocks") or []]
    n = 0
    printed_colours = {}                 # RUN T22 (D5): see excel_fit.fix_contrast
    across = []                          # (row, first col, last col) centred across
    import checkboxes
    import organized_layout as _OL
    for bi, b in enumerate(sh.get("blocks") or []):
        for c in checkboxes.tidy_cells(b.get("cells") or [], ldoc.setdefault("notes", [])):   # RUN T16
            cell = ws.cell(row=c["row"] + 1, column=c["col"] + 1, value=c["value"])
            if written is not None:
                written.append((bi, c, cell))
            if isinstance(c["value"], str) and (c.get("as_text") or c["value"][:1] in ("=", "+", "-", "@")):
                cell.data_type = "s"
                cell.quotePrefix = True
            # RUN T9 (3.1): the page's family (sans unless the page is serif),
            # its colour; RUN T20 P4: the page's printed size (organized_layout.font_pt)
            cell.font = Font(name=FONT_NAMES.get(c.get("font") or "sans", "Arial"),
                             bold=bool(c.get("bold")), italic=bool(c.get("italic")),
                             size=_OL.font_pt(c), color=c.get("font_color"))
            if c.get("number_format"):
                cell.number_format = c["number_format"]
            cell.alignment = Alignment(horizontal=c.get("align") or None,
                                       vertical="top", wrap_text=bool(c.get("wrap")),
                                       indent=int(c.get("indent") or 0))   # RUN T15 (L2)
            if c.get("fill"):
                cell.fill = PatternFill(fill_type="solid", fgColor=c["fill"])
                if c.get("colour_on_fill_printed") and c.get("font_color"):
                    printed_colours[cell.coordinate] = c["fill"]
            if c.get("unverified"):
                # RUN T12 (A7): header text read by OCR from a graphic
                from openpyxl.comments import Comment
                cell.comment = Comment("Unverified: read by OCR from the page's header "
                                       "graphic (no text layer).", "DocAgent")
            rs, cs = c.get("rowspan", 1), c.get("colspan", 1)
            if centre_across(c):
                # RUN T20 Phase 3: a one-line title the page centres over a
                # span keeps its look by centre-across-selection: no merge,
                # the text stays in its first cell and is editable
                across.append((c["row"] + 1, c["col"] + 1, c["col"] + cs))
                for k in range(c["col"] + 1, c["col"] + cs + 1):
                    x = ws.cell(row=c["row"] + 1, column=k)
                    x.alignment = Alignment(horizontal="centerContinuous", vertical="top")
                    if k > c["col"] + 1 and c.get("fill"):
                        x.fill = PatternFill(fill_type="solid", fgColor=c["fill"])
            elif needs_merge(c):
                ws.merge_cells(start_row=c["row"] + 1, start_column=c["col"] + 1,
                               end_row=c["row"] + rs, end_column=c["col"] + cs)
            n += 1
    apply_borders(ws, sh.get("borders") or [])
    _open_centre_spans(ws, across)
    _gutters(ws, sh)
    for r, h in (sh.get("row_heights") or {}).items():
        # RUN T20 P4: the page's line height (no 12 pt floor: a 7 pt line
        # is not written as a 12 pt row)
        ws.row_dimensions[int(r) + 1].height = round(max(6.0, float(h)), 1)
    for b in sh.get("blocks") or []:
        for c in b.get("cells") or []:
            if c.get("wrap") and c.get("role") == "paragraph":
                # a paragraph's one cell holds its lines: room for them
                lines = max(1, round(len(str(c["value"])) / max(20, sum(
                    widths[c["col"]:c["col"] + c.get("colspan", 1)]) / total * TARGET_CHARS)))
                ws.row_dimensions[c["row"] + 1].height = round(max(12.0, 14.0 * lines), 1)
            elif c.get("wrap") and "\n" in str(c["value"]) and c.get("rowspan", 1) == 1:
                ws.row_dimensions[c["row"] + 1].height = round(
                    14.0 * (str(c["value"]).count("\n") + 1), 1)
            elif c.get("wrap") and "\n" in str(c["value"]):
                # RUN T9 (3.6): a label or title merged down over its printed
                # lines - its rows together hold every line
                need = 1.3 * _OL.font_pt(c) * (str(c["value"]).count("\n") + 1)
                rows = range(c["row"] + 1, c["row"] + c.get("rowspan", 1) + 1)
                have = sum(float(ws.row_dimensions[r].height or 15.0) for r in rows)
                if have < need:
                    for r in rows:
                        d = ws.row_dimensions[r]
                        d.height = round(float(d.height or 15.0) * need / have, 1)
    # the file name is NOT written into the sheet (same words, nothing
    # added): the sheet's own name says which document it is
    _ = (pages, filename)
    # RUN T20 Phase 3: alignment and indent per column of each block
    from app.services import excel_align
    excel_align.normalise(ws, as_printed=True)
    column_gaps(ws, sh)          # RUN T22 (D4): after the alignment is final
    # RUN T7b: no number or date shows ###, print setup, readable text on fills
    from app.services import excel_fit
    ws._printed_colours = printed_colours    # the workbook-wide pass keeps them too
    excel_fit.finish(ws, printed_colours)
    return n


def write_layout_check(ws, checks):
    """checks: [(document name, ldoc)] - every printed word left out of a
    cell, with its reason, and every flag the layout raised."""
    from openpyxl.styles import Font
    from picture_text import said
    for k, h in enumerate(("Document", "What", "Detail"), 1):
        ws.cell(row=1, column=k, value=h).font = Font(bold=True)
    r = 2
    for name, ld in checks:
        for what, f in [("note", x) for x in dict.fromkeys(ld.get("notes") or [])] + [
                ("check", x) for x in ld.get("flags") or []]:
            ws.cell(row=r, column=1, value=name)
            ws.cell(row=r, column=2, value=what)
            ws.cell(row=r, column=3, value=said(f))
            r += 1
        from app.services.excel_organized import grouped_exclusions
        for e in grouped_exclusions(ld.get("excluded") or []):
            ws.cell(row=r, column=1, value=name)
            ws.cell(row=r, column=2, value=said(f"left out (page {e.get('page')})"))
            c = ws.cell(row=r, column=3, value=f"{e.get('text')} - {e.get('reason')}")
            if str(e.get("text"))[:1] in ("=", "+", "-", "@"):
                c.data_type = "s"
            r += 1
    fit_check_sheet(ws)


def fit_check_sheet(ws):
    """RUN T13 (W1): the Layout check sheet - each column wide enough for its
    text (capped), the name and detail wrapped in rows tall enough for their
    lines (the default 8.43-wide columns cut `Document`, every name and every
    detail)."""
    from openpyxl.styles import Alignment
    from openpyxl.utils import get_column_letter
    from app.services import excel_fit
    # RUN T21 P4: `left out (page 4 (picture 1))` is 29 characters; the What
    # column's cap is the completeness note's (30), which writes there too
    for k, cap in ((1, 45.0), (2, 30.0), (3, 100.0)):
        need = max([excel_fit.text_need(str(x.value), 11, x.row == 1)
                    for (x,) in ws.iter_rows(min_col=k, max_col=k) if x.value is not None] + [8.0])
        ws.column_dimensions[get_column_letter(k)].width = round(min(cap, need), 2)
    for k in (1, 3):
        for (x,) in ws.iter_rows(min_row=2, min_col=k, max_col=k):
            x.alignment = Alignment(vertical="top", wrap_text=True)
    excel_fit.fit_heights(ws)
