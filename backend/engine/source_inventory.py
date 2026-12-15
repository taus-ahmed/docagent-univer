"""
What the PAGE holds, counted without the model (Run A, A3).

The completeness gate needs facts that do not come from the answer it is
checking. This module reads the engine's own page words — the pdfplumber
text layer, the OCR words of a scanned page, and the AcroForm values
`read_page` wrote into them — and counts three things per page:

  (a) filled form-field (widget) values;
  (b) candidate table rows: a line that starts with a date and carries an
      amount (statement-style tables), or a line ending in an amount with a
      second amount or a quantity before it (line-item tables);
  (c) currency-like amounts: a number with two decimals or a currency
      symbol. Dates, years, phone numbers, percentages and long digit runs
      are not amounts.

`coverage()` then compares the extraction with the inventory. Every rule is
CONSERVATIVE on purpose: a gate that lights up on correct documents is the
same failure as the silence it replaces. Each rule says below what it does
NOT count, and why.

Nothing here calls a model and nothing here changes a value.
"""
from __future__ import annotations

import re
from decimal import Decimal
from typing import Optional

from amounts import parse_amount
from dates import looks_like_a_date

# ── tokens ───────────────────────────────────────────────────────────────────

_MONEY = re.compile(
    r"^\(?[-+]?(?:[$€£¥₹]|USD|EUR|GBP|CAD|AUD)?\s?\(?"
    r"(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d{2})?\)?-?$")
_HAS_SYMBOL = re.compile(r"[$€£¥₹]|USD|EUR|GBP|CAD|AUD")
_TRAIL = ".,;:"


def _clean(tok: str) -> str:
    t = str(tok or "").strip()
    while t and t[-1] in _TRAIL and not re.search(r"\.\d{2}$", t):
        t = t[:-1]
    return t


def total_figure(tok, label) -> Optional[Decimal]:
    """Run Q, Q9: `amount_of`, and for a TOTAL or summary label also a
    whole figure written with thousands commas ("13,060", "(1,300)") - how
    a financial statement prints its totals. Never a bare integer."""
    v = amount_of(tok)
    if v is not None or not _TOTALISH.search(str(label or "")):
        return v
    t = _clean(tok)
    if re.fullmatch(r"\(?\d{1,3}(?:,\d{3})+\)?", t or ""):
        return Decimal(re.sub(r"[^\d]", "", t))
    return None


def amount_of(tok: str) -> Optional[Decimal]:
    """The value of a currency-like token, or None.

    Two decimals OR a currency symbol is required: a bare integer is a
    count, a box number, a year or an identifier far more often than an
    amount, and calling it one would light up every form."""
    t = _clean(tok)
    if not t or len(t) > 24 or "%" in t:
        return None
    if not _MONEY.match(t):
        return None
    if not (re.search(r"\.\d{2}\)?-?$", t) or _HAS_SYMBOL.search(t)):
        return None
    digits = re.sub(r"\D", "", t)
    if len(digits) >= 12 or not digits:
        return None
    if looks_like_a_date(t):
        return None
    a = parse_amount(t, ".")
    if not a.ok or a.percent:
        return None
    v = abs(a.value)
    return v if v != 0 or "." in t else None


def _is_int(tok: str) -> bool:
    return bool(re.fullmatch(r"\d{1,4}", _clean(tok)))


#: a line naming one of these is a summary line, never a line item
_SUMMARY = re.compile(
    r"\b(sub-?total|total|balance|tax|vat|gst|hst|amount due|due|paid|"
    r"payment|discount|shipping|freight|tip|change|cash|credit|deposit|"
    r"previous|minimum|limit|apr|interest|fee|fees)\b", re.I)


_BALANCE_LINE = re.compile(
    r"\b(?:beginning|opening|previous|starting|ending|closing|new)\s+balance\b"
    r"|\bbalance\s+(?:forward|brought|carried)\b", re.I)


def _words(line):
    return [w for w in line if str(w.get("text", "")).strip()]


def _line_text(line) -> str:
    return " ".join(str(w.get("text", "")) for w in _words(line))


#: OCR's usual misreads of digits in a date ("O7/09/2019", "o7/12/2019",
#: "07/l5/2019"). Applied ONLY to the question "is this token date-shaped",
#: never to a value.
_OCR_DIGIT = str.maketrans({"O": "0", "o": "0", "D": "0", "Q": "0",
                            "l": "1", "I": "1", "|": "1", "i": "1"})


def _date_led(line) -> bool:
    ws = _words(line)
    if not ws:
        return False
    first = _clean(ws[0]["text"])
    if looks_like_a_date(first):
        return True
    if re.fullmatch(r"[\dOoDQlI|i]{1,4}[/.-][\dOoDQlI|i]{1,2}([/.-][\dOoDQlI|i]{2,4})?",
                    first) and looks_like_a_date(first.translate(_OCR_DIGIT)):
        return True
    if len(ws) > 1:
        two = f"{_clean(ws[0]['text'])} {_clean(ws[1]['text'])}"
        return looks_like_a_date(two)
    return False


def row_kind(line) -> Optional[str]:
    """'dated' / 'item' / None for one visual line."""
    ws = _words(line)
    amts = [amount_of(w["text"]) for w in ws]
    n_amt = sum(1 for a in amts if a is not None)
    if not n_amt:
        return None
    if _date_led(line):
        # A dated balance line is the statement's running total, not a
        # transaction ("09/01 BEGINNING BALANCE 18,240.12").
        if _BALANCE_LINE.search(_line_text(line)):
            return None
        return "dated"
    if amts[-1] is None or len(ws) < 3:
        return None
    if _SUMMARY.search(_line_text(line)):
        return None
    if n_amt >= 2 or any(_is_int(w["text"]) for w in ws[:-1]):
        return "item"
    return None


# ── the inventory ────────────────────────────────────────────────────────────

def _context(line, i, n=6) -> str:
    ws = _words(line)
    lo = max(0, i - n + 1)
    return " ".join(str(w["text"]) for w in ws[lo:i + 1])[:80]


_OCR_WHOLE = re.compile(r"^\(?-?[$€£]?\d{1,3}(?:,\d{3})+$|^\(?-?[$€£]\d{2,}$")
_OCR_DOT_THOUSANDS = re.compile(r"^\(?-?[$€£]?\d{1,3}\.\d{3}$")
_OCR_CENTS = re.compile(r"^\d{2}\)?$")


def ocr_amount_repair(line) -> tuple[list, int]:
    """(line, repairs): amounts an OCR reading split in two, rejoined.

    Run B, B7. On a small bank's scanned pages Tesseract drops the decimal
    point and reads the cents as a word of their own - `$9,428` `99`,
    `$2,688` `81` - or reads the thousands comma as a point - `$6.428` `29`.
    Neither half is an amount (`amount_of` wants two decimals or a symbol and
    a well-formed figure), so the page's money went uncounted and the scan
    was never asked for its rows. A repair needs BOTH: a whole-number amount
    with a currency symbol or thousands groups, and a two-digit word directly
    after it on the same line (gap under the word height). Used for the
    inventory only; the text the model reads is untouched."""
    ws = list(line or [])
    out, fixed, i = [], 0, 0
    while i < len(ws):
        w = ws[i]
        nxt = ws[i + 1] if i + 1 < len(ws) else None
        t = str(w.get("text", "")).strip()
        if nxt is not None and _OCR_CENTS.match(str(nxt.get("text", "")).strip()):
            h = max(1.0, float(w.get("bottom", 0) or 0) - float(w.get("top", 0) or 0))
            gap = float(nxt["x0"]) - float(w["x1"])
            joined = None
            if gap <= max(6.0, h) and "." not in t.lstrip("$€£(-")[-3:]:
                cents = str(nxt["text"]).strip().rstrip(")")
                if _OCR_WHOLE.match(t):
                    joined = f"{t}.{cents}"
                elif _OCR_DOT_THOUSANDS.match(t):
                    joined = f"{t.replace('.', ',')}.{cents}"
            if joined and amount_of(joined) is not None:
                out.append(dict(w, text=joined, x1=nxt["x1"], ocr_joined=True))
                fixed += 1
                i += 2
                continue
        out.append(w)
        i += 1
    return out, fixed


