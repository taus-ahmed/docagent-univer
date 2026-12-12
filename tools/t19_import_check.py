r"""RUN T19, phase 0B: the acceptance properties of a FILLED workbook imported as
a template, for ANY workbook (the owner's case stated as rules):

  1. tables == distinct heading rows of the file
  2. no table column has an invented name (every name is a cell of the file)
  3. no typed cell of the template is a value (template_structure.looks_like_data)
  4. no example row holds a value
  5. at most one empty row in a row; no leading empty row
  6. the banner's count == cells of the file with content - cells typed in the template

    backend\.venv\Scripts\python.exe tools\t19_import_check.py docs\t19_input\Tests3 [--out docs\t19_import_check.md] [--detail]

Says UTF-8 out loud; writes the failures by file and cause."""
from __future__ import annotations

import argparse
import datetime as dt
import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "backend" / "engine", ROOT / "backend", ROOT):
    sys.path.insert(0, str(p))

OURS = {"legend", "layout check", "not organized", "anomalies", "template check", "categories", "charts"}


def printed_name(h, file_texts) -> bool:
    """T21 P7 checker correction: a column name is the file's own words when it
    is one cell's text, or two cells' texts joined (a heading printed over two
    lines, `Annual` above `Percentage Rate`); a line break inside a cell is a
    space. Anything else is invented."""
    want = " ".join(str(h).split()).casefold()
    texts = {" ".join(t.split()) for t in file_texts}
    if want in texts:
        return True
    return any(want.startswith(t + " ") and want[len(t) + 1:] in texts for t in texts if t)


def _text(v):
    if isinstance(v, dt.datetime):
        return v.strftime("%Y-%m-%d" if not (v.hour or v.minute) else "%Y-%m-%d %H:%M")
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v).strip()


def _styled(c):
    return bool(c.font.b) or (c.fill is not None and c.fill.fill_type == "solid")


