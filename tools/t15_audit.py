"""RUN T15 (A1): the layout audit - finds layout defects on any rendered
workbook WITHOUT ground truth, so a new document can be checked by nobody.

    backend\.venv\Scripts\python.exe tools\t15_audit.py IN_DIR OUT.json [--render DIR] [--compare BASE.json]

IN_DIR holds either source PDFs (then both layouts are rendered into --render
DIR, default IN_DIR/../t15_rendered, through tools/t15_render.py) or finished
workbooks <stem>_as_printed.xlsx / <stem>_organized.xlsx with their source
<stem>.pdf beside them or under local_docs/DocAgent_testdocs. Images are
reported as not laid out (the layouts need a text layer).

Per document sheet (Layout check / Not organized / Legend are side sheets),
each check is a count, and every defect carries its cell address:
  a  columns used; spacer columns (no value, or only covered by merges, or
     width 5 or less); sparse columns (2 or fewer values)
  b  dot leaders (3 or more dots, spaced or not) in a cell
  c  page-number leaks (a lone integer, `Page n of m`, `n of m`, alone on its
     row) and footer rules (a rule-only cell) directly above them
  d  header block wider than the main table: a cell above the sheet's
     largest table reaching right of the table's right edge
  e  Organized: a data column of a detected table with no header cell; a
     table of 3+ columns with no header row (a 2-column key/value list is
     exempt)
  f  fused cells: a leader with its value; digits glued to a capitalised
     word; two figures (amount, date, id) in one non-prose cell that are
     not one range
  g  field drift: a table column carrying values on under a third of the
     rows while a neighbouring column carries them on most rows and is
     empty on those
  h  two-row records: 6+ consecutive rows whose column sets alternate with
     period 2
  i  Organized: total width in characters, widest column, columns wider
     than 40, wrapped cells longer than their span
  j  long unwrapped text spilling past the sheet's last column
  k  number conservation (per document): every number in the PDF text
     layer (OCR for scans) must appear in the sheets after normalising
     dates, separators and currency marks; a number found only on the
     Layout check sheet is `listed` (dropped on purpose, said so); a
     number found nowhere is `missing` (a defect)
The functions audit_sheet / conservation are importable (tests/test_t15_audit.py).
--compare BASE.json prints per check: baseline count, this count, worse/better.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import re
import sys
from collections import Counter
from decimal import Decimal, InvalidOperation
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "local_docs" / "DocAgent_testdocs"
SIDE_SHEETS = ("Layout check", "Not organized", "Legend")
DEFAULT_WIDTH = 8.43
SPACER_WIDTH = 5.0
MAX_ORGANIZED_WIDTH = 40.0
SPARSE_MAX = 2
JOIN = "\x01"          # keeps a date phrase one token while splitting on spaces

CHECKS = ["a_spacer", "a_sparse", "b_leaders", "c_page_numbers", "c_footer_rules",
          "d_header_wider", "e_no_header", "f_fused", "g_drift", "h_two_row",
          "i_over_40", "i_wrapped_long", "j_overflow", "k_missing"]

CURRENCY = "[$€£]"
LEADER = re.compile(r"(?:\.\s?){3,}")
PAGE_NO = re.compile(r"^(?:page\s*\d{1,4}(?:\s*(?:of|/)\s*\d{1,4})?|\d{1,4}\s*of\s*\d{1,4}|\d{1,3}|-\s*\d{1,3}\s*-)$", re.I)
RULE_ONLY = re.compile(r"^[\s\-_=—–─-╿]{3,}$")
GLUE_DIGIT_WORD = re.compile(r"(?<![A-Za-z0-9])\d+[a-z]?[A-Z][a-z]{2,}")
GLUE_WORD_DIGIT = re.compile(r"[a-z]{3,}\d{3,}")
AMOUNT = re.compile(r"(?<![\w.])" + CURRENCY + r"?\(?[-+]?\d{1,3}(?:,\d{3})+(?:\.\d+)?\)?-?%?(?![\w.])|"
                    r"(?<![\w.])" + CURRENCY + r"?\(?[-+]?\d+\.\d{2}\)?-?%?(?![\w.])|"
                    r"(?<![\w.])" + CURRENCY + r"\d+(?![\w.])")
DATE_NUM = re.compile(r"(?<!\d)(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{2,4})(?!\d)|(?<!\d)(\d{4})-(\d{1,2})-(\d{1,2})(?!\d)")
MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()
MONTH = (r"(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|"
         r"sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)")
DATE_TEXT_1 = re.compile(r"\b(\d{1,2})\s+" + MONTH + r"\.?,?\s+(\d{4})\b", re.I)
DATE_TEXT_2 = re.compile(r"\b" + MONTH + r"\.?\s+(\d{1,2}),?\s+(\d{4})\b", re.I)
IDENT = re.compile(r"(?<![\w.])\d[\d\-]{2,}\d(?![\w.])")
RANGE_JOIN = re.compile(r"\s*(?:-|–|—|to|through|thru|/)\s*", re.I)
MONEY_RE = re.compile(r"^" + CURRENCY + r"?\(?[-+]?\d[\d,]*(?:\.\d+)?\)?-?%?$")


# -- cell model ---------------------------------------------------------------

def _text(v):
    if v is None:
        return ""
    if isinstance(v, (_dt.datetime, _dt.date)):
        return v.isoformat()[:10]
    return str(v)


def _is_figure(v) -> bool:
    """A number, a date or a text that is one amount / date / id."""
    if isinstance(v, bool):
        return False
    if isinstance(v, (int, float, _dt.datetime, _dt.date)):
        return True
    s = str(v or "").strip()
    return bool(s) and (bool(MONEY_RE.match(s)) or bool(DATE_NUM.fullmatch(s)))


def sheet_model(ws) -> dict:
    """Anchors (row, col) -> value, merge spans, covered cells, widths."""
    anchors, spans, covered = {}, {}, set()
    for m in ws.merged_cells.ranges:
        spans[(m.min_row, m.min_col)] = (m.max_row, m.max_col)
        for r in range(m.min_row, m.max_row + 1):
            for c in range(m.min_col, m.max_col + 1):
                if (r, c) != (m.min_row, m.min_col):
                    covered.add((r, c))
    max_col, max_row = 0, 0
    for row in ws.iter_rows():
        for c in row:
            if c.value is not None and _text(c.value).strip() != "" and (c.row, c.column) not in covered:
                anchors[(c.row, c.column)] = c.value
                _r1, c1 = spans.get((c.row, c.column), (c.row, c.column))
                max_col = max(max_col, c1)
                max_row = max(max_row, c.row)
    from openpyxl.utils import get_column_letter
    widths = {}
    for k in range(1, max(max_col, 1) + 1):
        d = ws.column_dimensions.get(get_column_letter(k))
        w = d.width if d is not None and d.width else None
        widths[k] = float(w) if w else DEFAULT_WIDTH
    return {"anchors": anchors, "spans": spans, "covered": covered, "widths": widths,
            "max_col": max_col, "max_row": max_row, "ws": ws}


def _addr(r, c) -> str:
    from openpyxl.utils import get_column_letter
    return get_column_letter(c) + str(r)


def _col(c) -> str:
    from openpyxl.utils import get_column_letter
    return get_column_letter(c)


def _span_end(model, r, c):
    return model["spans"].get((r, c), (r, c))[1]


def _rows(model) -> dict:
    by = {}
    for (r, c), v in model["anchors"].items():
        by.setdefault(r, {})[c] = v
    return by


# -- tables -------------------------------------------------------------------

def detect_tables(model) -> list:
    """Runs of 3+ consecutive rows, each with 2+ values, each sharing 2+
    columns with the row before it or the run's first row. A table's
    header row is its first row when every cell of it is text and a later
    row holds a figure. Returns dicts: top, bottom, header (row or None),
    body (rows), cols (body column -> count), left, right (merges counted)."""
    rows = _rows(model)
    out = []
    order = sorted(rows)
    if not order:
        return out
    r, last = order[0], order[-1]
    while r <= last:
        cells = rows.get(r, {})
        if len(cells) < 2:
            r += 1
            continue
        first = set(cells)
        prev = first
        run = [r]
        q = r + 1
        while q <= last:
            cq = rows.get(q, {})
            if len(cq) < 2:
                break
            sq = set(cq)
            if (len(cq) >= 3 and not any(_is_figure(v) for v in cq.values())
                    and any(_is_figure(v) for v in rows[run[-1]].values())):
                break                          # an all-text heading row after figures starts a new table
            if len(sq & prev) >= 2 or len(sq & first) >= 2:
                run.append(q)
                prev = sq
                q += 1
            else:
                break
        if len(run) >= 3:
            top, bottom = run[0], run[-1]
            head = rows[top]
            body_has_fig = any(_is_figure(v) for rr in run[1:] for v in rows[rr].values())
            header = top if body_has_fig and not any(_is_figure(v) for v in head.values()) else None
            body = run[1:] if header else run
            cols = Counter()
            for rr in body:
                for c in rows[rr]:
                    cols[c] += 1
            left = min(min(rows[rr]) for rr in run)
            right = max(_span_end(model, rr, c) for rr in run for c in rows[rr])
            out.append({"top": top, "bottom": bottom, "header": header, "body": body,
                        "cols": dict(cols), "left": left, "right": right})
        r = q if q > r else r + 1
    return out


def _range(t) -> str:
    return _addr(t["top"], t["left"]) + ":" + _addr(t["bottom"], t["right"])


# -- the checks ---------------------------------------------------------------

def check_columns(model) -> tuple:
    """a: (spacer columns, sparse columns) as defect dicts."""
    count = Counter()
    for (_r, c) in model["anchors"]:
        count[c] += 1
    spacer, sparse = [], []
    for k in range(1, model["max_col"] + 1):
        n = count.get(k, 0)
        w = model["widths"][k]
        if n == 0:
            why = "only covered by merges" if any(c == k for (_r, c) in model["covered"]) else "no value"
            spacer.append({"check": "a_spacer", "cell": _addr(1, k), "detail": "column %s: %s" % (_col(k), why)})
        elif w <= SPACER_WIDTH:
            spacer.append({"check": "a_spacer", "cell": _addr(1, k),
                           "detail": "column %s: width %.1f with %d value(s)" % (_col(k), w, n)})
        elif n <= SPARSE_MAX:
            cells = sorted(r for (r, c) in model["anchors"] if c == k)
            sparse.append({"check": "a_sparse", "cell": _addr(cells[0], k),
                           "detail": "column %s: %d value(s) at %s" % (_col(k), n, ", ".join(_addr(r, k) for r in cells))})
    return spacer, sparse


def check_leaders(model) -> list:
    out = []
    for (r, c), v in sorted(model["anchors"].items()):
        if isinstance(v, str) and LEADER.search(v):
            out.append({"check": "b_leaders", "cell": _addr(r, c), "detail": v.strip()[:60]})
    return out


def _bands(rows, depth=3) -> set:
    """Rows within `depth` of a block's first or last row (a block is a run
    of consecutive non-blank rows): where page furniture sits."""
    order, out = sorted(rows), set()
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and order[j + 1] == order[j] + 1:
            j += 1
        out.update(order[i:i + depth])
        out.update(order[max(i, j - depth + 1):j + 1])
        i = j + 1
    return out


def check_page_numbers(model) -> tuple:
    rows = _rows(model)
    leaks, rules = [], []
    band = _bands(rows)
    for r in sorted(rows):
        cells = rows[r]
        if len(cells) != 1:
            continue
        (c, v), = cells.items()
        s = _text(v).strip()
        if isinstance(v, (int, float)) and not isinstance(v, bool) and float(v).is_integer():
            s = str(int(v))
        lone = bool(re.fullmatch(r"\d{1,3}", s))
        if PAGE_NO.match(s) and (r in band or not lone):
            leaks.append({"check": "c_page_numbers", "cell": _addr(r, c), "detail": s})
            rr = r - 1 if rows.get(r - 1) else r - 2          # directly above, or over one blank row
            above = rows.get(rr, {})
            if len(above) == 1:
                (cc, vv), = above.items()
                if isinstance(vv, str) and RULE_ONLY.match(vv):
                    rules.append({"check": "c_footer_rules", "cell": _addr(rr, cc), "detail": vv.strip()[:20]})
    return leaks, rules


#: a row with this many figures is a table record, never part of a header block
RECORD_FIGURES = 3


def check_header_block(model, tables) -> list:
    """d: cells of the header block over the largest table whose span reaches
    right of it. The header block is the rows directly above the table: it
    ends upward at the table before it or at a RECORD row (RECORD_FIGURES or
    more figures). On a many-page sheet another page's records above the
    table belong to that page's table (one the detector did not find), not
    to this table's header block (G1: long_digital_25pg page 5 vs page 6)."""
    if not tables:
        return []
    main = max(tables, key=lambda t: t["bottom"] - t["top"])
    before = [t for t in tables if t["bottom"] < main["top"]]
    start = max(t["bottom"] for t in before) + 1 if before else 1
    rows = _rows(model)
    for r in range(main["top"] - 1, start - 1, -1):
        if sum(1 for v in rows.get(r, {}).values() if _is_figure(v)) >= RECORD_FIGURES:
            start = r + 1
            break
    out = []
    for (r, c), v in sorted(model["anchors"].items()):
        if start <= r < main["top"] and _span_end(model, r, c) > main["right"]:
            out.append({"check": "d_header_wider", "cell": _addr(r, c),
                        "detail": "%s right of table %s" % (_text(v).strip()[:30], _range(main))})
    return out


