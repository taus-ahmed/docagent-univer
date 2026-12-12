"""RUN T18, phase 1: a filled-in workbook becomes its SHAPE.

A template is headings and labels with empty cells beside and under them. A
workbook that already holds one document's data has that document's words in
those cells, and every later document would get them copied in.
`Structure(sheet).read()` says what each non-empty cell of a filled-in sheet is:

  heading of a table, kept      label, kept      formula, kept
  value: emptied, and filled in from each document when a label names it

An ambiguous text (a business name, a title with no value beside it) is a
VALUE: an empty cell is seen, a wrong word is not. General features only:
position, look, kind of content, repetition.
"""
from __future__ import annotations

import datetime as dt
import re

# -- what a cell's content looks like -------------------------------------------
_CUR = r"(?:[A-Z]{2,3}\$?|[$£€¥₹])"
_NUM = re.compile(rf"^[(+\-−–]*\s*{_CUR}?\s*[(+\-−–]*\s*\d[\d,.' ]*\s*%?\)?\s*(?:{_CUR}|CR|DR|[-−])?\)?$", re.I)
_MON = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*"
_DATE = re.compile(rf"^(?:(?:\d{{1,2}}|\d{{4}})[/.\-]\d{{1,2}}[/.\-](?:\d{{1,2}}|\d{{4}})|\d{{1,2}}[ \-]{_MON}\.?,?[ \-]*\d{{2,4}}|{_MON}\.? \d{{1,2}},? *\d{{2,4}}"
                   rf"|\d{{1,2}}[ \-/]{_MON}|{_MON} \d{{1,2}}|\d{{1,2}}[/]\d{{1,2}}|{_MON}[ \-']*\d{{4}})(?:[ T]\d\d:\d\d(?::\d\d)?)?$", re.I)
_YEAR = re.compile(r"^(?:fy ?)?(?:19|20)\d\d(?:[/-]\d\d(?:\d\d)?)?$", re.I)
#: what heads a column of a statement: a year, a quarter, a half, a month
_PERIOD = re.compile(rf"^(?:(?:fy ?)?(?:19|20)\d\d(?:[/-]\d\d(?:\d\d)?)?|[QH][1-4](?: \d{{2,4}})?|{_MON}(?:[ \-']*\d{{2,4}})?)$", re.I)
_BOX = re.compile(r"^(\d{1,2})[a-z]{0,2}[.)]?\s+[A-Z][a-z]+")       # the number and name of a box on a form
# RUN T20 P8 (H): a label with its own colon and words after it, inside one
# long cell - "<instruction>: <options or answers>". A column's heading names
# the column; it does not carry a label and what follows it.
_INNER_LABEL = re.compile(r"^[^:]{8,}?[^\s\d:]:\s+\S.{8,}$")
_COMPANY = re.compile(r"(?:\b(?:ltd|limited|llc|l\.l\.c|inc|incorporated|corp|corporation|plc|llp|gmbh|fze|fzco|fzc|fz-llc|pvt|pte|"
                      r"bank|n\.a|s\.a|b\.v)|(?:&|\band) (?:co|sons|partners|associates))\.?\W*$", re.I)
_CONTACT = re.compile(r"@\w|https?:|www\.|\.(?:com|org|net|co\.uk|gov)\b", re.I)
_TOTAL = re.compile(r"^(?:(?:sub-?\s?totals?|grand totals?|totals?|net|gross|balance (?:due|c/?f|carried)|amount due|to pay|"
                    r"closing balance|ending balance|new balance)\b|[\w ]{3,30} totals?:?$|(?:tax|vat)(?: amount| \(?\d+%\)?)?:?$)", re.I)
_FILE = re.compile(r"\.(?:pdf|png|jpe?g|webp|tiff?|bmp|xlsx)\b", re.I)
_BOTH = re.compile(r"^[A-Za-z][^:\d]{1,30}:\s*\S")          # "Name: J Smith" in one cell
#: RUN T19 (0B, class B): page furniture - a page number or label, a count line
_PAGE = re.compile(r"^(?:page\s*)?(?:\d{1,4}|[ivx]{1,5})\s*(?:of|/|-)\s*\d{1,4}$|^page(?:\s*(?:no\.?|#|:))?\s*\d{0,4}$"
                   r"|^-\s*\d{1,4}\s*-$|^(?:continued|cont'd|cont\.)(?: on next page)?$", re.I)
_COUNT = re.compile(r"^\d{1,7}\s+[A-Za-z]{3,}s\.?$", re.I)  # "90 INVOICES", "112 records"
_AGG = re.compile(r"=\s*(?:SUM|SUBTOTAL|AVERAGE|COUNTA?|MAX|MIN)\(", re.I)
#: words labels are made of: a text of these alone is a label wherever it stands
_VOCAB = set("""account accounts acct activity address adjustment adjustments allowance amount amounts approved assets authorised
authorized balance balances bank bill billing bonus branch brought carried carrier cash category charge charges check checks cheque cheques city
client closing code commission company contact contractor contributions cost costs country credit credits currency current customer date dates
day days debit debits deduction deductions delivery department deposit deposits description detail details direct discount document due
earning earnings email employee employees employer end ending equity exempt expense expenses federal fee fees fixed forward freight from fund funds
general gross hour hours iban id income information insurance interest inventory invoice invoices invoiced issue issued item items job
liabilities liability line lines list loan location long medicare memo method month monthly name net notes no number office opening
operating order orders other overtime paid page particulars party pay payable payee payer payment payments payroll penalty pension period
personal phone po position post prepared price primary product profit loss project property purchase qty quantity quote rate receipt receipts
receivable received recipient ref reference regular remit rent report required reserves result retained revenue reviewed routing salary sales
schedule seller service services ship shipment shipping sick signature signed sku social security sold sort source start state status
street subtotal sub summary supplier swift tax taxable taxes tel telephone term terms time title to total totals trading transaction transactions
transfer type unit units vacation value vat vendor voucher wage wages withdrawal withdrawals withheld withholding year yearly ytd zip
agent borrower filer holder insured landlord lender member owner patient policy student tenant trader
before after taxation out in on of and the for at by per as with or a""".split())
_SMALL = {"of", "and", "the", "for", "at", "by", "per", "from", "as", "with", "or", "a", "to", "in", "on", "out", "other", "no"}


def kind(v) -> str:
    """num | date | id | name | some (a text with a digit or two) | label
    (ends with a colon) | word"""
    if isinstance(v, (bool, int, float)):
        return "num"
    if isinstance(v, (dt.date, dt.time)):
        return "date"
    s = str(v).strip()
    if _DATE.match(s):
        return "date"
    if _NUM.match(s) and not re.match(r"(?:vat|tax|gst|hst|pst) ?\d+ ?%", s, re.I):
        return "id" if re.fullmatch(r"0\d{3,}|\d{9,}", s) else "num"
    digits = sum(ch.isdigit() for ch in s)
    if s.endswith(":") and digits <= 2 and len(s) <= 60:
        return "label"
    if _CONTACT.search(s) or _COMPANY.search(s) or _FILE.search(s) or _BOTH.match(s):
        return "name"
    if re.fullmatch(r"[A-Za-z]{1,3}\d{1,2}", s):
        return "some"                                    # Q1, H2
    if digits >= 3 or (digits and " " not in s and not re.match(r"^\d{1,2}[.)]?[A-Za-z]", s)):
        return "id"
    if len(s.split()) > 9 or len(s) > 70:
        return "name"
    return "some" if digits else "word"


FIGURE = ("num", "date", "id")
VALUE = FIGURE + ("name",)
TEXT = ("word", "some", "name", "label")


def looks_like_data(v) -> bool:
    """RUN T19 (0B): a typed text that is one document's own - a figure, a
    date, a reference, a name - and not a year, a period, a numbered box or
    a label with a colon. The cell-level classifier; `Structure` adds position."""
    s = str(v if v is not None else "").strip()
    if not s:
        return False
    return kind(v) in VALUE and not _PERIOD.match(s) and not _YEAR.match(s) and not _BOX.match(s)


