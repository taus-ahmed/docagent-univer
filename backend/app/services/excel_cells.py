"""Excel cell values, number formats, provenance comments, styles, widths and the review legend.

Moved verbatim from app/api/routes/extract.py (round 13); extract.py re-exports every name.
"""

import app.services.paths  # noqa: F401  (engine on sys.path)
from app.core.confidence import UNVERIFIED
import re
# --imports-end--


#: Excel column widths, in characters. The floor keeps a narrow column
#: readable; the ceiling stops one long note from pushing every other column
#: off the screen.
_MIN_COL_WIDTH = 8


_MAX_COL_WIDTH = 60


# DocAgentSpreadsheet.tsx's DCW — the width every column starts at.
_EDITOR_DEFAULT_COL_PX = 120


def _fit_columns(ws, col_widths=()):
    """Give EVERY written column a width (D14).

    Widths used to be applied before the writer ran, across
    `_find_template_dimensions`, which counts only cells carrying TEXT. Under
    the one rule a value column carries no text, so the extent was routinely
    narrower than the sheet the writer then filled — every column past it got
    no width at all and fell back to Excel's 8.43, truncating extracted values
    and the user's own labels. Which columns that hit depended on where the
    template happened to have headings, so it looked like auto-fit applying on
    some runs and not others.

    Running afterwards means the real extent is known: `ws.max_column` is what
    was actually written. The template's own stored width wins where there is
    one — it is the width the user dragged — and any column without one is
    fitted to its longest cell.
    """
    from openpyxl.utils import get_column_letter

    # A GRID SAVED BY THE OLD EDITOR DECLARES A WIDTH FOR EVERY COLUMN.
    # `colWidths` was initialised to Array(26).fill(120) and persisted verbatim,
    # so "the width the user dragged" was true of all 26 columns of every
    # template ever saved and the fit branch below was unreachable. The editor
    # now persists 0 for a column nobody touched; this handles the grids
    # already in the database, where a uniform array of the editor's own
    # default carries no per-column information and cannot be a choice.
    if col_widths:
        vals = [v for v in col_widths if v]
        if vals and len(set(vals)) == 1 and vals[0] == _EDITOR_DEFAULT_COL_PX:
            col_widths = ()

    for c in range(1, (ws.max_column or 0) + 1):
        stored = None
        if c - 1 < len(col_widths or []):
            try:
                px = float((col_widths or [])[c - 1] or 0)
                stored = round(px / 7) if px > 0 else None
            except (TypeError, ValueError):
                stored = None
        if stored:
            # Honoured as given. The clamp below exists to stop ONE long value
            # from dominating a sheet nobody sized; a width the user dragged is
            # not a guess to be corrected.
            width = stored
        else:
            longest = 0
            for r in range(1, (ws.max_row or 0) + 1):
                v = ws.cell(row=r, column=c).value
                if v is not None:
                    longest = max(longest, len(str(v)))
            width = max(_MIN_COL_WIDTH, min(_MAX_COL_WIDTH, longest + 2))
        ws.column_dimensions[get_column_letter(c)].width = width


def _calculate_layout(sections):
    """
    Dynamic row expansion + push-down planner. Generic for any template.

    sections: list of dicts (template order) with 0-based template rows:
      {section_label, header_row, template_start_row, template_end_row,
       extracted_rows, [total_row], [label_col_letter], [value_col_letter]}

    Side-by-side sections (sharing the same template_start_row) form ONE band and
    share the band's overflow (max over the band's sections). Each band's overflow
    pushes everything below it down.

    A4 (gap rows): every band except the last gets a "gap" of 1 when the template
    has NO blank row between this band's content (data rows + its own totals row)
    and the next band's section header. The gap shifts rows BELOW the band's
    content end (so a totals row directly under the band stays attached to it,
    while the next section header moves down one row).

    Returns layout_plan (same order as input):
      {section_label, header_row_actual, data_start_actual, data_end_actual,
       overflow, gap, content_end_row, template_start_row, template_end_row,
       label_col_letter, value_col_letter}
    """
    if not sections:
        return []
    starts = sorted({int(s["template_start_row"]) for s in sections})
    band = {}
    for start in starts:
        secs = [s for s in sections if int(s["template_start_row"]) == start]
        end = max(int(s["template_end_row"]) for s in secs)
        header = min(int(s.get("header_row", start - 1)) for s in secs)
        tpl_rows = max(1, end - start + 1)
        band_rows = max(int(s.get("extracted_rows", 0)) for s in secs)
        # Content end = last data row OR the band's own totals row directly below it.
        totals = [int(s["total_row"]) for s in secs
                  if s.get("total_row") is not None and int(s["total_row"]) > end]
        content_end = max([end] + totals)
        band[start] = {"end": end, "header": header, "content_end": content_end,
                       "overflow": max(0, band_rows - tpl_rows), "gap": 0}
    # A4 — insert a gap row before the next band's header when the template has
    # no blank row between this band's content end and that header.
    for i, start in enumerate(starts[:-1]):
        next_header = band[starts[i + 1]]["header"]
        if next_header <= band[start]["content_end"] + 1:
            band[start]["gap"] = 1
    # Cumulative shift applied to each band (overflow + gap of all bands above it).
    cum, shift_at = 0, {}
    for start in starts:
        shift_at[start] = cum
        cum += band[start]["overflow"] + band[start]["gap"]
    plan = []
    for s in sections:
        start = int(s["template_start_row"])
        b, above = band[start], shift_at[start]
        er = max(int(s.get("extracted_rows", 0)), 0)
        plan.append({
            "section_label":      s["section_label"],
            "label_col_letter":   s.get("label_col_letter", ""),
            "value_col_letter":   s.get("value_col_letter", ""),
            "header_row_actual":  b["header"] + above,
            "data_start_actual":  start + above,
            "data_end_actual":    start + above + er - 1,
            "overflow":           b["overflow"],
            "gap":                b["gap"],
            "content_end_row":    b["content_end"],
            "template_start_row": start,
            "template_end_row":   b["end"],
        })
    return plan


#: Words that make a cell an IDENTIFIER — something you quote, not something
#: you add up. Matched as whole words so "Paid" does not contain "id".
_ID_LABEL = re.compile(
    r"\b(id|ids|no|nos|num|number|code|ref|reference|nmls|ein|ssn|tin|itin"
    r"|routing|aba|account|acct|licen[cs]e|policy|serial|iban|swift|sort"
    r"|zip|postcode|postal|phone|tel|fax|mobile|mic|file|folio|batch"
    # Run C, C3: a cheque / check / PO / invoice slot named by that word alone
    r"|cheque|check|chq|po|invoice"
    # overnight A3: a NAME or a locality / control / state-ID box holding
    # digits (W-2 Locality Name 481207) is text, never a quantity
    r"|name|locality|control|dept|corp)\b"
    # `#` is not a word character, so `\b#\b` never matched "Check #"
    r"|#"
    # Run T, 8: "P.O." is the PO heading as printed; `\bpo\b` cannot see it
    r"|\bp\.\s?o\.?(?!\w)", re.I)