def check_headers(model, tables) -> list:
    """e: body columns with no header cell; 3+ column tables with no header row."""
    rows = _rows(model)
    out = []
    for t in tables:
        body_cols = sorted(t["cols"])
        if t["header"] is None:
            first_col_text = all(isinstance(rows[r].get(body_cols[0]), str) and not _is_figure(rows[r].get(body_cols[0]))
                                 for r in t["body"] if body_cols[0] in rows[r])
            if len(body_cols) <= 2 and first_col_text:
                continue                       # a key/value list needs no header
            out.append({"check": "e_no_header", "cell": _addr(t["top"], body_cols[0]),
                        "detail": "table %s has no header row (%d columns)" % (_range(t), len(body_cols))})
            continue
        head = rows[t["header"]]
        headed = set()
        for c in head:
            for k in range(c, _span_end(model, t["header"], c) + 1):
                headed.add(k)
        for c in body_cols:
            if c not in headed:
                r = next(r for r in t["body"] if c in rows[r])
                out.append({"check": "e_no_header", "cell": _addr(r, c),
                            "detail": "column %s of table %s has no header (%d values)" % (_col(c), _range(t), t["cols"][c])})
    return out


def _figures(s: str) -> list:
    """The amount / date / id tokens of a text, as (start, end, kind)."""
    found = []
    for m in DATE_NUM.finditer(s):
        found.append((m.start(), m.end(), "date"))
    for rx in (DATE_TEXT_1, DATE_TEXT_2):
        for m in rx.finditer(s):
            mon = (m.group(2) if rx is DATE_TEXT_1 else m.group(1)).lower()[:3]
            if mon in MONTHS:
                found.append((m.start(), m.end(), "date"))
    for m in AMOUNT.finditer(s):
        if not any(a <= m.start() < b for a, b, _k in found):
            found.append((m.start(), m.end(), "amount"))
    for m in IDENT.finditer(s):
        if not any(a <= m.start() < b for a, b, _k in found):
            found.append((m.start(), m.end(), "id"))
    return sorted(found)