# RUN T21 (P7): the look for more records under a listing's totals ends where
# the listing's own headings are printed again (another table begins there)
HEADS_AGAIN_END = True
# RUN T21 P7 (run 72): a heading line printed again over every section is never
# read as headings down the side (`Structure._turned`); False = the old reading
TURNED_AGAIN = True
# RUN T21 P7 (run 68): a line whose next line repeats its shape is a listing's
# record, its word a label (`Structure._pairs`); False = the old reading
LISTING_RECORD = True


def vocab(s) -> bool:
    w = re.findall(r"[A-Za-z]+", str(s).casefold())
    return bool(w) and len(w) <= 6 and all(x in _VOCAB for x in w) and any(x not in _SMALL for x in w)


def is_filled(sheets) -> bool:
    """Whether any sheet holds a document's data: figures, ids or dates outside
    its tables, or a table of three records. `sheets` are readers in which the
    tables and examples of an EMPTY template have been looked for."""
    for s in sheets:
        def inside(r, c, s=s):
            return any(g["r1"] <= r <= g["r2"] and g["c1"] <= c <= g["c2"] for g in s.regions)
        for g in s.regions:
            rows = [r for r in range(g["r1"] + 1, g["r2"] + 1)
                    if sum((r, c) in s.value for c in range(g["c1"], g["c2"] + 1)) > 1]
            if len(rows) >= 3 or any((g["r1"], c) in s.value and kind(s.value[(g["r1"], c)]) == "id"
                                     for c in range(g["c1"], g["c2"] + 1)):
                return True
        for (r, c), v in s.value.items():
            if inside(r, c):
                continue
            k = kind(v)
            if k in ("num", "date") and not _YEAR.match(str(v).strip()):
                return True
            if k == "id" and len(re.findall(r"\d", str(v))) >= 5 or k == "name" and s.examples and _COMPANY.search(str(v)):
                return True
    return False


