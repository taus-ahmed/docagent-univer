"""RUN T16, phase 4: a client's own Excel (or CSV) file becomes a template.

`import_file(name, data)` reads the file with openpyxl and answers

    {"grid": <what the editor saves>, "findings": [...], "questions": [...],
     "warnings": [plain words], "name": suggested name}

and raises `ImportRefused(message, code)` with a sentence for the person when
the file is not one a template is made from. Nothing is stored here, nothing
in the file is run, and no link in it is followed.

Grid keys this adds (all optional, an old template has none):
  formulas   {"r,c": "=..."}  kept as formulas in the output, never filled in
  examples   {"r,c": "text"}  sample values, shown grey, never written
  noFill     ["r,c"]          empty cells the person said not to fill
  rowHeights {"r": points}, freeze "A2", hiddenRows/hiddenCols [n], page {...}
  imported   True             the download looks like the client's file
  structureOnly True          RUN T18: the file held data and it was taken out
  fill       {"r,c": "r,c"}   a cell to fill in -> the label that names it (and
                              "r,c,r,c": the label and the column's heading)
  emptied    {"r,c": "text"}  what stood in a cell; for the preview, not saved
A file with several sheets is {"sheets": [{"name", ...the same}]}.
"""
from __future__ import annotations

import csv
import datetime as dt
import io
import re
import zipfile

import app.services.paths  # noqa: F401  (engine on sys.path)

MAX_BYTES = 5 * 1024 * 1024
MAX_UNPACKED = 60 * 1024 * 1024
MAX_RATIO = 200                 # one entry's unpacked / packed size
MAX_ENTRIES = 2000
MAX_SHEETS = 20
MAX_CELLS = 20000
MAX_ROWS, MAX_COLS = 500, 60    # of a template sheet, example rows taken out
KEEP_EXAMPLES = 5               # example rows a table keeps on the sheet
LISTED = 40                     # findings listed one by one


class ImportRefused(ValueError):
    def __init__(self, message, code="unsupported"):
        super().__init__(message)
        self.code = code


# -- formulas ------------------------------------------------------------------
#: anything that reads outside the file or starts something
_REACHES_OUT = re.compile(
    r"\[\d+\]|\.xl\w{1,3}\b|://|\\\\|\||\b(?:WEBSERVICE|FILTERXML|HYPERLINK|RTD|CALL|REGISTER(?:\.ID)?|EXEC|"
    r"IMPORT\w+|CUBE\w+|DDE\w*|SQL\.REQUEST|INDIRECT|ENCODEURL|IMAGE|STOCKHISTORY|PY)\s*\(", re.I)
_REF = re.compile(r"^(?:(?P<sheet>'(?:[^']|'')+'|[A-Za-z0-9_.]+)!)?\$?(?P<c1>[A-Za-z]{1,3})\$?(?P<r1>\d+)"
                  r"(?::\$?(?P<c2>[A-Za-z]{1,3})\$?(?P<r2>\d+))?$")
_COLS = re.compile(r"^(?:(?:'(?:[^']|'')+'|[A-Za-z0-9_.]+)!)?\$?[A-Za-z]{1,3}:\$?[A-Za-z]{1,3}$")


def safe_formula(f) -> bool:
    f = str(f or "")
    return f.startswith("=") and len(f) <= 2000 and not _REACHES_OUT.search(f)


def quoted(sheet) -> str:
    return "'" + sheet.replace("'", "''") + "'"


def rewrite(formula, rows, sheets=None, cols=None):
    """`formula` with every row number passed through
    `rows(sheet or None, row, end)` (1-based; `end` for the second corner of a
    range), and, when `cols` is given, every column through
    `cols(sheet or None, col)` (1-based; RUN T19). `sheets` maps sheet names.
    None when a reference leads nowhere."""
    from openpyxl.formula import Tokenizer
    from openpyxl.utils import column_index_from_string as idx, get_column_letter as L
    try:
        tok = Tokenizer(formula)
    except Exception:
        return None

    def corner(part, name, end):
        m = re.match(r"^(\$?)([A-Za-z]{1,3})(\$?)(\d+)$", part)
        r = rows(name, int(m[4]), end)
        if r is None:
            return None
        c = m[2]
        if cols is not None:
            n = cols(name, idx(c.upper()))
            if n is None:
                return None
            c = L(n)
        return m[1] + c + m[3] + str(r)
    out = ["="]
    for t in tok.items:
        v = t.value
        if t.type == "OPERAND" and t.subtype == "RANGE":
            m = _REF.match(v)
            if not m:
                if not _COLS.match(v):
                    return None            # a name or a table nothing here knows
                out.append(v)
                continue
            sh = m["sheet"]
            name = sh.strip("'").replace("''", "'") if sh else None
            new = name
            if sheets is not None and name is not None:
                new = sheets.get(name)
                if new is None:
                    return None
            parts = v.split("!")[-1].split(":")
            a = corner(parts[0], name, False)
            if a is None:
                return None
            v = a
            if m["c2"]:
                b = corner(parts[1], name, True)
                if b is None:
                    return None
                # a range whose rows fell together keeps its corners in order
                ra, rb = int(re.search(r"\d+$", a)[0]), int(re.search(r"\d+$", b)[0])
                if rb < ra:
                    b = re.sub(r"\d+$", str(ra), b)
                v += ":" + b
            if new is not None:
                v = quoted(new) + "!" + v
        out.append(v)
    return "".join(out)


def _tables_to_cells(f, row, tables, names):
    """A formula with table words (`Items[Amount]`, `[@Qty]`) and workbook
    names written as plain cell addresses."""
    from openpyxl.utils import get_column_letter as L, range_boundaries as RB

    def col(t, name):
        heads = [c.name for c in t.tableColumns]
        return L(RB(t.ref)[0] + heads.index(name)) if name in heads else None

    inside = next((t for t in tables if RB(t.ref)[1] <= row <= RB(t.ref)[3]), None)

    def here(m):
        t = next((x for x in tables if x.name == m.group(1)), inside)
        c = col(t, m.group(2)) if t is not None else None
        return f"{c}{row}" if c else m.group(0)

    f = re.sub(r"(?:(\w+)\[)?\[#This Row\],\s*\[([^\]]+)\]\]", here, f)
    f = re.sub(r"(\w*)\[@\[?([^\]\[]+)\]?\]", here, f)

    def whole(m):
        t = next((x for x in tables if x.name == m.group(1)), None)
        c = col(t, m.group(2)) if t is not None else None
        if not c:
            return m.group(0)
        _c1, r1, _c2, r2 = RB(t.ref)
        return f"{c}{r1 + 1}:{c}{r2 - (t.totalsRowCount or 0)}"
    f = re.sub(r"(\w+)\[([^\]\[#@]+)\]", whole, f)
    for n, ref in names.items():
        f = re.sub(rf"(?<![\w.!'\"]){re.escape(n)}(?![\w.(!'\"])", lambda _m, ref=ref: ref, f)
    return f