def check_fused(model) -> list:
    out = []
    for (r, c), v in sorted(model["anchors"].items()):
        if not isinstance(v, str):
            continue
        s = v.strip()
        if "\n" in s or (len(s) > 60 and len(s.split()) >= 8):
            continue                                   # prose, not a field
        m = LEADER.search(s)
        if m and s[m.end():].strip():
            out.append({"check": "f_fused", "cell": _addr(r, c), "detail": "leader with value: " + s[:60]})
            continue
        if GLUE_DIGIT_WORD.search(s) or GLUE_WORD_DIGIT.search(s):
            out.append({"check": "f_fused", "cell": _addr(r, c), "detail": "digits glued to a word: " + s[:60]})
            continue
        figs = _figures(s)
        if len(figs) >= 2:
            fused = False
            for (_a0, a1, _ka), (b0, _b1, _kb) in zip(figs, figs[1:]):
                between = s[a1:b0]
                if RANGE_JOIN.fullmatch(between) and between.strip():
                    continue                           # one range: 08/01/2026 - 08/31/2026
                if between.strip() == "" or len(between.strip()) > 2:
                    fused = True
            if fused:
                out.append({"check": "f_fused", "cell": _addr(r, c), "detail": "two figures in one cell: " + s[:60]})
    return out


def check_drift(model, tables) -> list:
    rows = _rows(model)
    out = []
    for t in tables:
        body = t["body"]
        if len(body) < 3:
            continue
        n = len(body)
        headed = set()
        if t["header"] is not None:
            for c in rows[t["header"]]:
                headed.update(range(c, _span_end(model, t["header"], c) + 1))
        for c, cnt in sorted(t["cols"].items()):
            if cnt * 3 >= n or c in headed:
                continue                               # a headed column is a column
            for nb in (c - 1, c + 1):
                if t["cols"].get(nb, 0) * 2 < n:
                    continue
                nb_fig = any(_is_figure(rows[x][nb]) for x in body if nb in rows[x])
                for r in body:
                    if c in rows[r] and nb not in rows[r] and _is_figure(rows[r][c]) == nb_fig:
                        out.append({"check": "g_drift", "cell": _addr(r, c),
                                    "detail": "%s sits in column %s; the table's column is %s" % (
                                        _text(rows[r][c]).strip()[:30], _col(c), _col(nb))})
                break
    return out


