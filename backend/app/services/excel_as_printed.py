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
    if (c.get("align") or "left") not in ("left", "right"):
        return True
    return not isinstance(c.get("value"), str) or "\n" in c.get("value")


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
        ws.column_dimensions[get_column_letter(i + 1)].width = max(1.5, round(
            w / total * TARGET_CHARS, 2))
    for f in sh.get("fills") or []:
        for r in range(f["row"], f["row"] + f.get("rowspan", 1)):
            for k in range(f["col"], f["col"] + f.get("colspan", 1)):
                ws.cell(row=r + 1, column=k + 1).fill = PatternFill(
                    fill_type="solid", fgColor=f["fill"])
    pages = [b.get("page") for b in sh.get("blocks") or []]
    n = 0
    for bi, b in enumerate(sh.get("blocks") or []):
        for c in b.get("cells") or []:
            cell = ws.cell(row=c["row"] + 1, column=c["col"] + 1, value=c["value"])
            if written is not None:
                written.append((bi, c, cell))
            if isinstance(c["value"], str) and (c.get("as_text") or c["value"][:1] in ("=", "+", "-", "@")):
                cell.data_type = "s"
                cell.quotePrefix = True
            cell.font = Font(bold=bool(c.get("bold")), italic=bool(c.get("italic")),
                             size=c.get("size") or 11, color=c.get("font_color"))
            if c.get("number_format"):
                cell.number_format = c["number_format"]
            cell.alignment = Alignment(horizontal=c.get("align") or None,
                                       vertical="top", wrap_text=bool(c.get("wrap")))
            if c.get("fill"):
                cell.fill = PatternFill(fill_type="solid", fgColor=c["fill"])
            rs, cs = c.get("rowspan", 1), c.get("colspan", 1)
            if needs_merge(c):
                ws.merge_cells(start_row=c["row"] + 1, start_column=c["col"] + 1,
                               end_row=c["row"] + rs, end_column=c["col"] + cs)
            n += 1
    for r, h in (sh.get("row_heights") or {}).items():
        ws.row_dimensions[int(r) + 1].height = round(max(12.0, float(h)), 1)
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
    # the file name is NOT written into the sheet (same words, nothing
    # added): the sheet's own name says which document it is
    _ = (pages, filename)
    # RUN T7b: no number or date shows ###, print setup, readable text on fills
    from app.services import excel_fit
    excel_fit.finish(ws)
    return n


def write_layout_check(ws, checks):
    """checks: [(document name, ldoc)] - every printed word left out of a
    cell, with its reason, and every flag the layout raised."""
    from openpyxl.styles import Font
    for k, h in enumerate(("Document", "What", "Detail"), 1):
        ws.cell(row=1, column=k, value=h).font = Font(bold=True)
    r = 2
    for name, ld in checks:
        for f in ld.get("flags") or []:
            ws.cell(row=r, column=1, value=name)
            ws.cell(row=r, column=2, value="check")
            ws.cell(row=r, column=3, value=f)
            r += 1
        from app.services.excel_organized import grouped_exclusions
        for e in grouped_exclusions(ld.get("excluded") or []):
            ws.cell(row=r, column=1, value=name)
            ws.cell(row=r, column=2, value=f"left out (page {e.get('page')})")
            c = ws.cell(row=r, column=3, value=f"{e.get('text')} - {e.get('reason')}")
            if str(e.get("text"))[:1] in ("=", "+", "-", "@"):
                c.data_type = "s"
            r += 1
    return r