# -- the file ------------------------------------------------------------------
_HELP = "Open it in Excel, choose File, Save As, and save it as an Excel workbook (.xlsx), then upload that."


def _ext(name):
    m = re.search(r"\.([A-Za-z0-9]+)$", name or "")
    return m.group(1).lower() if m else ""


def _check_zip(data):
    """Refuses a file that is not a workbook or is built to exhaust memory.
    Sizes are the archive's own claims AND counted again while unpacking."""
    if not data.startswith(b"PK"):
        if data[:8] == b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1":
            raise ImportRefused("This file is password-protected or in the old Excel format. "
                                "Remove the password and save it as .xlsx, then upload it again.", "protected")
        raise ImportRefused("This is not an Excel file, although its name says so. " + _HELP, "not_excel")
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
        infos = z.infolist()
    except Exception:
        raise ImportRefused("This Excel file is damaged and cannot be opened.", "damaged")
    big = ImportRefused("This file unpacks to far more data than a template needs. "
                        "Please upload a smaller copy with only the headings and a few example rows.", "too_big")
    if len(infos) > MAX_ENTRIES or sum(i.file_size for i in infos) > MAX_UNPACKED:
        raise big
    total = 0
    for i in infos:
        if i.file_size > 1_000_000 and i.file_size > MAX_RATIO * max(1, i.compress_size):
            raise big
        tail = b""
        try:
            with z.open(i) as fh:
                while True:
                    b = fh.read(1 << 16)
                    if not b:
                        break
                    total += len(b)
                    if total > MAX_UNPACKED:
                        raise big
                    if i.filename.lower().endswith((".xml", ".rels")) and b"<!" in tail + b and (
                            b"<!ENTITY" in tail + b or b"<!DOCTYPE" in tail + b):
                        raise ImportRefused("This Excel file holds something unsafe and was not opened.", "unsafe")
                    tail = b[-10:]
        except ImportRefused:
            raise
        except Exception:
            raise ImportRefused("This Excel file is damaged or password-protected and cannot be opened.", "damaged")
    names = {i.filename.lower() for i in infos}
    if "xl/workbook.xml" not in names:
        raise ImportRefused("This is not an Excel workbook. " + _HELP, "not_excel")
    return names


def import_file(name, data, keep=False):
    """`keep`: every cell stays as it is typed (RUN T18)."""
    ext = _ext(name)
    if not data:
        raise ImportRefused("This file is empty.", "empty")
    if len(data) > MAX_BYTES:
        raise ImportRefused(f"This file is larger than {MAX_BYTES // (1024 * 1024)} MB. A template needs only the "
                            "headings and a few example rows; please upload a smaller copy.", "too_big")
    if ext == "csv":
        return _csv(name, data, keep)
    if ext in ("xls", "xlsb", "xlt", "ods", "numbers"):
        raise ImportRefused(f"Files ending in .{ext} cannot be read. {_HELP}", "old_format")
    if ext not in ("xlsx", "xlsm", "xltx", "xltm"):
        raise ImportRefused("Please upload an Excel file (.xlsx) or a CSV file. To start from a PDF or a picture, "
                            "use 'Start from a sample document'.", "unsupported")
    return _workbook(name, data, _check_zip(data), keep)


def _title(name):
    base = re.sub(r"\.[A-Za-z0-9]+$", "", re.split(r"[\\/]", name or "")[-1])
    return re.sub(r"[_\s]+", " ", base).strip()[:100] or "My template"


def _csv(name, data, keep=False):
    text = None
    for enc in ("utf-8-sig", "cp1252"):
        try:
            text = data.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    if text is None or "\x00" in text:
        raise ImportRefused("This is not a CSV file, although its name says so.", "not_csv")
    sample = text[:4000]
    try:
        delim = csv.Sniffer().sniff(sample, ",;\t|").delimiter
    except Exception:
        delim = ";" if sample.count(";") > sample.count(",") else ","
    try:
        rows = [r for r in csv.reader(io.StringIO(text), delimiter=delim) if any(x.strip() for x in r)]
    except csv.Error:
        raise ImportRefused("This CSV file could not be read.", "damaged")
    if rows and not keep:
        got = _csv_with_data(name, rows)
        if got:
            return got
    if not rows or len([x for x in rows[0] if x.strip()]) < 2:
        raise ImportRefused("This CSV file has no heading row to make a template from. "
                            "Its first line should be the column headings.", "no_headings")
    if len(rows[0]) > MAX_COLS:
        raise ImportRefused(f"This file has more than {MAX_COLS} columns.", "too_big")
    g = {"cells": {}, "colWidths": [], "merges": {}, "repeatRows": [], "examples": {}, "imported": True, "readTables": 2}
    for c, h in enumerate(rows[0]):
        if h.strip():
            g["cells"][f"0,{c}"] = {"value": h.strip()[:500], "style": {"bold": True, "borderAll": True}}
    for r, row in enumerate(rows[1:3], 1):
        for c, v in enumerate(row[:len(rows[0])]):
            if v.strip():
                g["examples"][f"{r},{c}"] = v.strip()[:200]
    g["regions"] = [{"type": "table", "r1": 0, "c1": 0, "r2": 10, "c2": len(rows[0]) - 1, "orientation": "rows",
                     "skipBlank": True, "name": ""}]
    return {"grid": g, "findings": findings(g), "questions": [], "name": _title(name),
            "warnings": (["Only the first two rows under the headings are shown, as examples."]
                         if len(rows) > 3 else [])}