def check_two_row(model) -> list:
    rows = _rows(model)
    out, order = [], sorted(rows)
    i = 0
    while i < len(order):
        run = [order[i]]
        while i + 1 < len(order) and order[i + 1] == order[i] + 1:
            i += 1
            run.append(order[i])
        i += 1
        if len(run) < 6:
            continue
        sigs = [frozenset(rows[r]) for r in run]
        k = 0
        while k + 5 < len(sigs):
            a, b = sigs[k], sigs[k + 1]
            if a != b and len(a & b) <= min(len(a), len(b)) // 2:
                j = k
                while j < len(sigs) and sigs[j] == (a if (j - k) % 2 == 0 else b):
                    j += 1
                if j - k >= 6:
                    out.append({"check": "h_two_row", "cell": _addr(run[k], min(a)),
                                "detail": "rows %d-%d alternate between columns %s and %s" % (
                                    run[k], run[j - 1], ",".join(_col(c) for c in sorted(a)),
                                    ",".join(_col(c) for c in sorted(b)))})
                    k = j
                    continue
            k += 1
    return out


def _need(text, size=11.0, bold=False) -> float:
    try:
        from app.services import excel_fit
        return float(excel_fit.text_need(text, size or 11.0, bool(bold)))
    except Exception:
        return 1.1 * len(text) * max(float(size or 11.0), 8.0) / 11.0


