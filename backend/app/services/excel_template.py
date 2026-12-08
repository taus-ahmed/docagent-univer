"""RUN T16, phase 4: the download that looks like the client's own file.

`write_template_workbook` writes one tab per template sheet with the ordinary
slot writer, then puts back what a grid may carry beyond text and style:
formulas (moved to where the rows really are), number formats, row heights,
hidden rows and columns, frozen panes, page set-up. A template with none of
these is written exactly as `_write_excel` writes it.
"""
from __future__ import annotations

import datetime as dt
import re

import app.services.paths  # noqa: F401  (engine on sys.path)

_CURRENCY = re.compile(r"[$€£¥₹]|\b(?:USD|EUR|GBP|CAD|AUD|JPY|INR|CHF|MXN)\b")


class _View:
    """A stored result as ONE sheet of a several-sheet template sees it."""

    def __init__(self, doc, ed):
        self._doc, self._ed = doc, ed

    def __getattr__(self, k):
        return getattr(self._doc, k)

    def get_extracted_data(self):
        return self._ed


def write_template_workbook(wb, ws, docs, grid, openpyxl_mod, regions=None, **kw):
    """Every sheet of `grid` into `wb` (its first tab is `ws`). Returns the
    notes for the reader (formats that could not be used)."""
    from app.services.excel_slot import _write_excel
    from app.services.template_parsing import _analyse_template_regions
    from template_sheets import is_multi, sheet_view, sheets_of
    parts = sheets_of(grid)
    multi = is_multi(grid)
    done, notes = [], []
    for i, (name, g) in enumerate(parts):
        sheet = ws if i == 0 else wb.create_sheet()
        title = name if multi else str(g.get("sheetName") or "").strip()
        if title:
            sheet.title = re.sub(r"[\[\]:*?/\\]", " ", title)[:31] or sheet.title
        views = [_View(d, sheet_view(d.get_extracted_data(), i)) for d in docs] if multi else docs
        trace = []
        kw2 = dict(kw)
        if _special(g):
            kw2["trace"] = trace
        reg = regions if regions is not None and not multi else _analyse_template_regions(g)
        _write_excel(sheet, views, g, reg, openpyxl_mod, continuous=not multi, **kw2)
        done.append((name, sheet, g, trace))
    for name, sheet, g, trace in done:
        if trace:
            notes += _finish(sheet, g, trace, {n: (s, t) for n, s, _g, t in done}, name)
    return notes


def add_format_notes(wb, notes):
    """The notes of `write_template_workbook`, at the foot of the Legend."""
    if not notes or "Legend" not in wb.sheetnames:
        return
    ws = wb["Legend"]
    r = ws.max_row + 2
    ws.cell(row=r, column=1, value="Number formats not taken from your template")
    from openpyxl.styles import Font
    ws.cell(row=r, column=1).font = Font(bold=True)
    for n in notes[:50]:
        r += 1
        ws.cell(row=r, column=1, value=n)
    if len(notes) > 50:
        ws.cell(row=r + 1, column=1, value=f"and {len(notes) - 50} more")


def _special(g) -> bool:
    return bool(g.get("imported") or g.get("formulas") or any(
        isinstance(c, dict) and (c.get("style") or {}).get("numberFormat") for c in (g.get("cells") or {}).values()))


def _rowmap(t):
    """Template row (0-based) -> output row, for one written document."""
    def place(r, end=False):
        for b in t["bands"]:
            if b["start"] <= r <= b["end"]:
                first, n = b["first"], b["count"]
                if n == 0:
                    return first
                return first + (n - 1 if end else min(r - b["start"], n - 1))
        return t["offset"] + t["row"](r)
    return place