def _csv_with_data(name, rows):
    """A CSV that is more than one table: read as a filled-in sheet (RUN T18).
    None when its first line is an ordinary row of headings."""
    from app.services.template_structure import FIGURE, kind
    if len([x for x in rows[0] if x.strip()]) > 1 and not any(kind(x) in FIGURE for x in rows[0] if x.strip()) \
            and all(len([x for x in r if x.strip()]) <= len(rows[0]) for r in rows) and not (
            len([x for x in rows[0] if x.strip()]) == 2 and len(rows[0]) > 2):
        return None
    if sum(map(len, rows)) > MAX_CELLS or max(map(len, rows)) > MAX_COLS:
        return None
    import openpyxl
    wb = openpyxl.Workbook()
    wb.active.title = "Sheet1"
    for r, row in enumerate(rows, 1):
        for c, v in enumerate(row, 1):
            if v.strip():
                cell = wb.active.cell(row=r, column=c)
                cell.value, cell.data_type = v.strip()[:500], "s"
    b = io.BytesIO()
    wb.save(b)
    out = _workbook(name, b.getvalue(), set())
    return out if any(x[1].get("structureOnly") for x in _parts(out["grid"])) else None


def _parts(grid):
    from template_sheets import sheets_of
    return sheets_of(grid)


_THEME = ["FFFFFF", "000000", "E7E6E6", "44546A", "4472C4", "ED7D31", "A5A5A5", "FFC000", "5B9BD5", "70AD47"]


def _colour(c):
    if c is None:
        return None
    try:
        if c.type == "rgb" and isinstance(c.rgb, str) and len(c.rgb) == 8:
            return "#" + c.rgb[2:].lower()
        if c.type == "theme" and 0 <= int(c.theme) < len(_THEME):
            h, t = _THEME[int(c.theme)], float(c.tint or 0)
            v = [int(h[i:i + 2], 16) for i in (0, 2, 4)]
            v = [round(x + (255 - x) * t) if t > 0 else round(x * (1 + t)) for x in v]
            return "#" + "".join(f"{x:02x}" for x in v)
    except Exception:
        pass
    return None


def _style(cell):
    s, f = {}, cell.font
    if f is not None:
        for k, on in (("bold", f.b), ("italic", f.i), ("underline", f.u), ("strike", f.strike)):
            if on:
                s[k] = True
        if f.sz and float(f.sz) != 11:
            s["fontSize"] = int(f.sz) if float(f.sz).is_integer() else float(f.sz)
        if f.name and f.name not in ("Calibri", "Aptos Narrow"):
            s["fontFamily"] = f.name
        col = _colour(f.color)
        if col and col != "#000000":
            s["fontColor"] = col
    if cell.fill is not None and cell.fill.fill_type == "solid":
        col = _colour(cell.fill.fgColor)
        if col:
            s["bgColor"] = col
    a = cell.alignment
    if a is not None:
        if a.horizontal in ("left", "center", "right"):
            s["align"] = a.horizontal
        if a.wrap_text:
            s["wrap"] = True
    b = cell.border
    sides = {k: getattr(b, k).style for k in ("left", "right", "top", "bottom")
             if getattr(b, k, None) is not None and getattr(b, k).style}
    if len(sides) == 4 and set(sides.values()) == {"thin"}:
        s["borderAll"] = True
    elif sides:
        s["borders"] = sides
    if cell.number_format and cell.number_format != "General":
        s["numberFormat"] = cell.number_format
    return s


def _shown(v):
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    if isinstance(v, dt.datetime):
        return v.strftime("%Y-%m-%d" if not (v.hour or v.minute) else "%Y-%m-%d %H:%M")
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v)[:500]


_TOTAL = re.compile(r"\b(?:sub-?\s?totals?|grand total|totals?|balance due|amount due|closing balance)\b", re.I)
_AGGREGATE = re.compile(r"=\s*(?:SUM|SUBTOTAL|AVERAGE|COUNTA?|MAX|MIN)\(", re.I)