#: "Last 4", "Last four", "Account Last 4 Digits": exactly four digits, held
#: as text — 0042 must not become 42, and 1234 is a suffix, not a quantity.
_LAST4_LABEL = re.compile(r"\blast\s*(4|four)\b", re.I)


#: Words that make it a QUANTITY, and which WIN. "Account Balance" and
#: "Invoice Total" both contain an identifier word and are both numbers; a rule
#: that turns quantities into text is the mirror-image failure of the one it
#: fixes, and a Qty of 40 must stay a number.
_QTY_LABEL = re.compile(
    r"\b(amount|amt|total|subtotal|balance|qty|quantity|count|price|cost|rate"
    r"|sum|due|paid|payment|charge|fee|tax|discount|credit|debit|value|units"
    r"|hours|days|percent|pct)\b|%"
    # RUN T6 B7: "Number of Checks", "No. of Items", "# of Days" count things
    r"|\b(?:number|no\.?|num)\s+of\b|#\s*of\b",
    re.I)


#: overnight A3 — a MONEY label always shows two decimals, even when the
#: document printed a whole amount (43 shows 43.00). Counts are not money.
_MONEY_LABEL = re.compile(
    r"\b(amount|amt|total|subtotal|balance|price|cost|sum|due|paid|payment"
    r"|charge|fee|tax|taxes|discount|credit|debit|wages|wage|tips|compensation"
    r"|withheld|income|benefits|salary|pay|earnings|deductions|shipping"
    r"|handling|freight|deposit|deposits|withdrawal|withdrawals|interest"
    r"|dividends|proceeds|premium|rent|royalties)\b", re.I)
_COUNT_LABEL = re.compile(
    r"\b(qty|quantity|count|units|hours|hrs|days|percent|pct|rate|year|yr"
    r"|line|item|items|no|number|seq)\b|%", re.I)
_YEAR_LABEL = re.compile(r"\b(year|yr)\b", re.I)


def labels_money(label) -> bool:
    """A label naming an amount of money (A3), never a count or a rate."""
    text = str(label or "")
    if _COUNT_LABEL.search(text) and not re.search(r"\b(price|amount|cost)\b", text, re.I):
        return False
    return bool(_MONEY_LABEL.search(text))


def labels_an_identifier(label) -> bool:
    """Does this cell's own label say its contents are an identifier?

    An NMLS ID of 222222 was exported as 222222.0: six digits, no leading
    zero, so the digit-shape rule below let it through as a quantity. No
    digit-shape rule can fix that on its own — 222222 is a perfectly ordinary
    number — but the column it sits in is headed "NMLS ID", and that settles
    it. The label is evidence the value does not carry.

    Quantity words WIN over identifier words, because the overlap is real and
    always resolves the same way: "Account Balance" and "Invoice Total" are
    money, "Account No" and "Invoice Number" are not.
    """
    text = str(label or "")
    if not text.strip():
        return False
    if _QTY_LABEL.search(text):
        return False
    return bool(_ID_LABEL.search(text))


def coerce_cell_value(value, label="", decimal_hint=None):
    """The value as it will actually appear in the spreadsheet cell.

    Money and numbers are written as NUMBERS: the currency symbol, thousands
    separators and accounting parentheses are notation, not content, so
    "$1,365,503" and "1,365,503" are the same cell. Anything that does not
    parse stays the string it was. Returns None for an empty value (write
    nothing).

    Public because the accuracy harness compares run-to-run stability with it.
    Two runs that differ only in how the model spelled a number produce an
    identical spreadsheet, and reporting that as an unstable field measures the
    model's formatting rather than its extraction.
    """
    if value is None or str(value).strip() == "":
        return None
    txt = str(value).strip()

    # IDENTIFIERS ARE NOT QUANTITIES. A bare run of digits with a leading zero,
    # or one longer than any realistic amount written without separators, is an
    # identifier — a routing number, an account number, a ZIP. Writing it as a
    # number silently CORRUPTS it: "021000021" becomes 21000021 and the leading
    # zero is gone, so the cheque exports a routing number that is not the
    # bank's. A quantity, by contrast, arrives with money notation on it (a
    # currency symbol, thousands separators, a decimal point, accounting
    # parentheses) or is short enough to be a count.
    # THE CELL'S OWN LABEL FIRST. A digit run in a cell headed "NMLS ID",
    # "Account No" or "Routing" is an identifier however short it is, and no
    # rule about digit shape can know that.
    if re.fullmatch(r"\d+", txt) and (labels_an_identifier(label)
                                      or _LAST4_LABEL.search(str(label or ""))):
        return txt
    # Then the shape of the digits themselves, for a cell whose label says
    # nothing: a leading zero, or longer than any amount written without
    # separators. A lone "0" is the number zero, not a leading zero (C3:
    # zero is a value).
    if re.fullmatch(r"\d+", txt) and ((txt[0] == "0" and len(txt) > 1)
                                      or len(txt) >= 9):
        return txt

    # ONE PARSER (engine/amounts.py), in any locale. It used to strip every
    # comma and call float(): "1.234,56" became 1.23456 — a wrong number in
    # the client's file, silently. An amount whose notation is AMBIGUOUS
    # ("1,234" with nothing on the document to say which style it uses) stays
    # the text it was: a number cell must never hold a guess.
    from amounts import parse_amount
    a = parse_amount(txt, decimal_hint)
    if a.ok and not a.percent:
        n = excel_number(a.value)
        return txt if n is None else n
    if a.ok and a.percent:
        # Run E, E2 (C3): a percentage is a number too — "12.5%" is 0.125,
        # and `cell_format` gives it a percent format so it still reads 12.5%.
        n = excel_number(a.value / 100)
        return txt if n is None else n
    return txt


#: Excel holds a number as an IEEE double and shows at most 15 significant
#: digits; anything longer is silently rounded when the file is opened.
EXCEL_MAX_DIGITS = 15
PRECISION_NOTE = ("Kept as text: this number has more than "
                  f"{EXCEL_MAX_DIGITS} significant digits, and Excel would "
                  "round it if it were stored as a number.")


def excel_number(value):
    """A Decimal as the number Excel will hold, or None when it cannot hold it.

    Up to 15 significant digits a double round-trips to exactly the decimal
    that was printed, so the float IS the exact value as far as Excel is
    concerned. Beyond that `float()` rounds — 123456789012345.67 became
    123456789012345.7 — so the caller writes the printed text instead and
    flags it (`precision_flag`). Never a rounded number.
    """
    from decimal import Decimal, InvalidOperation
    try:
        d = value if isinstance(value, Decimal) else Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None
    if not d.is_finite():
        return None
    digits = d.normalize().as_tuple().digits
    if len(digits) > EXCEL_MAX_DIGITS:
        return None
    return float(d)