class Structure:
    """What the cells of one filled-in sheet are. Rows and columns 0-based.

    regions   tables, as `grid["regions"]`, in the FILE's rows
    examples  the cells of each table's first record
    emptied   {cell: value} taken out of the sheet, label and value cells only
    fill      {cell: (label cell, heading cell or None)} filled in later
    drop      rows of the file the template does not need
    kept      cells whose text stays as it is typed
    """

    def __init__(self, s):
        self.s, self.v, self.f = s, s.value, s.formula
        self.k = {rc: kind(v) for rc, v in self.v.items()}
        self.regions, self.examples, self.emptied, self.fill, self.drop, self.kept = [], set(), {}, {}, set(), set()
        self.inner = set()               # a word repeated in every record of a block
        self.claimed, self.blocks, self.heads, self.again, self.under = set(), [], {}, set(), set()
        self.furniture = set()           # the page's own lines (T19 0B): never a label
        self.group_lines = set()         # a grouped listing's head / closing lines (T21 P7): never records
        self.rows = sorted({r for r, _c in set(self.v) | set(self.f)})
        self.last = self.rows[-1] if self.rows else 0
        self.byrow = {}
        for r, c in set(self.v) | set(self.f):
            self.byrow.setdefault(r, []).append(c)
        for x in self.byrow.values():
            x.sort()
        self.wide = {}                   # (row, covered column) -> the merge's own cell
        for r1, c1, r2, c2 in s.merges:
            if (r2 - r1 + 1) * (c2 - c1 + 1) < 5000:
                for r in range(r1, r2 + 1):
                    for c in range(c1, c2 + 1):
                        self.wide[(r, c)] = (r1, c1)

    def read(self, named=()):
        for g in named:                                   # Excel's own tables and filters
            g = {**g, "r2": max([r for r in self.rows if g["r1"] < r <= g["r2"]], default=g["r2"])}
            if not self._clash(g):
                self._claim(g, g["r1"] + 1)
        # RUN T19 (0B, class A): a list under a row of headings is ONE table
        # named by that row. The record-of-several-rows reader comes after,
        # on what no heading row claimed: before, it took the alternating
        # rows of a plain list for records and named its columns from the data.
        self._headed()
        self._many_rows()
        if not getattr(self.s, "ours", False):               # a download names each table once
            self._one_listing()
        self._turned()
        self._pairs()
        self._rows_to_drop()
        return self

    # -- looks -----------------------------------------------------------------
    def look(self, r, c):
        s = self.s.style.get((r, c), {}) if r not in getattr(self.s, "strip", ()) else {}
        return bool(s.get("bold")), s.get("bgColor") if s.get("bgColor") != "#ffffff" else None

    def bold(self, r, c):
        b, bg = self.look(r, c)
        if r in getattr(self.s, "strip", ()):
            return False
        return b or bg is not None

    def cols(self, r, lo=0, hi=10 ** 6):
        return [c for c in self.byrow.get(r, []) if lo <= c <= hi and (r, c) not in self.claimed]

    def kk(self, r, c):
        return "num" if (r, c) in self.f else self.k.get((r, c), "")

    def _clash(self, g):
        return any(x["r1"] <= g["r2"] and g["r1"] <= x["r2"] and x["c1"] <= g["c2"] and g["c1"] <= x["c2"] for x in self.regions)

    def _claim(self, g, first, record=1, head_rows=1):
        """A table: its headings kept, its first record the example."""
        self.regions.append(g)
        for r in range(g["r1"], g["r2"] + 1):
            for c in range(g["c1"], g["c2"] + 1):
                rc = (r, c)
                self.claimed.add(rc)
                if rc not in self.v:
                    continue
                if r < g["r1"] + head_rows:
                    self.kept.add(rc)
                elif first <= r < first + record:
                    (self.kept if rc in self.inner else self.examples).add(rc)
        g["_first"], g["_record"] = first, record

    # -- a record on two or three rows ------------------------------------------
    def _sig(self, r):
        return tuple((c, {"num": "n", "date": "d"}.get(self.kk(r, c), "t")) for c in self.cols(r))

    def _many_rows(self):
        sig = {r: self._sig(r) for r in range(self.last + 1)}
        r = 0
        while r <= self.last:
            best = None
            for p in (2, 3, 4) if sig[r] else ():
                n = 1
                while r + n * p <= self.last and all(
                        self._alike(sig.get(r + i, ()), sig.get(r + n * p + i, ())) for i in range(p)):
                    n += 1
                if n >= 2 and self._is_record(sig, r, p, n) and (best is None or n * p > best[0] * best[1]):
                    best = (n, p)
            if not best:
                r += 1
                continue
            self._record_block(sig, r, best[1], best[0])
            r += best[0] * best[1]

    @staticmethod
    def _alike(a, b):
        return a == b or (bool(a) and bool(b) and a[0] == b[0] and len(set(a) & set(b)) * 5 >= 4 * max(len(a), len(b)))

    def _is_record(self, sig, r, p, n):
        full = [i for i in range(p) if sig[r + i]]
        if len(full) < 2 or full[0] != 0:
            return False
        if any(self.k.get((r + i, c)) == "label" for i in full for c, _t in sig[r + i]):
            return False
        # RUN T19 (0B, class A): rows of a word and one value each are a list
        # of labels with their values, whatever rhythm the values' kinds keep
        if all(len(sig[r + i]) == 2 and sig[r + i][0][1] == "t" and self.k.get((r + i, sig[r + i][0][0])) in ("word", "some")
               for i in full):
            return False
        types = {}                                           # column -> kinds, per row of the record
        for i in full:
            for c, t in sig[r + i]:
                types.setdefault(c, []).append(t)
        if not any(t == "d" for x in types.values() for t in x):
            return False                                     # with no date it is rows of label and value
        mixed = any(len(set(x)) > 1 for x in types.values())  # one column holds a name, then a date
        a, b = sig[r], sig[r + full[1]]
        later = a[0][0] not in [c for c, _t in b] and len(b) >= 2 and any(t != "t" for _c, t in b)
        if not mixed and not (later and n >= 3 and len(full) == p):
            return False
        if n < 3:                                            # two records prove little
            return mixed and sum(len(sig[r + i]) for i in full) >= 4 and all(
                self.v.get((r + i, c)) != self.v.get((r + p + i, c)) for i in full for c, t in sig[r + i] if t != "n")
        return True

    def _record_block(self, sig, r, p, n):
        full = [i for i in range(p) if sig[r + i]]
        cells = sorted({(i, c) for k in range(n) for i in full for c, _t in sig.get(r + k * p + i, ())})
        same = {(i, c) for i, c in cells if n >= 3 and self.k.get((r + i, c)) == "word"
                and len({self.v.get((r + j * p + i, c)) for j in range(n)}) == 1}
        ask = [x for x in cells if x not in same]
        self.inner |= {(r + k * p + i, c) for i, c in same for k in range(n)}
        col = [c for _i, c in cells]
        # headings typed over the block: one row of words, or one for each row of the record
        head = 0
        for h in (len(full), 1):
            if r < h:
                continue
            up = list(range(r - h, r))
            if all(len(self.cols(x)) > 1 and all(self.k.get((x, c)) in ("word", "some") for c in self.cols(x))
                   and {c for c, _t in sig[r + full[j]]} >= set(self.cols(x)) for j, x in enumerate(up)):
                head = h
                break
        # RUN T19 (0B, class A): a column nobody headed says so in plain words;
        # no name is passed off as the file's own
        names = {rc: f"{nm} (no heading)" for rc, nm in self._names(r, p, n, ask, sig).items()}
        for j in range(head):
            for c in self.cols(r - head + j):
                names[(full[j], c)] = str(self.v[(r - head + j, c)]).strip()
        used, heads = {}, {}
        for rc in ask:
            base = names[rc]
            used[base] = used.get(base, 0) + 1
            heads[f"{rc[0]},{rc[1]}"] = base if used[base] == 1 else f"{base} {used[base]}"
        self._claim({"type": "table", "r1": r - head, "c1": min(col), "r2": min(r + n * p - 1, self.last), "c2": max(col),
                     "orientation": "rows", "recordRows": p, "headRows": head, "heads": heads,
                     "name": self._title(r - head, min(col))[:60] or "Records"}, r, p, head)

    def _names(self, r, p, n, ask, sig):
        """Names for the cells of a record nothing names: what they hold."""
        def num(k, rc):
            v = self.v.get((r + k * p + rc[0], rc[1]))
            if isinstance(v, (int, float)):
                return float(v)
            try:
                return float(re.sub(r"[^\d.\-]", "", str(v or "")))
            except ValueError:
                return None
        t = {rc: next((x for c, x in sig[r + rc[0]] if c == rc[1]), "t") for rc in ask}
        money = [rc for rc in ask if t[rc] == "n"]
        running = None
        for b in money:
            for a in money:
                got = [(num(k, b), num(k - 1, b), num(k, a)) for k in range(1, n)]
                if a != b and n >= 3 and sum(None not in x and abs(abs(x[0] - x[1]) - abs(x[2])) < .006 for x in got) >= n - 2:
                    running = b
        return {rc: "Balance" if rc == running else {"n": "Amount", "d": "Date"}.get(t[rc], "Description") for rc in ask}

    # -- headings with two or more records under them ----------------------------
    def _segments(self, r):
        """The row's cells, split where a blank column parts two tables."""
        out = []
        cs = self.cols(r)
        gaps = {b - a for a, b in zip(cs, cs[1:])}
        if len(cs) >= 4 and len(gaps) == 1 and gaps != {1}:
            return [cs]                                      # a spacer column after each one
        for c in cs:
            if out and self._joined(r, out[-1], c):
                out[-1].append(c)
            else:
                out.append([c])
        return out

    def _joined(self, r, seg, c):
        p = seg[-1]
        # RUN T21 P7 (run 71): the headings starting again from the first one
        # (`Date | Amount | Date | Amount`, panels side by side) part two tables
        # even with no blank column between them
        if c == p + 1 and len(seg) >= 2 and str(self.v.get((r, c), "")).strip().casefold() \
                == str(self.v.get((r, seg[0]), "")).strip().casefold() != "":
            return False
        if all((r, x) in self.wide or x in self.s.hidden[1] for x in range(p + 1, c)):
            return True                                     # next to it, or merged across
        if str(self.v.get((r, c), "")).casefold() in {str(self.v.get((r, x), "")).casefold() for x in seg}:
            return False                                    # its headings start again
        if len(seg) >= 2:
            under = range(r + 1, r + 6)
            left, right = [self.kk(x, p) for x in under], [self.kk(x, c) for x in under]
            if left.count("num") >= 2 and sum(k in TEXT for k in right) >= 2:
                return False                                # figures, a gap, then names: another table
            a = [any(self.kk(x, y) for y in seg) for x in under]
            if sum(a) >= 2 and sum(map(bool, right)) >= 2 and not any(x and y for x, y in zip(a, right)):
                return False
        return True

    def _title(self, r, c):
        for up in (r - 1, r - 2):
            near = self.byrow.get(up, [])
            if near:
                v = self.v.get((up, near[0]))
                return v.strip() if len(near) == 1 and near[0] <= c + 1 and isinstance(v, str) \
                    and self.k[(up, near[0])] == "word" and len(v.split()) <= 5 else ""
        return ""

    def _headed(self):
        for r in self.rows:
            for seg in [y for x in self._segments(r) for y in self._halves(r, x)]:
                if len(seg) >= 2 and not any((r, c) in self.claimed for c in seg):
                    self._try_table(r, seg)
            self._two_line_head(r)

    def _two_line_head(self, r):
        """RUN T21 (P7): headings printed over TWO lines whose words stand in
        different columns (`Annual` over `Percentage Rate`, `Date` only on the
        lower line): one table. Each heading word names the record column it
        stands over, else the column beside it (one step) that the word's own
        line leaves unheaded; a word that fits neither way leaves it as today.
        Written as a one-row record band whose heads the template carries."""
        a, b = self.cols(r), self.cols(r + 1)
        if len(a) < 2 or len(b) < 2 or set(a) & set(b) or any((x, c) in self.claimed for x, cs in ((r, a), (r + 1, b)) for c in cs):
            return
        if not (self._is_heading(r, a) and self._is_heading(r + 1, b)):
            return
        lo, hi = min(a + b), max(a + b)
        rows, _st = self._body(r + 1, lo, hi)
        body = [x for x in rows if len(self.cols(x, lo, hi)) > 1 and x not in self.group_lines]
        if len(body) < 2 or not all(self._match(body[0], x, lo, hi) for x in body[1:]):
            return
        vals = sorted({c for x in body for c in self.cols(x, lo, hi)})
        if not any(self.kk(x, c) in FIGURE for x in body for c in vals):
            return
        names = {}
        for x, mine in ((r, a), (r + 1, b)):
            for c in mine:
                near = [y for y in (c - 1, c + 1) if y in vals and y not in mine]
                if c not in vals and len(near) != 1:
                    return                                   # nothing, or two columns it could name
                to = c if c in vals else near[0]
                names.setdefault(to, []).append(" ".join(str(self.v[(x, c)]).split()))
        if set(names) != set(vals):
            return                                           # a record column nothing heads
        g = {"type": "table", "r1": r, "c1": min(vals + a + b), "r2": body[-1], "c2": max(vals + a + b), "orientation": "rows",
             "recordRows": 1, "headRows": 2, "heads": {f"0,{c}": " ".join(n) for c, n in sorted(names.items())},
             "name": self._title(r, lo)[:60] or "Records"}
        if not self._clash(g):
            self._claim(g, body[0], 1, 2)

    def _halves(self, r, seg):
        """Two tables with no gap between them: the same heading twice, names
        again after figures."""
        if any(self.k.get((r, c)) == "label" for c in seg):  # a label and its value beside the headings
            run = [[]]
            for c in seg:
                if run[-1] and self.bold(r, c) != self.bold(r, run[-1][-1]):
                    run.append([])
                run[-1].append(c)
            return [y for x in run if not any(self.k.get((r, c)) == "label" for c in x) for y in self._halves(r, x)]
        ws = [str(self.v.get((r, c), "")).strip().casefold() for c in seg]
        if len(set(ws)) == len(ws) or len(seg) < 4:
            return [seg]

        def col(c):
            ks = [self.kk(x, c) for x in range(r + 1, r + 5) if self.kk(x, c)]
            return "" if not ks else "t" if sum(k in TEXT for k in ks) * 2 > len(ks) else "n"
        cuts = [i for i in range(2, len(seg) - 1) if col(seg[i]) == "t" and col(seg[i - 1]) == "n" and col(seg[0]) == "t"]
        if len(cuts) != 1 or not set(ws[:cuts[0]]) & set(ws[cuts[0]:]):
            return [seg]
        return [seg[:cuts[0]], seg[cuts[0]:]]

    def _one_listing(self):
        """A listing over several pages has its headings again on each: one table."""
        def heads(g):
            return [str(self.v.get((g["r1"], c), "")).strip().casefold() for c in range(g["c1"], g["c2"] + 1)]
        first = []
        for g in sorted((g for g in self.regions if g["orientation"] == "rows" and not g.get("recordRows")), key=lambda g: g["r1"]):
            same = next((f for f in first if f["c1"] == g["c1"] and f["c2"] == g["c2"] and heads(f) == heads(g)
                         and not (g["name"] and g["name"] != f["name"])), None)
            if same is None or sum(1 for c in range(g["c1"], g["c2"] + 1) if (g["r1"], c) in self.v) < 3:
                first.append(g)
                continue
            self.regions.remove(g)
            for r in range(g["r1"], g["r2"] + 1):
                for c in range(g["c1"], g["c2"] + 1):
                    self.kept.discard((r, c))
                    self.examples.discard((r, c))
                if all(g["c1"] <= c <= g["c2"] for c in self.byrow.get(r, [])):
                    self.again.add(r)

    def _is_heading(self, r, seg):
        for i, c in enumerate(seg):
            v, k = self.v.get((r, c)), self.kk(r, c)
            if k in ("word", "some"):
                continue
            if i and _YEAR.match(str(v).strip()) or i and all(_YEAR.match(str(self.v.get((r, x))).strip()) or self.kk(r, x) == "date" for x in seg[i:]):
                continue                                    # years or periods head the last columns
            if k == "name" and len(str(v)) > 40 and not any(x.search(str(v)) for x in (_CONTACT, _COMPANY, _FILE, _BOTH, _INNER_LABEL)):
                continue                                    # a long heading (not an instruction line with its answers)
            if k == "id" and i and re.search(r"[A-Za-z]{3}", str(v)) and self.bold(r, c):
                continue
            return False
        return self.kk(r, seg[0]) in ("word", "some", "name") and not _TOTAL.match(str(self.v.get((r, seg[0]))).strip())

    def _try_table(self, r, seg):
        if not self._is_heading(r, seg):
            return
        lo, hi = seg[0], seg[-1]
        m = self.wide.get((r, hi))
        if m:
            hi = max(c for (rr, c), x in self.wide.items() if x == m)
        rows, statement = self._body(r, lo, hi)
        body = [x for x in rows if len(self.cols(x, lo, hi)) > 1 and x not in self.group_lines]
        if len(body) < 2:
            return
        # RUN T21 (P7): titles over label/value panels side by side - the
        # records' figures all stand in columns no heading cell stands over,
        # and none under a heading: each heading names a panel, not a column
        figs = {c for x in body for c in self.cols(x, lo, hi) if self.kk(x, c) in FIGURE}
        if figs and not figs & set(seg):
            return
        pure = [c for c in range(lo, hi + 1) if self._pure(c, body)]
        # columns that never meet in a row are not one table
        if sum(not any(self.kk(x, lo) and self.kk(x, c) for x in body) for c in seg[1:]) * 2 > len(seg) - 1:
            return
        # label, figure, label, figure: pairs side by side
        if sum(c not in pure and c + 1 in pure for c in seg) * 2 >= max(len(seg), 4):
            return
        if len(seg) == 2:                                   # label | value rows have no heading
            # RUN T21 P7 (run 71): the value heading is its OWN cell, and the
            # values are read where they stand under it; a heading merged across
            # columns (hi widened to the merge's end) is the same heading
            hc = seg[-1]
            got = {self.kk(x, c) for x in body for c in self.cols(x, hc, hi)} - {""}
            beside = all(self.bold(r, c) for c in seg) and any(g["r1"] == r and g["orientation"] == "rows" for g in self.regions)
            if len(got) > 1 or not (beside or vocab(self.v.get((r, hc))) or _YEAR.match(str(self.v.get((r, hc))).strip())
                                       or re.search(r"^[A-Z]{3}$|[$£€%]", str(self.v.get((r, hc))))):
                return
        b0 = [c for c in seg if self.kk(body[0], c)]
        distinct = all(self.bold(r, c) for c in seg) and sum(self.look(r, c) != self.look(body[0], c) for c in b0) * 2 > len(b0)
        if not distinct:
            words = [self.v.get((r, c)) for c in range(lo, hi + 1)]
            again = any(words == [self.v.get((g["r1"], c)) for c in range(g["c1"], g["c2"] + 1)] for g in self.regions)
            if not pure or len(pure) < 2 and len(seg) > 2 and len(body) < 4 or not again and not (
                    len(seg) > 2 and all(vocab(self.v.get((r, c))) for c in seg)) and any(self.kk(r - 1, c) in VALUE for c in self.cols(r - 1, lo, hi)):
                return
            if len(seg) == 2 and len(self.cols(r - 1)) > 1 and any((r - 1, c) in self.v for c in seg):
                return
        elif not pure and len(seg) < 3:
            return
        # a blank corner, years for headings, or a list broken by totals: the
        # words down its side are the template's own
        left = []
        for c in range(lo - 1, max(-1, lo - 4), -1):
            got = [self.kk(x, c) for x in body if (x, c) not in self.claimed]
            if (r, c) in self.v or any(k not in ("word", "some", "") for k in got):
                break
            if sum(map(bool, got)) * 2 > len(body):
                left = [c]
                break
        years = sum(bool(_PERIOD.match(str(self.v.get((r, c))).strip())) or self.kk(r, c) == "date" for c in seg[1:]) * 2 >= len(seg) - 1
        words = all(self.kk(x, lo) in ("word", "some", "") for x in rows)
        if left or (years and words) or (statement and words):
            for c in seg:
                self.heads[(r, c)] = rows[-1]
                self.kept.add((r, c))
                self.claimed.add((r, c))
            self.blocks.append((r, rows[-1], (left or [lo])[-1], hi))
            return
        g = {"type": "table", "r1": r, "c1": lo, "r2": rows[-1], "c2": hi, "orientation": "rows", "skipBlank": True,
             "name": self._title(r, lo)[:60]}
        if not self._clash(g):
            g["r2"] = self._goes_on(g, body[0])
            self._claim(g, body[0])

    def _goes_on(self, g, first):
        """The last row of a listing that runs over several pages: more records
        of three cells or more, with a page's own line or two between."""
        lo, hi, end, other = g["c1"], g["c2"], g["r2"], 0
        if sum((g["r1"], c) in self.v for c in range(lo, hi + 1)) < 3 or getattr(self.s, "ours", False):
            return end
        heads = [self.v.get((g["r1"], c)) for c in range(lo, hi + 1)]
        for r in range(end + 1, self.last + 1):
            cs = self.cols(r, lo, hi)
            if len(cs) != len(self.byrow.get(r, [])):
                break
            if not cs or [self.v.get((r, c)) for c in range(lo, hi + 1)] == heads:
                continue
            if len(cs) >= 3 and self._match(first, r, lo, hi):
                end, other = r, 0
                continue
            other += 1
            if other > 3 or len(cs) > 2 or _TOTAL.match(str(self.v.get((r, cs[0]), "")).strip()):
                break
        return end

    def _pure(self, c, rows):
        got = [self.kk(x, c) for x in rows if self.kk(x, c)]
        return len(got) >= 2 and sum(k in FIGURE for k in got) * 5 >= 4 * len(got)

    def _body(self, r, lo, hi):
        """(the rows of records under the headings of row `r`, whether the
        list goes on under its totals)."""
        rows, spaced, statement, rr = [], False, False, r
        while rr < self.last:
            rr += 1
            cs = self.cols(rr, lo, hi)
            if not cs:
                nx = next((x for x in range(rr, self.last + 1) if self.cols(x, lo, hi)), None)
                if nx is None or nx - rr > (1 if rows else 2):
                    break
                beside = rr in self.byrow and nx == rr + 1     # something stands beside the table there
                if rows and not ((len(rows) == 1 or spaced or beside) and self._match(rows[-1], nx, lo, hi)):
                    break
                spaced = bool(rows) and not (beside and len(rows) > 1)
                rr = nx - 1
                continue
            ks = [self.kk(rr, c) for c in cs]
            first = self.v.get((rr, cs[0]))
            first = first.strip() if isinstance(first, str) else ""
            agg = any(_AGG.match(self.f.get((rr, c)) or "") for c in cs) and not any(
                _AGG.match(self.f.get((rr + 1, c)) or "") for c in cs)
            if rows and (_TOTAL.match(first) or agg):
                # RUN T21 (P7): the look under the totals ends where the SAME
                # headings are printed again - another table begins there
                stop = min(rr + 12, self.last)
                heads = [self.v.get((r, c)) for c in self.cols(r, lo, hi)]
                for x in range(rr + 1, stop + 1):
                    if HEADS_AGAIN_END and len(heads) >= 2 and [self.v.get((x, c)) for c in self.cols(x, lo, hi)] == heads:
                        stop = x - 1
                        break
                after = [x for x in range(rr + 1, stop + 1) if self.kk(x, lo) in ("word", "some")
                         and self._match(rows[0], x, lo, hi) and not _TOTAL.match(str(self.v[(x, lo)]).strip())]
                est = [self.kk(x, lo) for x in rows if len(self.cols(x, lo, hi)) > 1]
                if len(after) >= 2 and est and est[0] in ("word", "some"):
                    statement = est.count("word") * 2 > len(est)  # else a list of records in groups
                    rows += list(range(rr, after[-1] + 1))
                    rr = after[-1]
                    continue
                break
            # RUN T19 (0B): a text ending in a colon inside a record ("ITEM:",
            # a cut description) is a value of its column, not a label row
            if "label" in ks and (len(cs) <= 2 or ks[0] == "label" or not self._match(rows[0] if rows else rr + 1, rr, lo, hi)):
                nx = self._groups_go_on(rows, rr, lo, hi) if len(cs) <= 2 else None
                if nx is None:
                    break
                # RUN T21 (P7): a listing in GROUPS - each group closes with a
                # label line (a date, a reference) and opens with a head line;
                # the next record like the first one shows the list goes on.
                # The lines between are the group's, never records.
                between = [x for x in range(rr, nx) if self.cols(x, lo, hi)]
                rows += between
                self.group_lines.update(between)
                rr = nx - 1
                continue
            if len(ks) >= 2 and all(k == "word" for k in ks):
                figures = any(self.kk(x, c) in FIGURE for x in rows for c in range(lo, hi + 1))
                if figures or not rows and not all(self.bold(r, c) and not self.bold(rr, c) for c in cs):
                    break
            if len(rows) >= 2:                               # a row without what every record has
                always = [c for c in range(lo, hi + 1) if all(self.kk(x, c) for x in rows)]
                if sum(c not in cs for c in always) >= 2 and not all(
                        self._match(rows[0], x, lo, hi) or self._group_row(rows[0], x, lo, hi)
                        for x in (rr + 1, rr + 2) if x <= self.last):
                    break
            if len(ks) == 1 and ks[0] not in FIGURE:
                nx = next((x for x in range(rr + 1, min(rr + 4, self.last) + 1) if len(self.cols(x, lo, hi)) > 1), None)
                if nx is None or not (self._match(rows[0], nx, lo, hi) if rows else self._match(nx, nx + 1, lo, hi)
                                      and self.kk(rr, lo) and any(self.kk(nx, c) in FIGURE for c in range(lo, hi + 1))):
                    break
            est, me = [self.kk(x, lo) if not self._free(x, lo) or self._figure(x, lo) else "word" for x in rows if self.kk(x, lo)], self.kk(rr, lo)
            if len(est) >= 2 and me and all(k in FIGURE for k in est) and me not in FIGURE:
                break                                        # a word under a column of dates
            rows.append(rr)
        return rows, statement

    def _groups_go_on(self, rows, rr, lo, hi):
        """RUN T21 (P7): the row of the next record when the label line `rr`
        closes one group of a listing: within 4 rows a row is a record like the
        listing's first (multi-cell) record, and every line between holds at
        most 2 cells, all inside the listing's columns. None otherwise."""
        recs = [x for x in rows if len(self.cols(x, lo, hi)) > 2 and x not in self.group_lines]
        if not recs or len(self.cols(rr, lo, hi)) != len(self.byrow.get(rr, [])):
            return None
        for x in range(rr + 1, min(rr + 4, self.last) + 1):
            cs = self.cols(x, lo, hi)
            if len(cs) > 2:
                return x if self._match(recs[0], x, lo, hi) else None
            if len(cs) != len(self.byrow.get(x, [])):
                return None
        return None

    def _group_row(self, a, b, lo, hi):
        """RUN T19 (0B): row `b` is a group's or a subtotal's line inside the
        list row `a` belongs to: its cells lie in the list's columns, start in
        the list's first column with the same kind of key, and are fewer than
        half the list's. Such a line does not end the list."""
        ca, cb = self.cols(a, lo, hi), self.cols(b, lo, hi)
        return bool(cb) and len(cb) == len(self.byrow.get(b, [])) and cb[0] == ca[0] and len(cb) * 2 < len(ca) \
            and (self.kk(a, ca[0]) in FIGURE) == (self.kk(b, cb[0]) in FIGURE)

    def _match(self, a, b, lo, hi):
        """Row `b` is a record like row `a`."""
        ca, cb = self.cols(a, lo, hi), self.cols(b, lo, hi)
        both = [c for c in cb if c in ca]

        def fam(k):
            return "t" if k in TEXT or k == "id" else k

        def alike(x, y):
            # RUN T19 (0B): a reference column holds "0025" (an id) and "41700"
            # (a number) in turn; an id goes with figures and with words alike
            return fam(x) == fam(y) or ("id" in (x, y) and "date" not in (x, y))
        return len(both) >= 2 and len(both) * 2 >= len(ca) and all(
            alike(self.kk(a, c), self.kk(b, c)) for c in both) and (
            len(both) >= 4 or any(self.kk(b, c) in FIGURE for c in both))

    # -- headings down the side, one record in each column -------------------------
    def _word_lines_again(self, times=3):
        """RUN T21 P7 (run 72): rows holding a LINE of 2+ words that the sheet
        prints whole (same columns, same texts) at least `times` times - a
        heading printed again over each section, never data."""
        def key(r):
            cs = [c for c in self.byrow.get(r, []) if (r, c) in self.v]
            if len(cs) >= 2 and all(self.k.get((r, c)) in ("word", "some") for c in cs):
                return tuple((c, str(self.v[(r, c)]).strip().casefold()) for c in cs)
            return None
        keys = {r: key(r) for r in self.rows}
        n = {}
        for k in keys.values():
            if k:
                n[k] = n.get(k, 0) + 1
        return {r for r, k in keys.items() if k and n[k] >= times}

    def _turned(self):
        def fam(r, c):
            return "t" if self.kk(r, c) in ("word", "some", "name", "id") else self.kk(r, c)
        # RUN T21 P7 (run 72): a run that starts at a heading line printed again
        # over every section (`Description | Previous Year | Current Year`) is
        # that heading over its records, not headings down the side: its words
        # name columns, its first column's words are records' labels
        again = TURNED_AGAIN and self._word_lines_again()
        for c in sorted({c for _r, c in self.v}):
            run = []
            for r in range(self.last + 2):
                cs = self.cols(r)
                vals = [x for x in cs if x > c]
                if cs and cs[0] == c and self._free(r, c) and self.kk(r, c) in ("word", "some", "label") and len(vals) >= 2 \
                        and vals == list(range(c + 1, c + 1 + len(vals))) and len({fam(r, x) for x in vals}) == 1 \
                        and "label" not in [self.kk(r, x) for x in vals] and (not run or vals == run[-1][1]):
                    run.append((r, vals))
                    continue
                if len(run) >= 3 and len({fam(x, v[0]) for x, v in run}) >= 2 and not (again and run[0][0] in again):
                    vs = run[0][1]
                    g = {"type": "table", "r1": run[0][0], "c1": c, "r2": run[-1][0], "c2": vs[-1], "orientation": "columns",
                         "name": self._title(run[0][0], c)[:60]}
                    if not self._clash(g):
                        self.regions.append(g)
                        for x in range(g["r1"], g["r2"] + 1):
                            self.claimed |= {(x, y) for y in range(c, vs[-1] + 1)}
                            self.kept.add((x, c))
                            self.examples.add((x, c + 1))
                run = []

    # -- label and value -----------------------------------------------------------
    def _free(self, r, c):
        return (r, c) in self.v and (r, c) not in self.claimed

    def _figure(self, r, c):
        """A figure, a date, or a number that names something - not a text
        with digits in it (an address)."""
        k = self.kk(r, c)
        return k in ("num", "date") or k == "id" and len(re.findall(r"[A-Za-z]{2,}", str(self.v[(r, c)]))) < 2

    def _label_of(self, r, c):
        """The cell that names the value at (r, c)."""
        strict = self._figure(r, c)
        mine = self.cols(r)
        if len(mine) > 1 and all(self._label_cell(r - 1, x) and self.kk(r - 1, x) in ("word", "some", "label") for x in mine)                 and not self._list_row(r, mine):
            return (r - 1, c)                                # a row of values under a row of labels
        if len(mine) > 1 and r + 1 in self.byrow and r not in self.under and all(
                self._label_cell(r + 1, x) and self.kk(r + 1, x) in ("word", "some") for x in mine) and not self._list_row(r, mine):
            return (r + 1, c)                                # ... or over one
        if strict and self._right(r, c) and sum(self._right(r + d, c) for d in (-2, -1, 1, 2)) >= 2:
            return (r, c + 1)                                # a form with each label after its value
        near, x, blank, far = None, c - 1, 0, False
        while x >= 0 and blank <= 4:
            if (r, x) in self.claimed:
                break
            k = self.kk(r, x)
            if (r, x) in self.furniture:
                break
            # RUN T19 (0B): a label with a digit in it ("Address Line 2") names
            # an address-like text beside it too, when its words are a label's
            if k in ("word", "label") or k == "some" and (strict or vocab(self.v[(r, x)])):
                near = (r, x)
                break
            if k and not (strict and self.kk(r, c) in ("num", "date") and k in ("num", "date")):
                break
            far = far or bool(k)
            blank = 0 if k else blank + 1
            x -= 1
        if near:
            # RUN T19 (0B): in a list of label | value rows the word that
            # starts a row names the text beside it ("Statement Date | July 31")
            sure = self.k[near] == "label" or vocab(self.v[near]) or (
                len(mine) == 2 and near[1] == mine[0] and self._list_row(r, mine))
            if not sure and (not strict or near[1] < c - 2 and not far and not self._column_of_figures(r, c)):
                near = None
        if near and not far and (near[1] == c - 1 or c - near[1] <= 2 and (sure or not strict or not self._above(r, c))):
            return near
        return (self._above(r, c) if strict else None) or near

    def _label_cell(self, r, c):
        """A free cell that may name a value: not one of the page's own lines."""
        return self._free(r, c) and (r, c) not in self.furniture

    def _right(self, r, c):
        return self._free(r, c) and self._figure(r, c) and c == min(self.byrow[r]) and self._free(r, c + 1)             and self.kk(r, c + 1) in ("word", "some") and (r, c + 2) not in self.v

    def _list_row(self, r, cs):
        """Row `r` is one of a list of label | value rows."""
        if self.kk(r, cs[0]) not in ("word", "some", "label") or (
                not vocab(self.v[(r, cs[0])]) and all(self.bold(r - 1, c) and not self.bold(r, c) and (r - 1, c) not in self.furniture for c in cs)):
            return False                                     # under a row of bold headings (a page line heads nothing)
        return self.kk(r, cs[0]) == "label" or bool(_TOTAL.match(str(self.v[(r, cs[0])]).strip())) or self.bold(r, cs[0]) and not self.bold(r, cs[1]) or vocab(self.v[(r, cs[0])]) or any(
            self._free(x, cs[0]) and self.kk(x, cs[0]) in ("word", "some", "label") and self.kk(x, cs[1]) in FIGURE for x in (r - 2, r - 1, r + 1, r + 2, r + 3))

    def _column_of_figures(self, r, c):
        return any(self.kk(r + d, c) == self.kk(r, c) for d in (-2, -1, 1, 2))

    def _above(self, r, c):
        for up in (1, 2):
            rc = self.wide.get((r - up, c), (r - up, c))
            if rc in self.v or rc in self.f:
                if rc in self.claimed or rc in self.furniture:
                    return None
                return rc if self.kk(*rc) in ("word", "label", "some") else None
        return None

    def _furniture(self, free):
        """RUN T19 (0B, class B): page numbers, page labels and count lines
        ("Page 3 of 8", "Page" with its number beside it, "90 INVOICES") are
        the page's own, not the template's: emptied, never labels, never
        filled in. A count line is a count and a plural with nothing but
        figures beside it on its row."""
        out = set()
        for rc in free:
            t = str(self.v[rc]).strip()
            if _PAGE.match(t):
                out.add(rc)
                if not re.search(r"\d", t):                   # "Page" and, beside it, its number
                    for x in (rc[1] + 1, rc[1] + 2):
                        if self._free(rc[0], x) and self.kk(rc[0], x) == "num":
                            out.add((rc[0], x))
                            break
            elif _COUNT.match(t) and all(self.kk(rc[0], c) in ("num", "") for c in self.cols(rc[0]) if c != rc[1]):
                out.add(rc)
        return out

    def _pairs(self):
        labels, values = set(), {}
        free = sorted(rc for rc in self.v if self._free(*rc))
        furniture = self.furniture = self._furniture(free)
        free = [rc for rc in free if rc not in furniture]
        for rc in furniture:
            self.emptied[rc] = self.v[rc]
        for rc in free:
            if self.k[rc] in VALUE:
                lab = self._label_of(*rc)
                if lab and lab[0] == rc[0] - 1:
                    self.under.add(rc[0])
                down = (rc[0] + 1, rc[1])                    # a form with each label UNDER its value
                if self._figure(*rc) and self.k.get(down) in ("word", "label", "some") and self._free(*down) and (
                        lab is None or lab[1] == rc[1] and any(x == lab and y[0] < lab[0] for y, x in values.items())):
                    lab = down
                values[rc] = lab
        for rc in self.f:                                    # a formula's label
            if rc not in self.claimed:
                labels.add(self._label_of(*rc))
        labels = {x for x in labels | set(values.values()) if x}
        pair_cols = {}
        again = {}                                           # the same word three times down a column is data
        for (r, c), v in self.v.items():
            again[(c, v)] = again.get((c, v), 0) + 1
        # RUN T21 P7 (run 71): ... unless it stands in a LINE of 2+ words that
        # is printed again whole each time (`Description | Previous Year |
        # Current Year` over every section): a heading printed again, not data
        lines = {}
        for r in self.rows:
            cs = [c for c in self.byrow.get(r, []) if (r, c) in self.v]
            if len(cs) >= 2 and all(self.k.get((r, c)) in ("word", "some") for c in cs):
                key = tuple((c, str(self.v[(r, c)]).strip().casefold()) for c in cs)
                lines[key] = lines.get(key, 0) + 1
        heads_again = set()
        for r in self.rows:
            cs = [c for c in self.byrow.get(r, []) if (r, c) in self.v]
            if lines.get(tuple((x, str(self.v[(r, x)]).strip().casefold()) for x in cs), 0) > 2:
                heads_again |= {(r, c) for c in cs}
        bad = {x for x in labels if self.k.get(x) in ("word", "some") and again[(x[1], self.v[x])] > 2 and not vocab(self.v[x])
               and x not in heads_again}
        labels -= bad
        values = {k: (None if x in bad else x) for k, x in values.items()}
        for (r, c), lab in values.items():
            if lab and lab[0] == r and lab[1] < c:
                pair_cols.setdefault((lab[1], c), []).append(r)
        for r, c in free:                                    # a word beside a label
            if self.k[(r, c)] not in ("word", "some") or (r, c) in labels:
                continue
            x = next((x for x in range(c - 1, max(-1, c - 4), -1) if (r, x) in self.v), None)
            if x is None or (r, x) in values or not self._free(r, x):
                continue
            lab = self.k[(r, x)]
            if lab == "label" or lab in ("word", "some") and (
                    self.bold(r, x) and not self.bold(r, c) or any(abs(q - r) <= 6 for q in pair_cols.get((x, c), []))
                    or vocab(self.v[(r, x)]) and not vocab(self.v[(r, c)])):
                values[(r, c)] = (r, x)
                labels.add((r, x))
        over = {r for (r, c), lab in values.items() if lab and lab == (r + 1, c)}
        for r, c in free:
            down = (r + 1, c)
            if r in over and (r, c) not in values and (r, c) not in labels and self.k[(r, c)] in ("word", "some")                     and self.k.get(down) in ("word", "some") and down not in values.values():
                values[(r, c)] = down
                labels.add(down)
        labels |= {(r + 1, c) for r in over for c in self.cols(r + 1) if (r + 1, c) not in values and self.k.get((r + 1, c)) in ("word", "some")}
        under = {r for (r, c), lab in values.items() if lab and lab[1] == c and lab[0] < r}
        # RUN T21 P7 (run 68): a line whose NEXT line repeats its shape (words
        # and figures in the same columns) is the first record of a LISTING
        # under a heading row (`Leave Type | Balance` over two leave lines):
        # its word is that record's label, as the next record's is, never the
        # value of the heading cell above it
        listing = {r for r in self.rows if LISTING_RECORD and len(self.cols(r)) > 1 and self._sig(r + 1) == self._sig(r)
                   and any(k != "t" for _c, k in self._sig(r)) and any(k == "t" for _c, k in self._sig(r))}
        for r in self.rows:                                  # words under a row of bold ones
            cs = self.cols(r)
            if r in listing:
                continue
            if len(cs) > 1 and not vocab(self.v.get((r, cs[0]), "")) and all(self._free(r, c) and self._label_cell(r - 1, c) and self.bold(r - 1, c) and not self.bold(r, c)
                                   and self.k[(r - 1, c)] in ("word", "some", "label") and (r - 1, c) not in values for c in cs):
                under.add(r)
                for c in cs:
                    labels.discard((r, c))
                    labels.add((r - 1, c))
                    values[(r, c)] = (r - 1, c)
        for r, c in free:                                    # a word in a row whose figures stand under their labels
            if r in under and (r, c) not in values and (r, c) not in labels and self.k[(r, c)] in ("word", "some"):
                if r in listing and r - 1 not in listing:
                    labels.add((r, c))
                    continue
                up = self._above(r, c)
                if up and not up in values and up not in values.values():
                    values[(r, c)] = up
                    labels.add(up)
        for (r, c), lab in list(values.items()):             # and a label there with nothing under it
            if lab and lab[1] == c and lab[0] < r:
                row = [x for x in self.cols(lab[0]) if self._free(lab[0], x)]
                if sum((lab[0], x) in labels for x in row) >= 2:
                    labels |= {(lab[0], x) for x in row if (lab[0], x) not in values and self.k[(lab[0], x)] in ("word", "some")
                               and (lab[0] + 1, x) not in self.v}
        for rc in free:                                      # a list of labels goes on where nothing was filled in
            r, c = rc
            if rc not in values and rc not in labels and self.k[rc] in ("word", "some") and (r - 1, c) in labels \
                    and any((r, vc) not in self.v for (lc, vc), at in pair_cols.items() if lc == c and len(at) >= 2
                            and any(0 < r - q <= 12 for q in at)) and c + 1 not in self.byrow[r]:
                labels.add(rc)
        for rc in free:                                      # a text under a label that stands alone
            if self.k[rc] not in ("word", "some", "name") or rc in labels or values.get(rc) or vocab(self.v[rc]):
                continue
            up = (rc[0] - 1, rc[1])
            if self._label_cell(*up) and up not in values and (self.k[up] == "label" or self.k[up] == "word" and vocab(self.v[up])) \
                    and up not in values.values() and (up[0], up[1] + 1) not in self.v:
                values[rc] = up
                labels.add(up)
        for rc in free:
            if rc in values or rc in labels or self.k[rc] not in ("word", "label"):
                continue
            r, c = rc
            if self.k[rc] == "label" or vocab(self.v[rc]) or self._titles_table(r, c) \
                    or any(a < r <= b + 1 and lo - 1 <= c <= lo for a, b, lo, _h in self.blocks) \
                    or any((r - d, c) in labels for d in (1, 2)) and any((r + d, c) in labels for d in (1, 2)):
                labels.add(rc)
        box = [rc for rc in free if _BOX.match(str(self.v[rc])) and self.k[rc] != "date"]
        if len({self.v[rc] for rc in box}) >= 4:
            for rc in box:                                   # the numbered boxes of a form, filled in or not
                labels.add(rc)
                values.pop(rc, None)
        if TURNED_AGAIN:
            # RUN T21 P7 (run 72): a heading line printed again over every
            # section keeps every word, also over a section of ONE record (no
            # table there): `Previous Year` is not the value of `Description`
            for r in self._word_lines_again():
                for c in self.byrow.get(r, []):
                    if (r, c) in free:
                        labels.add((r, c))
                        values.pop((r, c), None)
        labels -= furniture                                  # a figure beside "90 INVOICES" has no label
        values = {k: (None if lab in furniture else lab) for k, lab in values.items()}
        self.kept |= labels
        for rc in free:
            if rc in labels:
                continue
            self.emptied[rc] = self.v[rc]
            lab = values.get(rc)
            if lab:
                head = self._head_of(*rc, labels)
                # one label, two values: without a heading of its own the second
                # would be asked for with the first one's name
                if not any(to == lab and (h is None or head is None) for to, h in self.fill.values()):
                    self.fill[rc] = (lab, head if head != lab else None)

    def _head_of(self, r, c, labels):
        for up in range(r - 1, -1, -1):
            if (up, c) in self.heads:
                return (up, c)
            if (up, c) in labels or (up, c) in self.claimed:
                return None
        return None

    def _titles_table(self, r, c):
        hits = [g for g in self.regions if self._title(g["r1"], g["c1"])]
        for g in self.regions if len(hits) > 1 else ():
            top = g["r1"]
            if r < top <= r + 2 and not any(self.byrow.get(x) for x in range(r + 1, top)) and g["c1"] - 1 <= c <= g["c2"] \
                    and len(str(self.v[(r, c)]).split()) <= 4 and len(self.byrow[r]) <= 2:
                return True
        return False

    # -- rows the template does not need -------------------------------------------
    def _rows_to_drop(self):
        spare = {}
        for g in self.regions:
            if g["orientation"] == "columns":
                continue
            for r in range(g["r1"] + g.get("headRows", 1), g["r2"] + 1):
                if not g["_first"] <= r < g["_first"] + g["_record"]:
                    spare.setdefault(r, []).append(g)
        for r, gs in spare.items():
            if len(gs) == sum(g["r1"] <= r <= g["r2"] for g in self.regions) and all(
                    any(g["c1"] <= c <= g["c2"] for g in gs) for c in self.byrow.get(r, [])):
                self.drop.add(r)
        self.drop |= self.again
        for g in self.regions:
            first, n = g.pop("_first", None), g.pop("_record", 1)
            if g.get("recordRows"):
                g["r2"] = first + n - 1