class _Sheet:
    """One worksheet being read. Rows and columns are 0-based."""

    def __init__(self, ws, names, warnings):
        self.ws, self.warn, self.value, self.formula, self.style = ws, warnings, {}, {}, {}
        self.tables = list(ws.tables.values())
        hid_r = {r - 1 for r, d in ws.row_dimensions.items() if d.hidden}
        hid_c = set()
        for d in ws.column_dimensions.values():
            if d.hidden:
                hid_c |= set(range((d.min or 1) - 1, min(d.max or d.min or 1, 16384)))
        self.hidden = (hid_r, hid_c)
        seen, dropped = 0, []
        if ws.max_row * ws.max_column > 2_000_000:
            raise ImportRefused(f"Sheet '{ws.title}' is far larger than a template. Please upload a copy with only "
                                "the headings and a few example rows.", "too_big")
        for row in ws.iter_rows():
            for cell in row:
                v = cell.value
                if v is None and not cell.has_style:
                    continue
                r, c = cell.row - 1, cell.column - 1
                seen += v is not None
                if seen > MAX_CELLS:
                    raise ImportRefused(f"This workbook has more than {MAX_CELLS:,} filled cells. Please upload a copy "
                                        "with only the headings and a few example rows.", "too_big")
                if c < MAX_COLS:
                    st = _style(cell)
                    if st:
                        self.style[(r, c)] = st
                if v is None or r in hid_r or c in hid_c:
                    continue
                if not isinstance(v, (str, int, float, bool, dt.date, dt.time)):
                    v = getattr(v, "text", None)          # an array formula
                    if not (isinstance(v, str) and v.startswith("=")):
                        dropped.append(cell.coordinate)
                        self.formula[(r, c)] = None
                        continue
                if isinstance(v, str) and v.startswith("=") and len(v) > 1:
                    if not safe_formula(v):
                        dropped.append(cell.coordinate)
                        self.formula[(r, c)] = None
                        continue
                    self.formula[(r, c)] = _tables_to_cells(v, cell.row, self.tables, names)
                elif str(v).strip():
                    self.value[(r, c)] = v
        if dropped:
            warnings.append(f"Sheet '{ws.title}': the formula in {_list(dropped)} was left out because it reads from "
                            "outside this file or cannot be kept. That cell stays empty.")
        self.merges = [(m.min_row - 1, m.min_col - 1, m.max_row - 1, m.max_col - 1) for m in ws.merged_cells.ranges]
        self.regions, self.examples, self.questions, self.shape = [], set(), [], None

    def fresh(self):
        self.regions, self.examples, self.questions = [], set(), []

    def used(self):
        return set(self.value) | set(self.formula)

    def words(self, r, c):
        v = self.value.get((r, c))
        return v if isinstance(v, str) else None

    def row(self, r):
        return sorted(c for rr, c in self.used() if rr == r)

    def _box(self, ref):
        from openpyxl.utils import range_boundaries
        c1, r1, c2, r2 = range_boundaries(ref)
        return r1 - 1, c1 - 1, r2 - 1, c2 - 1

    # -- tables, strongest sign first --------------------------------------
    def find_tables(self):
        self.find_named()
        self.find_headings()

    def find_named(self):
        for t in self.tables:                                # 1. an Excel table
            r1, c1, r2, c2 = self._box(t.ref)
            if t.tableStyleInfo is not None and t.tableStyleInfo.name:
                for c in range(c1, c2 + 1):           # its look is not on the cells
                    s = self.style.setdefault((r1, c), {})
                    for k, v in (("bold", True), ("bgColor", "#4472c4"), ("fontColor", "#ffffff")):
                        s.setdefault(k, v)
            nm = t.displayName or ""
            self._table(r1, c1, r2 - (t.totalsRowCount or 0), c2, "" if re.fullmatch(r"Table_?\d*", nm) else nm)
        if self.ws.auto_filter is not None and self.ws.auto_filter.ref:      # 2. a filter
            r1, c1, r2, c2 = self._box(self.ws.auto_filter.ref)
            if not self._taken(r1, c1, r2, c2):
                self._table(r1, c1, max(self._body_end(r1, range(c1, c2 + 1)), r1 + 1), c2, "")

    def find_headings(self):
        for r in sorted({r for r, _c in self.used()}):       # 3. headings with rows beneath
            runs = self._heading_runs(r)
            if not runs:
                continue
            if len(runs) > 1 and all(len(x) == 1 for x in runs):             # A, C, E
                cols = [x[0] for x in runs]
                if len(cols) >= 3 or self._filled(r + 1, cols) > 1:
                    self._table(r, cols[0], self._body_end(r, range(cols[0], cols[-1] + 1)), cols[-1], "")
                continue
            ends = [self._body_end(r, run) for run in runs]
            for run, end in zip(runs, ends):
                if len(run) >= 2:
                    self._table(r, run[0], end, run[-1], "")
            two = [x for x in runs if len(x) >= 2]
            if len(two) == 2 and len(runs) == 2 and min(map(len, two)) == 2 and two[1][0] - two[0][-1] == 2 \
                    and ends[0] == ends[1] and not (self._title(r, two[0][0]) and self._title(r, two[1][0])):
                whole = {"type": "table", "r1": r, "c1": two[0][0], "r2": ends[0], "c2": two[1][-1],
                         "orientation": "rows", "skipBlank": True, "name": ""}
                self.questions.append({"row": r, "text": "Is this one table with a gap in the middle, or two tables "
                                       "side by side?", "one": [whole], "two": [g for g in self.regions if g["r1"] == r],
                                       "columns": [[self.words(r, c) for c in x] for x in two]})

    def _title(self, r, c):
        near = [x for x in self.row(r - 1) if c - 1 <= x <= c + 1] if r else []
        return (self.words(r - 1, c) or "").strip() if near == [c] else ""

    def _taken(self, r1, c1, r2, c2):
        return any(g["r1"] <= r2 and r1 <= g["r2"] and g["c1"] <= c2 and c1 <= g["c2"] for g in self.regions)

    def _filled(self, r, cols):
        return sum((r, c) in self.value or (r, c) in self.formula for c in cols)

    def _table(self, r1, c1, r2, c2, name):
        r2 = max(r2, r1 + 1)
        if c2 > c1 and not self._taken(r1, c1, r2, c2):
            self.regions.append({"type": "table", "r1": r1, "c1": c1, "r2": r2, "c2": c2, "orientation": "rows",
                                 "skipBlank": True, "name": (name or self._title(r1, c1))[:60]})
            self.examples |= {(r, c) for r, c in self.value if r1 < r <= r2 and c1 <= c <= c2}

    def _bold(self, r, c):
        s = self.style.get((r, c), {})
        return bool(s.get("bold") or (s.get("bgColor") not in (None, "#ffffff")))

    def _typed(self, r, c):
        return (r, c) in self.formula or ((r, c) in self.value and self.words(r, c) is None)

    def _heading_runs(self, r):
        """Groups of neighbouring heading cells when row `r` heads a table."""
        cols = self.row(r)
        if len(cols) < 2 or any(self.words(r, c) is None for c in cols) or any(
                g["r1"] <= r <= g["r2"] and g["c1"] <= c <= g["c2"] for g in self.regions for c in cols):
            return []
        if any(self.words(r, c).rstrip().endswith((":", "?")) for c in cols) or _TOTAL.match(self.words(r, cols[0])):
            return []
        if sum((r - 1, c) in self.value and self._bold(r - 1, c) == self._bold(r, c) for c in cols) > 1:
            return []                                  # inside a list of rows
        below = [c for c in cols if (r + 1, c) in self.value or (r + 1, c) in self.formula]
        styled = all(self._bold(r, c) for c in cols) and not (below and all(self._bold(r + 1, c) for c in below))
        if below and not styled:
            if not any(self._typed(r + 1, c) for c in cols):
                return []
            if len(cols) == 2 and (not self._bold(r, cols[1]) and self._bold(r, cols[0])):
                return []                              # label | value pairs
        if not below and not styled and not (len(cols) >= 3 and r == max(rr for rr, _c in self.value)):
            return []                                  # left to the template's own rules
        runs = []
        for c in cols:
            if runs and c == runs[-1][-1] + 1:
                runs[-1].append(c)
            else:
                runs.append([c])
        # a heading merged across columns fills the columns it covers
        wide = {(m[0], c) for m in self.merges for c in range(m[1], m[3] + 1)}
        joined = []
        for x in runs:
            if joined and all((r, c) in wide or c in self.hidden[1] for c in range(joined[-1][-1] + 1, x[0])):
                joined[-1] += x
            else:
                joined.append(list(x))
        return joined

    def _body_end(self, r, cols):
        """The last row of the table headed by row `r` in `cols`."""
        cols = list(cols)
        end = r
        last = max(rr for rr, _c in self.used())
        for rr in range(r + 1, min(max(last, r + 12), r + 5000) + 1):
            n = self._filled(rr, cols)
            first = next((self.words(rr, c) for c in cols if self.words(rr, c)), "") or ""
            agg = [c for c in cols if _AGGREGATE.match(self.formula.get((rr, c)) or "")
                   and not _AGGREGATE.match(self.formula.get((rr + 1, c)) or "")]
            if n and ((_TOTAL.search(first) and (n < len(cols) or agg or len(cols) == 2)) or (agg and n <= len(agg) + 1)):
                return rr - 1 if rr > r + 1 else r
            if n == 0:
                drawn = any(k in self.style.get((rr, c), {}) for c in cols for k in ("borderAll", "borders", "numberFormat"))
                if drawn:
                    end = rr
                    continue
                if end > r:
                    return end                          # the rows ended
                nxt = next((x for x in range(rr + 1, last + 1) if self._filled(x, cols)), None)
                if nxt is None:
                    return r + 10                       # headings only
                f2 = next((self.words(nxt, c) for c in cols if self.words(nxt, c)), "") or ""
                agg2 = any(_AGGREGATE.match(self.formula.get((nxt, c)) or "") for c in cols)
                return nxt - 1 if _TOTAL.search(f2) or agg2 else max(r + 1, nxt - 2)
            if n == 1 and len(cols) > 2 and self._bold(rr, cols[0]):
                return end if end > r else max(r + 1, rr - 1)     # the title of the next part
            end = rr
        return end if end > r else r + 10

    # -- example values in label | value pairs ------------------------------
    def find_examples(self):
        for (r, c), v in sorted(self.value.items(), key=lambda x: x[0]):
            if not c or any(g["r1"] <= r <= g["r2"] and g["c1"] <= c <= g["c2"] for g in self.regions):
                continue
            left = self.words(r, c - 1)
            if left is None or (r, c - 1) in self.examples:
                continue
            if not isinstance(v, str):
                self.examples.add((r, c))
            elif v.rstrip().endswith(":"):
                continue
            elif left.rstrip().endswith(":"):
                self.examples.add((r, c))
            elif self._bold(r, c - 1) and not self._bold(r, c) and self.words(r, c + 1) is None:
                self.examples.add((r, c))

    # -- the sheet as the editor saves it ------------------------------------
    def empty_template(self):
        """The tables and examples of a file that is a template already."""
        self.fresh()
        self.find_tables()
        self.find_examples()

    def filled(self):
        """RUN T18: the file holds a document's data; only its shape is kept."""
        from app.services.template_structure import Structure
        self.fresh()
        self.find_named()
        self.shape = Structure(self).read(self.regions)
        self.regions, self.examples = self.shape.regions, self.shape.examples

    def grid(self, sheet_names, typed=False):
        """`sheet_names`: {a sheet's name in the file: its name in the template}"""
        sh = self.shape
        if typed:
            self.fresh()
        if sh:
            # RUN T19 (0B, class C): a filled-in file keeps only the rows the
            # template needs - its labels, headings, formulas, cells to fill
            # in and one example row per table. Rows that only held data go;
            # a run of rows between two kept ones becomes ONE empty row (the
            # gap stays if it was one row); nothing empty leads.
            kept = sorted(self._needed_rows(sh))
            content = {r for r, _c in self.used()}
            at, nxt = {}, 0
            for i, r in enumerate(kept):
                if i:
                    # rows that only held data go without a trace; a blank row
                    # of the file between two kept rows stays, once
                    nxt += 2 if any(x not in content for x in range(kept[i - 1] + 1, r)) else 1
                at[r] = nxt
            hi = kept[-1] if kept else 0
        else:
            drop = self._spare_rows()
            hi = max([r for r, _c in self.used()] + [g["r2"] for g in self.regions], default=0)
            kept = [r for r in range(hi + 1) if r not in drop]
            at = {r: i for i, r in enumerate(kept)}
        order = kept

        def new(r):                                 # a row of the file -> a row of the template
            if r in at:
                return at[r]
            if r > hi:
                return at.get(hi, 0) + (r - hi)
            below = [k for k in order if k < r]
            return at[max(below)] if below else 0
        maxc = max([c for _r, c in self.used()] + [g["c2"] for g in self.regions], default=0)
        drawn = [c for (r, c), s in self.style.items() if r in at and c < MAX_COLS
                 and any(k in s for k in ("borderAll", "borders", "bgColor", "numberFormat"))]
        maxc = max([maxc, *drawn])
        if len(kept) > MAX_ROWS or maxc >= MAX_COLS:
            raise ImportRefused(f"Sheet '{self.ws.title}' is larger than a template can be ({MAX_ROWS} rows by {MAX_COLS} "
                                "columns). Please upload a copy with only the part to be filled in.", "too_big")
        g = {"cells": {}, "colWidths": [], "merges": {}, "repeatRows": [], "regions": [], "imported": True, "readTables": 2}
        ex, fo, lost, no, out = {}, {}, [], [], {}
        for (r, c), st in self.style.items():
            if r in at and c <= maxc:
                g["cells"][f"{at[r]},{c}"] = {"value": "", "style": st}
        for (r, c), v in self.value.items():
            if r not in at:
                continue
            k = f"{at[r]},{c}"
            if (r, c) in self.examples:
                if not sh:                           # RUN T19 (0B, class B): an example row of a filled file is EMPTY
                    ex[k] = _shown(v)
            elif sh and (r, c) not in sh.kept:
                if (r, c) in sh.emptied:
                    out[k] = _shown(v)
            else:
                g["cells"].setdefault(k, {"value": "", "style": {}})["value"] = _shown(v)
        own = self.ws.title
        for (r, c), f in self.formula.items():
            if r not in at:
                continue
            f2 = f and rewrite(f, lambda sh, row, end: (new(row - 1) + 1) if sh in (None, own) else row,
                               sheet_names)
            if f2 is None:
                if f:
                    lost.append(f"{_letters(c)}{r + 1}")
                no.append(f"{at[r]},{c}")
            else:
                fo[f"{at[r]},{c}"] = f2
        if lost:
            self.warn.append(f"Sheet '{own}': the formula in {_list(lost)} could not be kept. That cell stays empty.")
        # a formula repeated down a table's rows is kept once, on its first row
        for reg in self.regions:
            head = reg.get("headRows", 1)
            first = next((at[r] for r in range(reg["r1"] + head, reg["r2"] + 1) if r in at), None)
            for c in range(reg["c1"], reg["c2"] + 1):
                down = [at[r] for r in range(reg["r1"] + 1, reg["r2"] + 1) if r in at and f"{at[r]},{c}" in fo]
                if not down or first is None:
                    continue
                f = fo[f"{down[0]},{c}"]
                for r in down:
                    fo.pop(f"{r},{c}")
                by = down[0] - first
                fo[f"{first},{c}"] = rewrite(f, lambda sh, row, end, by=by, d=down[0]: row - by if row == d + 1 else row)
            end = new(reg["r2"]) if reg.get("orientation") == "columns" or reg.get("recordRows") else max(new(reg["r2"]), at[reg["r1"]] + 1)
            g["regions"].append({**reg, "r1": at[reg["r1"]], "r2": end})
        for q in self.questions:
            for side in ("one", "two"):
                q[side] = [{**x, "r1": at[x["r1"]], "r2": max(new(x["r2"]), at[x["r1"]] + 1)} for x in q[side]]
            q["row"] = at[q["row"]]
        for r1, c1, r2, c2 in self.merges:
            if r1 in at and c1 <= maxc:
                g["merges"][f"{at[r1]},{c1}"] = {"rows": max(1, new(r2) - at[r1] + 1), "cols": c2 - c1 + 1}
        dims = {}
        for d in self.ws.column_dimensions.values():
            if d.width and d.customWidth:
                for c in range((d.min or 1) - 1, min(d.max or d.min or 1, MAX_COLS)):
                    dims[c] = round(float(d.width) * 7)
        g["colWidths"] = [dims.get(c, 0) for c in range(maxc + 1)]
        hs = {str(at[r - 1]): float(d.height) for r, d in self.ws.row_dimensions.items() if d.height and (r - 1) in at}
        if hs:
            g["rowHeights"] = hs
        hid_r, hid_c = self.hidden
        hid_c = {c for c in hid_c if c <= maxc}
        hid_r = {r for r in hid_r if r in at}
        if hid_r or hid_c:
            g["hiddenRows"], g["hiddenCols"] = sorted(at[r] for r in hid_r), sorted(hid_c)
            # nothing is read into a cell nobody can see
            no += [f"{at[r]},{c}" for r in kept for c in range(maxc + 1) if r in hid_r or c in hid_c]
            what = " and ".join(w for w, on in (("rows", hid_r), ("columns", hid_c)) if on)
            self.warn.append(f"Sheet '{own}': hidden {what} stay hidden and are not filled in.")
        m = re.fullmatch(r"([A-Z]+)(\d+)", str(self.ws.freeze_panes or ""))
        if m:
            g["freeze"] = f"{m[1]}{new(int(m[2]) - 1) + 1}"
        ps = self.ws.page_setup
        fit = self.ws.sheet_properties.pageSetUpPr
        page = {"landscape": ps.orientation == "landscape", "fitWidth": bool(fit and fit.fitToPage),
                "paper": ps.paperSize}
        if any(page.values()):
            g["page"] = {k: v for k, v in page.items() if v}
        fill = {}
        if sh:
            g["structureOnly"] = True
            # RUN T19 (0B, class D): the count the banner shows = every cell of
            # the file that held something and is not typed in the template
            self.taken = sum((r, c) not in sh.kept for r, c in self.value)
            for rc, (lab, head) in sh.fill.items():
                if rc[0] in at and lab[0] in at:
                    fill[f"{at[rc[0]]},{rc[1]}"] = f"{at[lab[0]]},{lab[1]}" + (f",{at[head[0]]},{head[1]}" if head and head[0] in at else "")
            for k in list(out) + list(ex):                  # the review colours of an earlier download
                st = (g["cells"].get(k) or {}).get("style") or {}
                if st.get("bgColor") in _REVIEW:
                    st.pop("bgColor")
        for k, v in (("examples", ex), ("formulas", fo), ("noFill", sorted(set(no))), ("fill", fill), ("emptied", out)):
            if v:
                g[k] = v
        if sh:
            _drop_empty_columns(g)
            _only_what_was_there(g)
        return g

    def _needed_rows(self, sh):
        """RUN T19 (0B): the rows of a filled-in file the template keeps."""
        rows = {r for (r, c) in self.value if (r, c) in sh.kept}
        rows |= {r for (r, c), f in self.formula.items() if f}
        rows |= {r for r, _c in sh.fill}
        rows |= {r for rc in sh.fill.values() for r in (rc[0][0], rc[1][0] if rc[1] else rc[0][0])}
        for g in self.regions:
            if g.get("orientation") == "columns":
                rows |= set(range(g["r1"], g["r2"] + 1))
                continue
            rows |= {r for r in range(g["r1"], g["r2"] + 1) if r not in sh.drop}
        return {r for r in rows if r not in sh.drop or any(g["r1"] <= r <= g["r2"] and g.get("orientation") == "columns"
                                                              for g in self.regions)}

    def _spare_rows(self):
        """Example rows past the first few: taken out of the template sheet."""
        out = set()
        for g in self.regions:
            out |= set(range(g["r1"] + 1 + KEEP_EXAMPLES, g["r2"]))
        for r in set(out):
            for c in self.row(r):
                if not any(g["r1"] + KEEP_EXAMPLES < r < g["r2"] and g["c1"] <= c <= g["c2"] for g in self.regions):
                    out.discard(r)
            if any(g["r1"] <= r <= g["r1"] + KEEP_EXAMPLES or r == g["r2"] for g in self.regions):
                out.discard(r)
        return out


