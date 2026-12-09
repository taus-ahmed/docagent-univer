"""RUN T19 phase 2: many documents, one sheet, each document its own block.

Every document of a job is first written ALONE by the ordinary writer (the
workbook a one-document download gives). This module then puts those sheets
together in one of two ways:

  * `stack`     - ONE SHEET (the default, `sheets=combined`): each document's
                  sheet is copied, in upload order, onto `All documents` as a
                  BLOCK starting in column A at the next free row, followed by
                  exactly ONE empty row (the last block too). A block keeps its
                  own columns and rows and nothing else: no title row, no
                  padding to another document's columns. Everything inside it
                  is copied - values, number formats, fonts, fills, borders,
                  alignment, merged cells, row heights, comments, review marks,
                  data validation, and formulas (rewritten to the block's rows).
                  A sheet that would pass Excel's row limit continues on
                  `All documents (2)`, and the Layout check says so.
  * `name_by_file` - DIFFERENT SHEETS (`sheets=per_document`): each document's
                  own sheet, named from its file (unique, at most 31 characters,
                  no character Excel refuses), cell for cell what the
                  one-document download gives.

Column widths on a stacked sheet are each the widest any block needs (capped);
a column is hidden only when every block hides it. Freeze panes are a sheet's,
not a block's, and are not carried onto a stacked sheet; the page set-up is the
first block's. Pictures and charts are not drawn on a document's sheet by any
writer, so none are copied.

`where_table` writes the table the Layout check carries for the job: file
name, sheet, first row, last row of every block.
"""
from __future__ import annotations

import re
from copy import copy

import app.services.paths  # noqa: F401  (engine on sys.path)

#: empty rows after EVERY block on a stacked sheet (the last one too)
GAP_AFTER_BLOCK = 1
#: the stacked sheet's name; an overflow sheet is "All documents (2)" and so on
COMBINED_TITLE = "All documents"
#: Excel's row limit; a block that would pass it starts a new sheet
EXCEL_MAX_ROWS = 1_048_576
#: no stacked column wider than this (characters)
MAX_WIDTH = 100.0

_FORBIDDEN_SHEET = re.compile(r"[\[\]:*?/\\]")


def sheet_name(wb, name, used=(), own=None) -> str:
    """A sheet name from a file name: without its extension and the
    characters Excel refuses, at most 31 characters, unique in `wb` (and
    among `used`). `own`: the current title of the sheet being renamed, which
    it may keep."""
    title = _FORBIDDEN_SHEET.sub("_", (str(name).rsplit(".", 1)[0] or "Document")).strip("'")
    title = (title or "Document")[:31]
    base, k = title, 2
    taken = (set(wb.sheetnames) - {own}) | set(used)
    while title in taken:
        title = f"{base[:28]} {k}"
        k += 1
    return title


def overflow_title(title, part) -> str:
    """`All documents` for part 0, `All documents (2)` for part 1, ..."""
    if part == 0:
        return title
    tail = f" ({part + 1})"
    return title[:31 - len(tail)] + tail


def plan(sources, title=COMBINED_TITLE, max_rows=None, gap=GAP_AFTER_BLOCK) -> list:
    """Where each source sheet lands when stacked under `title`:
    [{"sheet", "first", "last", "height", "part"}] (1-based rows). A block
    that would pass `max_rows` starts the next part at row 1."""
    max_rows = max_rows or EXCEL_MAX_ROWS
    out, r0, part = [], 1, 0
    for src in sources:
        h = max(1, int(src.max_row or 1))
        if r0 > 1 and r0 + h - 1 > max_rows:
            part += 1
            r0 = 1
        out.append({"sheet": overflow_title(title, part), "first": r0, "last": r0 + h - 1,
                    "height": h, "part": part})
        r0 += h + gap
    return out


class _Renames(dict):
    """A sheet-name map that leaves a sheet it does not know as it is."""

    def get(self, k, default=None):
        return dict.get(self, k, k)