# -- RUN T19, phase 0B: an OLD template that holds typed values ---------------------
class _GridSheet:
    """A saved grid read as the import reads a worksheet, so that
    `Structure` can say which typed cells are a document's values."""

    def __init__(self, grid):
        self.value, self.formula, self.style = {}, {}, {}
        for k, c in (grid.get("cells") or {}).items():
            try:
                r, col = map(int, str(k).split(","))
            except (ValueError, AttributeError):
                continue
            if not isinstance(c, dict):
                continue
            st = c.get("style") or {}
            if st:
                self.style[(r, col)] = st
            v = str(c.get("value") or "").strip()
            if v:
                self.value[(r, col)] = v
        for k in grid.get("formulas") or {}:
            try:
                r, col = map(int, str(k).split(","))
                self.formula[(r, col)] = str((grid.get("formulas") or {})[k])
            except (ValueError, AttributeError):
                continue
        self.merges = []
        for k, m in (grid.get("merges") or {}).items():
            try:
                r, col = map(int, str(k).split(","))
                self.merges.append((r, col, r + int(m.get("rows") or 1) - 1, col + int(m.get("cols") or 1) - 1))
            except (ValueError, AttributeError, TypeError):
                continue
        self.hidden = (set(grid.get("hiddenRows") or []), set(grid.get("hiddenCols") or []))
        self.regions = [g for g in grid.get("regions") or [] if isinstance(g, dict) and all(k in g for k in ("r1", "c1", "r2", "c2"))]
        self.examples, self.questions, self.shape, self.ours, self.strip = set(), [], None, False, set()