def build(page_lines, page_numbers=None, widget_values=None, origins=None,
          ocr_failed=(), ocr_zero=()) -> dict:
    """{"pages": {file page: {...}}, "totals": {...}} for one document.

    `page_lines` is one list of visual lines per page (words with x0/x1/top);
    `page_numbers` gives each entry's FILE page; `widget_values` is
    {file page: [value, ...]} from the preprocessor."""
    numbers = list(page_numbers or range(1, len(page_lines or []) + 1))
    pages = {}
    for k, n in enumerate(numbers):
        lines = (page_lines or [])[k] if k < len(page_lines or []) else []
        amounts, dated, item = [], 0, 0
        row_lines = {"dated": [], "item": []}
        words = 0
        scanned = (origins or {}).get(n) in ("ocr", "pre_ocr")
        joined = 0
        for li, line in enumerate(lines or []):
            if scanned:
                line, fixed = ocr_amount_repair(line)
                joined += fixed
            ws = _words(line)
            words += len(ws)
            kind = row_kind(line)
            if kind == "dated":
                dated += 1
            elif kind == "item":
                item += 1
            if kind in row_lines:
                row_lines[kind].append(li)
            for wi, w in enumerate(ws):
                v = amount_of(w["text"])
                if v is not None:
                    amounts.append({"value": _clean(w["text"]), "norm": str(v),
                                    "line": li, "row_kind": kind,
                                    "context": _context(line, wi)})
        state = None
        if n in set(ocr_failed or ()):
            state = "ocr_failed"
        elif n in set(ocr_zero or ()) or (words == 0 and (origins or {}).get(n) == "ocr"):
            state = "ocr_zero_words"
        pages[n] = {
            "origin": (origins or {}).get(n),
            "words": words,
            "widget_values": list((widget_values or {}).get(n) or []),
            "dated_rows": dated,
            "item_rows": item,
            "row_lines": row_lines,
            "amounts": amounts,
            "ocr_joined_amounts": joined,
            "unreadable": state,
        }
    return {"pages": pages, "totals": {
        "pages": len(pages),
        "words": sum(p["words"] for p in pages.values()),
        "widget_values": sum(len(p["widget_values"]) for p in pages.values()),
        "dated_rows": sum(p["dated_rows"] for p in pages.values()),
        "item_rows": sum(p["item_rows"] for p in pages.values()),
        "amounts": sum(len(p["amounts"]) for p in pages.values()),
    }}


# ── template ↔ page ──────────────────────────────────────────────────────────

#: words too common in labels to say a label is printed
_GENERIC = {"total", "totals", "amount", "amounts", "balance", "number", "date",
            "name", "value", "listed", "other", "from", "with", "this", "that",
            "page", "line", "code", "type", "and", "the", "for", "per", "box",
            "item", "items", "description", "details", "info", "information",
            "current", "period", "year", "month", "address", "first", "last"}


def _stems(text) -> list:
    return [w for w in re.findall(r"[a-z]{4,}", str(text or "").lower())
            if w not in _GENERIC]


_STOP = {"and", "the", "for", "per", "of", "no", "to", "in", "on", "at"}


def _head_stems(text) -> list:
    """A table HEADING's words. Unlike a label's, generic words count: a
    heading row is made of Date, Description, Amount, Balance."""
    return [w for w in re.findall(r"[a-z]{3,}", str(text or "").lower())
            if w not in _STOP]


def _word_matches(stem: str, word: str) -> bool:
    w = re.sub(r"[^a-z]", "", str(word or "").lower())
    if len(w) < 4:
        return False
    k = min(len(stem), len(w), 6)
    return w[:k] == stem[:k] and abs(len(w) - len(stem)) <= 4


def band_kind(table) -> str:
    heads = " ".join(str(c.get("header", "")) for c in table.get("columns") or [])
    return "dated" if re.search(r"\bdate\b", heads, re.I) else "item"