def exceeds_excel_precision(value, decimal_hint=None) -> bool:
    """True when `value` reads as a number Excel cannot hold exactly."""
    if value is None:
        return False
    txt = str(value).strip()
    if not txt or re.fullmatch(r"\d+", txt) and (txt[0] == "0" or len(txt) >= 9):
        return False                       # an identifier, text anyway
    from amounts import parse_amount
    a = parse_amount(txt, decimal_hint)
    return bool(a.ok and not a.percent and excel_number(a.value) is None)


def precision_flag(cell, value, decimal_hint=None):
    """Flag a cell whose number was kept as text for precision: a comment
    saying so, kept ahead of any comment a writer adds later."""
    if not exceeds_excel_precision(value, decimal_hint):
        return False
    from openpyxl.comments import Comment
    text = PRECISION_NOTE + (f"\n\n{cell.comment.text}" if cell.comment else "")
    w, h = provenance_note_size(text)
    cell.comment = Comment(text, "DocAgent", width=w, height=h)
    return True


# ── Run G, G6: real Excel dates ──────────────────────────────────────────────
#: The display format of every date cell the export writes.
DATE_FORMAT = "mm/dd/yyyy"
DATE_AMBIGUOUS_NOTE = ("Kept as text: this date can be read day-first or "
                       "month-first, and nothing on the document says which.")
DATE_TWO_DIGIT_NOTE = ("Kept as text: the year is printed with two digits, so "
                       "the document does not say which century it is.")
_DATE_IN_QUOTE = re.compile(r"(?<![\d/.\-])\d{1,2}[/.\-]\d{1,2}[/.\-]\d{4}(?![\d/.\-])")
_ORDER_MEMO: list = [None, None]


def date_order_of(ed):
    """"DMY", "MDY" or None: the day/month order THIS record fixes — its
    locale, else every unambiguous numeric date it holds (its values and the
    page lines they were quoted from) agreeing on one order (a day above 12
    settles it). engine/dates.py::document_order; memoised per record."""
    if _ORDER_MEMO[0] is ed and ed is not None:
        return _ORDER_MEMO[1]
    from dates import document_order
    texts = []
    if isinstance(ed, dict):
        texts += [str(v) for v in (ed.get("extracted_fields") or {}).values()]
        for p in (ed.get("field_provenance") or {}).values():
            if isinstance(p, dict) and p.get("source"):
                texts += _DATE_IN_QUOTE.findall(str(p["source"]))
        for k, rows in ed.items():
            if isinstance(k, str) and k.endswith("_rows") and isinstance(rows, list):
                for r in rows:
                    if not isinstance(r, dict):
                        continue
                    texts += [str(v) for c, v in r.items() if not str(c).startswith("_")]
                    texts += _DATE_IN_QUOTE.findall(str(r.get("_source") or ""))
    order, _how = document_order(texts, ed.get("locale") if isinstance(ed, dict) else None)
    _ORDER_MEMO[0], _ORDER_MEMO[1] = ed, order
    return order


def excel_date(value, label="", order=None):
    """(date or None, note or None) for one value of a DATE slot.

    A value becomes a real date only when it is a whole date by itself and its
    meaning is fixed: an ISO or month-name date, a numeric date whose day is
    above 12, or one whose order the record fixes (`order`). Day-first or
    month-first with nothing to say which, or a two-digit year, stays the
    printed text with a note saying why. A date inside a sentence, a range
    ("09/01/2026 to 09/30/2026") or anything not shaped like one date is not
    a date value and is left alone (no note). A slot whose label does not say
    date is never touched."""
    from format_rules import slot_type
    from dates import looks_like_a_date, parse_date
    if slot_type(label) != "date":
        return None, None
    txt = str(value or "").strip()
    if not txt or not looks_like_a_date(txt):
        return None, None
    d = parse_date(txt, order)
    if d.ambiguous:
        return None, DATE_AMBIGUOUS_NOTE
    if not d.ok:
        return None, None
    if d.two_digit_year:
        return None, DATE_TWO_DIGIT_NOTE
    return d.value, None


def date_note(cell, note):
    """Put a date's kept-as-text note on a cell, ahead of any comment."""
    if not note:
        return
    from openpyxl.comments import Comment
    text = note + (f"\n\n{cell.comment.text}" if cell.comment else "")
    w, h = provenance_note_size(text)
    cell.comment = Comment(text, "DocAgent", width=w, height=h)


def put_date(cell, value, label, ed):
    """Write `value` as a real date when `excel_date` allows it; True if the
    cell was written (as a date, or as text with its note)."""
    d, note = excel_date(value, label, date_order_of(ed))
    if d is not None:
        cell.value = d
        cell.number_format = DATE_FORMAT
        return True
    if note:
        cell.value = value if isinstance(value, str) else str(value)
        date_note(cell, note)
        return True
    return False


def put_extracted(cell, value, label="", ed=None, numeric=True):
    """Write one extracted value the way every writer does (Review-3 F3).

    The legacy writers each had their own number guess — strip `$` and `,`
    and call float() — so "1.234,56" or an ambiguous "1,234" became a number
    nobody had printed. Now the shared parser decides, through
    `coerce_cell_value`: an ambiguous or unparseable amount and an identifier
    stay the text they were, a number past 15 significant digits stays text and
    is flagged, and a number keeps its printed notation as a number format.
    `numeric=False` keeps a writer's own "text unless it is an amount" rule.
    Returns the number written, or None when the cell holds text.
    """
    if value is None or str(value).strip() == "":
        cell.value = ""
        return None
    if numeric and put_date(cell, value, label, ed):
        return None
    hint = money_hint(label, document_hint_of(ed), us_money_document(ed), value)
    out = coerce_cell_value(value, label, hint) if numeric else None
    if isinstance(out, float):
        cell.value = out
        fmt = cell_format(value, label, hint)
        if fmt:
            cell.number_format = fmt
        return out
    cell.value = value if isinstance(value, str) else str(value)
    if numeric:
        precision_flag(cell, value, hint)
    return None


def document_hint_of(ed):
    """The decimal separator a stored result's own numbers agree on, or None."""
    from amounts import document_hint
    if not isinstance(ed, dict):
        return None
    texts = list((ed.get("extracted_fields") or {}).values())
    for k, rows in ed.items():
        if k.endswith("_rows") and isinstance(rows, list):
            texts += [v for r in rows if isinstance(r, dict)
                      for c, v in r.items() if not str(c).startswith("_")]
    return document_hint(texts, ed.get("locale"))


#: Run E, E14: a slot whose label says it holds MONEY
MONEY_LABEL = re.compile(
    r"\b(?:compensation|wages|tax|taxes|amount|total|income|interest|dividends?"
    r"|rents?|royalt(?:y|ies))\b|\bbox\s*\d+", re.I)
_US_FORM = re.compile(r"1099|1098|\bw-?2\b|form_w2|\birs\b", re.I)