def data_cells(grid) -> dict:
    """RUN T19 (0B, route b): {"row,col": text} - the typed cells of a saved
    template that the T18 import classifier calls a document's VALUES. An
    imported structure-only template has none by construction; a grid that
    holds no figure, date or reference at all has none; the cells the person
    marked "keep as typed" (`typed`) are left out. Never raises."""
    try:
        if not isinstance(grid, dict) or grid.get("structureOnly"):
            return {}
        s = _GridSheet(grid)
        if not s.value or not is_filled([s]):
            return {}
        # the engine's own tables come first: a heading row with empty rows
        # beneath is a template's normal state, not a row of values
        from template_shape import compute_shape
        shape = compute_shape(grid)
        # A text the template itself uses as a LABEL is never data (phase 4:
        # an inferred grid saved as a template lost "Statement Period", the
        # W-2's box "9" and "Beginning Market Value May 1, 2017" - every one a
        # label with its empty cell beside or beneath it, or the heading of a
        # table with empty rows under it). The one rule: a text with an empty
        # cell to fill next to it is a label. A row of a document's values has
        # no empty cell to fill beside it, so a filled register is unaffected.
        # A text typed straight after another text on its row ("Account holder |
        # Plover Street Joinery LLC | _") is that label's VALUE, not a label of
        # the empty cell after it, so only a text with no text just before it
        # is kept this way.
        labels = set()

        def label_at(rc):
            if rc in s.value and (rc[0], rc[1] - 1) not in s.value:
                labels.add(rc)
        for f in shape.get("field_slots") or []:
            r, c = f.get("row"), f.get("col")
            if not isinstance(r, int) or not isinstance(c, int):
                continue
            if f.get("below"):
                label_at((r - 1, c))
                continue
            left = [k for k in range(c) if (r, k) in s.value]
            if left:
                label_at((r, max(left)))
        for b in shape.get("repeat_bands") or []:
            cols = [c["col"] for c in b.get("columns") or []]
            if b.get("orientation") != "columns" and len(cols) >= 3:
                labels.update((b["header_row"], c) for c in cols)
            # a table's title: the lone text on the line directly above it
            above = [k for (r, k) in s.value if r == b.get("header_row", 0) - 1]
            if len(above) == 1:
                labels.add((b["header_row"] - 1, above[0]))
        for b in shape.get("repeat_bands") or []:
            cols = [c["col"] for c in b.get("columns") or []]
            heads = [s.value.get((b["header_row"], c)) for c in cols]
            # a pair "Opening balance | 1254" over an empty row is a band to the
            # shape and a label with its value here: only rows of words count
            if b.get("orientation") == "columns" or len(cols) < 2 or any(h is None or looks_like_data(h) for h in heads):
                continue
            g = {"type": "table", "r1": b["header_row"], "c1": min(cols), "r2": max(b["end_row"], b["header_row"] + 1),
                 "c2": max(cols), "orientation": "rows"}
            if not any(x["r1"] <= g["r2"] and g["r1"] <= x["r2"] and x["c1"] <= g["c2"] and g["c1"] <= x["c2"] for x in s.regions):
                s.regions.append(g)
        sh = Structure(s).read(s.regions)
        keep = set(grid.get("typed") or [])
        return {f"{r},{c}": s.value[(r, c)] for (r, c) in sorted(sh.emptied)
                if (r, c) in s.value and f"{r},{c}" not in keep and (r, c) not in labels}
    except Exception:                                # noqa: BLE001 - a check, never a failure
        return {}