def check_width(model, layout) -> tuple:
    """i: (summary dict, defects) - the defects for Organized only."""
    widths = model["widths"]
    total = sum(widths.values())
    widest = max(widths.values()) if widths else 0.0
    defects = []
    if layout == "organized":
        for k, w in widths.items():
            if w > MAX_ORGANIZED_WIDTH:
                defects.append({"check": "i_over_40", "cell": _addr(1, k), "detail": "column %s width %.1f" % (_col(k), w)})
        ws = model["ws"]
        for (r, c), v in model["anchors"].items():
            cell = ws.cell(row=r, column=c)
            if isinstance(v, str) and cell.alignment is not None and cell.alignment.wrap_text:
                span = sum(widths.get(k, DEFAULT_WIDTH) for k in range(c, _span_end(model, r, c) + 1))
                # wrapping breaks at spaces: the longest WORD must fit, or it is cut mid-word
                longest = max(_need(word, cell.font.size, cell.font.bold) for word in v.split()) if v.strip() else 0
                if longest > span * 1.05:
                    defects.append({"check": "i_wrapped_long", "cell": _addr(r, c), "detail": "longest word needs %.0f, span %.0f wide" % (longest, span)})
    return {"i_width_total": round(total, 1), "i_widest": round(widest, 1)}, defects


def check_overflow(model) -> list:
    ws, widths = model["ws"], model["widths"]
    rows = _rows(model)
    out = []
    for (r, c), v in sorted(model["anchors"].items()):
        if not isinstance(v, str) or "\n" in v:
            continue
        cell = ws.cell(row=r, column=c)
        al = cell.alignment
        if al is not None and (al.wrap_text or (al.horizontal or "left") != "left"):
            continue
        end = _span_end(model, r, c)
        have = sum(widths.get(k, DEFAULT_WIDTH) for k in range(c, end + 1))
        need = _need(v, cell.font.size, cell.font.bold)
        if need <= have * 1.05 + 1:
            continue
        if al is not None and al.shrink_to_fit and (need <= have * 1.1 + 1 or len(v.split()) <= 2):
            continue                                   # shown whole: a label, or prose at >= 10/11 size
        if end > c:
            # a merged cell never spills: its text is cut at the merge
            out.append({"check": "j_overflow", "cell": _addr(r, c),
                        "detail": "%.0f chars needed, %.0f in merge %s:%s, not wrapped: cut" % (need, have, _addr(r, c), _addr(r, end))})
            continue
        k = end + 1
        while need > have:
            if k in rows.get(r, {}) or (r, k) in model["covered"]:
                break                                  # cut by a neighbour, not a spill
            if k > model["max_col"]:
                out.append({"check": "j_overflow", "cell": _addr(r, c),
                            "detail": "%.0f chars needed, %.0f in span, spills past column %s" % (need, have, _col(model["max_col"]))})
                break
            have += widths.get(k, DEFAULT_WIDTH)
            k += 1
    return out