def us_money_document(ed) -> bool:
    """Run E, E14: does this result come from a document that writes money the
    US way — a US IRS form, an extracted amount written with `$`, or other
    extracted amounts using a decimal point? Only the document type and the
    values themselves count, not the quotes: the stricter reading, so an
    amount nothing else on the record settles stays the text it was."""
    from amounts import document_hint
    if not isinstance(ed, dict):
        return False
    if _US_FORM.search(str(ed.get("document_type") or "")):
        return True
    texts = [str(v) for v in (ed.get("extracted_fields") or {}).values()]
    for k, rows in ed.items():
        if k.endswith("_rows") and isinstance(rows, list):
            texts += [str(v) for r in rows if isinstance(r, dict) for v in r.values()]
    if any("$" in t for t in texts):
        return True
    return document_hint(texts) == "."


#: Run Q, Q10: a value WRITTEN as money - a currency sign, accounting
#: parentheses, or comma groups of exactly three digits ("$2,750",
#: "( 4,125)", "12,000"). On a US-money document that notation is US.
_MONEY_NOTATION = re.compile(
    r"^\(?\s*-?\s*[$]\s*-?\s*\d"                                  # $2,750
    r"|^\(\s*[$]?\s*\d{1,3}(?:,\d{3})*(?:\.\d{1,2})?\s*\)$"        # (1,300)
    r"|^-?\s*\d{1,3}(?:,\d{3})+(?:\.\d{1,2})?$")                  # 12,000


def money_hint(label, hint, us_money, value=None) -> str | None:
    """The decimal hint for one cell: the document's own when it has one; for
    a MONEY-labelled cell of a US-money document, "." — so `15,250` in Box 1
    is fifteen thousand two hundred and fifty, never a European 15.25.

    Run Q, Q10: also for a cell whose VALUE is written as money on a US-money
    document, whatever its label says (a balance sheet's "Cash  $2,750",
    "Treasury stock  ( 4,125)") - unless the label names an identifier."""
    if hint:
        return hint
    if us_money and MONEY_LABEL.search(str(label or "")):
        return "."
    if us_money and value is not None and not labels_an_identifier(label) \
            and _MONEY_NOTATION.search(str(value).strip()):
        return "."
    return None


def keep_precision_note(cell, text):
    """`text` with the cell's precision (or date kept-as-text) note in front,
    when it carries one."""
    if cell.comment:
        for note in (PRECISION_NOTE, DATE_AMBIGUOUS_NOTE, DATE_TWO_DIGIT_NOTE):
            if cell.comment.text.startswith(note):
                return f"{note}\n\n{text}"
    return text


#: Excel number formats, by the notation the document actually used. Money
#: written in accounting parentheses keeps them; money written with a minus
#: sign keeps that.
_FMT_PLAIN = "#,##0"


def cell_format(value, label="", decimal_hint=None):
    """The Excel number format that reproduces how the document wrote it.

    `coerce_cell_value` deliberately writes money as a NUMBER, so the cell
    sums, sorts and charts. That is right, and it is also why the exported
    sheet lost the currency symbol and the trailing cents: "$7,750.00" became
    7750 on screen. A number format restores the notation without giving up
    the number — the cell still holds 7750.0, and still reads "$7,750.00".

    Deriving the format from the SOURCE STRING rather than from a setting is
    what keeps a multi-currency document honest: the symbol in the cell is the
    symbol that was printed on that line, not one chosen globally.

    Returns None when the value is not a number, or is an identifier held as
    text — a routing number has no format and must not acquire one.
    """
    if value is None:
        return None
    txt = str(value).strip()
    if not txt or coerce_cell_value(txt, label, decimal_hint) is None:
        return None
    if isinstance(coerce_cell_value(txt, label, decimal_hint), str):
        return None                       # identifier or free text

    from amounts import parse_amount
    a = parse_amount(txt, decimal_hint)
    if a.percent:
        # E2: exactly as many decimals as printed, as a percent
        return f"0.{'0' * a.decimals}%" if a.decimals else "0%"
    sym = next((c for c in "$£€₹¥" if c in txt), "")
    accounting = bool(re.match(r"\(", re.sub(r"^[A-Z]{3}\s*", "", txt.replace(sym, "").strip())))
    frac = a.decimals
    # I6 — exactly as many decimals as the document printed. This used to floor
    # every count of 2 or more at 2, so a rate printed `$0.04116` displayed
    # `$0.04` and four others displayed `$0.00`: the cell held the full number,
    # but CSV, copy-as-values, print and anyone reading the sheet got the
    # rounded one, and nothing flagged it. Never fewer digits than the source,
    # and never more.
    if _YEAR_LABEL.search(str(label or "")) and not frac and not sym \
            and re.fullmatch(r"(1[89]|2[0-9])\d\d", txt):
        return "0"                        # A3: a year has no thousands separator
    code = printed_code(txt, a)
    if labels_money(label) or sym or code:
        frac = max(frac, 2)               # A3: money always shows its cents
    # RUN T16: a whole number printed without separators is shown without
    # them - a year, a box code, a meter reading is never "2,024"
    plain = not frac and bool(re.fullmatch(r"[-(]?\d{4,}[-)]?", txt))
    base = f"#,##0.{'0' * frac}" if frac else "0" if plain else _FMT_PLAIN
    if code:
        base = f'"{code} "{base}' if txt.lstrip("(- ").upper().startswith(code) else f'{base}" {code}"'
    elif sym:
        base = f'"{sym}"{base}'
    if accounting:
        return f"{base}_);({base})"
    if trailing_minus(txt):
        # Run T, 7: a TRAILING minus is shown trailing, as printed. The cell
        # still holds the negative number (sums work); the second section of
        # the format draws a negative as "26.08-", never "-26.08".
        return f"{base};{base}-"
    return base


def printed_code(text, amount=None):
    """RUN T16: the currency CODE printed with an amount ("AED 1,204.00",
    "12.50 EUR"), or "" - the code is notation, kept in the number format."""
    m = re.fullmatch(r"[(\-\s]*([A-Z]{3})\b.*|.*\d\W*\s?([A-Z]{3})\W*", str(text or "").strip())
    if not m:
        return ""
    from amounts import ISO_4217
    c = m.group(1) or m.group(2)
    return c if c in ISO_4217 else ""


def trailing_minus(text) -> bool:
    """Is this a number printed with its minus AFTER it ("26.08-",
    "$1,204.00 -")?"""
    t = str(text or "").strip()
    return bool(re.fullmatch(r"[^\d\-]{0,3}\d[\d,.\s]*\s?-", t))


def zero_padded(text) -> bool:
    """A digit run that starts with 0 and is longer than one digit: an
    identifier by shape ("0025")."""
    return bool(re.fullmatch(r"0\d+", str(text or "").strip()))


def column_keeps_text(values) -> bool:
    """Run T, 8: a column whose digit runs include a zero-padded one ("0025"
    beside "2937") is a column of identifiers, so EVERY digit run in it stays
    text - otherwise one column holds the text "0025" and the number 2937,
    and its sorting and its alignment both lie."""
    return any(zero_padded(v) for v in values)