def without_data(grid):
    """RUN T19 (0B, route b): the grid with its data cells emptied - what a job
    reads and a download copies. The grid itself is not changed."""
    found = data_cells(grid)
    if not found:
        return grid
    cells = dict(grid.get("cells") or {})
    for k in found:
        c = cells.get(k)
        cells[k] = {**(c if isinstance(c, dict) else {}), "value": ""}
    return {**grid, "cells": cells}


# -- RUN T18, phase 2: nothing of the old document in the template -----------------
def figures_not_formulas(s):
    """A "formula" that works nothing out (=1254+100, ="Acme") is a value, and
    so is one with a figure of the document typed into it (=B3+1254.50)."""
    from openpyxl.formula import Tokenizer
    nums = {abs(float(v)) for v in s.value.values() if isinstance(v, (int, float)) and abs(v) >= 100}
    for rc, f in list(s.formula.items()):
        try:
            ops = [t for t in Tokenizer(f).items if t.type == "OPERAND"] if f else []
        except Exception:
            continue
        lit = [t.value for t in ops if t.subtype == "NUMBER"]
        words = [t.value.strip('"').strip() for t in ops if t.subtype == "TEXT"]
        refs = [t for t in ops if t.subtype == "RANGE"]
        named = [w for w in words if kind(w) == "name" or kind(w) == "id" and len(w) >= 5]
        own = [x for x in lit if abs(float(x)) in nums]
        if ops and (not refs and "(" not in f or own or named):
            if rc in s.value:
                continue
            s.value[rc] = named[0] if named else float((own or lit)[0]) if own or lit else next(iter(words), "")
            del s.formula[rc]