def _undress(ws):
    """The file's name a DocAgent download puts in the first row of each document.
    Returns the rows (0-based) it stood in."""
    rows = set()
    for row in ws.iter_rows():
        at = [c for c in row if isinstance(c.value, str) and re.search(r"\.(?:pdf|png|jpe?g|webp|tiff?|bmp)(?: · .*)?$", c.value, re.I)
              and c.font.b and c.fill.fill_type == "solid"]
        if at:
            at[-1].value = None
            rows.add(row[0].row - 1)
        own = [c for c in row if c.value == "Source document"]
        if own and [x.value for x in row[own[0].column:own[0].column + 2]] == ["Page", "Line"]:
            for x in ws.iter_rows(min_row=row[0].row, min_col=own[0].column, max_col=own[0].column + 2):
                for c in x:
                    c.value = None
                    c.style = "Normal"
    return rows


def _drop_empty_columns(g):
    """RUN T19 (0B, class C): a column of a filled-in file that only held data
    - nothing typed, styled, filled in, calculated, merged or in a table - is
    taken out, and everything to its right moves left (formulas follow)."""
    from openpyxl.utils import column_index_from_string as idx

    def cols_of(keys):
        return {int(str(k).split(",")[1]) for k in keys}
    used = cols_of(g["cells"]) | cols_of(g.get("formulas") or {}) | cols_of(g.get("examples") or {}) | cols_of(g.get("noFill") or [])
    for k, v in (g.get("fill") or {}).items():
        used |= cols_of([k]) | {int(x) for x in str(v).split(",")[1::2]}
    for reg in g.get("regions") or []:
        used |= set(range(reg["c1"], reg["c2"] + 1))
    for k, m in (g.get("merges") or {}).items():
        c = int(k.split(",")[1])
        used |= set(range(c, c + int(m.get("cols") or 1)))
    hi = max(used, default=-1)
    gone = [c for c in range(hi + 1) if c not in used]
    if not gone:
        return
    to = {}
    for c in range(hi + 1):
        if c not in gone:
            to[c] = len(to)

    def key(k):
        parts = [int(x) for x in str(k).split(",")]
        parts[1] = to[parts[1]]
        if len(parts) == 4:
            parts[3] = to[parts[3]]
        return ",".join(map(str, parts))
    for name in ("cells", "formulas", "examples", "fill", "emptied"):
        if g.get(name):
            g[name] = {key(k): (key(v) if name == "fill" else v) for k, v in g[name].items()}
    if g.get("noFill"):
        g["noFill"] = sorted(key(k) for k in g["noFill"])
    if g.get("merges"):
        g["merges"] = {key(k): m for k, m in g["merges"].items()}
    for reg in g.get("regions") or []:
        reg["c1"], reg["c2"] = to[reg["c1"]], to[reg["c2"]]
        if reg.get("heads"):
            reg["heads"] = {key(k): v for k, v in reg["heads"].items()}
    g["colWidths"] = [w for c, w in enumerate(g.get("colWidths") or []) if c in to]
    if g.get("hiddenCols"):
        g["hiddenCols"] = sorted(to[c] for c in g["hiddenCols"] if c in to)
    if g.get("freeze"):
        m = re.fullmatch(r"([A-Z]+)(\d+)", g["freeze"])
        if m:
            c = idx(m[1]) - 1
            g["freeze"] = f"{_letters(to.get(c, max((x for x in to if x <= c), default=0)))}{m[2]}"
    for k, f in list((g.get("formulas") or {}).items()):
        f2 = rewrite(f, lambda sh, row, end: row, cols=lambda sh, col: (to[col - 1] + 1) if sh is None and (col - 1) in to else
                     (None if sh is None and col - 1 <= hi else col))
        if f2 is None:
            g["formulas"].pop(k)
            g["noFill"] = sorted(set(g.get("noFill") or []) | {k})
        else:
            g["formulas"][k] = f2