def page_has_band(lines, table) -> bool:
    """Does this page print the band's headings? At least half of them, and
    at least two (one for a band of two columns or fewer). A page that does not
    is "no matching table", and its lines are never counted as rows the band
    missed — the guard that keeps a bank-transactions template quiet on a
    vendor list or a receipts guide."""
    heads = [h for h in (c.get("header", "") for c in table.get("columns") or [])
             if _head_stems(h)]
    if not heads:
        return False
    words = [w.get("text", "") for ln in lines or [] for w in _words(ln)]
    hit = 0
    for h in heads:
        if any(_word_matches(s, w) for s in _head_stems(h) for w in words):
            hit += 1
    need = 1 if len(heads) <= 2 else max(2, (len(heads) + 1) // 2)
    return hit >= need


def label_lines(lines, label):
    """[(line index, word index)] where a distinctive word of `label` is
    printed. Empty when the label has no distinctive word or the page does
    not print one."""
    stems = _stems(label)
    out = []
    for li, ln in enumerate(lines or []):
        for wi, w in enumerate(_words(ln)):
            if any(_word_matches(s, w.get("text", "")) for s in stems):
                out.append((li, wi))
                break
    return out


def _is_box_caption(ws, wi, label, own) -> bool:
    """B3 (overnight): a FORM BOX slot's caption, not a word of it in another
    caption. Every distinctive word of the label must be printed in one run
    starting at `wi` (`Social Security Tips`, never the `Tips` of `Wages,
    Tips & Other Compensation`), and no different box code may lead the line
    (`14E NonQualified Moving` is box 14's caption, not box 11's)."""
    stems = _stems(re.sub(r"^\s*box\s+\S+", "", str(label or ""), flags=re.I))
    num = re.match(r"\d+", own)
    for w in ws[:wi]:
        m = re.fullmatch(r"(\d{1,2})[A-Za-z]?", str(w.get("text", "")))
        if m and num and m.group(1) != num.group(0):
            return False
    if not stems:
        return True
    hit = set()
    for w in ws[wi:wi + 2 * len(stems) + 2]:
        t = str(w.get("text", ""))
        if not re.search(r"[A-Za-z]{2,}", t):
            continue
        m = [st for st in stems if _word_matches(st, t)]
        if not m and len(re.sub(r"[^a-z]", "", t.lower())) >= 4:
            break
        hit.update(m)
    return hit >= set(stems)


def band_widget_backed(table, form_entries) -> bool:
    """Run G review (batch 1, item 8): does a FILLED form widget belong to
    this band — a strong match (box id, or most of the words) between one of
    its column headings and a filled entry? On a fillable form a band no
    filled box belongs to is confirmed empty by the form itself."""
    try:
        import form_fields as FF
    except Exception:
        return True
    for c in table.get("columns") or []:
        entry, strong = FF.match(str(c.get("header") or ""), form_entries or [])
        if entry is not None and strong and str(entry.get("value") or "").strip():
            return True
    return False


#: Overnight A5 — a slot asking which FORM the document is.
FORM_TYPE_LABEL = re.compile(r"\s*(form|document|doc)(\s+(type|name|title|kind))?\s*:?\s*$",
                             re.I)
_FORM_TITLE = re.compile(
    r"\bForm\s+((?:W-2[A-Z]?|W-9|1099-[A-Z]{1,4}|1098(?:-[A-Z]{1,2})?|SSA-1099|"
    r"1040(?:-[A-Z]{1,3})?|1042-S|5498(?:-[A-Z]{1,3})?|W-4))\b")


def form_titles(lines) -> list:
    """[(title, line text)] — each distinct printed form title (`Form
    1099-DIV`), first occurrence, in reading order. A footnote marker glued
    to the title (`1099-DIV*`) is not part of it."""
    out, seen = [], set()
    for ln in lines or []:
        text = _line_text(ln)
        for m in _FORM_TITLE.finditer(text):
            t = f"Form {m.group(1)}"
            if t not in seen:
                seen.add(t)
                out.append((t, text))
    return out


_VALUE_TOKEN = re.compile(r"\d")


def _counts_as_missed(f, label, numbers, lines_of, form_lane, form_entries) -> bool:
    """B3 (overnight): does an EMPTY slot whose label is printed count towards
    "N of M field slots are empty while their labels are printed"?

    On a fillable form, only when a FILLED widget matches the slot: an empty
    box is the document confirming the slot is empty (job 52, irs_1099int_mod3).
    On a text layer, only when the label's whole caption is printed with a
    value-like token (a digit) within the next three words, and that token is
    not the start of another caption (a two-page statement: "Account Type" is not
    printed — "Account:" is the account number's label)."""
    if form_lane:
        if not form_entries:
            return False
        try:
            import form_fields as FF
            entry, _strong = FF.match(label, form_entries)
        except Exception:
            return False
        return bool(entry and str(entry.get("value") or "").strip())
    stems = _stems(label)
    if not stems:
        return False
    for n in numbers:
        for li, wi in label_lines(lines_of.get(n) or [], label):
            ws = _words((lines_of.get(n) or [])[li])
            hit, k = set(), wi
            while k < len(ws):
                m = [st for st in stems if _word_matches(st, ws[k].get("text", ""))]
                if not m:
                    break
                hit.update(m)
                k += 1
            if hit < set(stems):
                continue
            nxt = [str(w.get("text", "")) for w in ws[k:k + 3]]
            if any(_VALUE_TOKEN.search(t) for t in nxt):
                return True
    return False


#: Run N, N7: the label of an address line of a form party.
_ADDRESS_PART = re.compile(r"\b(street|address|city|town|zip|postal|country|apt)\b", re.I)
#: ... and a slot holding a party's name.
_PARTY_NAME = re.compile(r"\bname\b", re.I)
#: Run Q, Q9 (review N7 gap): a widget that describes the FORM, not the
#: document's business - its revision, version, catalogue/OMB/form number,
#: page, or a print/reset/submit button. Its value is no lost data, so it
#: never makes a document NEEDS_ATTENTION. Matched on the widget's own
#: label only; a business widget ("Client Reference") is still reported.
_FORM_METADATA = re.compile(
    r"^\s*(?:pdf\s+|form\s+|doc(?:ument)?\s+)?(?:rev(?:ision)?|version|ver)\b"
    r"|\b(?:form|omb|cat(?:alog(?:ue)?)?\.?)\s*(?:no\.?|number|id|code)\b"
    r"|^\s*page(?:\s*(?:no\.?|number))?\s*$"
    r"|\b(?:print|reset|submit|clear)(?:\s*(?:form|button))?\s*$", re.I)


def _quote_beyond_label(source, label, caption_words=()) -> bool:
    """Run Q, Q5: does the model's quote for an EMPTY answer hold anything
    besides captions? A quote that is only the label - with its colon, a
    fill-in line, dummy text, a box number or the NEXT box's caption printed
    on the same line - is the model showing the box is empty. The same blank
    W-2 gave 21 grey flags alone (job 81) and none in a combined job (83)
    only because the two answers differed in whether they quoted the labels.
    Caption words match by prefix, so an abbreviation ("other comp.") is a
    caption too."""
    caps = {w for w in re.findall(r"[a-z]+", str(label or "").casefold())} |         {str(w) for w in caption_words}
    caps = {w for w in caps if len(w) >= 2}

    def is_caption(tok):
        t = re.sub(r"[^a-z0-9]", "", tok.casefold())
        if not t or re.fullmatch(r"\d{1,2}[a-z]?|[a-z]", t):
            return True                       # a box code: 1, 12a, e
        return t in caps or (len(t) >= 3 and any(c.startswith(t) or t.startswith(c)
                                                 for c in caps if len(c) >= 3))
    rest = [w for w in re.findall(r"[A-Za-z0-9$.,/()'-]+", str(source or ""))
            if re.search(r"[A-Za-z0-9]", w) and not is_caption(w)]
    left = " ".join(rest).strip()
    # what is left must look like a VALUE - a figure, or two words - and not
    # one stray caption word of the form's own ("Last" of "Last name")
    if not left or _placeholder(left):
        return False
    return bool(re.search(r"\d", left)) or len(rest) >= 2


def _quoted_line_holds_unplaced_amount(source, numbers, lines_of, placed) -> bool:
    """Run Q, Q5: the quote is only captions, but on the PAGE LINE it was
    read from, the first thing after the quote's caption words is an amount
    no cell holds ("1 Wages, tips, other comp. 23500.00" quoted as "1 Wages,
    tips, other comp."). That is a missed value, whatever the quote left out:
    a caption-only quote never calls a box empty when its own line says
    otherwise. By POSITION, so the figure is never charged to the next box's
    caption printed later on the same line."""
    def norm(t):
        return re.sub(r"[^a-z0-9]", "", str(t or "").casefold())
    qt = [norm(t) for t in str(source or "").split()]
    qt = [t for t in qt if t]
    if len(qt) < 2:
        return False
    head = qt[:3]
    for n in numbers:
        for ln in lines_of.get(n) or []:
            ws = _words(ln)
            toks = [norm(w.get("text", "")) for w in ws]
            for i in range(len(toks) - len(head) + 1):
                if toks[i:i + len(head)] != head:
                    continue
                k = i + len(head)
                while k < len(toks) and toks[k] and (toks[k] in qt or any(
                        len(toks[k]) >= 3 and q.startswith(toks[k]) for q in qt)):
                    k += 1
                if k < len(ws):
                    txt = ws[k].get("text", "")
                    v = amount_of(txt)
                    if v is not None and v not in placed and not _placeholder(txt):
                        return True
    return False


def _placeholder(text) -> bool:
    """Run Q, Q5/Q6: dummy text printed on a sample form (9999.99, XX,XXX.00,
    YOUR CITY, ...) - evidence a box is empty, never a missed value."""
    import real_data as RD
    return RD.placeholder_value(text)


def _close_beside(last, nxt) -> bool:
    """RUN T6 D: a word is the value printed beside a label only when it
    follows the label's last word closely (a gap of at most 4 x the text
    size) and at about the same size (within 25%). `Copy 1` printed 55 pt
    away, in a larger heading size, at the far edge of a form box is the
    form's copy marker, not the box's value. Words without geometry pass."""
    try:
        gap = float(nxt["x0"]) - float(last["x1"])
        s1 = float(last.get("size") or 0) or float(last["bottom"]) - float(last["top"])
        s2 = float(nxt.get("size") or 0) or float(nxt["bottom"]) - float(nxt["top"])
    except (KeyError, TypeError, ValueError):
        return True
    if s1 <= 0 or s2 <= 0:
        return True
    return gap <= 4 * s1 and abs(s2 - s1) <= 0.25 * max(s1, s2)


def prose_beside_label(label, numbers, lines_of, caption_words=()):
    """Run N, N7 (review B3): (page, text) when an EMPTY slot's whole label is
    printed with a WORD value right after it on the same line — `Employee
    Name Alice Rivera` — or None.

    The label's own words (generic ones too: `Name`) and a colon are stepped
    over; the value is the next one to four words, read until a word that is
    part of ANY slot's caption (`caption_words`) or ends in a colon (another
    caption). It must start with a capital letter and carry no digit (a digit
    is `_counts_as_missed`'s case) — a sentence continuing in lower case
    (`Employee name must be printed`) is instruction text, not a value."""
    own = {w for w in re.findall(r"[a-z]+", str(label or "").lower())}
    stems = _stems(label)
    if not stems or not own:
        return None
    stop = {w for w in caption_words} | own
    for n in numbers:
        lines = lines_of.get(n) or []
        for li, wi in label_lines(lines, label):
            ws = _words(lines[li])
            k, hit = wi, set()
            while k < len(ws):
                t = re.sub(r"[^a-z]", "", str(ws[k].get("text", "")).lower())
                if not t or t not in own:
                    break
                hit.update(st for st in stems if _word_matches(st, t))
                k += 1
            seq = {re.sub(r"[^a-z]", "", str(w.get("text", "")).lower())
                   for w in ws[wi:k]}
            if hit < set(stems) or not own <= seq or k >= len(ws):
                continue          # the WHOLE caption, every word of it
            if str(ws[k - 1].get("text", "")).endswith(":") is False and \
                    str(ws[k].get("text", "")).strip() == ":":
                k += 1
            if not _close_beside(ws[k - 1], ws[k]):
                continue          # RUN T6 D: printed far off, or in another size
            val = []
            for w in ws[k:k + 4]:
                t = str(w.get("text", "")).strip()
                low = re.sub(r"[^a-z]", "", t.lower())
                if not t or re.search(r"\d", t) or low in stop or t.endswith(":"):
                    break
                val.append(t)
            if val and val[0][:1].isupper() and len(" ".join(val)) >= 3:
                # Run Q, Q5/Q6: printed dummy text ("YOUR CITY, YOUR STATE,
                # ZIP", "YOUR PHONE") beside a label is evidence the box is
                # EMPTY, not a missed value
                rest = " ".join(str(w.get("text", "")) for w in ws[k:k + 8])
                if _placeholder(" ".join(val)) or _placeholder(rest):
                    continue
                return n, " ".join(val)
    return None


def slot_area_amounts(lines, label) -> list:
    """Amounts that sit where `label`'s value would: the first amount to the
    right of a label word on its own line, else the amount on the NEXT line
    whose centre is nearest the label word's (within 40 pt) — the
    column-heading layout, `Withdrawals` over `$10,309.62`."""
    out = []
    box = re.match(r"\s*box\s+(\d{1,2}[a-z]?|[a-f])\b", str(label or ""), re.I)
    stems = _stems(label)
    for li, wi in label_lines(lines, label):
        ws = _words(lines[li])
        anchor = ws[wi]
        if box and not _is_box_caption(ws, wi, label, box.group(1)):
            continue
        # RUN T8 (stage 4): the line must print the LABEL - every distinctive
        # word of it - and not a total of it (`Total current assets` is not
        # where `Current assets` is answered)
        texts = [str(w.get("text", "")) for w in ws]
        if len(stems) >= 2 and not all(any(_word_matches(st, t) for t in texts)
                                       for st in stems):
            continue
        line_text = " ".join(texts)
        if _TOTALISH.search(line_text) and not _TOTALISH.search(str(label or "")):
            continue
        # Same line: the first amount within three words of the label, and
        # nothing but the label's own words, `$` or a colon before it. "Payer
        # made direct sales totaling $5,000" is a sentence, not a value.
        right = None
        # Run Q, Q9: step over the label's OWN words first, so a long caption
        # ("Total liabilities and owners' equity 13,060") still reaches its
        # figure; then the same short window as before
        own = {re.sub(r"[^a-z]", "", t) for t in str(label or "").casefold().split()} - {""}
        k0 = wi + 1
        while k0 < len(ws) and re.sub(r"[^a-z]", "", str(ws[k0].get("text", "")).casefold()) in own:
            k0 += 1
        for k, w in enumerate(ws[k0:k0 + 4] if k0 > wi + 1 else ws[wi + 1:wi + 5]):
            if total_figure(w["text"], label) is not None:
                right = w
                break
        if right is not None:
            out.append((li, right))
            continue
        if li + 1 < len(lines):
            cx = (float(anchor["x0"]) + float(anchor["x1"])) / 2
            below = [w for w in _words(lines[li + 1])
                     if amount_of(w["text"]) is not None]
            if below:
                best = min(below, key=lambda w: abs(
                    (float(w["x0"]) + float(w["x1"])) / 2 - cx))
                if abs((float(best["x0"]) + float(best["x1"])) / 2 - cx) <= 40:
                    out.append((li + 1, best))
    return out


# ── coverage ─────────────────────────────────────────────────────────────────

def _placed_numbers(values) -> set:
    out = set()
    for v in values:
        s = str(v or "")
        for tok in re.findall(r"[-(]?[$€£¥₹]?\s?[\d,]+(?:\.\d+)?\)?", s):
            a = parse_amount(tok.strip(), ".")
            if a.ok and not a.percent:
                out.add(abs(a.value))
    return out


def _open_candidates(page, kind, placed) -> int:
    """RUN T6 D: candidate rows of `kind` on a page that nothing extracted
    accounts for. A line whose every printed amount is already an extracted
    value (a form's monthly boxes, filled as fields) is not a row a table
    missed; a line printing no amount at all (`$  $` - blank boxes) is no
    row either. Pages built before `row_lines` was recorded keep the count."""
    lines = (page.get("row_lines") or {}).get(kind)
    if lines is None:
        return page.get(f"{kind}_rows", 0)
    by_line = {}
    for a in page.get("amounts") or []:
        by_line.setdefault(a["line"], []).append(a)
    n = 0
    for li in lines:
        amts = by_line.get(li) or []
        if not amts:
            continue
        try:
            if all(abs(float(a["norm"])) in placed for a in amts):
                continue
        except (TypeError, ValueError):
            pass
        n += 1
    return n


def _norm_text(s) -> str:
    return re.sub(r"[^a-z0-9]", "", str(s or "").lower())


def coverage(inventory, slots, extracted_fields, tables_out, raw_fields=None,
             page_lines=None, page_numbers=None, form_lane=False,
             form_entries=None) -> dict:
    """Compare the extraction with the inventory.

    Returns {"reasons": [plain sentences], "flag_slots": {ref: why},
    "absent": [labels], "widget_unplaced": [...], "unplaced_amounts": [...],
    "unplaced_other": n, "rows": {...}} — `reasons` non-empty means the
    document NEEDS ATTENTION.

    `raw_fields` is the model's answer per slot id ({F1: {value, source}}),
    used for one signal: an empty value WITH a source quote means the model
    found the label and no value (job 25).

    `form_lane` (Run B, B1): the document's filled form fields were read as
    labelled entries and matched to slots. On such a form the WIDGETS are the
    evidence of what was filled in, so a label quoted with no value - an
    empty box on the form - is not by itself a sign of a miss."""
    pages = (inventory or {}).get("pages") or {}
    numbers = list(page_numbers or sorted(pages))
    lines_of = {n: ((page_lines or [])[k] if k < len(page_lines or []) else [])
                for k, n in enumerate(numbers)}
    values = list((extracted_fields or {}).values())
    for rows in (tables_out or {}).values():
        for r in rows:
            values += [v for k, v in r.items() if not str(k).startswith("_")]
    placed = _placed_numbers(values)
    placed_text = [_norm_text(v) for v in values if str(v or "").strip()]

    reasons, flag_slots, absent = [], {}, []

    # ── unreadable pages (scans) ──
    for n, p in sorted(pages.items()):
        if p.get("unreadable"):
            reasons.append(f"Page {n} could not be read "
                           f"({'OCR failed' if p['unreadable'] == 'ocr_failed' else 'OCR found no words'}), "
                           f"so nothing on it was extracted.")

    # ── widget values ──
    widget_all = [(n, v) for n, p in sorted(pages.items())
                  for v in p.get("widget_values") or []]

    def widget_placed(v):
        for part in re.split(r"[\r\n]+", str(v)):
            t = _norm_text(part)
            if len(t) >= 2 and any(t in x or (len(x) >= 4 and x in t)
                                   for x in placed_text):
                return True
        return False

    widget_unplaced = [(n, v) for n, v in widget_all if not widget_placed(v)]
    # B3 (overnight): on a fillable form, every filled AMOUNT widget in a cell
    # means the form's figures are all accounted for; the inventory's "rows"
    # there are those widget values written into the text layer.
    form_amounts_placed = bool(form_lane and widget_all) and not any(
        amount_of(str(v).strip()) is not None for _n, v in widget_unplaced)
    widgets_missing = (len(widget_unplaced) >= 3
                       and len(widget_unplaced) * 2 >= len(widget_all))
    if widgets_missing:
        reasons.append(
            f"{len(widget_unplaced)} of {len(widget_all)} filled form field(s) on "
            f"the page are not in any cell (e.g. "
            f"{', '.join(repr(str(v).splitlines()[0][:30]) for _n, v in widget_unplaced[:3])}).")
    elif widget_unplaced and form_entries:
        party_named = any(
            _PARTY_NAME.search(str(f.get("row_label") or ""))
            and str((extracted_fields or {}).get(f["ref"]) or "").strip()
            for f in slots.get("fields") or [])
        # Run N, N7 (review B3): below the batch threshold each filled widget
        # in no cell is still a value the document holds and the sheet does
        # not — named, with its value. Blank widgets have no value and are
        # never here.
        for n, v in widget_unplaced:
            first = str(v).splitlines()[0][:60] if str(v).strip() else ""
            if not first:
                continue
            entry = next((e for e in form_entries
                          if _norm_text(e.get("value")) == _norm_text(v)), None)
            name = str((entry or {}).get("label") or "").strip()
            if name and _FORM_METADATA.search(name):
                continue
            if _ADDRESS_PART.search(name) and party_named:
                # the address lines of a party whose NAME a slot holds: the
                # template captures that party and chose not to ask for its
                # address (irs_1099int_mod3's recipient) — not a lost value
                continue
            slot = None
            if entry is not None:
                try:
                    import form_fields as FF
                    slot = next((f.get("row_label") for f in slots.get("fields") or []
                                 if FF.match(str(f.get("row_label") or ""),
                                             form_entries)[0] is entry), None)
                except Exception:
                    slot = None
            reasons.append(
                f"The filled form field {name!r} on page {n} holds {first!r}, "
                + (f"which belongs to slot {slot!r} but is not in any cell."
                   if slot else
                   "which matches no slot of the template and is not in any cell.")
                if name else
                f"A filled form field on page {n} holds {first!r}, which is not "
                f"in any cell.")

    # ── table rows ──
    rows_report = {}
    for t in slots.get("tables") or []:
        kind = band_kind(t)
        matching = [n for n in numbers if page_has_band(lines_of.get(n), t)]
        cand = sum(pages.get(n, {}).get(f"{kind}_rows", 0) for n in matching)
        rows = (tables_out or {}).get(t["name"]) or []
        got = len(rows)
        rows_report[t["name"]] = {"kind": kind, "matching_pages": matching,
                                  "candidates": cand, "extracted": got,
                                  "no_matching_table": [n for n in numbers
                                                        if n not in matching]}
    # Several bands of one kind share a page's candidates (a pay stub's
    # earnings and deductions are both line items), so the shortfall is
    # judged per kind, against all bands of that kind together.
    by_kind = {}
    for name, r in rows_report.items():
        k = by_kind.setdefault(r["kind"], {"cand_pages": set(), "got": 0,
                                           "names": []})
        k["cand_pages"] |= set(r["matching_pages"])
        k["got"] += r["extracted"]
        k["names"].append(name)
    for kind, k in by_kind.items():
        cand = sum(_open_candidates(pages.get(n, {}), kind, placed) for n in k["cand_pages"])
        got = k["got"]
        what = "transaction lines" if kind == "dated" else "line items"
        if form_amounts_placed:
            continue          # B3: the form itself says these bands are empty
        if form_lane and form_entries is not None and not any(
                band_widget_backed(t, form_entries) for t in slots.get("tables") or []
                if t["name"] in k["names"]):
            continue          # Run G review (item 8): no filled box belongs to them
        if cand >= 2 and got == 0:
            reasons.append(f"The page has about {cand} {what} but 0 were "
                           f"extracted (table {', '.join(repr(x) for x in k['names'])}).")
        elif cand - got >= 3 and got * 4 < cand * 3:
            reasons.append(f"The page has about {cand} {what} but only {got} "
                           f"were extracted (table {', '.join(repr(x) for x in k['names'])}).")
    # Run G review (batch 1, item 5): a whole PAGE lost. The document-level
    # shortfall above tolerates a quarter missing, which is exactly one page
    # of a two-page statement (one in the corpus: 37 of 48). A page that prints
    # the band with 2+ candidate rows and not one extracted row is a reason
    # of its own. Judged only where rows say which page they were read from.
    for t in slots.get("tables") or []:
        rows = (tables_out or {}).get(t["name"]) or []
        if not rows or not all(isinstance(r, dict) and r.get("_page") for r in rows):
            continue
        got_pages = {int(r["_page"]) for r in rows}
        kind = band_kind(t)
        what = "transaction lines" if kind == "dated" else "line items"
        if form_lane and form_entries is not None and not band_widget_backed(t, form_entries):
            continue
        for n in rows_report[t["name"]]["matching_pages"]:
            cand = pages.get(n, {}).get(f"{kind}_rows", 0)
            # RUN T10 (stage 4, a real bank statement: 15 reasons naming tables that
            # exist): the page's candidate lines went into ANOTHER table of the
            # same kind (page 1's transactions, matched also by CHECKS'
            # `Date`/`Amount` headings) - accounted for, not lost
            taken = sum(1 for o in slots.get("tables") or [] if o is not t
                        and band_kind(o) == kind
                        for r in (tables_out or {}).get(o["name"]) or []
                        if isinstance(r, dict) and str(r.get("_page")) == str(n))
            if cand >= 2 and n not in got_pages and taken < cand - 1:
                reasons.append(f"Page {n} prints about {cand} {what} of table "
                               f"{t['name']!r} but none of them were extracted.")
    empty_band = {name for name, r in rows_report.items()
                  if r["extracted"] == 0 and r["candidates"] >= 2}

    # ── field slots: absent / empty-flagged ──
    fields = slots.get("fields") or []
    caption_words = {w for f in fields
                     for w in re.findall(r"[a-z]+", str(f.get("row_label", "")).lower())}
    raw_fields = raw_fields if isinstance(raw_fields, dict) else {}
    empty = [f for f in fields if f["ref"] not in (extracted_fields or {})]
    titles_all = form_titles([ln for n in numbers for ln in (lines_of.get(n) or [])])
    printed_empty = 0
    flagged_amounts = []
    for f in empty:
        label = f.get("row_label", "")
        area_vals = []
        printed = False
        for n in numbers:
            lines = lines_of.get(n) or []
            if label_lines(lines, label):
                printed = True
            own_lines = {l for l, _w in label_lines(lines, label)}
            for li, w in slot_area_amounts(lines, label):
                v = total_figure(w["text"], label)
                # Run Q, Q9: a TOTAL or summary label's own line printing a
                # figure is evidence for THIS slot even when an equal figure
                # sits in another cell - a balance sheet prints "Total
                # assets 13,060" and "Total liabilities and owners' equity
                # 13,060" (job 58), and the second stayed empty, silently,
                # because 13,060 was "placed" already
                # ...and the line itself prints the total word: "Purchases
                # $2,146.88" is not the line of "Total Purchases Listed"
                own_total = li in own_lines and _TOTALISH.search(str(label or ""))                     and _TOTALISH.search(" ".join(str(w.get("text", "")) for w in lines[li]))
                # RUN T14 F5: a figure the slot's OWN LABEL prints ("Note:
                # ... Not to Exceed $176,100") is part of the label, already
                # on the sheet as the label's text - not a value left out
                in_label = v is not None and any(
                    total_figure(tok, label) == v for tok in str(label or "").split())
                if v is not None and (v not in placed or own_total) \
                        and not in_label and not _placeholder(w["text"]):
                    area_vals.append((n, _clean(w["text"]),
                                      _context(lines[li], _words(lines[li]).index(w))))
        ans = raw_fields.get(f.get("slot_id")) if f.get("slot_id") else None
        quoted = isinstance(ans, dict) and str(ans.get("source") or "").strip() \
            and not str(ans.get("value") or "").strip() \
            and (_quote_beyond_label(ans.get("source"), label, caption_words)
                 or _quoted_line_holds_unplaced_amount(ans.get("source"), numbers,
                                                       lines_of, placed))
        why = None
        if area_vals:
            n, val, ctx = area_vals[0]
            why = f"amount {val} printed near this label (page {n}) is not in any cell"
            flagged_amounts.append({"page": n, "value": val, "context": ctx,
                                    "slot": label})
        elif FORM_TYPE_LABEL.match(label) and len(titles_all) >= 2:
            # A5: the page answers this slot, in several ways; which one is
            # meant is not said, so the empty slot says so with the evidence
            why = (f"the page prints {len(titles_all)} form titles ("
                   + ", ".join(t for t, _x in titles_all[:5])
                   + ") and nothing says which one this slot means")
        elif quoted and not form_lane:
            why = "the model quoted this label from the page but returned no value"
        elif printed and widgets_missing:
            why = "the label is printed and the form's filled values were not placed"
        if not why and printed and not form_lane:
            # Run N, N7: a WORD value printed beside its label, not extracted
            pb = prose_beside_label(label, numbers, lines_of, caption_words)
            if pb and not any(_norm_text(pb[1]) in x for x in placed_text):
                why = (f'"{pb[1]}" is printed beside this label on page {pb[0]} '
                       f"but is not in any cell")
                reasons.append(f'"{label}" is printed on page {pb[0]} with '
                               f'"{pb[1]}" beside it, but that value is not in '
                               f"any cell.")
        if why:
            flag_slots[f["ref"]] = why
        if printed:
            if _counts_as_missed(f, label, numbers, lines_of, form_lane, form_entries):
                printed_empty += 1
        elif not why:
            absent.append(label)

    seen = {}
    for a in flagged_amounts:
        seen.setdefault((a["page"], a["value"]), []).append(a["slot"])
    for (page, value), labels in seen.items():
        names = ", ".join(f'"{x}"' for x in labels[:3])
        reasons.append(f"Amount {value} appears on page {page} next to {names} "
                       f"but is not in any cell.")

    # On a form read through its fields (B1) with every filled value placed,
    # printed labels over empty boxes are the blank part of the form.
    blank_form = form_lane and not widget_unplaced
    if not blank_form and fields and len(empty) * 2 > len(fields) \
            and printed_empty * 2 > len(empty) \
            and (inventory or {}).get("totals", {}).get("words", 0) > 0:
        reasons.append(f"{len(empty)} of {len(fields)} field slots are empty while "
                       f"the labels of {printed_empty} of them are printed on the "
                       f"page.")

    # ── unplaced amounts (information; only slot-area ones are reasons) ──
    unplaced = []
    for n, p in sorted(pages.items()):
        for a in p.get("amounts") or []:
            if Decimal(a["norm"]) not in placed:
                unplaced.append({"page": n, "value": a["value"],
                                 "context": a["context"],
                                 "on_candidate_row": bool(a.get("row_kind"))})

    # ── a whole page of amounts in no cell (Run R, R2) ──
    # Job 95's page 4 (a line-of-credit summary under a checking statement)
    # printed 27 amounts, none in any cell, and nothing said so: the table
    # checks above only look at pages that print the table. A page of 5+
    # amounts of which at most one in four reached a cell is named, with its
    # figures, as a completeness reason.
    not_captured = []
    for n, p in sorted(pages.items()):
        amts = p.get("amounts") or []
        if len(amts) < 5 or p.get("unreadable"):
            continue
        un = [a for a in amts if Decimal(a["norm"]) not in placed]
        if len(un) < 5 or len(un) * 4 < len(amts) * 3:
            continue            # 3 in 4: an equal figure elsewhere (0.00,
                                # a credit limit equal to a balance) is not
                                # evidence this page was read
        shown = "; ".join(str(a["context"]).strip()[:48] for a in un[:8])
        more = f" and {len(un) - 8} more" if len(un) > 8 else ""
        say = (f"Page {n} prints {len(amts)} amounts and "
               + ("none of them is" if len(un) == len(amts)
                  else f"only {len(amts) - len(un)} of them is")
               + f" in any cell: {shown}{more}.")
        reasons.append(say)
        not_captured.append(say)

    # ── row sum against the printed total (Run B, B6) ──
    row_sums = row_sum_checks(slots, tables_out, page_lines, numbers)
    for m in row_sums:
        shown = ", ".join(m["printed"][:3])
        reasons.append(
            f"row_sum_mismatch: the {m['rows']} extracted row(s) of table "
            f"{m['table']!r} sum to {m['row_sum']} in column {m['column']!r}, "
            f"but the page prints a total of {shown}.")

    # ── row count against a printed count (Run Q, Q1b) ──
    row_counts = row_count_checks(slots, tables_out, page_lines)
    for m in row_counts:
        reasons.append(
            f"row_count_mismatch: the document prints {m['printed']} "
            f"{m['noun']} (\"{m['line']}\") but {m['rows']} row(s) of table "
            f"{m['table']!r} were extracted.")

    return {"reasons": reasons, "flag_slots": flag_slots, "absent": absent,
            "not_captured": not_captured,
            "row_sums": row_sums, "row_counts": row_counts,
            "form_confirms_empty": form_amounts_placed,
            "empty_bands": sorted(empty_band),
            "widget_values": len(widget_all),
            "widget_unplaced": [{"page": n, "value": str(v)[:60]}
                                for n, v in widget_unplaced],
            "unplaced_amounts": unplaced[:40],
            "unplaced_amount_count": len(unplaced),
            "rows": rows_report}


def stacked_entries(lines, label, value) -> list:
    """Run B, B5: every entry printed in ONE slot's box, in order.

    A W-2's Box 14 (or 12a-d) can hold several `amount code` entries stacked
    in its column; the template has one cell for it. The first entry is the
    amount on the label's line (or the next) equal to the slot's value; the
    rest are amounts on the next three lines whose x-span overlaps it, read
    until a non-amount word sits in that column (a new box). Each entry's
    code is the short token right after its amount, with the box number
    prefix stripped (`14H` -> `H`). [] when the value is not an amount or is
    not found under its label."""
    want = [amount_of(t) for t in str(value or "").split()]
    want = [a for a in want if a is not None]
    if not want:
        return []
    box = re.match(r"\s*(?:box\s+)?(\d{1,2})\b", str(label or ""), re.I)
    prefix = box.group(1) if box else ""
    if not prefix:
        return []          # only a numbered form box holds stacked entries

    def code_after(ws, k):
        if k + 1 < len(ws):
            t = str(ws[k + 1].get("text", ""))
            if prefix and t.startswith(prefix) and 1 <= len(t) - len(prefix) <= 3:
                return t[len(prefix):]
        return ""

    if prefix:
        # a numbered box is found by its printed number (`14`, `14Other`)
        spots = [(li, wi) for li, ln in enumerate(lines or [])
                 for wi, w in enumerate(_words(ln))
                 if str(w.get("text", "")) == prefix
                 or re.fullmatch(re.escape(prefix) + r"[A-Za-z]{3,}", str(w.get("text", "")))]
    else:
        spots = label_lines(lines, label)
    for li, wi in spots:
        anchor, entries = None, []
        for lj in (li, li + 1):
            if lj >= len(lines):
                break
            ws = _words(lines[lj])
            start = wi + 1 if lj == li else 0
            for k in range(start, len(ws)):
                if amount_of(ws[k]["text"]) == want[0]:
                    anchor = ws[k]
                    entries.append({"amount": _clean(ws[k]["text"]),
                                    "code": code_after(ws, k), "line": lj})
                    break
            if anchor is not None:
                break
        if anchor is None:
            continue
        x0, x1 = float(anchor["x0"]) - 4, float(anchor["x1"]) + 4
        left = float(_words(lines[li])[wi]["x0"]) - 4      # the box's label
        for lj in range(entries[0]["line"] + 1, min(len(lines), entries[0]["line"] + 4)):
            ws = _words(lines[lj])
            col = [(k, w) for k, w in enumerate(ws)
                   if float(w["x0"]) < x1 and float(w["x1"]) > x0]
            if not col:
                continue
            k, w = col[0]
            if amount_of(w["text"]) is None:
                break
            if any(left <= float(v["x0"]) and float(v["x1"]) <= x0 for v in ws[:k]):
                break      # a word of its own to the left: a new labelled line
            entries.append({"amount": _clean(w["text"]), "code": code_after(ws, k),
                            "line": lj})
        return entries
    return []


_TOTAL_WORD = re.compile(r"\b(?:sub-?total|totals?|sum)\b", re.I)
#: Run Q, Q9: a label in a total or summary position
_TOTALISH = re.compile(r"\b(?:sub-?total|totals?|net\s+(?:pay|income|loss|benefits)"
                       r"|grand|balance|year[-\s]?to[-\s]?date|ytd|average)\b", re.I)
_RUNNING = re.compile(r"\bbalance\b", re.I)
#: RUN T14 F5: a row that is its band's own total line ("Total fixed
#: assets", "Total:", "Subtotal")
_OWN_TOTAL_ROW = re.compile(r"^\s*(?:sub-?\s*total|total)\b", re.I)
#: RUN T14 F5: a line totalling a YEAR, not a period's rows
_YEAR_TOTAL = re.compile(r"\b(?:year[-\s]?to[-\s]?date|ytd)\b|\b(?:in|for)\s+(?:19|20)\d\d\b", re.I)


#: RUN T8 (stage 4): a table's total line is printed within this many lines
#: after its last row
OWN_TOTAL_WINDOW = 6


def _column_band(rows, key, texts, tol: float = 8.0):
    """(x_left, x_right) the column's figures occupy on the page: for each
    row, the word of its quoted line whose amount equals the row's value in
    this column. None when fewer than two rows can be placed (then every
    figure of a total line is a candidate, as before)."""
    xs = []
    for r in rows:
        if not isinstance(r, dict):
            continue
        src = _norm_text(r.get("_source"))
        v = signed_row_amount(r, key)
        if not src or v is None or len(src) < 4:
            continue
        for txt, ln in texts:
            if src not in _norm_text(txt):
                continue
            for w in _words(ln):
                a = amount_of(w.get("text", ""))
                if a is not None and a == abs(v) and "x0" in w:
                    xs.append((float(w["x0"]), float(w["x1"])))
                    break
            break
    if len(xs) < 2:
        return None
    return (min(x for x, _ in xs) - tol, max(x for _, x in xs) + tol)


def _own_total_lines(use, rows, texts) -> list:
    """RUN T8 (stage 4): a table's rows are checked against the total line
    of their OWN block - a total line printed after the last row of the
    table on that page, within OWN_TOTAL_WINDOW lines and before any other
    table row - never against the totals of the other tables of the page
    (a statement printing assets, liabilities and equity blocks). When no
    row can be found on the page (no quoted line), or no total line closes
    the table's own block, the lines are kept as before."""
    srcs = {_norm_text(r.get("_source")) for r in rows
            if isinstance(r, dict) and str(r.get("_source") or "").strip()}
    srcs.discard("")
    if not srcs:
        return use
    norm = [_norm_text(txt) for txt, _ln in texts]
    row_idx = [i for i, t in enumerate(norm) if t and any(x in t or t in x for x in srcs
                                                          if len(x) >= 4)]
    if not row_idx:
        return use
    pos = {id(ln): i for i, (_t, ln) in enumerate(texts)}
    # the last row of each run of rows: a block ends where a total follows
    ends = [i for i in row_idx if i + 1 not in row_idx]
    keep = []
    for txt, ln in use:
        i = pos.get(id(ln))
        if i is None:
            continue
        last = max((e for e in ends if e < i), default=None)
        # only total lines (or nothing) between the block's last row and it
        if last is not None and i - last <= OWN_TOTAL_WINDOW and all(
                _TOTAL_WORD.search(texts[j][0]) for j in range(last + 1, i)):
            keep.append((txt, ln))
    # no total line closes the table's own block (a statement prints its
    # totals in a summary ABOVE the transactions): the named total lines of
    # the document, as before - a real shortfall stays reported
    return keep or use


def _total_in_a_sentence(txt: str) -> bool:
    """RUN T10 (stage 4, real W-2): a line with 8 or more words before its
    first figure is a sentence that happens to say "total" ("Note: Total
    Social Security Wage Base Not to Exceed $176,100"), never a printed total
    of a table's rows."""
    head = re.split(r"[$€£]?\s?\d", txt, maxsplit=1)[0]
    return len(re.findall(r"[A-Za-z][A-Za-z'’&/\-]*", head)) >= 8


#: figures nobody adds up
_AVERAGE = re.compile(r"\b(?:average|avg|unit (?:price|cost)|per unit)\b", re.I)


def row_sum_checks(slots, tables_out, page_lines, page_numbers=None) -> list:
    """Run B, B6 (the A8.3 gap): the extracted rows of a band against the
    total the page prints for it.

    For each summable column (two or more rows carrying an amount; a running
    BALANCE is never summed), the candidate printed totals are the amounts on
    lines that say "total" / "subtotal" / "sum" and name the column or the
    table - or, when the table has only one summable column, every such line.
    ANY candidate equal to the rows' sum settles it, so a sheet that prints
    subtotal, tax and total is consistent by its subtotal. Only a column whose
    candidates exist and none of which equals the sum is reported.

    Returns [{table, column, rows, row_sum, printed}], printed being the
    candidates, as plain decimal strings. Reports only; nothing is changed.
    """
    lines = [ln for page in (page_lines or []) for ln in (page or [])]
    texts = [(_line_text(ln), ln) for ln in lines]
    numbers = list(page_numbers or range(1, len(page_lines or []) + 1))
    page_of_line = {id(ln): numbers[k] if k < len(numbers) else None
                    for k, page in enumerate(page_lines or []) for ln in (page or [])}
    out = []
    for t in slots.get("tables") or []:
        rows = (tables_out or {}).get(t["name"]) or []
        cols = [(c.get("key") or c.get("header"), c.get("header") or "")
                for c in (t.get("columns") or [])]
        summable = []
        for key, header in cols:
            if _RUNNING.search(header) or _AVERAGE.search(header):
                continue
            # Run D, D4: a row's amount is SIGNED — parentheses and a trailing
            # minus through the amount parser, and a "Less ..." line is a
            # deduction. `amount_of` is unsigned on purpose (it places page
            # amounts), and summing it made 100.00 + (20.00) = 120.00.
            pairs = [(r.get("_page"), signed_row_amount(r, key)) for r in rows]
            # RUN T14 F5: a band holding its OWN printed total line as a row
            # ("Total fixed assets 35,476.00" closing the Fixed assets lines,
            # "Total: 31 14.09" under the interest lines) is consistent when
            # that row equals the sum of the rows above it - checked here and
            # not summed into itself
            tot = [i for i, r in enumerate(rows) if pairs[i][1] is not None and (any(
                _OWN_TOTAL_ROW.match(str(v)) for k, v in r.items()
                if not str(k).startswith("_") and k != key)
                or _OWN_TOTAL_ROW.match(str(r.get("_source") or "")))]
            if tot and len(tot) < len(rows):
                items = [v for i, (_p, v) in enumerate(pairs) if i not in tot and v is not None]
                if items and any(pairs[i][1] == sum(items, Decimal(0)) for i in tot):
                    continue
            pairs = [(p, v) for p, v in pairs if v is not None]
            vals = [v for _p, v in pairs]
            if len(vals) >= 2:
                summable.append((key, header, vals, pairs))
        if not summable:
            continue
        row_text = {_norm_text(" ".join(str(v) for k, v in r.items()
                                        if not str(k).startswith("_")))
                    for r in rows}
        total_lines = [(txt, ln) for txt, ln in texts
                       if _TOTAL_WORD.search(txt) and _norm_text(txt) not in row_text]
        name_stems = _head_stems(t.get("name", ""))
        for key, header, vals, pairs in summable:
            stems = _head_stems(header) + name_stems
            named = [(txt, ln) for txt, ln in total_lines
                     if any(_word_matches(s, w) for s in stems
                            for w in re.findall(r"[a-z]+", txt.casefold()))]
            use = named or (total_lines if len(summable) == 1 else [])
            # RUN T10 (stage 4): a "total" inside a sentence is no printed
            # total - dropped AFTER the choice above, so a table named only
            # by a sentence is not then compared with every other total line
            use = [(txt, ln) for txt, ln in use if not _total_in_a_sentence(txt)]
            # RUN T14 F5: a YEAR's total ("Total Fees Charged In 2019",
            # "Year-to-date total") is not the total of one period's rows -
            # unless the column or table itself is a year's figures
            if not _YEAR_TOTAL.search(f"{header} {t.get('name', '')}"):
                use = [(txt, ln) for txt, ln in use if not _YEAR_TOTAL.search(txt)]
            if not use:
                continue
            use = _own_total_lines(use, rows, texts)
            # RUN T22 D6: a sum check judges only the figures of ONE table on
            # ONE page. When every row of this column was read from one known
            # page, a total line printed on another page belongs to another
            # table or statement (a file of several statements prints a
            # balance sheet, a profit and loss and a cash flow, each with its
            # own totals), so it is never compared with these rows; a page
            # that prints no total of its own has nothing to disagree with.
            # Rows over several pages keep the page-by-page check below.
            own_pages = {p for p, _v in pairs}
            if len(own_pages) == 1 and None not in own_pages:
                use = [(txt, ln) for txt, ln in use
                       if page_of_line.get(id(ln)) in own_pages]
                if not use:
                    continue
            band = _column_band(rows, key, texts)

            def printed_on(pages=None):
                got = []
                for _txt, ln in use:
                    if pages is not None and page_of_line.get(id(ln)) not in pages:
                        continue
                    figs = sum(1 for w in _words(ln) if amount_of(w.get("text", "")) is not None)
                    # RUN T18: two tables side by side print their totals on one
                    # line; which is whose cannot be told without the column
                    if band is None and len(_TOTAL_WORD.findall(_txt)) >= 2:
                        continue
                    for w in _words(ln):
                        a = amount_of(w.get("text", ""))
                        if a is None:
                            continue
                        if figs < 2:
                            got.append(a)        # one figure: no column to choose
                            continue
                        # RUN T9 (stage 5): only a figure printed UNDER this
                        # column counts (a pay stub: an Hours column is never compared
                        # with the amount totals printed beside it)
                        if band is not None and "x0" in w and not (
                                band[0] <= (float(w["x0"]) + float(w["x1"])) / 2 <= band[1]):
                            continue
                        got.append(a)
                return got

            printed = printed_on()
            if not printed:
                continue
            s = sum(vals, Decimal(0))
            # Run E, E6 (D5): when EVERY page of the band prints its own total
            # line, each page is checked first — a Grand Total that equals the
            # all-page sum must not hide a page whose subtotal is wrong.
            pages_of = {p for p, _v in pairs}
            per_page = (len(pages_of) >= 2 and None not in pages_of
                        and all(printed_on({p}) for p in pages_of))
            if not per_page and any(p == abs(s) for p in printed):
                continue
            # RUN T17: the page prints this very sum on a line of its own that
            # carries no "total" (a pay slip's `Gross: 2,018.64` beside its
            # `Deductions total`): the rows are complete, and the total line
            # compared above belongs to another list
            if not per_page and s and len(vals) >= 2 and any(
                    amount_of(w.get("text", "")) == abs(s)
                    for _txt, ln in texts if _norm_text(_txt) not in row_text
                    and sum(1 for w in _words(ln) if amount_of(w.get("text", "")) is not None) == 1
                    for w in _words(ln)):
                continue
            # Run D, D5: a band whose rows run over several pages, each page
            # closing with its OWN subtotal, is checked page by page — the
            # rows of each page against that page's total lines — never as one
            # flattened sum compared with each page's subtotal. A page that
            # does not add up is still reported; and a "grand total" line,
            # where the document prints one, must equal the rows' whole sum.
            seg = {}
            for p, v in pairs:
                seg.setdefault(p, []).append(v)
            if len(seg) >= 2 and None not in seg:
                bad = []
                for p, vs in sorted(seg.items()):
                    here = printed_on({p})
                    ss = sum(vs, Decimal(0))
                    # RUN T18: a page that prints no total has nothing to disagree with
                    if here and not any(x == abs(ss) for x in here):
                        bad.append((p, ss, here))
                grand = [a for txt, ln in use if _GRAND.search(txt)
                         for a in (amount_of(w.get("text", "")) for w in _words(ln))
                         if a is not None]
                some = any(printed_on({p}) for p in seg)     # else the total is on a page of its own
                if not bad and some and (not grand or any(g == abs(s) for g in grand)):
                    continue
                if bad:
                    for p, ss, here in bad:
                        out.append({"table": t["name"], "column": header,
                                    "rows": len(seg[p]), "row_sum": str(ss),
                                    "printed": [str(x) for x in here], "page": p})
                    continue
                printed = grand if some else printed
            out.append({"table": t["name"], "column": header, "rows": len(vals),
                        "row_sum": str(s), "printed": [str(p) for p in printed]})
    return out


#: Run Q, Q1b — a document stating how many rows it holds. Three printed
#: shapes, each measured on a real statement or report:
#:   "Total Invoices Count 90"   "Number of Checks 8"   "90 INVOICES 237,183.08"
#: The noun is what ties the count to a table: it must be a stem of the
#: table's name or one of its headings (a generic noun - transactions, items -
#: may stand for a template's only table).
_COUNT_NOUNS = r"(invoices?|checks?|cheques?|transactions?|items?|deposits?|withdrawals?|batches?|payments?)"
_COUNT_SHAPES = [
    re.compile(r"\b(?:number|no\.?|count|#)\s+of\s+" + _COUNT_NOUNS + r"\s*:?\s*(\d{1,5})\b", re.I),
    re.compile(r"\btotal\s+" + _COUNT_NOUNS + r"\s+count\s*:?\s*(\d{1,5})\b", re.I),
    re.compile(r"\b" + _COUNT_NOUNS + r"\s+count\s*:?\s*(\d{1,5})\b", re.I),
    # "90 INVOICES 237,183.08": the count opens the line and an amount follows
    re.compile(r"^\s*(\d{1,5})\s+" + _COUNT_NOUNS + r"\b(?=.*\d[\d,]*\.\d{2})", re.I),
]


def _count_on(txt):
    """(noun, count) when this line states a row count, else None."""
    for k, rx in enumerate(_COUNT_SHAPES):
        m = rx.search(txt)
        if m:
            noun, n = (m.group(2), m.group(1)) if k == 3 else (m.group(1), m.group(2))
            return noun.casefold(), int(n)
    return None


def row_count_checks(slots, tables_out, page_lines) -> list:
    """Run Q, Q1b: a printed row count against the rows extracted.

    Reports only - nothing is changed and nothing is "corrected". Several
    lines may state a count (a subtotal per vendor and a report total); ANY
    one equal to the extracted row count settles a table, so a per-section
    count can never accuse a table whose report total agrees. Only a table
    whose candidates exist and none of which agree is reported, with the
    largest printed count (the total, by construction of the shapes above).
    """
    tables = [t for t in (slots.get("tables") or [])]
    if not tables:
        return []
    found = []
    for page in page_lines or []:
        for ln in page or []:
            txt = _line_text(ln)
            got = _count_on(txt)
            if got:
                found.append((got[0], got[1], txt.strip()[:80]))
    if not found:
        return []
    out = []
    for t in tables:
        stems = _head_stems(t.get("name", "")) + [
            s for c in (t.get("columns") or []) for s in _head_stems(c.get("header") or "")]
        # a SPECIFIC noun ("checks") must name this table; only a generic one
        # ("transactions", "items") may stand for a template's single table -
        # "Number of Checks 8" says nothing about a transactions band
        mine = [(noun, n, txt) for noun, n, txt in found
                if any(_word_matches(s, noun) for s in stems)
                or (len(tables) == 1 and noun.rstrip("s") in ("transaction", "item"))]
        if not mine:
            continue
        rows = [r for r in ((tables_out or {}).get(t["name"]) or []) if isinstance(r, dict)]
        if any(n == len(rows) for _noun, n, _txt in mine):
            continue
        noun, n, txt = max(mine, key=lambda x: x[1])
        out.append({"table": t["name"], "rows": len(rows), "printed": n,
                    "noun": noun, "line": txt})
    return out


_GRAND = re.compile(r"\bgrand\s+total\b", re.I)
_LESS = re.compile(r"^\s*less\b", re.I)


def signed_row_amount(row, key) -> Optional[Decimal]:
    """A table row's amount in column `key`, with its sign (Run D, D4):
    parentheses and a trailing or leading minus are negative (the amount
    parser), and a row whose description begins with "Less" is a deduction
    however its amount is printed. None when the cell holds no amount."""
    text = str(row.get(key, "") or "")
    mag = amount_of(text)
    if mag is None:
        return None
    a = parse_amount(_clean(text), ".")
    neg = bool(a.ok and a.value < 0)
    if not neg:
        neg = any(_LESS.match(str(v)) for k, v in row.items()
                  if k != key and not str(k).startswith("_") and isinstance(v, str))
    return -mag if neg else mag


def expected_rows(inventory, slots, page_lines=None, page_numbers=None,
                  field_values=None) -> dict:
    """{table name: candidate rows on its matching pages} — what
    `llm_contract.check_answer` compares an empty table against.

    RUN T6 D: with `field_values` (the answer's field values), a line whose
    every amount is one of them, or that prints no amount, is no candidate
    row (`_open_candidates`)."""
    pages = (inventory or {}).get("pages") or {}
    numbers = list(page_numbers or sorted(pages))
    placed = _placed_numbers(field_values) if field_values is not None else None
    out = {}
    for t in slots.get("tables") or []:
        kind = band_kind(t)
        out[t["name"]] = sum(
            (pages.get(n, {}).get(f"{kind}_rows", 0) if placed is None
             else _open_candidates(pages.get(n, {}), kind, placed))
            for k, n in enumerate(numbers)
            if page_has_band((page_lines or [])[k] if k < len(page_lines or []) else [], t))
    return out