_TAB = set("sheet data results statement lines form template table log ledger register budget forecast cover main input output".split())


def _old(shapes):
    """The texts of the file that name ONE document, folded: names, references
    and the words that were filled in beside a label."""
    out = set()
    for sh in shapes:
        for rc, v in sh.v.items():
            if rc in sh.kept or not isinstance(v, str):
                continue
            t = " ".join(v.casefold().split())
            if len(t) >= 5 and (sh.k[rc] in ("name", "id") or rc in sh.emptied and " " in t) and not vocab(t):
                out.add(t)
    return out


def _holds(text, old):
    t = " ".join(str(text).casefold().split())
    return any(re.search(rf"(?<!\w){re.escape(x)}(?!\w)", t) for x in old)


def old_words(shapes):
    """A title that repeats a value that was taken out ("Statement of Acme LLC")
    is a value too, and no table is called by one."""
    old = _old(shapes)
    for sh in shapes:
        told = {lab for lab, _h in sh.fill.values()}
        for rc in [x for x in sh.kept if x not in sh.claimed and x not in told and x in sh.v and _holds(sh.v[x], old)]:
            sh.kept.discard(rc)
            sh.emptied[rc] = sh.v[rc]
        kept = {str(sh.v[rc]).strip()[:60] for rc in sh.kept if rc in sh.v}
        for g in sh.regions:
            if g.get("name") and g["name"] != "Records" and g["name"] not in kept:
                g["name"] = ""