def heading_rows(wb, found=None):
    """The heading rows of the file: a row of two or more words (or periods),
    all bold or filled, with TWO or more rows of records (two or more cells,
    a figure or a date among them) in the three rows beneath. Returns (rows
    by position, distinct by their texts): a heading printed again on every
    page heads the same table; the same headings over another section do
    not. The import is right when text-distinct <= tables <= positions.

    A sheet where NO candidate row (words with records beneath) is styled -
    a plain export: its bold is the document's header strip, its fills are
    review marks - cannot show its headings by style (T21 P7 checker error
    a), so there the style test is replaced by the geometry
    of a table: the row has three or more cells, each holding a letter (a
    `-` is a printed nil figure), and the first two records
    beneath each hold a cell under at least two of its columns, one of them
    a figure or a date under a heading column (a label/value pair line has
    two cells and is never a heading row).

    T21 P7 checker error b: panel titles side by side (`Assets | Liabilities`)
    or a title line (`CHECKS | (continued)`) are no heading row: the records
    beneath stand mostly in columns no title stands over. A heading printed
    over two lines counts once, with both lines' columns. `found`, if given, collects
    (sheet, row, texts) per heading row."""
    from app.services.template_structure import _PERIOD, kind
    seen, at = set(), 0
    for ws in wb.worksheets:
        if ws.title.lower() in OURS:
            continue
        rows = {}
        for row in ws.iter_rows():
            cells = [c for c in row if c.value is not None and str(c.value).strip()]
            if cells:
                rows[row[0].row] = cells
        cands, ones = [], []
        for r, cells in rows.items():
            if len(cells) < 2 or not all(isinstance(c.value, str) and (kind(c.value) == "word" or _PERIOD.match(c.value.strip()))
                                         for c in cells):
                continue
            # T21 P7 checker error f: a one-cell line under a heading (a group's
            # head, `OVB LOAN PAYMENT`: one cell of words) is no record and does
            # not use up the look; a row of 2+ cells all words (the next
            # heading) ends it
            below, x, span = [], r + 1, 3
            while x <= r + span and x <= r + 6:
                if x in rows:
                    row_x = rows[x]
                    if x > r + 1 and len(row_x) >= 2 and all(
                            isinstance(c.value, str) and kind(c.value) == "word" for c in row_x):
                        break
                    below.append(row_x)
                    if len(row_x) == 1 and isinstance(row_x[0].value, str) and kind(row_x[0].value) == "word":
                        span += 1
                x += 1
            records = [b for b in below if len(b) >= 2 and any(kind(c.value) in ("num", "date", "id") for c in b)]
            if len(records) == 1:
                ones.append((r, cells))
            if len(records) < 2:
                continue
            cands.append((r, cells, records))
        plain = not any(all(_styled(c) for c in cells) for _r, cells, _rec in cands)
        taken = set()
        for r, cells, records in cands:
            if not plain and not all(_styled(c) for c in cells):
                continue
            if plain and not (_table_under(cells, records[:2], kind)
                              or _two_col_head(r, cells, rows, kind)):
                continue
            # a heading printed over two lines: the line above, words only, is
            # its first line - one heading row, whose columns are both lines'
            upper = rows.get(r - 1)
            cols = {c.column for c in cells}
            if upper and all(isinstance(c.value, str) and kind(c.value) == "word" for c in upper) \
                    and (plain or all(_styled(c) for c in upper)) and len(upper) >= 2:
                cols |= {c.column for c in upper}
                if r - 1 in taken:
                    continue
            lower = rows.get(r + 1)                  # ... or the line below is its second line
            if lower and all(isinstance(c.value, str) and kind(c.value) == "word" for c in lower):
                cols |= {c.column for c in lower}
            if _panel_titles(cols, records[:2], kind):
                if found is not None:
                    found.append((ws.title, r, ["(panel titles, not counted)"] + [_text(c.value) for c in cells]))
                continue
            if _form_copies(cells, records[:2]) or _box_labels(r, cells, rows, kind):
                if found is not None:
                    found.append((ws.title, r, ["(form boxes, not counted)"] + [_text(c.value) for c in cells]))
                continue
            taken.add(r)
            # T21 P7 checker error l: the same headings printed k times side by
            # side (`Date | Amount | Date | Amount | Date | Amount`) head k panels,
            # k tables: k heading rows by position, one by its texts
            texts = tuple(_text(c.value).casefold() for c in cells)
            k = _repeats(texts)
            at += k
            seen.add(texts[:len(texts) // k])
            if found is not None:
                found.append((ws.title, r, [_text(c.value) for c in cells]))
        # T21 P7 checker error j: the SAME heading printed again over a section
        # of one record heads a table too (statement sections: `Description |
        # Previous Year | Current Year` over one line and its total); counted
        # by position only when its texts equal a heading row counted above
        mine = {tuple(_text(c.value).casefold() for c in cells) for r, cells, _rec in cands if r in taken}
        for r, cells in ones:
            if r - 1 in taken or tuple(_text(c.value).casefold() for c in cells) not in mine:
                continue
            at += 1
            if found is not None:
                found.append((ws.title, r, [_text(c.value) for c in cells] + ["(again, one record)"]))
    return at, seen


def _repeats(texts):
    """How many times one sequence of 2+ heading texts is repeated side by side
    to make `texts` (1 when it is not a repetition)."""
    n = len(texts)
    for size in range(2, n // 2 + 1):
        if n % size == 0 and all(texts[i] == texts[i % size] for i in range(n)):
            return n // size
    return 1


def _copies(texts, k):
    """`texts` is one sequence printed k times side by side."""
    n = len(texts)
    return k >= 2 and n % k == 0 and all(texts[i] == texts[i % (n // k)] for i in range(n))


def _form_copies(cells, records):
    """T21 P7 checker error c (a form's copies side by side): the headings are
    one sequence printed k times AND every record beneath prints the same
    texts in each copy - the same values k times, copies of one form, no
    k panels of records."""
    texts = tuple(_text(c.value).casefold() for c in cells)
    ks = [k for k in range(2, len(texts) + 1) if _copies(texts, k)]
    return bool(records) and any(all(_copies(tuple(_text(c.value).casefold() for c in rec), k) for rec in records)
                                 for k in ks)


def _box_labels(r, cells, rows, kind):
    """T21 P7 checker error c (form boxes): before the second record beneath
    there is ANOTHER line of labels - 2+ cells, all text, no figure, date or
    id - standing at the heading row's own columns: label over value, box by
    box, not a heading over records."""
    cols = {c.column for c in cells}
    seen = 0
    for x in range(r + 1, r + 7):
        line = rows.get(x)
        if not line:
            continue
        if len(line) >= 2 and any(kind(c.value) in ("num", "date", "id") for c in line):
            seen += 1
            if seen == 2:
                return False
            continue
        if seen and len(line) >= 2 and all(isinstance(c.value, str) and kind(c.value) in ("word", "some") for c in line) \
                and {c.column for c in line} == cols:
            return True
    return False


def _panel_titles(cols, records, kind=None):
    """Titles of panels side by side, or a title line (`TRANSACTIONS |
    (continued)`), not a table's heading row: in the records beneath, more
    cells stand in columns no heading cell stands over than under one (each
    panel's labels and values spread under one title). T21 P7 checker error
    e: or NO figure, date or id stands under any of its columns - every cell
    under a title is a label, the values stand beside them (label/value
    panels side by side); a table's heading stands over its values."""
    on = sum(1 for rec in records for c in rec if c.column in cols)
    off = sum(1 for rec in records for c in rec if c.column not in cols)
    if off >= on:
        return True
    if kind is not None and not any(kind(c.value) in ("num", "date", "id")
                                    for rec in records for c in rec if c.column in cols):
        return True
    return False


def _table_under(head, records, kind):
    """A plain sheet's heading row: 3+ cells, and every one of the records
    beneath holds a cell under 2+ of its columns, a figure or date among them."""
    if len(head) < 3 or not all(any(ch.isalpha() for ch in str(c.value)) for c in head):
        return False                        # a `-` is a printed nil figure, not a heading word
    cols = {c.column for c in head}
    for rec in records:
        under = [c for c in rec if c.column in cols]
        if len(under) < 2 or not any(kind(c.value) in ("num", "date", "id") for c in under):
            return False
    return True


def _two_col_head(r, head, rows, kind):
    """T21 P7 checker error h: a TWO-column heading in a plain sheet (`Date |
    Amount`, `Description | Amount` under a section title). By geometry alone
    it looks like a label/value pair line, so it counts only when: (1) the
    line above is a one-cell title or nothing (a pair line sits among other
    pair lines), (2) neither text ends in `:` (a label does), (3) the line
    directly beneath and the one after it are records holding a cell under
    BOTH its columns, (4) a figure or date under its SECOND column in each
    (5) the same kind (figure or date) in both: a pair panel mixes them. (a pair's value column holds the pair's own value first: `Statement
    Title | Income Statement` stands over a text line)."""
    if len(head) != 2 or any(str(c.value).strip().endswith(":") for c in head):
        return False
    above = rows.get(r - 1)
    if above is not None and len(above) != 1:
        return False
    if above is not None and kind(above[0].value) != "word":
        return False
    c1, c2 = head[0].column, head[1].column
    got = set()
    for x in (r + 1, r + 2):
        rec = rows.get(x)
        if not rec:
            return False
        cols = {c.column: c for c in rec}
        if c1 not in cols or c2 not in cols or kind(cols[c2].value) not in ("num", "date"):
            return False
        got.add(kind(cols[c2].value))
    return len(got) == 1                     # a column holds one kind; a pair panel mixes them


def kept_blocks(wb, found, grid, sheets_of):
    """T21 P7 checker error d: a heading the import keeps as a STATEMENT BLOCK
    (T19 design: the words down its side are the template's own row labels)
    is that heading's table, declared without a region. Seen in the imported
    grid: the heading's texts typed side by side on one row, and the first
    record's label typed in the heading's first column one or two rows
    beneath, the cell beside it emptied; none of it inside a region (in a
    table the records' labels are values and are emptied). Returns how many
    counted heading rows are kept so."""
    typed = []
    for _name, g in sheets_of(grid):
        cells = {tuple(map(int, k.split(","))): " ".join(str(c.get("value") or "").split()).casefold()
                 for k, c in g["cells"].items() if str(c.get("value") or "").strip()}
        regs = [x for x in g.get("regions") or []]
        typed.append((cells, regs))
    n = 0
    for sheet, r, texts in found:
        if texts and texts[0].startswith("(panel titles"):
            continue
        ws = wb[sheet]
        row = [c for c in ws[r] if c.value is not None and str(c.value).strip()]
        if not row:
            continue
        first = row[0].column
        # T21 P7 run 68: the heading's cells keep their own columns in the
        # import (a printed heading may skip columns: A, C, D, F, H), so the
        # typed texts are looked for at the same offsets, not side by side
        offs = [c.column - first for c in row]
        label = None
        for x in (r + 1, r + 2):
            v = ws.cell(row=x, column=first).value
            if isinstance(v, str) and v.strip():
                label = " ".join(v.split()).casefold()
                break
        if label is None:
            continue
        want = [" ".join(t.split()).casefold() for t in texts]
        hit = False
        for cells, regs in typed:
            for (R, C), v in cells.items():
                if v != want[0]:
                    continue
                if any(x["r1"] <= R <= x["r2"] and x["c1"] <= C <= x["c2"] for x in regs):
                    continue
                if len(offs) == len(want):
                    side = [cells.get((R, C + k)) for k in offs[1:]]
                else:
                    side = [cells.get((R, C + k)) for k in range(1, len(want))]
                if side != want[1:]:
                    continue
                if any(cells.get((R + d, C)) == label and not cells.get((R + d, C + 1)) for d in (1, 2)):
                    hit = True
                    break
            if hit:
                break
        n += hit
    return n


def check(path, keep_typed=()):
    """(verdicts {property: (ok, detail)}, the import's answer)."""
    import openpyxl
    from app.services.template_import import import_file
    from app.services.template_structure import looks_like_data
    from template_sheets import sheets_of
    data = path.read_bytes()
    got = import_file(path.name, data)
    wb = openpyxl.load_workbook(io.BytesIO(data))
    file_texts = {_text(c.value).casefold() for ws in wb.worksheets if ws.title.lower() not in OURS
                  for row in ws.iter_rows() for c in row if c.value is not None and str(c.value).strip()}
    filled = sum(1 for ws in wb.worksheets if ws.title.lower() not in OURS for row in ws.iter_rows() for c in row
                 if c.value is not None and str(c.value).strip() and not str(c.value).startswith("="))
    out = {}
    found = []
    positions, heads = heading_rows(wb, found)
    tables, invented, values, examples, gaps, typed_n, headless = 0, [], [], 0, [], 0, 0
    tables += kept_blocks(wb, found, got["grid"], sheets_of)
    for name, g in sheets_of(got["grid"]):
        cells = {k: str(c.get("value") or "").strip() for k, c in g["cells"].items() if str(c.get("value") or "").strip()}
        typed_n += len(cells)
        regs = [x for x in g.get("regions") or [] if x.get("orientation") != "columns"]
        tables += len(regs)
        # T21 P7 checker error g: a table the import declares with NO printed
        # heading (every head `(no heading)`) stands where the file prints no
        # heading row; it is judged by its records, not against heading rows
        headless += sum(1 for x in regs if (x.get("heads") or {}) and
                        all("(no heading)" in str(h) for h in x["heads"].values()))
        for x in g.get("regions") or []:
            for h in (x.get("heads") or {}).values():
                if not printed_name(h, file_texts) and "(no heading)" not in str(h):
                    invented.append(f"{name}: {h}")
        for k, v in cells.items():
            if looks_like_data(v) and k not in keep_typed:
                values.append(f"{name} {k}: {v[:40]}")
        examples += sum(1 for v in (g.get("examples") or {}).values() if str(v).strip())
        content = {int(k.split(",")[0]) for k in cells} | {int(k.split(",")[0]) for k in g.get("formulas") or {}}
        content |= {int(k.split(",")[0]) for k in g.get("fill") or {}}
        for x in g.get("regions") or []:
            content |= set(range(x["r1"], x["r2"] + 1))
        if content and 0 not in content:
            gaps.append(f"{name}: first row with content is {min(content) + 1}")
        run = 0
        for r in range(max(content, default=-1) + 1):
            run = 0 if r in content else run + 1
            if run == 2:
                gaps.append(f"{name}: two empty rows before row {r + 2}")
    out["1 one table per heading row"] = (len(heads) <= tables and tables - headless <= max(positions, len(heads)),
                                          f"{tables} tables; the file has {positions} heading rows, {len(heads)} distinct")
    out["2 no invented column name"] = (not invented, "; ".join(invented[:5]))
    out["3 no value typed"] = (not values, "; ".join(values[:6]))
    out["4 example rows empty"] = (examples == 0, f"{examples} example values")
    out["5 compact"] = (not gaps, "; ".join(gaps[:4]))
    read = got.get("cellsRead", filled)
    out["6 count agrees"] = (got.get("emptied", 0) == read - typed_n, f"banner {got.get('emptied')}, read {read} - typed {typed_n}")
    return out, got


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("--out", default="")
    ap.add_argument("--detail", action="store_true")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    import app.services.paths  # noqa: F401
    files = sorted(Path(a.folder).rglob("*.xlsx"))
    lines = ["| file | result | cause |", "|---|---|---|"]
    passed = 0
    per = {}
    for f in files:
        try:
            v, got = check(f)
        except Exception as e:                       # noqa: BLE001 - every file is reported
            lines.append(f"| {f.relative_to(a.folder)} | ERROR | {type(e).__name__}: {str(e)[:120]} |")
            per["error"] = per.get("error", 0) + 1
            continue
        bad = [(k, d) for k, (ok, d) in v.items() if not ok]
        if not bad:
            passed += 1
            lines.append(f"| {f.relative_to(a.folder)} | pass | {'' if not got.get('hadData') else 'filled file'} |")
        else:
            for k, _d in bad:
                per[k] = per.get(k, 0) + 1
            lines.append(f"| {f.relative_to(a.folder)} | FAIL | " + "; ".join(f"{k}: {d}" for k, d in bad).replace("|", "/") + " |")
        if a.detail:
            print(lines[-1])
    head = [f"# T19 phase 0B: import acceptance on {a.folder}", "",
            f"{passed} of {len(files)} workbooks pass all six properties.", "",
            "Failures by property: " + (", ".join(f"{k}: {n}" for k, n in sorted(per.items())) or "none"), ""]
    text = "\n".join(head + lines) + "\n"
    print("\n".join(head))
    if a.out:
        Path(a.out).write_text(text, encoding="utf-8")
        print("written", a.out)


if __name__ == "__main__":
    main()