def _only_what_was_there(g):
    """A filled-in file shows what is filled in: an empty cell beside a title
    is not a cell to fill, and words in a row are not a table. One beside a
    label in a list of labels that have values is."""
    from table_suggest import suggestions
    from template_shape import compute_shape
    fill = {tuple(map(int, k.split(","))): tuple(map(int, v.split(",")[:2])) for k, v in (g.get("fill") or {}).items()}
    words = {tuple(map(int, k.split(","))): str(c.get("value") or "") for k, c in g["cells"].items() if str(c.get("value") or "").strip()}
    for _turn in range(4):
        no, sh = [], compute_shape(g)
        for f in sh.get("field_slots") or []:
            rc = (f["row"], f["col"])
            lab = next(((rc[0], x) for x in range(rc[1] - 1, -1, -1) if (rc[0], x) in words), None)
            by = lab and any((rc[0] + d, rc[1]) in fill and fill[(rc[0] + d, rc[1])] == (rc[0] + d, lab[1]) for d in (-1, 1))
            if rc not in fill and not by and not (lab and words[lab].rstrip().endswith(":")):
                no.append(f"{rc[0]},{rc[1]}")
        refused = [{"r1": b["header_row"], "c1": min(c["col"] for c in b["columns"]), "r2": b["end_row"],
                    "c2": max(c["col"] for c in b["columns"])} for b in sh.get("repeat_bands") or []
                   if not b.get("declared") and b.get("columns")]
        refused += [{k: s[k] for k in ("r1", "c1", "r2", "c2")} for s in suggestions(g)]
        if not no and not refused:
            return
        if no:
            g["noFill"] = sorted(set(g.get("noFill") or []) | set(no))
        if refused:
            g["notTables"] = (g.get("notTables") or []) + refused