def tab_names(titles, shapes):
    """{old tab name: new one} for tabs named after the document: every later
    download would carry that name. Only a name of ordinary words stays."""
    old, out = _old(shapes), {}
    for i, n in enumerate(titles):
        plain = all(x in _VOCAB or x in _TAB for x in re.findall(r"[A-Za-z]+", n.casefold())) and len(re.findall(r"\d", n)) < 3
        if not (plain or _YEAR.match(n.strip()) or _PERIOD.match(n.strip())) or _holds(n, old):
            new, j = f"Sheet{i + 1}", i + 1
            while new in titles or new in out.values():
                j += 1
                new = f"Sheet{j}"
            out[n] = new
    return out


def words_only(inferred, grid):
    """"Start from a sample document": the proposed template without what is
    the sample's own - a figure, a date or a reference offered as a label, a
    business's name offered as a table's. (inferred, grid), as they came when
    there is nothing to take out."""
    from shape_inference import build_grid

    def own(s):
        k = kind(s)
        return k in ("num", "date") and not _YEAR.match(str(s).strip()) or k == "id" and len(
            re.findall(r"[A-Za-z]{2,}", str(s))) < 2 or bool(_CONTACT.search(str(s)))

    def named(s):
        return own(s) or bool(_COMPANY.search(str(s))) and not vocab(s)
    new = {**inferred, "fields": [f for f in inferred["fields"] if not own(f)],
           "totals": [f for f in inferred["totals"] if not own(f)],
           "tables": [{**t, "name": "Table" if named(t["name"]) else t["name"]} for t in inferred["tables"]]}
    keys = ("fields", "totals", "tables")
    return (inferred, grid) if all(new[k] == inferred[k] for k in keys) else (new, build_grid(new))