def _finish(ws, g, trace, sheets, name):
    from app.services.template_import import rewrite, safe_formula
    from openpyxl.cell import MergedCell
    notes = []
    cells = g.get("cells") or {}
    formats = {}
    for k, c in cells.items():
        f = isinstance(c, dict) and (c.get("style") or {}).get("numberFormat")
        if f and f != "General":
            r, col = map(int, k.split(","))
            formats[(r, col)] = str(f)
    for d, t in enumerate(trace):
        place = _rowmap(t)
        # number formats: a field's own cell, a table column's first drawn row
        for (r, c), fmt in formats.items():
            band = next((b for b in t["bands"] if b["start"] <= r <= b["end"]
                         and b["c1"] <= c <= b["c2"]), None)
            if band is None and t.get("follows"):
                continue
            per = band.get("per", 1) if band else 1
            rows = [place(r)] if band is None else range(
                band["first"] + r - band["start"], band["first"] + band["count"], per) if per > 1 else (
                range(band["first"], band["first"] + band["count"]) if r == band["start"] else [])
            for rr in rows:
                cell = ws.cell(row=rr + 1, column=c + 1)
                if isinstance(cell, MergedCell) or cell.value is None:
                    continue
                why = _apply_format(cell, fmt, t.get("order"))
                if why:
                    notes.append(f"{ws.title}!{cell.coordinate}: {why}")
        # formulas
        for k, f in (g.get("formulas") or {}).items():
            try:
                r, c = map(int, k.split(","))
            except ValueError:
                continue
            if not safe_formula(f):
                continue
            band = next((b for b in t["bands"] if b["start"] <= r <= b["end"]
                         and b["c1"] <= c <= b["c2"]), None)

            def rows(sheet, row, end, rec=None, r=r, d=d, place=place):
                tr = row - 1
                if sheet is not None and sheet != name:
                    other = sheets.get(sheet)
                    if not other or d >= len(other[1]):
                        return None
                    return _rowmap(other[1][d])(tr, end) + 1
                if rec is not None and tr == r:
                    return rec + 1
                return place(tr, end) + 1
            titles = {n: s[0].title for n, s in sheets.items()}
            targets = [(place(r), None)] if band is None else [
                (rr, rr) for rr in range(band["first"] + (r - band["start"] if band.get("per", 1) > 1 else 0),
                                         band["first"] + band["count"], band.get("per", 1))]
            for rr, rec in targets:
                cell = ws.cell(row=rr + 1, column=c + 1)
                if isinstance(cell, MergedCell):
                    continue
                st = (cells.get(k) or {}).get("style") or {}
                new = rewrite(f, lambda s, n, e, rec=rec: rows(s, n, e, rec), titles)
                if new is None:
                    continue
                cell.value = new
                if st:
                    from app.services.excel_cells import _apply_cell_style
                    _apply_cell_style(cell, st, None)
                if st.get("numberFormat"):
                    cell.number_format = st["numberFormat"]
        for r, h in (g.get("rowHeights") or {}).items():
            try:
                r = int(r)
                if not t.get("follows") and not any(b["start"] <= r <= b["end"] for b in t["bands"]):
                    ws.row_dimensions[place(r) + 1].height = min(float(h), 409)
            except (TypeError, ValueError):
                continue
        for r in (g.get("hiddenRows") or []) if not t.get("follows") else ():
            ws.row_dimensions[place(int(r)) + 1].hidden = True
    from openpyxl.utils import get_column_letter
    for c in g.get("hiddenCols") or []:
        ws.column_dimensions[get_column_letter(int(c) + 1)].hidden = True
    if re.fullmatch(r"[A-Z]{1,3}\d{1,4}", str(g.get("freeze") or "")):
        ws.freeze_panes = g["freeze"]
    page = g.get("page") or {}
    if page.get("landscape"):
        ws.page_setup.orientation = "landscape"
    if page.get("paper"):
        try:
            ws.page_setup.paperSize = int(page["paper"])
        except (TypeError, ValueError):
            pass
    if page.get("fitWidth"):
        ws.sheet_properties.pageSetUpPr.fitToPage = True
        ws.page_setup.fitToHeight = 0
    return notes


def _apply_format(cell, fmt, order=None):
    """Gives the cell the template's number format, or says why not."""
    from openpyxl.styles.numbers import is_date_format
    v = cell.value
    if isinstance(v, bool) or fmt in ("General", "@"):
        return None
    if isinstance(v, (dt.date, dt.datetime)):
        if is_date_format(fmt):
            cell.number_format = fmt
            return None
        return "the template formats this cell as a number; the document has a date, shown as printed"
    if isinstance(v, (int, float)):
        if is_date_format(fmt):
            return "the template formats this cell as a date; the document has a number, shown as printed"
        had = cell.number_format or "General"
        if ("%" in had) != ("%" in fmt):
            return ("the template shows this cell as a percentage; the document prints no % sign" if "%" in fmt
                    else "the document prints a percentage, shown as printed")
        a, b = set(_CURRENCY.findall(had)), set(_CURRENCY.findall(fmt))
        if a and b and a != b:
            return f"the template's currency differs from the one the document prints ({', '.join(sorted(a))})"
        cell.number_format = fmt
        return None
    if isinstance(v, str) and is_date_format(fmt) and not v.startswith("="):
        from app.services.excel_cells import excel_date
        d, _note = excel_date(v, "Date", order)          # the template says it is a date
        if d is not None:
            cell.value, cell.number_format = d, fmt
            return None
    if isinstance(v, str) and not v.startswith("=") and re.search(r"[0#]", fmt) and re.search(r"\d", v):
        return "the document's value could not be turned into a number or a date, shown as printed"
    return None