#: the fills a DocAgent download marks a doubtful value with, and its own sheets
_REVIEW = {"#ffc7ce", "#ffeb9c", "#d9d9d9", "#c6efce", "#ddebf7"}
_OURS = {"legend", "layout check", "not organized", "anomalies", "template check"}


def _letters(c):
    from openpyxl.utils import get_column_letter
    return get_column_letter(c + 1)


def _list(xs, n=4):
    xs = [str(x) for x in xs]
    return ", ".join(xs[:n]) + (f" and {len(xs) - n} more" if len(xs) > n else "")


def _workbook(name, data, entries, keep=False):
    import warnings as W

    import openpyxl
    try:
        with W.catch_warnings():
            W.simplefilter("ignore")
            wb = openpyxl.load_workbook(io.BytesIO(data), data_only=False, keep_links=False, keep_vba=False)
    except Exception:
        raise ImportRefused("This Excel file could not be opened. " + _HELP, "damaged")
    warn = []
    if any("vbaproject" in e for e in entries):
        warn.append("This file contains macros. They were not read and will not be in your downloads.")
    if any(e.startswith("xl/externallinks/") for e in entries):
        warn.append("This file links to other workbooks. The links were removed.")
    sheets = [ws for ws in wb.worksheets if ws.sheet_state == "visible"]
    ours = "Legend" in wb.sheetnames and len(sheets) > 1     # one of DocAgent's own downloads
    hidden = [ws.title for ws in wb.worksheets if ws.sheet_state != "visible"]
    if hidden:
        warn.append(f"Hidden sheets were left out: {_list(hidden)}.")
    if "Legend" in wb.sheetnames and len(sheets) > 1:        # one of DocAgent's own downloads
        sheets = [ws for ws in sheets if ws.title.lower() not in _OURS] or sheets
    if len(sheets) > MAX_SHEETS:
        raise ImportRefused(f"This workbook has more than {MAX_SHEETS} sheets.", "too_big")
    names = {n: str(d.attr_text) for n, d in wb.defined_names.items() if _REF.match(str(d.attr_text or ""))}
    read, empty = [], []
    for ws in sheets:
        extra = [w for w, has in (("colours set by a rule", len(ws.conditional_formatting)),
                                  ("drop-down lists", ws.data_validations and ws.data_validations.dataValidation)) if has]
        if extra:
            warn.append(f"Sheet '{ws.title}': {' and '.join(extra)} are not kept.")
        strip = _undress(ws) if "Legend" in wb.sheetnames else set()
        sh = _Sheet(ws, names, warn)
        sh.strip, sh.ours = strip, bool(strip)
        if sh.value or sh.formula:
            read.append((ws.title, sh))
        else:
            empty.append(ws.title)
    if any(e.startswith("xl/charts/") for e in entries):
        warn.append("Charts are not kept.")
    if any(e.startswith("xl/media/") for e in entries):
        warn.append("Pictures (such as a logo) are not kept.")
    if any(re.match(r"xl/comments", e) for e in entries):
        warn.append("Comments are not kept.")
    if empty:
        warn.append(f"Empty sheets were left out: {_list(empty)}.")
    if not read:
        raise ImportRefused("This workbook is empty: there are no headings or labels to make a template from.", "empty")
    titles = [n for n, _s in read]
    from app.services.template_structure import is_filled
    for _n, s in read:
        s.empty_template()
    full = is_filled([s for _n, s in read])
    # RUN T20 P8 (H): a DocAgent download is one READ document. A value beside
    # a label in it was read from a page - there are no example values in our
    # own output - so a small download (a few label/value cells, no figure) is
    # filled too, not a template with examples.
    full = full or ours and any(s.examples for _n, s in read)
    rename = {}
    if full and not keep:
        from app.services.template_structure import figures_not_formulas, old_words, tab_names
        for _n, s in read:
            figures_not_formulas(s)
        for _n, s in read:
            s.filled()
        old_words([s.shape for _n, s in read])
        rename = tab_names(titles, [s.shape for _n, s in read])
    # values kept as typed: no table's records may be taken for examples
    grids = [(rename.get(n, n), s.grid({n: rename.get(n, n) for n in titles}, typed=full and keep)) for n, s in read]
    questions = [{**q, "sheet": i} for i, (_n, s) in enumerate(read) for q in s.questions]
    if len(grids) == 1:
        grid = {**grids[0][1], "sheetName": grids[0][0]}
    else:
        grid = {"sheets": [{"name": n, **g} for n, g in grids]}
    return {"grid": grid, "findings": findings(grid), "questions": questions, "warnings": warn, "name": _title(name),
            "emptied": sum(getattr(s, "taken", 0) for _n, s in read), "hadData": full,
            # RUN T19 (0B, class D): the cells with content the file was read with;
            # emptied + the cells typed in the template = this, always
            "cellsRead": sum(len(s.value) for _n, s in read)}