#: Excel's own limit on the text of a cell comment.
_EXCEL_COMMENT_MAX = 32767


def provenance_note(source, page, filename, grounded=True, confidence=""):
    """The comment on an extracted value: the words it was read from, and where.

    The quote is shown as a quote only when it was verified against the
    document. Otherwise the comment says so first, because a hover reading like
    a verbatim quote is exactly the claim this must not make for a span that
    was never found.

    That is a statement about the QUOTE, not a confidence score. Confidence
    levels, flag reasons and review state stay in the app (test_confidence.py
    TestExportCarriesNoConfidence) — the file says where a value came from, not
    how sure the engine was.
    """
    quote = " ".join(str(source or "").split())
    where = f"{filename}, page {page}" if page else filename
    lines = []
    if confidence == UNVERIFIED:
        lines.append("Not checked: this document has no text layer, so the "
                     "quoted words could not be verified.")
    elif confidence == "arithmetic":
        lines.append("Checked by arithmetic: machine-read, and confirmed by an "
                     "exact sum printed on the same document.")
    elif confidence == "derived":
        lines.append("Derived: not printed on the page. Computed as the sum of "
                     "the rows it totals, and the arithmetic checks.")
    elif grounded is False:
        lines.append("Not verified: these words were not found in the document.")
    if quote:
        lines.append(f"“{quote}”")
    else:
        lines.append("No source words were quoted for this value.")
    lines.append(where)
    return "\n".join(lines)[:_EXCEL_COMMENT_MAX]


def provenance_edited_note(original, page, filename):
    """The comment on a value a person typed in place of the extracted one.

    It opens by saying what the value IS (typed, not read), then names what the
    document gave before, labelled as the replaced value, never as this cell's
    source.
    """
    where = f"{filename}, page {page}" if page else filename
    lines = ["Edited in DocAgent: typed by a person, not read from the document."]
    before = " ".join(str(original or "").split())
    lines.append(f"Replaced the extracted value “{before}” ({where})."
                 if before else f"No value had been extracted here ({where}).")
    return "\n".join(lines)[:_EXCEL_COMMENT_MAX]