# -- k: number conservation ---------------------------------------------------

def _num_key(s: str):
    t = s.strip().replace(",", "").replace("−", "-").replace("–", "-")
    for ch in "$€£":
        t = t.replace(ch, "")
    neg = t.startswith("(") and t.endswith(")")
    t = t.strip("()").rstrip("%")
    if t.endswith("-"):
        t, neg = t[:-1], True
    t = t.lstrip("+")
    if not re.fullmatch(r"-?\d+(\.\d+)?", t or ""):
        return None
    try:
        d = Decimal(t)
    except InvalidOperation:
        return None
    if neg:
        d = -d
    f = format(d.normalize(), "f")
    if "." in f:
        f = f.rstrip("0").rstrip(".")
    return "N:" + (f if f not in ("", "-0") else "0")


def _num_keys(s: str) -> set:
    """The number key and, for a negative, its unsigned twin: a trailing
    minus printed a space away (`26.08 -`) is read as two tokens."""
    k = _num_key(s)
    if not k:
        return set()
    return {k, "N:" + k[3:]} if k.startswith("N:-") else {k}


def _date_keys(s: str) -> set:
    out = set()
    m = DATE_NUM.fullmatch(s.strip())
    if m:
        if m.group(4):
            cands = [(int(m.group(4)), int(m.group(5)), int(m.group(6)))]
        else:
            a, b, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
            if y < 100:
                y += 2000
            cands = [(y, a, b), (y, b, a)]
        for y, mo, d in cands:
            if 1 <= mo <= 12 and 1 <= d <= 31:
                out.add("D:%04d-%02d-%02d" % (y, mo, d))
    for rx in (DATE_TEXT_1, DATE_TEXT_2):
        m = rx.fullmatch(s.strip())
        if m:
            if rx is DATE_TEXT_1:
                d, mon, y = int(m.group(1)), m.group(2).lower()[:3], int(m.group(3))
            else:
                mon, d, y = m.group(1).lower()[:3], int(m.group(2)), int(m.group(3))
            if mon in MONTHS and 1 <= d <= 31:
                out.add("D:%04d-%02d-%02d" % (y, MONTHS.index(mon) + 1, d))
    return out


def token_keys(tok: str) -> set:
    """Every key a printed or written token can match under: its raw form,
    its number (separators, currency, parentheses, trailing minus
    normalised), its date (both day/month readings), its box prefix."""
    raw = tok.strip().strip(",;:()[]`\"'*").lower()
    keys = {raw} if raw else set()
    keys |= _num_keys(tok)
    keys |= _date_keys(tok)
    m = re.match(r"\d+[a-z]?", raw)
    if m and m.group(0) != raw and raw[len(m.group(0)):len(m.group(0)) + 1].isalpha():
        keys.add(m.group(0))                           # `1atotal` carries box 1a
    return keys


def text_tokens(line: str) -> list:
    """Tokens holding a digit; a date with a month name stays one token. A
    dot leader is a separator, never part of a token (`Gain.....0.00` is
    the word `Gain` and the figure `0.00`)."""
    s = re.sub(r"\.{3,}|…+", " ", line)
    s = DATE_TEXT_1.sub(lambda m: m.group(0).replace(" ", JOIN).replace(",", ""), s)
    s = DATE_TEXT_2.sub(lambda m: m.group(0).replace(" ", JOIN).replace(",", ""), s)
    out = []
    for piece in s.split():
        piece = piece.replace(JOIN, " ")
        if any(ch.isdigit() for ch in piece):
            out.append(piece)
    return out


def value_keys(v) -> set:
    if v is None or isinstance(v, bool):
        return set()
    if isinstance(v, (_dt.datetime, _dt.date)):
        return {"D:%04d-%02d-%02d" % (v.year, v.month, v.day)}
    if isinstance(v, (int, float)):
        return _num_keys(repr(float(v)) if isinstance(v, float) else str(v))
    keys = set()
    for line in str(v).split("\n"):
        for tok in text_tokens(line):
            keys |= token_keys(tok)
    return keys