def findings(grid):
    """What the template holds, one plain sentence each, for the preview."""
    from template_sheets import sheets_of
    from template_shape import compute_shape
    out, sheets = [], sheets_of(grid)
    for i, (name, g) in enumerate(sheets):
        sh = compute_shape(g)
        where = {"sheet": i, "sheetName": name if len(sheets) > 1 else ""}
        cells, formulas = g.get("cells") or {}, g.get("formulas") or {}
        for b in sh.get("repeat_bands") or []:
            cols = b.get("columns") or b.get("fields") or []
            at = [c["col"] for c in b.get("columns") or []]
            calc = [str((cells.get(f"{b['header_row']},{k.split(',')[1]}") or {}).get("value") or "")
                    for k in formulas if b["start_row"] <= int(k.split(",")[0]) <= b["end_row"]]
            calc = [x for x in calc if x]
            out.append({**where, "kind": "table", "r1": b["header_row"], "r2": b["end_row"],
                        "c1": min(at, default=0), "c2": max(at, default=0),
                        "text": f"Table with columns {', '.join(c['header'] for c in cols)}. "
                                "A new row is added for every record."
                                + (f" {', '.join(calc)}: worked out by your formula." if calc else "")})
        fields = sh.get("field_slots") or []
        for f in fields[:LISTED]:
            lab = f["row_label"].rstrip(": ") + (f" ({f['col_header']})" if f.get("col_header") else "")
            out.append({**where, "kind": "field", "row": f["row"], "col": f["col"], "text": f"{lab}: filled in at {f['ref']}"})
        if len(fields) > LISTED:
            out.append({**where, "kind": "more", "text": f"and {len(fields) - LISTED} more cells to fill in"})
        if formulas:
            n = len(formulas)
            out.append({**where, "kind": "formula", "text": f"{n} formula{'s are' if n > 1 else ' is'} kept and will "
                                                            "calculate in your download."})
        if g.get("examples"):
            out.append({**where, "kind": "example",
                        "text": f"Treated as examples and not copied: {_list(g['examples'].values())}."})
        if not sh.get("repeat_bands") and not fields:
            out.append({**where, "kind": "none", "text": "Nothing to fill in was found on this sheet. It is copied as it is."})
    return out