def provenance_note_size(text):
    """(width, height) in points for a comment box that shows `text` whole.

    Excel draws a comment at a fixed box size and clips what does not fit, so
    the box is sized to the text. Presentation constants only: roughly 6pt per
    character of the default 9pt comment font, 13pt per line, a 360pt cap on
    width so a long quote wraps rather than running off the screen.
    """
    width = 360
    per_line = width // 6
    lines = sum(max(1, -(-len(ln) // per_line)) for ln in text.splitlines())
    return width, 13 * lines + 12


def _apply_template_merges(ws, merges, addr, band_rows, openpyxl_mod):
    """Re-create the template's merges at their shifted addresses.

    A merge is a RANGE, so it can only be re-created where the range still
    means the same thing. A merge crossing a band whose rows moved is SKIPPED:
    the writer expands a band to the document's row count, so the cells the
    range used to cover are not the cells it would cover now, and a merge
    landing on the wrong rows would hide real values behind a heading.
    """
    for key, span in (merges or {}).items():
        try:
            tr, tc = map(int, str(key).split(","))
            rows = max(1, int((span or {}).get("rows") or 1))
            cols = max(1, int((span or {}).get("cols") or 1))
        except (ValueError, AttributeError, TypeError):
            continue
        if rows == 1 and cols == 1:
            continue
        if any(r in band_rows for r in range(tr, tr + rows)):
            continue
        start, end = addr(tr, tc), addr(tr + rows - 1, tc + cols - 1)
        if not start or not end:
            continue
        try:
            ws.merge_cells(start_row=start[0], start_column=start[1],
                           end_row=end[0], end_column=end[1])
        except Exception:
            continue


def _review_status_unknown(value):
    """The status of a value the export computed itself (a template formula
    evaluated by the legacy form writer): no level, so it owes a look."""
    from app.core import review as _review
    return _review.value_status(value, None)


def _add_charts_sheet(wb, doc_results):
    """A "Charts" sheet with native Excel charts when the job asked for
    graphs (Part A5): per currency, spend by category and by month, from the
    same aggregation the app shows (engine/charts.py), with the banner of how
    many values still need review. Never one chart over two currencies."""
    eds = [d.get_extracted_data() for d in doc_results]
    eds = [e for e in eds if isinstance(e, dict)]
    if not any("graphs" in (e.get("options_requested") or []) for e in eds):
        return
    from openpyxl.chart import BarChart, LineChart, Reference
    from charts import aggregate
    from app.core import review as _review
    agg = aggregate(eds)
    open_ = _review.summarise([v for e in eds for v in _review.export_values(e)])["needs_review"]
    ws = wb.create_sheet("Charts")
    ws.append([f"Includes {open_} value(s) that still need review." if open_
               else "Every charted value has been checked or needed no review."])
    if agg.get("message"):
        ws.append([agg["message"]])
    row = ws.max_row + 2
    for cur, g in sorted(agg["currencies"].items()):
        for title, series, kind in (("Spend by category", g["by_category"], BarChart),
                                    ("Spend by month", g["by_month"], LineChart)):
            if len(series) < 1:
                continue
            ws.cell(row=row, column=1, value=f"{title} ({cur})")
            ws.cell(row=row + 1, column=1, value="Label")
            ws.cell(row=row + 1, column=2, value=f"Amount ({cur})")
            for k, (label, amount) in enumerate(series, start=row + 2):
                ws.cell(row=k, column=1, value=label)
                n = excel_number(amount)
                c = ws.cell(row=k, column=2, value=str(amount) if n is None else n)
                if n is None:
                    precision_flag(c, str(amount))
            last = row + 1 + len(series)
            ch = kind()
            ch.title = f"{title} ({cur})"
            ch.add_data(Reference(ws, min_col=2, min_row=row + 1, max_row=last), titles_from_data=True)
            ch.set_categories(Reference(ws, min_col=1, min_row=row + 2, max_row=last))
            ch.height, ch.width = 7, 14
            ws.add_chart(ch, f"D{row}")
            row = max(last, row + 15) + 2


def _add_anomalies_sheet(wb, doc_results, demo=False):
    """An "Anomalies" sheet when the option ran (Part A3): rule, severity,
    rows, numbers and the sentence, per document. Informational: no value's
    mark changes because of an anomaly."""
    rows = []
    for d in doc_results:
        ed = d.get_extracted_data()
        for a in (ed.get("anomalies") if isinstance(ed, dict) else None) or []:
            if isinstance(a, dict):
                rows.append(["" if demo else (getattr(d, "filename", "") or ""),
                             a.get("severity", ""), a.get("rule", ""), a.get("message", ""),
                             ", ".join(a.get("rows") or []),
                             "; ".join(f"{k}={v}" for k, v in (a.get("numbers") or {}).items())])
    if not rows:
        return
    ws = wb.create_sheet("Anomalies")
    ws.append(["Document", "Severity", "Rule", "What", "Rows", "Numbers"])
    for r in rows:
        ws.append(r)
    for col, w in zip("ABCDEF", (28, 10, 22, 70, 30, 40)):
        ws.column_dimensions[col].width = w


def _add_categories_sheet(wb, doc_results, demo=False):
    """A "Categories" sheet when the categorization option ran (Part A2):
    one row per categorized table row, the category cell marked exactly as
    any other value (a model guess or "Uncategorized" is filled and
    explained). Categories are never written into the results sheet's own
    cells: the document did not print them."""
    from app.core import review as _review
    from app.core.export_marks import SheetMarks
    rows = []
    for d in doc_results:
        ed = d.get_extracted_data()
        if isinstance(ed, dict):
            name = "" if demo else (getattr(d, "filename", "") or "")
            rows += [(name, v) for v in _review.category_values(ed, _review.document_reviewed(ed))]
    if not rows:
        return
    ws = wb.create_sheet("Categories")
    ws.append(["Document", "Table", "Row", "Category", "How it was assigned"])
    sm = SheetMarks(ws)
    for name, v in rows:
        ws.append([name, v["table"], v["row"] + 1, v["value"], v["source"]])
        sm.mark(ws.cell(row=ws.max_row, column=4), v)
    sm.finish()
    for col, w in zip("ABCDE", (28, 14, 6, 22, 48)):
        ws.column_dimensions[col].width = w


def _add_review_legend(wb, doc_results, demo=False):
    """A "Legend" sheet: how many values need review, what each mark means,
    and one line per document. Added to every export, whichever writer drew
    the results sheet, so even a sheet with no per-cell marks (a legacy job,
    the image fallback) says how much of it is unchecked."""
    from openpyxl.styles import Font, PatternFill
    from app.core import review as _review
    _add_categories_sheet(wb, doc_results, demo=demo)
    _add_anomalies_sheet(wb, doc_results, demo=demo)
    _add_charts_sheet(wb, doc_results)
    lg = wb.create_sheet("Legend")
    per_doc, total = [], {"values": 0, "needs_review": 0, "low": 0,
                          "unverified": 0, "empty_flagged": 0,
                          "accepted_after_low": 0}
    attention_docs, attention_open = 0, 0
    for d in doc_results:
        ed = d.get_extracted_data()
        s = _review.summarise(_review.export_values(ed if isinstance(ed, dict) else {}))
        failed = not isinstance(ed, dict) or not ed
        opened = _review.attention_open(ed if isinstance(ed, dict) else {})
        s["attention"] = len(opened)
        attention_open += len(opened)
        attention_docs += 1 if opened else 0
        per_doc.append((d, s, failed))
        for k in total:
            total[k] += s[k]
    # RUN T18: a layout sheet (Organized, As Printed) counts what IT shows; a
    # value of Download Excel no cell of it holds is said once, below
    shown = getattr(wb, "_organized_marks", None)
    if shown is not None:
        for d, s, _f in per_doc:
            m = shown.get(id(d))
            if m is None:
                continue
            gone = s["needs_review"] - m["marked"]
            hidden = {"low": 0, "unverified": 0, "empty_flagged": 0}
            for v in m["unplaced"] + m.get("agreed", []):
                if v["status"] in hidden:
                    hidden[v["status"]] += 1
            s["_all"] = s["needs_review"]
            for k, x in (("needs_review", gone), *hidden.items()):
                x = min(x, s[k])
                s[k] -= x
                total[k] -= x
    n = total["needs_review"]
    # Run A, A5: a document whose extraction is known to be incomplete is a
    # DRAFT, said on the first line of this sheet (never in the data area),
    # and counted in the headline: "Nothing needs review" is never written
    # while a completeness reason is open.
    top = 1
    # RUN T22 D6: a layout download (Organized, As Printed; `shown` set) is
    # geometry only - it carries no DRAFT banner and no model name; the open
    # completeness reasons are still counted in the headline below
    if attention_open and shown is None:
        lg["A1"] = (f"DRAFT — {attention_docs} document"
                    f"{'' if attention_docs == 1 else 's'} NEED ATTENTION: "
                    f"{attention_open} completeness reason"
                    f"{'' if attention_open == 1 else 's'} open (a table, section, "
                    f"amount or page the extraction is missing). Settle each in "
                    f"review before relying on this file.")
        lg["A1"].font = Font(bold=True, size=13, color="FFC00000")
        top = 2
    # RUN T6 C: an organized sheet's own layout findings (glued figures, a
    # character that cannot be read) are counted, so a file with such cells
    # never says "Nothing needs review"
    org = getattr(wb, "_organized_marks", None)
    layout_open = sum(m.get("layout", 0) for m in (org or {}).values())
    head = (f"{n} value{'' if n == 1 else 's'} need{'s' if n == 1 else ''} review"
            if n else ("No value needs review" if attention_open or layout_open or any(
                m["unplaced"] for m in (org or {}).values())
                       else "Nothing needs review"))
    if layout_open:
        head += (f" · {layout_open} cell{'' if layout_open == 1 else 's'} of the layout "
                 f"need{'s' if layout_open == 1 else ''} a look (marked, see Layout check)")
    if attention_open:
        head += (f" · {attention_open} completeness reason"
                 f"{'' if attention_open == 1 else 's'} open")
    # RUN T20 Phase 6: printed text the file does not hold (excel_completeness)
    # is said here; an unread page is never under "No value needs review"
    from app.services.excel_completeness import legend_words
    told = legend_words(wb)
    if told:
        unread = bool((getattr(wb, "_completeness", None) or {}).get("pages"))
        opener = next((o for o in ("No value needs review", "Nothing needs review")
                       if head.startswith(o)), None)
        if opener is None:                       # "N values need review ..."
            head += " · " + told
        elif unread:
            head = told + head[len(opener):]
        else:
            head = "No value needs review" + head[len(opener):] + " · " + told
    lg.cell(row=top, column=1, value=head).font = Font(bold=True, size=13)
    lg.cell(row=top + 1, column=1,
            value=(f"{total['low']} low · {total['unverified']} unverified · "
                   f"{total['empty_flagged']} empty and flagged · "
                   f"{total['values']} values in all"))
    # Run Q, Q13: "Nothing needs review" never hides values a person accepted
    # after the machine flagged them Low - said here, per document below, and
    # each such cell keeps its original reasons in its comment
    if total["accepted_after_low"]:
        n_acc = total["accepted_after_low"]
        lg.cell(row=top + 1, column=3,
                value=(f"{n_acc} value{'' if n_acc == 1 else 's'} accepted after "
                       f"being flagged Low (pale green; the original reasons are "
                       f"in each cell's comment)")).font = Font(bold=True,
                                                                color="FF9C5700")
    # Overnight M2: which model produced these values, as the API named it
    models = sorted({str(getattr(d, "model_used", "") or "").strip()
                     for d, _s, _f in per_doc} - {""})
    if models and shown is None:
        lg.cell(row=top + 2, column=1,
                value="Extracted by: " + ", ".join(models))
    lg.cell(row=top + 3, column=1, value="Mark").font = Font(bold=True)
    lg.cell(row=top + 3, column=2, value="Meaning").font = Font(bold=True)
    r = top + 4
    for name, fill, meaning in _review.LEGEND:
        lg.cell(row=r, column=1, value=name)
        if fill:
            lg.cell(row=r, column=1).fill = PatternFill(fill_type="solid", fgColor=fill)
        lg.cell(row=r, column=2, value=meaning)
        r += 1
    lg.cell(row=r, column=2, value="Each marked cell carries a comment naming its "
                                   "status and the reasons.")
    r += 2
    for col, head in enumerate(("Document", "Values", "Need review", "Low",
                                "Unverified", "Empty, flagged",
                                "Needs attention", "Accepted after Low"), 1):
        lg.cell(row=r, column=col, value=head).font = Font(bold=True)
    for i, (d, s, failed) in enumerate(per_doc, 1):
        r += 1
        name = (f"document {i}" if demo else (d.filename or f"document {i}"))
        ed_i = d.get_extracted_data()
        if failed or (isinstance(ed_i, dict) and ed_i.get("document_state") == "FAILED"):
            name += " — FAILED, no values extracted"
            # Run R, R4: and why, from the engine's own attempts
            why = str((ed_i or {}).get("failure_reason") or "").strip() \
                if isinstance(ed_i, dict) else ""
            if why:
                name += f" ({why})"
        for col, v in enumerate((name, s["values"], s["needs_review"], s["low"],
                                 s["unverified"], s["empty_flagged"],
                                 s["attention"], s["accepted_after_low"]), 1):
            lg.cell(row=r, column=col, value=v)
    # Run R, R2/R3: what each document prints that this file does not hold,
    # and every completeness reason still open, in words - the counts above
    # say how many, never which
    # RUN T16: what the template asked for and what it got, per document
    asked = [(f"document {i}" if demo else (d.filename or f"document {i}"), c["text"])
             for i, (d, _s, _f) in enumerate(per_doc, 1)
             for c in [(d.get_extracted_data() or {}).get("completeness")
                       if isinstance(d.get_extracted_data(), dict) else None]
             if isinstance(c, dict) and c.get("text")]
    if asked:
        r += 2
        lg.cell(row=r, column=1, value="What the template asked for").font = Font(bold=True)
        for name, text in asked:
            r += 1
            lg.cell(row=r, column=1, value=name)
            lg.cell(row=r, column=2, value=text)
    missing = []
    for i, (d, _s, _f) in enumerate(per_doc, 1):
        ed = d.get_extracted_data()
        if not isinstance(ed, dict):
            continue
        name = f"document {i}" if demo else (d.filename or f"document {i}")
        says = list(ed.get("not_captured") or [])
        for a in _review.attention_open(ed):
            t = a.get("text") if isinstance(a, dict) else str(a)
            if t and t not in says:
                says.append(t)
        missing += [(name, t) for t in says]
    # Run S, 3g (job 130): a blank form finishes with no values by design;
    # the Legend says so, by document, so an empty sheet is not read as a
    # failed extraction
    blank = []
    for i, (d, _s, _f) in enumerate(per_doc, 1):
        ed = d.get_extracted_data()
        if isinstance(ed, dict) and ed.get("blank_form") and ed.get("blank_form_note"):
            blank.append((f"document {i}" if demo else (d.filename or f"document {i}"),
                          str(ed["blank_form_note"])))
    if blank:
        r += 2
        lg.cell(row=r, column=1, value="Blank forms").font = Font(bold=True)
        for name, t in blank:
            r += 1
            lg.cell(row=r, column=1, value=name)
            lg.cell(row=r, column=2, value=t)
    if org is not None:
        # RUN T6 C: every value counted above is a marked cell of this sheet,
        # or named here; the counts must agree or the export fails
        unplaced = []
        for i, (d, s_, _f) in enumerate(per_doc, 1):
            m = org.get(id(d))
            if m is None:
                continue
            if m["counted"] != s_.get("_all", s_["needs_review"]) or \
                    m["marked"] + len(m["unplaced"]) + len(m.get("agreed", [])) != m["counted"]:
                raise RuntimeError(
                    f"organized export: the Legend counts {m['counted']} value(s) "
                    f"needing review but {m['marked']} cell(s) are marked and "
                    f"{len(m['unplaced'])} named")
            name = f"document {i}" if demo else (d.filename or f"document {i}")
            unplaced += [(name, v) for v in m["unplaced"]]
        if unplaced:
            r += 2
            k = len(unplaced)
            lg.cell(row=r, column=1, value=(
                f"{k} more value{'' if k == 1 else 's'} of Download Excel need{'s' if k == 1 else ''} review there; "
                f"no cell of this sheet shows {'it' if k == 1 else 'them'}.")).font = Font(bold=True)
    if missing:
        r += 2
        lg.cell(row=r, column=1,
                value="Printed in the document but not in this file").font = Font(bold=True)
        for name, t in missing:
            r += 1
            lg.cell(row=r, column=1, value=name)
            lg.cell(row=r, column=2, value=t)
    # Run G, G4: rows a person ADDED are written into their band like any
    # other row (marked edited there); this list says which they are, with
    # the values exactly as typed, who and when — the file must not pass a
    # hand-entered row off as one the extraction found.
    added = []
    for i, (d, _s, _f) in enumerate(per_doc, 1):
        ed = d.get_extracted_data()
        for e in ((ed or {}).get("edit_log") or []) if isinstance(ed, dict) else []:
            if isinstance(e, dict) and e.get("kind") == "add_row":
                added.append((f"document {i}" if demo else (d.filename or f"document {i}"), e))
    if added:
        r += 2
        lg.cell(row=r, column=1, value="Rows added by hand").font = Font(bold=True)
        for name, e in added:
            r += 1
            vals = " · ".join(f"{k}: {v}" for k, v in (e.get("values") or {}).items())
            lg.cell(row=r, column=1, value=f"{name} — {e.get('table')}")
            lg.cell(row=r, column=2, value=(f"{vals} (added by {e.get('by')}, "
                                            f"{e.get('at')})"))
    lg.column_dimensions["A"].width = 40
    lg.column_dimensions["B"].width = 90
    if shown is not None:
        # RUN T20 Phase 3 (rule 4): a layout download (Organized, As
        # Printed) - every used column of every sheet has a width
        from app.services import excel_fit
        for s in wb.worksheets:
            excel_fit.width_every_column(s)
    return n


def _is_draft(doc_results) -> bool:
    """True when any document is not settled: an open completeness reason
    (Run A, A5) OR a value still owed a look (Run G, G4). Its export is a
    DRAFT and its file name says so. The same test the review screen's
    document state and the approve route use (`review.unsettled`)."""
    from app.core import review as _review
    return any(_review.unsettled(d.get_extracted_data()) for d in doc_results or [])


def _marks_or_off(ws, marks):
    """The writer's SheetMarks, or one that marks nothing (a direct caller)."""
    if marks is not None:
        return marks
    from app.core.export_marks import SheetMarks
    return SheetMarks(ws, enabled=False)


def _ref_to_rowcol(ref):
    """'B12' -> (11, 1) 0-based, or None."""
    m = re.fullmatch(r"([A-Za-z]+)(\d+)", str(ref).strip())
    if not m:
        return None
    col = 0
    for ch in m.group(1).upper():
        col = col * 26 + (ord(ch) - 64)
    return int(m.group(2)) - 1, col - 1


def _parse_hex_color(hex_color):
    if not hex_color: return None
    h = hex_color.lstrip("#")
    if len(h)==3: h="".join(ch*2 for ch in h)
    return f"FF{h.upper()}" if len(h)==6 else None


def _apply_cell_style(xl_cell, style, _openpyxl_mod):
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    fk = {}
    if style.get("bold"): fk["bold"]=True
    if style.get("italic"): fk["italic"]=True
    if style.get("underline"): fk["underline"]="single"
    if style.get("fontSize"): fk["size"]=style["fontSize"]
    if style.get("fontFamily"): fk["name"]=style["fontFamily"]
    fc = _parse_hex_color(style.get("fontColor"))
    if fc: fk["color"]=fc
    if fk:
        try: xl_cell.font = Font(**fk)
        except Exception: pass
    bg = _parse_hex_color(style.get("bgColor"))
    if bg:
        try: xl_cell.fill = PatternFill(fill_type="solid", fgColor=bg)
        except Exception: pass
    try:
        xl_cell.alignment = Alignment(
            horizontal={"left":"left","center":"center","right":"right"}.get(style.get("align",""),"left"),
            wrap_text=bool(style.get("wrap")), vertical="center"
        )
    except Exception: pass
    if style.get("strike"):
        from copy import copy
        f = copy(xl_cell.font)
        f.strike = True
        xl_cell.font = f
    if isinstance(style.get("borders"), dict) and not style.get("borderAll"):      # RUN T16: an imported file's own
        try: xl_cell.border = Border(**{k: Side(style=v) for k, v in style["borders"].items()
                                        if k in ("left", "right", "top", "bottom")})
        except Exception: pass
    if style.get("borderAll"):
        t = Side(style="thin")
        try: xl_cell.border = Border(left=t,right=t,top=t,bottom=t)
        except Exception: pass


def _find_template_dimensions(cells):
    """Bounding box of the template's CONTENT cells only (non-empty value,
    extract target, or merge). The spreadsheet editor keeps style-only and
    cleared cells ({value:""}) in the saved grid — counting those inflated the
    box to the full 50x26 editor canvas and made the writers materialize dozens
    of empty (None) columns in the exported Excel (bug A6)."""
    max_r, max_c = 0, 0
    for key, cell in cells.items():
        parts = key.split(",")
        if len(parts) != 2:
            continue
        try:
            r, c = int(parts[0]), int(parts[1])
        except (ValueError, TypeError):
            continue
        if isinstance(cell, dict) and not (
                str(cell.get("value") or "").strip()
                or cell.get("extractTarget")
                or cell.get("mergeSpan") or cell.get("mergeParent")):
            continue
        max_r = max(max_r, r); max_c = max(max_c, c)
    return max_r, max_c


# ── Run C, C5: table rows in the flat exports ────────────────────────────────

def table_rows_of(ed):
    """[(table name, [column keys], [row dicts])] for every band a stored
    result carries, in the template's column order where the slot map has it.

    A band named `table` writes its rows to `table_rows` (CLAUDE.md, result
    contract), so that key is read like every other `<name>_rows`.
    """
    if not isinstance(ed, dict):
        return []
    order = {}
    for t in (ed.get("slot_map") or {}).get("tables") or []:
        cols = t.get("columns") or t.get("fields") or []
        order[f"{t.get('name')}_rows"] = [c.get("key") or c.get("header")
                                          for c in cols if isinstance(c, dict)]
    out = []
    for key, rows in ed.items():
        if not (isinstance(key, str) and key.endswith("_rows")
                and isinstance(rows, list)):
            continue
        rows = [r for r in rows if isinstance(r, dict)]
        if not rows:
            continue
        cols = [c for c in order.get(key, []) if c]
        for r in rows:
            for c in r:
                if not str(c).startswith("_") and c not in cols:
                    cols.append(c)
        name = "table" if key == "table_rows" else key[:-len("_rows")]
        out.append((name, cols, rows))
    return out


def write_line_items(ws, start_row, ed, *, filename=None, marks=None,
                     with_header=True):
    """Write one document's table rows from `start_row` (1-based): a heading
    row per table, then one row per document row. Returns the next free row.
    Numbers go through `put_extracted`, so a money cell is a number with its
    printed notation, exactly as in the template export."""
    from openpyxl.styles import Font
    r = start_row
    lead = [filename] if filename is not None else []
    for name, cols, rows in table_rows_of(ed):
        if with_header:
            head = (["File"] if filename is not None else []) + ["Table"] + cols
            for i, h in enumerate(head, 1):
                ws.cell(row=r, column=i, value=h).font = Font(bold=True)
            r += 1
        for row in rows:
            for i, v in enumerate(lead + [name], 1):
                ws.cell(row=r, column=i, value=v)
            base = len(lead) + 2
            for k, col in enumerate(cols):
                cell = ws.cell(row=r, column=base + k)
                put_extracted(cell, row.get(col, ""), col, ed)
                if marks is not None and col in row:
                    marks.row_cell(cell, ed, row, col)
            r += 1
    return r


def write_line_items_below(ws, doc_results, show_filename=True, sm=None):
    """Every document's table rows, under a "Line items" heading two rows
    below what the sheet already holds; nothing when no document has any.
    One heading row per (document, table). Returns the number of rows written.

    `sm` is the sheet's own SheetMarks: the line items carry the same fills
    and comments as every other exported value, and — written before its
    `finish` — are counted in the sheet's Review status header.
    """
    from openpyxl.styles import Font
    docs = [(d, d.get_extracted_data()) for d in doc_results]
    docs = [(d, ed) for d, ed in docs if table_rows_of(ed)]
    if not docs:
        return 0
    r = ws.max_row + 3
    ws.cell(row=r, column=1, value="Line items").font = Font(bold=True, size=12)
    r += 1
    n = 0
    for i, (d, ed) in enumerate(docs, 1):
        name = (str(getattr(d, "filename", "") or "") if show_filename
                else f"Document {i}")
        nxt = write_line_items(ws, r, ed, filename=name, marks=sm)
        n += nxt - r
        r = nxt + 1
    return n