def pdf_lines(path) -> list:
    """[(page, line text)] from the perception (OCR for scan pages)."""
    sys.path.insert(0, str(ROOT))
    from tests.harness.bootstrap import bootstrap
    bootstrap()
    import perception as P
    doc = P.read_document(path)
    if any(p.get("needs_ocr") for p in doc.get("pages") or []):
        try:
            P.ocr_pages(doc, path)
        except Exception as e:
            print("[AUDIT] OCR not run (%s)" % type(e).__name__)
    out = []
    for pg in doc.get("pages") or []:
        words = {w["id"]: w for w in pg.get("words") or []}
        for ln in pg.get("lines") or []:
            ws = [words[i] for i in ln.get("word_ids") or [] if i in words]
            ws.sort(key=lambda w: w["x0"])
            if ws:
                out.append((pg.get("page") or 0, " ".join(str(w["text"]) for w in ws)))
    return out


def conservation(doc_sheets, check_ws, lines) -> dict:
    """k: every token with a digit in `lines` ([(page, text)]) must have a
    key in the document sheets; found only on the Layout check sheet =
    listed; found nowhere = missing."""
    have, listed = set(), set()
    for ws in doc_sheets:
        for row in ws.iter_rows():
            for c in row:
                have |= value_keys(c.value)
    if check_ws is not None:
        for row in check_ws.iter_rows():
            for c in row:
                listed |= value_keys(c.value)
    missing, only_listed, total = [], [], 0
    seen = set()
    for page, line in lines:
        for tok in text_tokens(line):
            total += 1
            keys = token_keys(tok)
            if keys & have:
                continue
            key = min(keys) if keys else tok
            if key in seen:
                continue
            seen.add(key)
            if keys & listed:
                only_listed.append({"page": page, "token": tok, "line": line[:60]})
            else:
                missing.append({"check": "k_missing", "cell": "page %s" % page, "detail": tok + "  in: " + line[:60]})
    return {"tokens": total, "k_listed": len(only_listed), "k_missing": len(missing),
            "listed": only_listed, "missing": missing}


# -- a sheet, a workbook, a folder --------------------------------------------

def audit_sheet(ws, layout: str) -> dict:
    model = sheet_model(ws)
    tables = detect_tables(model)
    spacer, sparse = check_columns(model)
    leaks, rules = check_page_numbers(model)
    width, wdef = check_width(model, layout)
    defects = (spacer + sparse + check_leaders(model) + leaks + rules
               + check_header_block(model, tables)
               + (check_headers(model, tables) if layout == "organized" else [])
               + check_fused(model) + check_drift(model, tables) + check_two_row(model)
               + wdef + check_overflow(model))
    counts = Counter(d["check"] for d in defects)
    rep = {"sheet": ws.title, "layout": layout, "columns": model["max_col"], "rows": model["max_row"],
           "counts": {k: counts.get(k, 0) for k in CHECKS if k != "k_missing"},
           "tables": [{"range": _range(t), "header": t["header"], "columns": len(t["cols"])} for t in tables],
           "defects": defects}
    rep["counts"].update(width)
    return rep


def audit_workbook(wb, layout: str, lines=None) -> dict:
    sheets = [ws for ws in wb.worksheets if ws.title not in SIDE_SHEETS]
    check = wb["Layout check"] if "Layout check" in wb.sheetnames else None
    rep = {"layout": layout, "sheets": [audit_sheet(ws, layout) for ws in sheets]}
    if lines is not None:
        rep["conservation"] = conservation(sheets, check, lines)
    return rep


def totals(report: dict) -> Counter:
    tot = Counter()
    for _stem, d in report["documents"].items():
        for layout, rep in d["layouts"].items():
            for sh in rep["sheets"]:
                for k, v in sh["counts"].items():
                    if k in CHECKS:
                        tot[layout + "." + k] += v
            if rep.get("conservation"):
                tot[layout + ".k_missing"] += rep["conservation"]["k_missing"]
    return tot


HEAD = ["doc", "layout", "cols", "spacer", "sparse", "leader", "pageno", "rule", "hdrwide",
        "nohdr", "fused", "drift", "2row", "width", "widest", ">40", "wraplong", "spill", "missing", "listed"]
ROW = "%-28s %-10s %4s %6s %6s %6s %6s %4s %7s %5s %5s %5s %4s %6s %6s %3s %8s %5s %7s %6s"