def _shift_formula(f, own_title, offset, shifts, renames):
    """`f` with every row reference moved: a reference into this sheet by
    `offset`, into another sheet by that sheet's own offset (`shifts`:
    {title: offset}); sheet names renamed by `renames`. Unchanged when a
    reference leads somewhere unknown (a name, a table)."""
    from app.services.template_import import rewrite

    def rows(sheet, row, _end):
        if sheet is None or sheet == own_title:
            return row + offset
        return row + (shifts or {}).get(sheet, 0)
    new = rewrite(f, rows, _Renames(renames or {}))
    return new if new is not None else f


def _shift_sqref(sqref, offset) -> str:
    from openpyxl.worksheet.cell_range import CellRange, MultiCellRange
    out = []
    for r in sorted(MultiCellRange(str(sqref)).ranges, key=lambda x: (x.min_row, x.min_col)):
        cr = CellRange(str(r))
        cr.shift(row_shift=offset)
        out.append(str(cr))
    return " ".join(out)


def copy_block(src, dst, first, shifts=None, renames=None) -> int:
    """Copies everything of worksheet `src` onto `dst` with its row 1 at
    `first` (1-based). Returns the block's height (`src.max_row`). `shifts`
    and `renames` serve the formulas (see `_shift_formula`)."""
    from openpyxl.cell import MergedCell
    from openpyxl.comments import Comment
    offset = first - 1
    for row in src.iter_rows():
        for c in row:
            if isinstance(c, MergedCell):
                continue
            if c.value is None and not c.has_style and c.comment is None and c.hyperlink is None:
                continue
            t = dst.cell(row=c.row + offset, column=c.column)
            v = c.value
            if isinstance(v, str) and v.startswith("=") and c.data_type == "f":
                v = _shift_formula(v, src.title, offset, shifts, renames)
            t.value = v
            if c.has_style:
                t._style = copy(c._style)
            if c.data_type == "s" and isinstance(v, str):
                t.data_type = "s"            # printed text beginning with = + - @ stays text
            if c.comment is not None:
                t.comment = Comment(c.comment.text, c.comment.author,
                                    height=c.comment.height, width=c.comment.width)
            if c.hyperlink is not None:
                t.hyperlink = copy(c.hyperlink)
    for m in src.merged_cells.ranges:
        dst.merge_cells(start_row=m.min_row + offset, start_column=m.min_col,
                        end_row=m.max_row + offset, end_column=m.max_col)
        # merging redraws the range's edge borders from its first cell; the
        # block keeps the own sheet's borders, covered cells included (a
        # ruled box whose right edge sits on a covered cell)
        for row in src.iter_rows(min_row=m.min_row, max_row=m.max_row,
                                 min_col=m.min_col, max_col=m.max_col):
            for c in row:
                t = dst.cell(row=c.row + offset, column=c.column) if not isinstance(c, MergedCell) \
                    else dst._cells.get((c.row + offset, c.column))
                if t is None and c.has_style:
                    t = MergedCell(dst, row=c.row + offset, column=c.column)
                    dst._cells[(t.row, t.column)] = t
                if t is not None:
                    t._style = copy(c._style)
    for k, d in src.row_dimensions.items():
        if d.height or d.hidden:
            o = dst.row_dimensions[k + offset]
            if d.height:
                o.height = d.height
            if d.hidden:
                o.hidden = True
    for dv in src.data_validations.dataValidation:
        n = copy(dv)
        n.sqref = _shift_sqref(dv.sqref, offset)
        for a in ("formula1", "formula2"):
            f = getattr(dv, a, None)
            if isinstance(f, str) and f.startswith("="):
                setattr(n, a, _shift_formula(f, src.title, offset, shifts, renames))
        dst.data_validations.append(n)
    for cf in src.conditional_formatting:
        where = _shift_sqref(cf.sqref, offset)
        for rule in cf.rules:
            r = copy(rule)
            if r.formula:
                r.formula = [_shift_formula("=" + x, src.title, offset, shifts, renames)[1:]
                             for x in r.formula]
            dst.conditional_formatting.add(where, r)
    return max(1, int(src.max_row or 1))


def stack(wb, sources, names, title=COMBINED_TITLE, index=0, placed=None,
          shifts=None, renames=None, max_rows=None):
    """Stacks the worksheets `sources` (of `wb`, in document order, named
    `names`) onto the sheet `title` created at `index`; removes the sources.
    `placed` is a precomputed `plan` (else computed here); `shifts` /
    `renames` are per source (lists), for formulas that reach other sheets.
    Returns ([{"name", "sheet", "first", "last"}], [notes])."""
    placed = placed or plan(sources, title, max_rows)
    outs, widths, hidden, placements, notes = {}, {}, {}, [], []
    for i, (src, p) in enumerate(zip(sources, placed)):
        out = outs.get(p["sheet"])
        if out is None:
            out = wb.create_sheet(p["sheet"], index + p["part"])
            outs[p["sheet"]] = out
            if p["part"]:
                notes.append(f"The sheet would pass Excel's limit of {EXCEL_MAX_ROWS:,} rows, so the "
                             f"documents from {names[i]} on continue on the sheet '{p['sheet']}'.")
            _page_setup(src, out)
        copy_block(src, out, p["first"],
                   shifts=(shifts or [None] * len(sources))[i],
                   renames=(renames or [None] * len(sources))[i])
        for letter, d in src.column_dimensions.items():
            key = (p["sheet"], letter)
            if d.width:
                widths[key] = max(widths.get(key, 0.0), float(d.width))
            hidden[key] = hidden.get(key, True) and bool(d.hidden)
        placements.append({"name": names[i], "sheet": p["sheet"], "first": p["first"], "last": p["last"]})
    for (sheet, letter), w in widths.items():
        outs[sheet].column_dimensions[letter].width = min(MAX_WIDTH, w)
    for (sheet, letter), h in hidden.items():
        if h:
            outs[sheet].column_dimensions[letter].hidden = True
    for src in sources:
        wb.remove(src)
    return placements, notes


def _page_setup(src, dst):
    """The first block's print set-up on the stacked sheet."""
    try:
        if src.page_setup.orientation:
            dst.page_setup.orientation = src.page_setup.orientation
        if src.page_setup.paperSize:
            dst.page_setup.paperSize = src.page_setup.paperSize
        if src.sheet_properties.pageSetUpPr and src.sheet_properties.pageSetUpPr.fitToPage:
            dst.sheet_properties.pageSetUpPr.fitToPage = True
            dst.page_setup.fitToHeight = src.page_setup.fitToHeight
            dst.page_setup.fitToWidth = src.page_setup.fitToWidth
    except Exception:
        pass


def name_by_file(wb, sources, names) -> list:
    """One sheet per document, named from its file. Returns the placements
    ([{"name", "sheet", "first": 1, "last"}])."""
    out = []
    for src, name in zip(sources, names):
        src.title = sheet_name(wb, name, used=[s.title for s in sources if s is not src], own=src.title)
        out.append({"name": name, "sheet": src.title, "first": 1, "last": max(1, int(src.max_row or 1))})
    return out


def where_table(ws, placements, notes=()) -> None:
    """The Layout check's table of where each document is: file name, sheet,
    first row, last row; then the notes (a sheet that continued), one a line."""
    from openpyxl.styles import Font
    from openpyxl.utils import get_column_letter
    r = 1 if ws.max_row <= 1 and ws.cell(row=1, column=1).value is None else ws.max_row + 2
    ws.cell(row=r, column=1, value="Where each document is").font = Font(bold=True)
    r += 1
    for k, h in enumerate(("Document", "Sheet", "First row", "Last row"), 1):
        ws.cell(row=r, column=k, value=h).font = Font(bold=True)
    for p in placements:
        r += 1
        for k, v in enumerate((p["name"], p["sheet"], p["first"], p["last"]), 1):
            ws.cell(row=r, column=k, value=v)
    for n in notes:
        r += 1
        ws.cell(row=r, column=1, value=n)
    for k, w in ((1, 45.0), (2, 31.0), (3, 10.0), (4, 10.0)):
        col = ws.column_dimensions[get_column_letter(k)]
        col.width = max(float(col.width or 0), w)


def remap_note(note, old_title, new_title, offset) -> str:
    """A reader's note naming `old_title!B7` now names the cell's new place."""
    m = re.match(r"^(.*?)!([A-Z]{1,3})(\d+)(: .*)$", str(note), re.S)
    if not m or m[1] != old_title:
        return note
    return f"{new_title}!{m[2]}{int(m[3]) + offset}{m[4]}"