def print_table(report: dict) -> None:
    print(ROW % tuple(HEAD))
    for stem, d in sorted(report["documents"].items()):
        for layout, rep in sorted(d["layouts"].items()):
            cons = rep.get("conservation") or {}
            for sh in rep["sheets"]:
                c = sh["counts"]
                print(ROW % (stem[:28], layout, sh["columns"], c["a_spacer"], c["a_sparse"], c["b_leaders"],
                             c["c_page_numbers"], c["c_footer_rules"], c["d_header_wider"], c["e_no_header"],
                             c["f_fused"], c["g_drift"], c["h_two_row"], c.get("i_width_total", ""),
                             c.get("i_widest", ""), c["i_over_40"], c["i_wrapped_long"], c["j_overflow"],
                             cons.get("k_missing", ""), cons.get("k_listed", "")))
            if not rep["sheets"]:
                print(ROW % ((stem[:28], layout, 0) + ("",) * 17) + "  (not laid out: %s)" % rep.get("missed"))


def find_pdf(stem: str, folder: Path):
    for p in (folder / (stem + ".pdf"), folder / (stem + ".PDF")):
        if p.exists():
            return p
    hits = sorted(DOCS.rglob(stem + ".pdf"))
    return hits[0] if hits else None


IMAGES = (".jpg", ".jpeg", ".png", ".webp", ".tif", ".tiff", ".bmp")


def audit_folder(in_dir: Path, render_dir=None) -> dict:
    import openpyxl
    sys.path.insert(0, str(ROOT / "tools"))
    pdfs = sorted(list(in_dir.glob("*.pdf")) + list(in_dir.glob("*.PDF")))
    books = sorted(in_dir.glob("*_as_printed.xlsx")) + sorted(in_dir.glob("*_organized.xlsx"))
    report = {"in_dir": str(in_dir), "documents": {}}
    if pdfs and not books:
        import t15_render as R
        render_dir = Path(render_dir) if render_dir else in_dir.parent / "t15_rendered"
        render_dir.mkdir(parents=True, exist_ok=True)
        sys.path.insert(0, str(ROOT))
        from tests.harness.bootstrap import bootstrap
        bootstrap()
        for pdf in pdfs:
            R.render(pdf, render_dir)
        for img in sorted(p for p in in_dir.iterdir() if p.suffix.lower() in IMAGES):
            report["documents"][img.stem] = {"layouts": {}, "note": "image: no text layer, not laid out by either layout"}
        books = sorted(render_dir.glob("*_as_printed.xlsx")) + sorted(render_dir.glob("*_organized.xlsx"))
    lines_cache = {}
    for book in books:
        layout = "as_printed" if book.stem.endswith("_as_printed") else "organized"
        stem = book.stem[: -len("_" + layout)]
        pdf = find_pdf(stem, in_dir)
        if pdf is not None and stem not in lines_cache:
            lines_cache[stem] = pdf_lines(pdf)
        wb = openpyxl.load_workbook(book)
        rep = audit_workbook(wb, layout, lines_cache.get(stem))
        rep["workbook"] = str(book)
        if pdf is None:
            rep["note"] = "source PDF not found: conservation not checked"
        if "Not organized" in wb.sheetnames:
            rep["missed"] = [[c.value for c in row] for row in wb["Not organized"].iter_rows(min_row=2)]
        report["documents"].setdefault(stem, {"layouts": {}})["layouts"][layout] = rep
    report["totals"] = dict(totals(report))
    return report


def compare(base: dict, now: dict) -> None:
    b, n = Counter(base.get("totals") or {}), Counter(now.get("totals") or {})
    print("%-28s %8s %8s %s" % ("check", "baseline", "now", "change"))
    for k in sorted(set(b) | set(n)):
        d = n.get(k, 0) - b.get(k, 0)
        word = ("WORSE +%d" % d) if d > 0 else ("better %d" % d) if d < 0 else "same"
        print("%-28s %8d %8d %s" % (k, b.get(k, 0), n.get(k, 0), word))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("in_dir")
    ap.add_argument("out")
    ap.add_argument("--render", default=None, help="where rendered workbooks go when IN_DIR holds PDFs")
    ap.add_argument("--compare", default=None, help="a previous OUT.json to compare totals with")
    a = ap.parse_args(argv)
    report = audit_folder(Path(a.in_dir), a.render)
    Path(a.out).write_text(json.dumps(report, indent=1, default=str), encoding="utf-8")
    print_table(report)
    print("TOTALS", json.dumps(report["totals"], sort_keys=True))
    if a.compare:
        compare(json.loads(Path(a.compare).read_text(encoding="utf-8")), report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
