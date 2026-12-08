"""
DocAgent — Slot-Directed Extraction (Phase 1)
=============================================

Replaces "extract a bag of values, then match them into template cells" with
"enumerate the template's cells as addressed slots, ask the model to fill each
slot, write the answer where it was asked for."

There is no matching step afterward. That removes, as a class:
  - wrong-cell placement      (the answer is written where it was requested)
  - silent empty cells        (every slot is asked about; "" is an answer)
  - duplicate values          (a slot is asked once and holds one answer)
  - total-vs-line ambiguity   (the total slot is a different address from the
                               line-item slots, and is asked for separately)

GROUNDING. Every filled slot returns the value AND the verbatim source span it
came from, plus the page. The span is checked against the document text (read
with pdfplumber, independently of the model). A value whose span cannot be
located in the document is not written as a confident value: it is kept, marked
low confidence, and flagged for review.

Table rows carry a ROW-level source span — the document line the row was read
from. That grounds every cell in the row (each cell's value must appear inside
its own row's span) and additionally catches fabricated or duplicated rows,
which a per-cell span cannot.

SHAPE. Slots are derived from the grid by one rule, the same rule Phase 2a will
persist as template metadata:

    a cell with text is a STATIC label;  an empty cell is a SLOT.

  - a row with a static label in the label column and an empty cell beside it
    is a FIELD slot, addressed by that label
  - a row of two or more adjacent static cells with empty rows beneath it is a
    TABLE HEADER; the empty rows below are that table's band, and each cell in
    the band is addressed by (row ordinal, column header)

This module produces `DocumentExtractionResult` objects whose `.extracted_data`
matches the existing downstream contract, so writers, routes and the save path
are unchanged.
"""

import contextvars
import re
import time
from pathlib import Path

from extractor import _llm_json, _log
from log_safety import doc_ref
from micr import field_role, find_micr_line, parse_micr
from validators import FAIL, UNREADABLE, CheckContext, run_checks
from total_row_validators import split_duplicate_totals
from text_layer import outlined_pages, image_only_pages
from text_layer import (canonical_value, check_placement, column_bands,
                        set_column_anchors,
                        find_line, flatten_pages, line_page, matches_loosely,
                        overprinted_value, page_for_prompt_page, place_values,
                        record_span, source_occurrences, unprinted_headers)
from text_layer import own_column, respace_value as _respace


# ── text normalisation (grounding) ───────────────────────────────────────────

_DASHES = {"–": "-", "—": "-", "−": "-", "‐": "-", "‑": "-", "﹣": "-", "－": "-"}
#: Run E, E11: the spaces a PDF prints that are not U+0020
_SPACES = {" ": " ", " ": " ", " ": " ", " ": " ", " ": " "}


def _unify(s) -> str:
    """Every minus and dash variant as `-`, every non-breaking or thin space
    as a space — BEFORE numbers are read or compared. A typographic minus
    (U+2212) is how many statements print a negative, and `−45.00` failed to
    ground against an answer of `-45.00`."""
    t = str(s or "")
    for k, v in _DASHES.items():
        t = t.replace(k, v)
    for k, v in _SPACES.items():
        t = t.replace(k, v)
    return t


def figure_glued_to_label(value, lines) -> bool:
    """RUN T9 (stage 5): a figure the text layer prints GLUED to the label
    before it (`Total Amount of Checks$1,783.32` is one word) is printed
    whole: the value `$1,783.32` (or `1,783.32`) equals the figure part of
    that word exactly, digits and separators as printed. Never a part of a
    longer number (`$11,783.32` does not witness `$1,783.32`)."""
    import re as _re
    v = str(value or "").strip().replace(" ", "")
    if not _re.fullmatch(r"\(?[-+]?[$€£¥]?\d[\d,]*(?:\.\d+)?\)?", v):
        return False
    bare = v.lstrip("$€£¥")
    pats = [_re.escape(v)] + ([_re.escape(bare)] if bare != v else [])
    for ln in lines or []:
        t = ln.get("text") if isinstance(ln, dict) else str(ln)
        for pat in pats:
            if _re.search(r"[A-Za-z:#)]\$?" + pat + r"(?![\d.,]*\d)", str(t or "")):
                return True
    return False


def _flag(ref, value, reason) -> dict:
    """One entry in `validation.flagged_fields`.

    ONE SHAPE, because there were three. This path appended plain strings
    (`"Closing Balance: not found in document text"`), the image path appended
    `{ref, value, issue}`, and the legacy path `{ref, value, reason}` — while
    both consumers assumed the last of those. The job runner built its
    `validation_warnings` summary with `f['ref']`, which raises TypeError on a
    string, and that exception was caught by the per-document handler: ANY
    document with a flagged field failed to save, with the failure counted and
    the cause visible only on stdout. The review panel, reading `f.reason` off
    a string, rendered a row of blanks.

    `ref` is the human-facing identifier — a row label, or `Table[3].Amount`
    for a table cell. Cell addresses live in `confidence_map`, which is keyed
    by them.
    """
    return {"ref": str(ref), "value": "" if value is None else str(value),
            "reason": str(reason or "")}


def _flat(s) -> str:
    """Collapse whitespace, unify dashes, drop case — for span matching."""
    return re.sub(r"\s+", " ", _unify(s)).strip().casefold()


# ── printed numbers ──────────────────────────────────────────────────────────
#
# A number grounds only as a WHOLE printed token (see verify_span). That needs
# the tokens, and the text layer does not always hand them over whole: on the
# round-2 earnings release pdfplumber splits `19,694` into the words `19,6`
# and `94`, and `9.13` into `9`, `.`, `13`. The word boxes touch (gap within
# 0.1pt), but the flattened text puts a space between them like any other
# words, so from the text alone a split number and two columns look the same.
#
# The rejoin therefore rests on the NUMBER, not on the spacing. A piece joins
# the next only when it is visibly incomplete:
#
#   `19,6` + `94`        a final thousands group of fewer than 3 digits, which
#                        the next piece completes to exactly 3
#   `9` + ` . ` + `13`   a decimal point standing alone as its own word
#
# and only across exactly one space. A complete number never absorbs anything,
# so `$ 848 $ 9,020` is two numbers and `18 000` is two numbers: nothing in `18`
# says it was cut short. The same argument as text_layer._shortfall, which
# makes the same decision across a line break.

_NUM_PIECE = re.compile(
    r"(?<![\d.,])"                 # not the tail of a longer number
    r"(?P<open>\()?"
    r"(?P<sign>(?<!\w)-)?"         # a minus, unless it joins two words (INV-2024)
    r"(?:(?P<cur>[$£€])\s?)?"
    r"(?P<sign2>-)?"
    r"(?P<body>\d[\d,]*(?:\.\d+)?)"
    r"(?P<tsign>-(?![\w-]))?"      # Run F review, E11: a trailing minus (46.32-)
    r"(?P<close>\))?"
    r"(?![\d])")


def _piece(m):
    return {"open": bool(m.group("open")),
            "sign": bool(m.group("sign") or m.group("sign2") or m.group("tsign")),
            "cur": m.group("cur") or "", "body": m.group("body").rstrip(","),
            "close": bool(m.group("close")), "start": m.start(), "end": m.end()}


def _joins(left, right, gap):
    if left["close"] or right["open"] or right["sign"] or right["cur"]:
        return None
    lb, rb = left["body"], right["body"]
    if gap == " " and "," in lb and "." not in lb:
        last = lb.rsplit(",", 1)[1]
        lead = re.match(r"\d+", rb).group(0)
        if len(last) < 3 and len(last) + len(lead) == 3 and "," not in rb[:len(lead)]:
            return lb + rb
    if gap == " . " and "." not in lb and re.fullmatch(r"\d+", rb):
        return lb + "." + rb
    return None


def printed_numbers(text) -> list[str]:
    """Every number printed in `text`, split words rejoined, whitespace removed.

    `$ 19,6 94 $ 37,574` -> ['$19,694', '$37,574'].
    """
    text = _unify(text)
    # B1 (overnight): a dot leader is not part of the number it leads to —
    # "1 Interest Income .....70.00" prints 70.00 (jobs 53/54)
    text = re.sub(r"(?:\.{2,}|…+)(?=[\d$£€(-])", " ", text)
    pieces = [_piece(m) for m in _NUM_PIECE.finditer(text)]
    out = []
    for p in pieces:
        if out:
            joined = _joins(out[-1], p, text[out[-1]["end"]:p["start"]])
            if joined is not None:
                out[-1].update(body=joined, end=p["end"], close=p["close"])
                continue
        out.append(p)
    return [f"{'(' if p['open'] else ''}{'-' if p['sign'] else ''}{p['cur']}"
            f"{p['body']}{')' if p['close'] else ''}" for p in out]


def _number_key(s):
    """A printed number reduced to what it SAYS: sign, digits, decimal point.
    None when `s` is not purely a number in some notation."""
    t = re.sub(r"\s", "", _unify(s))
    # E11: the currency symbol before or after the figure, the sign either side
    m = re.fullmatch(r"(\()?(-)?([$£€])?(-)?(\d[\d,]*(?:\.\d+)?)([$£€])?(-)?(\))?", t)
    if not m or bool(m.group(1)) != bool(m.group(8)) or (m.group(3) and m.group(6)):
        return None
    neg = bool(m.group(1) or m.group(2) or m.group(4) or m.group(7))
    return ("-" if neg else "") + m.group(5).replace(",", "")


# ══════════════════════════════════════════════════════════════════════════════
# SLOT ENUMERATION
# ══════════════════════════════════════════════════════════════════════════════

def slots_from_shape(shape):
    """Shape (2a) -> the addressed slots this module fills."""
    return {"fields": list((shape or {}).get("field_slots") or []),
            "tables": list((shape or {}).get("repeat_bands") or [])}


def table_headers(t):
    """The keys the model answers a table with, whichever way it runs.

    A transposed table's headings live down its first COLUMN, so its "columns"
    for answering purposes are its field names — one answer object per record
    (per document column) instead of per row. Everything downstream then treats
    both orientations identically; only the writer has to transpose.
    """
    if t.get("orientation") == "columns":
        return [f["header"] for f in t.get("fields") or []]
    return [c.get("key") or c["header"] for c in t.get("columns") or []]


def _table_map(t):
    """The geometry the writer needs to place a table's answers."""
    m = {"name": t["name"], "header_row": t.get("header_row", t.get("start_row", 0)),
         "start_row": t["start_row"], "end_row": t["end_row"],
         "columns": t.get("columns") or []}
    if t.get("record_rows"):
        m["record_rows"] = t["record_rows"]
    if t.get("orientation") == "columns":
        m.update({"orientation": "columns", "header_col": t["header_col"],
                  "start_col": t["start_col"], "end_col": t["end_col"],
                  "fields": t.get("fields") or []})
    return m


def enumerate_slots(grid, shape=None):
    """Addressed slots for a template.

    Prefers the template's STORED shape (Phase 2a). Falls back to inferring it
    from the grid for templates saved before shape metadata existed — the
    inference is identical, it just has not been persisted yet.
    """
    if shape:
        return slots_from_shape(shape)
    from template_shape import compute_shape
    return slots_from_shape(compute_shape(grid, log=lambda msg: _log("SLOT", msg)))


# ══════════════════════════════════════════════════════════════════════════════
# PROMPT
# ══════════════════════════════════════════════════════════════════════════════

_SYSTEM = (
    "You are filling in a spreadsheet from a source document. You are given a "
    "list of SLOTS, each with its address in the sheet. You fill each slot with "
    "the value that belongs at that address, and you quote the exact text you "
    "read it from. You never move a value from one slot to another, and you "
    "never invent a value that is not in the document."
)


#: Run C, C7 — said to the model for a cheque read by OCR. Order differs by
#: cheque style, so the fields are named by their symbols and digit counts.
CHEQUE_BOTTOM_LINE = (
    "CHEQUE BOTTOM LINE (MICR): the line printed along the bottom edge holds "
    "three numbers. The ROUTING number is exactly 9 digits, between two "
    "transit symbols (⑆, often read as 'A' or ':'). The ACCOUNT number is the "
    "longer on-us field (usually 6-17 digits) ending with the on-us symbol "
    "(⑈, often read as 'C' or '\"'). The CHEQUE number is the short 3-6 digit "
    "group; it is also printed at the top right of the cheque. Business "
    "cheques print cheque number, routing, account in that order; personal "
    "cheques print routing, account, cheque number. Put each number only in "
    "its own slot - a 9-digit routing number never goes in the account or "
    "cheque-number slot.\n")


def cheque_bottom_line_hint(doc_type, slots, page_origins, file_type="") -> str:
    """The bottom-line instruction, for a cheque whose page was read by OCR
    and whose template asks for a routing, account or cheque number. Empty
    otherwise, so every other prompt — and every recorded answer to it — is
    byte-identical to what it was."""
    from validators import family_of
    if family_of(doc_type) != "cheque":
        return ""
    scanned = any(str(o) == "ocr" for o in (page_origins or {}).values()) \
        or str(file_type or "").lower() in ("image", "scanned_pdf")
    if not scanned:
        return ""
    from micr import field_role
    from cheque_validators import is_cheque_number_label
    if not any(field_role(f["row_label"]) or is_cheque_number_label(f["row_label"])
               for f in slots.get("fields") or []):
        return ""
    return CHEQUE_BOTTOM_LINE


#: free-text table columns, the ones a model fills by copying a neighbour
_FREE_TEXT_COL = re.compile(
    r"\b(?:description|desc|memo|notes?|reference|ref|comments?|details?|"
    r"narrative|particulars|payee|remarks?)\b", re.I)

COLUMN_COPY_RULE = (
    "TABLE COLUMNS: never copy a value from one column into another. A column "
    "the document prints nothing for in a row is left EMPTY (\"\") in that "
    "row, even when a neighbouring column holds text that could fit it.\n")


def column_copy_hint(slots) -> str:
    """Run E, E9: the no-copying rule, for a template whose table has TWO OR
    MORE free-text columns (`Description` and `Memo`) — the shape in which a
    model filled Memo with each row's Description. Empty for every other
    template, so their prompts and recorded answers are byte-identical."""
    for t in slots.get("tables") or []:
        heads = [h for h in table_headers(t) if _FREE_TEXT_COL.search(str(h or ""))]
        if len(heads) >= 2:
            return COLUMN_COPY_RULE
    return ""


def _same_column_name(a, b) -> bool:
    """Two columns the author drew separately are the same column only when
    their headings agree once qualifiers are dropped (`Item Description` /
    `Description`). A synonym group does not make them one: a template that
    draws both `Description` and `Memo` means two things."""
    import aliases as AL
    na, nb = AL._norm(a), AL._norm(b)
    if na == nb:
        return True
    core = lambda s: " ".join(w for w in s.split() if w not in AL._QUALIFIERS)  # noqa: E731
    return bool(core(na)) and core(na) == core(nb)


def copied_columns(rows, keys, printed=None) -> list:
    """Run E, E9: [(copy, source)] for two text columns holding the same
    value on every row either fills, over two or more rows — one is a copy of
    the other, not a reading. The SOURCE is the column whose own heading the
    document prints (`DESCRIPTION`, not `MEMO`); when that does not decide,
    the later column is the copy. Amount columns are left alone: a
    debit-only statement legitimately repeats an amount."""
    from amounts import parse_amount
    printed = printed or (lambda _h: False)

    def _txt(r, k):
        return str(r.get(k, "") or "").strip()

    out, taken = [], set()
    for i, a in enumerate(keys):
        for b in keys[i + 1:]:
            if a in taken or b in taken or _same_column_name(a, b):
                continue
            filled = [r for r in rows if _txt(r, a) or _txt(r, b)]
            if not filled or any(_txt(r, a) != _txt(r, b) for r in filled):
                continue
            if all(parse_amount(_txt(r, a)).ok for r in filled):
                continue
            copy, src = b, a
            if printed(b) and not printed(a):
                copy, src = a, b
            if printed(copy):
                # Run F review: the page prints a heading for this column too
                # (`Payee` and `Description`; `Order Date` and `Delivery
                # Date`), so equal values are two readings, not a copy.
                continue
            # Two rows make a copy; ONE does when the page prints the source
            # column's heading and not the copy's (Batch 2, test_01: a
            # one-line PO whose Memo repeats its Description, no Memo printed).
            need = 1 if (printed(src) and not printed(copy)) else 2
            if len(filled) < need:
                continue
            out.append((copy, src))
            taken.add(copy)
    return out


class OcrText(str):
    """RUN T16: the text of a page an OCR engine read. It is what grounding
    compares with; the prompt does not show it (the model reads the page
    IMAGE), so the two readings of a scan are independent of each other."""


OCR_TEXT_SHOWN = contextvars.ContextVar("ocr_text_shown", default=None)

#: what the prompt says in place of an OCR page's words
OCR_PAGE_PROMPT = ("(This page is a scanned picture: read it from the page image. Quote each "
                   "source exactly as the picture prints it.)")


def independent_readers() -> bool:
    import os
    v = os.environ.get("SCAN_INDEPENDENT_READERS")
    if v is None:
        try:
            from app.config import settings
            v = getattr(settings, "SCAN_INDEPENDENT_READERS", True)
        except Exception:
            v = True
    return str(v).strip().lower() not in ("0", "false", "off", "no")


def build_prompt(slots, page_texts, doc_type="", extra=""):
    """`extra` is appended after the document text: the form-field lane (B1)
    and the meaning-match guidance (B2). It is empty for a document that
    needs neither, so the prompt - and every cached answer to it - is
    byte-identical to what it was."""
    fields, tables = slots["fields"], slots["tables"]
    import llm_contract as _C
    compact = _C.compact_rows()      # RUN T14 S5 (off by default)

    def cols_line(cols, n):
        if compact:
            return (f"  cells: a LIST of {n} strings, one per column in EXACTLY this "
                    f"order: {cols}")
        return f"  columns (use EXACTLY these keys): {cols}"
    p = []
    p.append(f"Fill in a {doc_type or 'document'} spreadsheet from the document below.\n")

    p.append("=== DOCUMENT TEXT ===")
    for i, txt in enumerate(page_texts, 1):
        p.append(f"--- page {i} ---\n"
                 f"{OCR_PAGE_PROMPT if isinstance(txt, OcrText) else (txt or '')}")
    p.append("=== END DOCUMENT ===\n")
    if extra:
        p.append(extra)

    if fields:
        # The label is the slot's ADDRESS, not its answer. Saying only
        # 'row label "Net Revenue"' let the model read the label as the thing
        # to output, and it answered every slot with its own label — read off
        # the right line, so grounding passed and the sheet said
        # "Net Revenue | Net Revenue".
        p.append("FIELD SLOTS — each is one cell of the sheet. The label is the "
                 "slot's ADDRESS, not its answer: find that row in the document "
                 "and give the VALUE printed on it. Answer every slot by its id:")
        for f in fields:
            addr = f'the value on the row labelled "{f["row_label"]}"'
            if f["section"]:
                addr = f'in section "{f["section"]}", ' + addr
            p.append(f'  {f["slot_id"]}: {addr}')
        p.append("")

    for t in tables:
        cols = " | ".join(table_headers(t))
        if t.get("orientation") == "columns":
            # A transposed table is answered exactly like any other — one object
            # per record — so the model never has to think in columns. Only the
            # writer transposes.
            p.append(f'TABLE "{t["name"]}" — one object per record present in the document.')
            if t.get("section"):
                p.append(f'  section: "{t["section"]}"')
            p.append(cols_line(cols, len(table_headers(t))))
            p.append(f'  the sheet has room for {t["end_col"] - t["start_col"] + 1} '
                     f"records; return as many as the document actually has, not "
                     f"that number.")
            p.append("")
            continue
        p.append(f'TABLE "{t["name"]}" — one object per row present in the document.')
        if t["section"]:
            p.append(f'  section: "{t["section"]}"')
        p.append(cols_line(cols, len(table_headers(t))))
        if t.get("record_rows"):                # RUN T18
            p.append("  each record of this table may be printed over several lines of the document: give ONE "
                     "object for each record, never one for each line. Return every record.")
            p.append("")
            continue
        # `prompt_rows`: a header-only band reserves no rows (Run D) but is
        # described as it always was, so recorded answers stay valid.
        room = t.get("prompt_rows") or (t["end_row"] - t["start_row"] + 1)
        p.append(f'  the sheet has {room} blank rows for it; '
                 f"return as many rows as the document actually has, not that number.")
        p.append("")

    p.append("Return ONLY this JSON:")
    p.append("{")
    if fields:
        p.append('  "fields": {')
        p.append('    "F1": {"value": "...", "source": "<exact line from the document>", "page": 1}')
        p.append("  },")
    if tables:
        t0 = tables[0]
        keys = ", ".join(f'"{h}": "..."' for h in table_headers(t0)[:3])
        p.append('  "tables": {')
        p.append(f'    "{t0["name"]}": [')
        if compact:
            keys = ", ".join(f'"<{h}>"' for h in table_headers(t0)[:3])
            p.append(f'      {{"cells": [{keys}, ...], '
                     f'"source": "<the exact document line this row was read from>", "page": 1}}')
        else:
            p.append(f'      {{"cells": {{{keys}, ...}}, '
                     f'"source": "<the exact document line this row was read from>", "page": 1}}')
        p.append("    ]")
        p.append("  }")
    p.append("}\n")

    p.append("RULES")
    p.append('- "source" MUST be copied verbatim from the document text above — the exact '
             "line or span the value was read from. It is checked against the document; a "
             "source that does not appear there marks the value unverified.")
    p.append("- Every value you give must appear inside its own source span.")
    p.append('- A slot the document has no value for: {"value": "", "source": "", "page": 0}. '
             "Never guess, never carry a value over from a neighbouring slot.")
    p.append("- In a table row, a column that is blank on that document line must be \"\". "
             "Never shift a value into a different column to fill a gap — a Debit is not a "
             "Credit, and an empty cell is a real answer.")
    p.append("- One row object per document line. Never merge two lines into one row, and "
             "never repeat a line as two rows.")
    # SELECTION FIELDS. Where the document marks which option is chosen — a
    # printed [X], or a form widget whose state was written into the text —
    # this is read correctly. Where NOTHING marks it, every option is equally
    # printed and equally groundable, so any answer is a guess that passes
    # every check the pipeline has. An invented entity type is worse than a
    # blank one: these are the fields that decide treatment.
    p.append('- A slot whose line offers SEVERAL OPTIONS and marks none of '
             'them as chosen has no answer: give "". Do not pick the first, '
             'the most likely, or the most common. Only a marked option '
             '([X], a tick, "Yes"/"No" written in) is an answer.')
    p.append("- Give the value only, not the label. For a slot labelled "
             '"Closing Balance" on the line "Closing Balance: 125,357.26", '
             'answer "125,357.26" — NOT "Closing Balance: 125,357.26", and '
             'NEVER "Closing Balance". Repeating the label back is not an '
             'answer; if the line has no value, give "".')
    return "\n".join(p)


def _answer_value(ans) -> str:
    """The value of one slot answer, however the model shaped it."""
    if isinstance(ans, dict):
        return str(ans.get("value") or "").strip()
    return str(ans or "").strip()


def _table_rows_of(parsed, t, slots) -> list:
    """The model's rows for band `t` (the renamed-table tolerance included)."""
    import llm_contract as C
    raw = C._table_answer((parsed or {}).get("tables"), t, len(slots["tables"]))
    return [r for r in raw if isinstance(r, dict)] if isinstance(raw, list) else []


def _echoed_header(cells, headers) -> bool:
    """A row whose values are the band's own headings (a header line reprinted
    at the top of a later page, answered as data)."""
    heads = {str(h or "").strip().casefold() for h in headers if str(h or "").strip()}
    vals = [str(v or "").strip().casefold() for v in (cells or {}).values()
            if str(v or "").strip()]
    return len(vals) >= 2 and sum(1 for v in vals if v in heads) * 2 >= len(vals)


def page_at_a_time(ask, slots, pages, page_lines, page_images, nums, inventory,
                   doc_type, strategy=None):
    """(parsed, resp, {file page: why it failed}) for a long document.

    Fields: ONE call over the whole document. Tables: one call per PAGE that
    prints the band's headings, or continues it (the page after one that
    does, holding candidate rows of the band's kind), at most
    PAGE_CALL_CONCURRENCY at once. A page whose call fails is retried ALONE,
    once; a page that still fails is reported, and every other page's rows
    are kept — a failure on page 17 does not discard pages 1-16. A page that
    prints no part of a band is never asked for its rows, so a statement
    template run on a vendor list returns nothing for it rather than
    something invented."""
    import contextvars
    from concurrent.futures import ThreadPoolExecutor

    import llm_contract as C
    import source_inventory as SI

    want = {}                          # page index -> [band]
    for t in slots["tables"]:
        kind = SI.band_kind(t)
        prev = False
        for k, _n in enumerate(nums):
            lines = page_lines[k] if k < len(page_lines) else []
            rows_here = (inventory["pages"].get(nums[k]) or {}).get(
                f"{kind}_rows", 0) > 0
            # Asked only where the page prints the band's headings AND holds
            # a row of its kind, or directly continues a page that did.
            here = rows_here and SI.page_has_band(lines, t)
            cont = prev and rows_here
            # A MACHINE-READ page: OCR misreads dates and headings, so the
            # inventory cannot be trusted to say a page holds no rows. Any
            # such page carrying amounts is asked; the model is told a table
            # the page does not print is [].
            pg = inventory["pages"].get(nums[k]) or {}
            if pg.get("origin") in ("ocr", "pre_ocr") and len(pg.get("amounts") or []) >= 5:
                here = True
            if here or cont:
                want.setdefault(k, []).append(t)
            prev = here or cont
    # A band NO page was selected for is not skipped: the inventory may be
    # blind to it (an OCR misread, a layout it does not know), and skipping
    # would return no rows with nothing to say so. It is asked in one call
    # over the whole document, as before page-at-a-time existed.
    whole = [t for t in slots["tables"]
             if not any(t in bands for bands in want.values())]
    fields_parsed, fields_resp = {}, None
    # Run T1, 1a: bands no page was selected for are asked with the fields
    # in ONE call only while their answer fits; past the budget they are
    # asked in sized page groups (the 8-page list: 270 rows, MAX_TOKENS).
    import call_sizing as CS
    strategy = strategy if strategy is not None else []
    sized_whole, sized_failed = {}, {}
    sized_fut = None
    sized_pool = None
    if whole:
        est = CS.estimate_tokens(len(slots["fields"]), [_row_budget_cols(whole)],
                                 [CS.page_rows(t) for t in pages])
        if CS.presize() and not CS.fits_whole(est, CS.output_limit()):
            strategy.append(f"unselected band(s) estimated at {est} output tokens: "
                            f"asked in sized page groups")
            _log("SIZING", strategy[-1])
            # RUN T10: the sized groups start NOW, beside the fields and page
            # calls (they need only the template and their pages)
            sized_pool = ThreadPoolExecutor(max_workers=1)
            sized_fut = sized_pool.submit(contextvars.copy_context().run, sized_tables,
                                          ask, whole, pages, nums, page_images, doc_type,
                                          None, strategy)
            whole = []
    # RUN T9 (stage 7.2): the fields call runs IN the page pool, beside the
    # page calls (it waited for nothing but used to run before all of them)
    fields_sub = ({"fields": slots["fields"], "tables": whole}
                  if (slots["fields"] or whole) else None)
    conc = max(1, int(C.setting("PAGE_CALL_CONCURRENCY", 8) or 1))

    def one(k, label):
        sub = {"fields": [], "tables": want[k]}
        n = nums[k]
        p = build_prompt(sub, [pages[k]], doc_type) + (
            f"\n\nThis is page {n} of {len(nums)} of the document, sent on its "
            f"own. Return only the rows printed on THIS page; a table this page "
            f"does not print is [].")
        img = [page_images[k]] if k < len(page_images) and page_images[k] else []
        exp = {t["name"]: (inventory["pages"].get(n) or {}).get(
            f"{SI.band_kind(t)}_rows", 0) for t in sub["tables"]}
        parsed, resp = ask(p, sub, f"{label} {n}", images=img, text=pages[k],
                           expect=exp)
        bad = None
        if not isinstance(parsed, dict):
            bad = getattr(resp, "error_kind", None) or "no usable answer"
        else:
            miss = [f for f in C.check_answer(parsed, sub, resp)
                    if f["kind"] == C.MISSING_TABLE]
            if miss:
                bad = "the answer left out the table"
        return k, parsed, resp, bad

    results, last_resp, resps = {}, None, {}
    order = sorted(want)
    with ThreadPoolExecutor(max_workers=conc) as pool:
        ffut = (pool.submit(contextvars.copy_context().run, ask,
                            build_prompt(fields_sub, pages, doc_type), fields_sub,
                            "fields" + ("+tables" if fields_sub["tables"] else ""))
                if fields_sub is not None else None)
        futs = [pool.submit(contextvars.copy_context().run, one, k, "page")
                for k in order]
        for f in futs:
            k, parsed, resp, bad = f.result()
            results[k] = (parsed, bad)
            resps[k] = resp
            last_resp = resp or last_resp
        if ffut is not None:
            fields_parsed, fields_resp = ffut.result()
    if sized_fut is not None:
        sized_whole, sized_failed, _r = sized_fut.result()
        sized_pool.shutdown(wait=False)
    failed = dict(sized_failed)
    split_rows = {}
    for k in order:
        if results[k][1]:
            if CS.splittable_kind(resps.get(k)):
                # Run T1, 1a: a page too big for its answer is asked by row
                # ranges, not again whole (the same request fails the same way)
                rows_k, f_k, resp = sized_tables(ask, want[k], [pages[k]], [nums[k]],
                                                 [page_images[k]] if k < len(page_images)
                                                 else [], doc_type, groups=[[0]],
                                                 strategy=strategy)
                last_resp = resp or last_resp
                if f_k and not any(rows_k.values()):
                    failed[nums[k]] = next(iter(f_k.values()))
                    continue
                if f_k:
                    failed[nums[k]] = "part of the page: " + next(iter(f_k.values()))
                split_rows[k] = {n: [{**r, "page": k + 1} for r in rs]
                                 for n, rs in rows_k.items()}
                results[k] = ({"tables": {}}, None)
                continue
            # RUN T8 (stage 5): a retry only for a page whose call failed or
            # left its table out - once, and said in the job log with why
            _log("RETRY", f"page {nums[k]}: {results[k][1]} - asked once more, alone")
            _k, parsed, resp, bad = one(k, "retry:page")
            results[k] = (parsed, bad)
            last_resp = resp or last_resp
            if bad:
                failed[nums[k]] = bad
    tables = {t["name"]: [] for t in slots["tables"]}
    for name, rows in sized_whole.items():
        tables[name] = list(rows)
    for t in whole:
        tables[t["name"]] = list(_table_rows_of(fields_parsed or {}, t,
                                                {"tables": whole}))
    for k in order:
        parsed, bad = results[k]
        if bad or not isinstance(parsed, dict):
            continue
        if k in split_rows:
            for name, rows in split_rows[k].items():
                tables[name].extend(rows)
            continue
        for t in want[k]:
            heads = table_headers(t)
            for r in _table_rows_of(parsed, t, {"tables": want[k]}):
                cells = r.get("cells") if isinstance(r.get("cells"), dict) else r
                if _echoed_header(cells, heads):
                    continue
                tables[t["name"]].append({**r, "page": k + 1})
    fields_ok = not (slots["fields"] or whole) or isinstance(fields_parsed, dict)
    pages_ok = any(not results[k][1] for k in order)
    if not fields_ok and not pages_ok:
        # Nothing at all came back: a FAILED document, not an empty success.
        return None, fields_resp or last_resp, failed
    if order and not pages_ok and not (slots["fields"] or whole):
        return None, last_resp, failed
    merged = {"fields": (fields_parsed or {}).get("fields") or {}, "tables": tables}
    if not fields_ok:
        failed[0] = "the call for the field slots failed"
    return merged, fields_resp or last_resp, failed


def _row_budget_cols(tables) -> int:
    return max([len(table_headers(t)) for t in tables or []] or [0])


def sized_tables(ask, bands, pages, nums, page_images, doc_type, groups=None,
                 strategy=None):
    """({band name: rows}, {file page: why}, last_resp) for `bands`, asked in
    page groups sized to the output budget (Run T1, 1a; engine/call_sizing).

    Each group is one call; a group that fails for a size reason is halved,
    a single page split by row ranges, later pieces carrying the table's
    heading line and current group header. Rows come back in page order, a
    row repeated at a seam kept once, a carried line never a row. A piece
    that fails at the smallest size names its pages; the rest are kept."""
    import call_sizing as CS
    import llm_contract as C
    strategy = strategy if strategy is not None else []
    cols = _row_budget_cols(bands)
    rows_pp = [CS.page_rows(t) for t in pages]
    per_page = [CS.estimate_tokens(0, [cols], rows_pp, [k]) for k in range(len(pages))]
    budget = CS.WHOLE_RATIO * CS.output_limit()
    # RUN T10 (stage 3, found on the real vendor list): a group of ~25k output
    # tokens takes longer than the call timeout (120 s) and was asked twice
    # before being halved; groups are capped at SIZED_GROUP_MAX_TOKENS so each
    # call ends well inside the timeout, and they run at once (below)
    cap = float(C.setting("SIZED_GROUP_MAX_TOKENS", 0) or 0)
    if cap > 0:
        budget = min(budget, cap)
    if groups is None:
        groups = CS.pack_groups(list(range(len(pages))), per_page, budget)
    heads_of = {t["name"]: table_headers(t) for t in bands}

    def heading_test(s):
        low = s.casefold()
        return any(sum(1 for h in hs if str(h).strip() and str(h).casefold() in low) >= 2
                   for hs in heads_of.values())

    sub = {"fields": [], "tables": bands}
    last = {"resp": None}
    carried_lines = set()

    def piece(pg, text=None, carry=None, part=None):
        texts = [pages[k] for k in pg] if text is None else [text]
        span = (f"page {nums[pg[0]]}" if len(pg) == 1 else
                f"pages {nums[pg[0]]}-{nums[pg[-1]]}")
        if part:
            span += " (one part of that page's rows; the other part is asked separately)"
        c = dict(carry or {})
        if c and len(bands) == 1:
            c.setdefault("table", bands[0]["name"])
        for v in (c.get("heading"), c.get("group")):
            if v:
                carried_lines.add(re.sub(r"\s+", "", v).casefold())
        p = build_prompt(sub, texts, doc_type) + (
            f"\n\nThis is {span} of the document's {len(nums)} pages, sent on "
            f"its own. Return only the rows printed in THIS text; a table it "
            f"does not print is [].") + CS.context_block(c)
        imgs = ([page_images[k] for k in pg if k < len(page_images) and page_images[k]]
                if text is None else [])
        if text is not None and any(isinstance(pages[k], OcrText) for k in pg)                 and OCR_TEXT_SHOWN.get() is not None:
            OCR_TEXT_SHOWN.get().append(pg)      # part of a scanned page, as text
        n_rows = sum(CS.page_rows(t) for t in texts)
        exp = {t["name"]: n_rows for t in bands}
        tok = C.SPLIT_ON_TIMEOUT.set(True)       # RUN T11 S1: halve, never re-ask whole
        try:
            parsed, resp = ask(p, sub, f"sized {span}", images=imgs,
                               text="\n".join(texts), expect=exp)
        finally:
            C.SPLIT_ON_TIMEOUT.reset(tok)
        last["resp"] = resp or last["resp"]
        if isinstance(parsed, dict) and any(
                f["kind"] == C.MISSING_TABLE for f in C.check_answer(parsed, sub, resp)):
            return None, resp
        return parsed, resp

    strategy.append(f"sized: {len(groups)} group(s) of pages "
                    + ", ".join(f"{nums[g[0]]}-{nums[g[-1]]} "
                                f"(~{int(sum(per_page[k] for k in g if k < len(per_page)))})"
                                for g in groups)
                    + f" (budget {int(budget)} output tokens)")
    _log("SIZING", strategy[-1])
    tables = {t["name"]: [] for t in bands}
    failed = {}
    pidx = 0

    def est_text(text):
        return CS.estimate_tokens(0, [cols], [CS.page_rows(text)])

    # RUN T14 S1: a group after the first starts with what a reader carries
    # over the page break before it - the table's heading line and the group
    # line its first rows continue under - as a halved group already did
    first = {}
    for i, g in enumerate(groups):
        if i and g:
            before = [ln for k in range(g[0]) for ln in str(pages[k] or "").splitlines()]
            first[i] = {key: v for key, v in CS.carried_context(before, heading_test).items()
                        if v} or None

    def one_group(i):
        return CS.ask_adaptive(piece, groups[i], page_text=lambda k: pages[k],
                               heading_test=heading_test,
                               log=lambda s: _log("SIZING", s),
                               estimate=est_text, budget=budget, carry=first.get(i))
    # RUN T10: the groups are asked AT ONCE (each through the process-wide
    # call limit), and their rows taken in page order as before
    import contextvars
    from concurrent.futures import ThreadPoolExecutor
    conc = max(1, min(len(groups), int(C.setting("PAGE_CALL_CONCURRENCY", 8) or 1)))
    if conc > 1:
        with ThreadPoolExecutor(max_workers=conc) as pool:
            futs = [pool.submit(contextvars.copy_context().run, one_group, i)
                    for i in range(len(groups))]
            group_results = [f.result() for f in futs]
    else:
        group_results = [one_group(i) for i in range(len(groups))]
    for g, res in zip(groups, group_results):
        strategy.extend(res["strategy"])
        for k, why in res["failed"].items():
            failed[nums[k]] = f"too large to answer even split ({why})" \
                if "rows" in str(why) else str(why)
        for pg, part, parsed in res["pieces"]:
            pidx += 1
            for t in bands:
                for r in _table_rows_of(parsed, t, sub):
                    cells = r.get("cells") if isinstance(r.get("cells"), dict) else r
                    if _echoed_header(cells, heads_of[t["name"]]):
                        continue
                    if re.sub(r"\s+", "", str(r.get("source") or "")).casefold() \
                            in carried_lines:
                        continue
                    try:
                        p_in = int(r.get("page") or 1)
                    except (TypeError, ValueError):
                        p_in = 1
                    k = pg[min(max(p_in, 1), len(pg)) - 1]
                    tables[t["name"]].append({**r, "page": k + 1, "_piece": pidx})
    for name in tables:
        tables[name] = [{k: v for k, v in r.items() if k != "_piece"}
                        for r in CS.dedupe_rows(tables[name])]
    return tables, failed, last["resp"]


def sized_document(ask, slots, pages, nums, page_images, doc_type, strategy):
    """(parsed, resp, {file page: why}) for a document whose answer does not
    fit one call: the field slots in one call of their own (small), every
    table through `sized_tables`."""
    import contextvars
    from concurrent.futures import ThreadPoolExecutor
    fields_parsed, fields_resp = {}, None
    failed = {}
    ffut, fpool = None, None
    if slots["fields"]:
        # RUN T10: the fields call runs beside the table groups, not before them
        fsub = {"fields": slots["fields"], "tables": []}
        fpool = ThreadPoolExecutor(max_workers=1)
        ffut = fpool.submit(contextvars.copy_context().run, ask,
                            build_prompt(fsub, pages, doc_type), fsub, "sized fields")
    tables, tfailed, tresp = sized_tables(ask, slots["tables"], pages, nums,
                                          page_images, doc_type, strategy=strategy)
    if ffut is not None:
        fields_parsed, fields_resp = ffut.result()
        fpool.shutdown(wait=False)
        if not isinstance(fields_parsed, dict):
            failed[0] = "the call for the field slots failed"
    failed.update(tfailed)
    any_rows = any(tables.values())
    pages_ok = len(tfailed) < len(nums)
    if not isinstance(fields_parsed, dict) and not pages_ok:
        return None, fields_resp or tresp, failed
    if not slots["fields"] and not pages_ok and not any_rows:
        return None, tresp, failed
    merged = {"fields": (fields_parsed or {}).get("fields") or {}, "tables": tables}
    return merged, fields_resp or tresp, failed


def _row_file_page(r, all_lines, page_lines, nums):
    """The file page a table row was read from: geometry first, then the
    model's prompt page mapped to file numbering; None when unknown."""
    try:
        pg = page_of(r.get("source", ""), r.get("page", 0), all_lines, page_lines)
    except Exception:
        pg = None
    if pg:
        return int(pg)
    try:
        k = int(r.get("page") or 0)
    except (TypeError, ValueError):
        return None
    return nums[k - 1] if 1 <= k <= len(nums) else None


def _row_text(r, quote=True) -> str:
    """Every cell of an answer row, and the line it was quoted from."""
    if not isinstance(r, dict):
        return ""
    cells = r.get("cells") if isinstance(r.get("cells"), dict) else r
    vals = [v.get("value") if isinstance(v, dict) else v for k, v in cells.items()
            if not str(k).startswith("_") and k not in ("source", "page", "cells", "status")]
    src = str(r.get("source") or r.get("_source") or "") if quote else ""
    # the quote says the same words as the cells: the longer of the two
    text = " ".join(str(v) for v in vals if v is not None and str(v).strip())
    return src if len(src) > len(text) else text


def _answer_values(parsed) -> list:
    """Every value string of a raw model answer (fields and table cells)."""
    out = []
    for v in ((parsed or {}).get("fields") or {}).values():
        out.append(v.get("value") if isinstance(v, dict) else v)
    tabs = (parsed or {}).get("tables") or {}
    for rows in (tabs.values() if isinstance(tabs, dict) else []):
        for r in rows or ():
            if not isinstance(r, dict):
                continue
            cells = r.get("cells") if isinstance(r.get("cells"), dict) else r
            out += [v for k, v in cells.items()
                    if k not in ("source", "page", "cells") and not str(k).startswith("_")]
    return [v for v in out if v is not None and str(v).strip()]


def lost_row_lines(lines, page_no, values) -> list:
    """Run S, 1c: the ROW LINES of one page none of whose figures is held by
    `values` - conservation's reading of what an answer left out, used to
    ask for exactly those rows before any reason is raised."""
    import conservation as CV
    holder = CV.Holder(values)
    by_line = {}
    for t in CV.structural_tokens([lines], [page_no]):
        if t.role == "row":
            by_line.setdefault(t.line, []).append(holder.holds(t))
    # lost: fewer than half of the line's figures are anywhere in the answer
    # (one coincidence - a 0.00, an amount another row also has - does not
    # make a line read)
    return [ln for ln, held in by_line.items() if held and sum(held) * 2 < len(held)]


def recover_lost_pages(ask, parsed, slots, pages, page_lines, page_images, nums,
                       inventory, doc_type, notes, not_recovered=None):
    """Overnight A4: ask each page whose rows the answer lost, on its own.

    A page qualifies for a band when the inventory counts at least 2
    candidate rows of the band's kind on it, the page prints the band's
    headings or directly follows a page that does, and the answer holds
    none of its rows or fewer than half. Calls are capped by
    PAGE_RECOVERY_MAX_CALLS (default 4; 0 turns recovery off). A page's
    recovered rows replace its rows only when there are more of them; every
    band's rows are then put back in page order.

    Run N, N6 (review A4): a qualifying page past the cap is never silently
    left out. (file page, [table names], candidate rows) is appended to
    `not_recovered` for the caller to raise as a NEEDS-ATTENTION reason."""
    import llm_contract as C
    import source_inventory as SI

    cap = int(C.setting("PAGE_RECOVERY_MAX_CALLS", 4) or 0)
    if cap <= 0:
        return parsed
    all_lines = flatten_pages(page_lines)
    want = {}                                   # page index -> [band]
    current = {}
    answer_values = _answer_values(parsed)
    lost_lines = {}                             # page index -> [line text]
    # RUN T18: two tables with the SAME headings (deposits, withdrawals): what
    # the first answer put in one of them, the other has not lost
    def alike(t):
        return [o for o in slots["tables"] if o is not t and table_headers(o) == table_headers(t)]

    import row_coverage as RC
    by_page = {}
    for name, n, miss in RC.lost(page_lines, nums, [
            {"name": t["name"], "headers": table_headers(t),
             "rows": [(_row_file_page(r, all_lines, page_lines, nums), _row_text(r))
                      for r in _table_rows_of(parsed, t, slots)]} for t in slots["tables"]],
            [_row_text(f) for f in (parsed.get("fields") or {}).values() if isinstance(f, dict)]
            if isinstance(parsed.get("fields"), dict) else ()):
        if len(miss) >= 2 and (inventory["pages"].get(n) or {}).get("origin") in (None, "native"):
            by_page.setdefault(n, {})[name] = miss
    for t in slots["tables"]:
        kind = SI.band_kind(t)
        rows = _table_rows_of(parsed, t, slots)
        current[t["name"]] = rows
        if not rows:
            # a table missing WHOLE is the second request's job (one targeted
            # call, then NEEDS_ATTENTION); recovery is for a LOST PAGE of a
            # table that did come back
            continue
        got = {}
        for r in rows:
            n = _row_file_page(r, all_lines, page_lines, nums)
            got[n] = got.get(n, 0) + 1
        prev = False
        for k, n in enumerate(nums):
            lines = page_lines[k] if k < len(page_lines) else []
            cand = (inventory["pages"].get(n) or {}).get(f"{kind}_rows", 0)
            # Run Q, Q2: a line of k side-by-side groups is k printed records
            import column_groups as CG
            grouped = sum(len(g["records"]) for g in CG.find_groups(lines)
                          if not CG.is_balance_block(g))
            if grouped > cand:
                cand = grouped
                inventory["pages"].setdefault(n, {})[f"{kind}_rows"] = cand
            here = SI.page_has_band(lines, t)
            if cand >= 2 and (here or prev) and got.get(n, 0) * 2 < cand:
                want.setdefault(k, []).append(t)
            elif (here or prev) and got.get(n, 0) < cand:
                # Run S, 1c: a dense page read in part - the page prints more
                # rows of this band's kind than the answer holds for it, and
                # two or more row lines have under half their figures in the
                # answer (a form's box lines are not this band's rows)
                if k not in lost_lines:
                    lost_lines[k] = lost_row_lines(lines, n, answer_values)
                if len(lost_lines[k]) >= 2:
                    want.setdefault(k, []).append(t)
            if t["name"] in by_page.get(n, {}) and t not in want.get(k, []):
                want.setdefault(k, []).append(t)
                lost_lines.setdefault(k, []).extend(
                    x for x in by_page[n][t["name"]] if x not in lost_lines.get(k, []))
            prev = here or (prev and cand > 0)
    if not want:
        return parsed
    tables = parsed.get("tables")
    if not isinstance(tables, dict):
        tables = parsed["tables"] = {}
    if not_recovered is not None:
        for k in sorted(want)[cap:]:
            n = nums[k]
            cand = max((inventory["pages"].get(n) or {}).get(
                f"{SI.band_kind(t)}_rows", 0) for t in want[k])
            not_recovered.append((n, [t["name"] for t in want[k]], cand))
            notes.append(f"page {n}: not recovered - PAGE_RECOVERY_MAX_CALLS "
                         f"({cap}) was reached")
    for k in sorted(want)[:cap]:
        n = nums[k]
        sub = {"fields": [], "tables": want[k]}
        p = build_prompt(sub, [pages[k]], doc_type) + (
            f"\n\nRECOVERY REQUEST. Your previous answer left out the rows printed "
            f"on page {n} of {len(nums)}. This is page {n} sent on its own. "
            f"Return every row printed on THIS page; a heading row reprinted at "
            f"the top of the page is not a row."
            + (("\nThese lines of the page were not in your answer: "
                + "; ".join(repr(x) for x in lost_lines[k][:15])
                + (f" (and {len(lost_lines[k]) - 15} more)" if len(lost_lines[k]) > 15
                   else "") + ".") if lost_lines.get(k) else "")
            + CG.prompt_hint([page_lines[k]] if k < len(page_lines) else []))
        img = [page_images[k]] if k < len(page_images) and page_images[k] else []
        exp = {t["name"]: (inventory["pages"].get(n) or {}).get(
            f"{SI.band_kind(t)}_rows", 0) for t in want[k]}
        got_parsed, _resp = ask(p, sub, f"recover:page {n}", images=img,
                                text=pages[k], expect=exp)
        if not isinstance(got_parsed, dict):
            notes.append(f"page {n}: recovery request returned no usable answer")
            continue
        for t in want[k]:
            heads = table_headers(t)
            new = []
            for r in _table_rows_of(got_parsed, t, {"tables": want[k]}):
                cells = r.get("cells") if isinstance(r.get("cells"), dict) else r
                if _echoed_header(cells, heads):
                    continue
                # Run G review (batch 1, item 5): a row is recovered only if
                # its line is printed on THIS page; an answer repeating
                # another page's rows recovers nothing
                at = _row_file_page({**r, "page": 0}, all_lines, page_lines, nums)
                if at is not None and at != n:
                    continue
                new.append({**r, "page": k + 1})
            old = current[t["name"]]
            mine = [r for r in old if _row_file_page(r, all_lines, page_lines, nums) == n]
            if len(new) <= len(mine):
                notes.append(f'{t["name"]}: recovery request for page {n} added no rows')
                continue
            # RUN T18: a row a table with the same headings already holds is
            # that table's, not a row this one lost
            def words(r):
                return sorted(RC._toks(r.get("source") or _row_text(r, quote=False)))
            own = [words(r) for r in _table_rows_of(parsed, t, slots)]
            held = [words(r) for o in alike(t) for r in _table_rows_of(parsed, o, slots)]
            held = [x for x in held if x not in own]
            # a scan is read a little differently each time: one word may differ
            slack = int((inventory["pages"].get(n) or {}).get("origin") not in (None, "native"))
            fresh = []
            for r in new:
                x = words(r)
                x = x if x in held else next(
                    (h for h in held if slack and len(h) == len(x) > 3
                     and RC._overlap(h, x) >= len(x) - 1), None)
                if x is not None:
                    held.remove(x)
                else:
                    fresh.append(r)
            new = fresh
            if len(new) <= len(mine):
                notes.append(f'{t["name"]}: recovery request for page {n} added no rows')
                continue
            kept = [r for r in old if not any(r is m for m in mine)]
            current[t["name"]] = kept + new
            notes.append(f'{t["name"]}: {len(new) - len(mine)} row(s) recovered from '
                         f"page {n} by a page-targeted request")
    for t in slots["tables"]:
        rows = current[t["name"]]
        order = {id(r): (_row_file_page(r, all_lines, page_lines, nums) or 0, i)
                 for i, r in enumerate(rows)}
        rows = sorted(rows, key=lambda r: order[id(r)])
        if t["name"] not in tables and len(tables) == 1 and len(slots["tables"]) == 1:
            tables.pop(next(iter(tables)))          # the model renamed the table
        tables[t["name"]] = rows
    return parsed


def output_cap(slots, expected_rows, lines=0) -> int:
    """maxOutputTokens for one call, sized from what the page holds.

    A fixed cap is too small for a dense statement once thinking spends part
    of it (on gemini-2.5 thinking tokens count against the cap), and a cap
    the answer cannot reach costs nothing. Estimated: ~80 tokens per field
    answer, and per expected row ~60 + 20 per column; added to the base.

    RUN T17: `lines` are the printed lines of the pages asked about. A list of
    names and addresses prints no date and no amount, so no row was expected
    of it: its answer was cut at the base cap, thrown away, and paid for again
    in full. The widest table is now given room for every line."""
    import llm_contract as C
    base = int(C.setting("GEMINI_MAX_OUTPUT_TOKENS", 8192))
    est = 300 + 80 * len(slots.get("fields") or [])
    for t in slots.get("tables") or []:
        rows = max(int((expected_rows or {}).get(t["name"], 0) or 0), 5)
        est += rows * (60 + 20 * len(table_headers(t)))
    wide = max((len(table_headers(t)) for t in slots.get("tables") or []), default=0)
    if wide:
        est = max(est, 300 + 80 * len(slots.get("fields") or []) + int(lines or 0) * (60 + 20 * wide))
    return min(65536, base + est)


# ══════════════════════════════════════════════════════════════════════════════
# GROUNDING
# ══════════════════════════════════════════════════════════════════════════════

_EMAIL = re.compile(r"[^\s@]+@[^\s@]+\.[A-Za-z]{2,}")
# Run Q Phase 2 (jobs 72, 73): bounded by non-digits. Unbounded, every run of
# 10+ digits "contained" a phone - batch 600000000412, invoice 01112520260301 -
# and ~322 cells of two real jobs were Low as "more than one piece".
_PHONE = re.compile(r"(?<!\d)\(?\d{3}\)?[\s.\-]?\d{3}[\s.\-]?\d{4}(?!\d)")


def _single_datum(value, label):
    """One cell, one piece of information.

    A value carrying an email, a phone number or a pipe alongside something
    else is two data crammed into one cell — 'Mr. Robert Chen –
    rchen@apex.com' where the slot asked for a contact name. It reads as
    plausible, which is exactly why it must not be called high confidence.
    A slot that ASKS for an email or a phone may of course contain one.
    """
    v = str(value or "")
    lab = str(label or "").casefold()
    if "|" in v:
        return False
    if _EMAIL.search(v) and not any(w in lab for w in ("email", "e-mail", "mail")):
        return False
    if _PHONE.search(v) and not any(w in lab for w in ("phone", "tel", "mobile",
                                                       "fax", "contact no")):
        # A3: an IDENTIFIER slot (`Box d Control Number` = 0000004410 ABC)
        # holds a long digit run by definition; it is not a phone number.
        if not (_ID_LABEL_HEAD.search(lab) and not _EMAIL.search(v)):
            return False
    return True


# ── a scalar label holding a scalar wrapped in prose (I11) ───────────────────
#
# Round 2 run 9 answered "Contract End Date" with "the last day of October
# 2020" — a sentence fragment, and wrong besides: the bill says the agreement
# expires on the meter read date FOLLOWING that day. Every check passed. The
# words really are printed on page 3, so `verify_span` grounds them; there is
# no pipe, no email and no phone, so `_single_datum` passes; the cell came back
# HIGH and unflagged and the fragment was written into the sheet.
#
# WHAT THIS IS NOT. It is not "return a parsed value or return nothing". That
# strict reading was measured across every recorded answer in the repo and
# BLANKS 24 of the 849 scalar values written today — 19 of them legitimate date
# ranges, because a period field holds two dates when the document prints two:
#
#     Pay Period      April 1–30, 2024
#     Period          March 15–22, 2024
#     Billing Period  Aug 12, 2020 to Sep 11, 2020
#
# Twenty-three correct values destroyed to catch one wrong one is the trade
# already refused for the strict span rule (see the NOTE below and
# DECISION-LOG §2, where it demoted 250 correct cells to reach a WORSE number).
# So the value is KEPT, demoted and flagged — the same trade as a misplaced
# value and an overprinted one. A visible wrong cell beats an invisible missing
# one, and which half of a sentence was wanted is not knowable here either.
#
# THREE CONDITIONS, ALL REQUIRED, and each one is what keeps a real template out
# of the net:
#
#   1. the LABEL implies a scalar — and a label naming prose beats every other
#      word in it, because "Charge Description" is a description and "Payment
#      Terms" are terms;
#   2. the value CONTAINS a token of that kind. "No date at all" deliberately
#      does not fire: that is where a band's label column lives — a column
#      headed "CURRENT ASSETS" holds account names, not amounts;
#   3. what is left over is PROSE — a lowercase closed-class English word that
#      is not one of the kind's own connectors. "shares" and "par" in "Common
#      Stock (100 shares @ $1,000 par)" are ordinary words, not function words,
#      so a balance sheet's equity line survives; "the" and "of" in "the last
#      day of October 2020" are not.
#
# ⚠ THE WORD LISTS ARE ENGLISH, so THE RULE IS SILENT ON A NON-ENGLISH
# DOCUMENT. A French date field holding "le dernier jour d'octobre 2020" is not
# caught: "octobre" is not in `_MONTHS`, so condition 2 fails and nothing fires.
# That is a gap, not a safeguard, and it is stated rather than papered over —
# the same class of limit `_VALUE_KW` was deleted for. Being silent is the right
# failure for an English-only rule (it demotes nothing it cannot read), but it
# must not be mistaken for coverage.

#: A label naming PROSE wins over every other word in it.
_PROSE_LABEL = re.compile(
    r"\b(description|desc|particulars|narration|notes?|comments?|remarks?|memo"
    r"|terms|method|status|name|address|title|type|category|purpose"
    r"|instructions?|message|label|holder|words|signature|line)\b", re.I)
_DATE_LABEL = re.compile(
    r"\b(date|dated|period|expiry|expires|expiration|maturity|dob|birth)\b",
    re.I)
_AMOUNT_LABEL = re.compile(
    r"\b(amount|amt|total|subtotal|balance|price|cost|fee|fees|charge|charges"
    r"|tax|vat|gst|discount|salary|wage|wages|gross|deduction|deductions"
    r"|deposit|payable|receivable|earnings|income|revenue|expenses?|profit"
    r"|loss|equity|assets?|liabilit(?:y|ies)|debit|credit|pay)\b|\$", re.I)
_COUNT_LABEL = re.compile(
    r"\b(qty|quantity|count|hours|hrs|days|percent|pct|number of|no of)\b|%",
    re.I)
#: `labels_an_identifier` (extract.py) asks the same question for a different
#: job — is this digit run a quantity or something you quote — and matches the
#: word ANYWHERE. Here it must be the label's HEAD, because "Account Number" is
#: an identifier and "Account Holder" is a person.
_ID_LABEL_HEAD = re.compile(
    r"(id|ids|no|nos|num|number|#|code|ref|reference|nmls|ein|ssn|tin|itin"
    r"|routing|aba|acct|licen[cs]e|policy|serial|iban|swift|zip|postcode"
    r"|postal)\b[\s:.)*]*$", re.I)

_MONTHS = r"jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec"
_DATE_TOKEN = re.compile(
    r"\d{1,4}[/.-]\d{1,2}(?:[/.-]\d{1,4})?"
    r"|(?:" + _MONTHS + r")[a-z]*\.?\s+\d{1,2}(?:st|nd|rd|th)?,?\s*\d{0,4}"
    r"|\d{1,2}(?:st|nd|rd|th)?\s+(?:" + _MONTHS + r")[a-z]*\.?,?\s*\d{0,4}"
    r"|(?:" + _MONTHS + r")[a-z]*\.?\s+\d{4}"
    r"|\d{1,2}\s*[-–]\s*\d{1,2},?\s*\d{4}", re.I)
_NUMBER_TOKEN = re.compile(
    r"\(?\s*[-+]?\s*[$£€₹¥]?\s*\d[\d,  ]*(?:\.\d+)?\s*\)?\s*"
    r"(?:%|usd|eur|gbp|cad|aud|kwh|kw|hrs?|hours?|days?)?", re.I)
_ANY_TOKEN = re.compile(r"[A-Za-z0-9][A-Za-z0-9./#*-]*")

#: What a kind's own notation may legitimately leave behind. A RANGE is the
#: reason this exists: a period field holds two dates joined by a word.
_CONNECTORS = {
    "date": {"to", "through", "thru", "and", "until", "till"},
    "amount": {"cr", "dr", "usd", "eur", "gbp", "each", "per"},
    "number": {"each", "per", "hr", "hrs", "hours", "days", "kwh", "kw",
               "units", "unit", "pcs"},
    "id": set(),
}

#: CLOSED-CLASS English words — determiners, prepositions, conjunctions,
#: pronouns, auxiliaries. An open-class word ("shares", "par", "Inventory") is
#: what an ordinary short value is made of; a function word is what a SENTENCE
#: is made of, and a sentence is what does not belong in a date cell.
_FUNCTION_WORDS = {
    "the", "a", "an", "this", "that", "these", "those", "my", "your", "his",
    "her", "its", "our", "their",
    "of", "on", "in", "at", "for", "to", "from", "by", "with", "into", "onto",
    "upon", "over", "under", "after", "before", "during", "until", "till",
    "within", "without", "between", "among", "about", "through", "across",
    "per", "via", "than", "since", "against", "toward", "towards",
    "and", "or", "but", "nor", "if", "unless", "whether", "because", "so",
    "as", "while", "when", "where", "which", "who", "whom", "whose", "what",
    "is", "are", "was", "were", "be", "been", "being", "am", "will", "shall",
    "would", "should", "may", "might", "can", "could", "must", "do", "does",
    "did", "has", "have", "had",
    "not", "no", "any", "all", "each", "every", "such", "same", "other",
    "both", "either", "neither",
    "it", "they", "them", "he", "she", "we", "you",
}
_WORDS = re.compile(r"[A-Za-z]{2,}")


def scalar_kind(label):
    """'date' | 'amount' | 'number' | 'id' | None — what the LABEL promises.

    Precedence is the same shape as `labels_an_identifier`'s: the more specific
    class wins, and a label naming prose beats them all.
    """
    lab = str(label or "")
    if not lab.strip() or _PROSE_LABEL.search(lab):
        return None
    if _DATE_LABEL.search(lab):
        return "date"
    if _AMOUNT_LABEL.search(lab):
        return "amount"
    if _COUNT_LABEL.search(lab):
        return "number"
    if _ID_LABEL_HEAD.search(lab):
        return "id"
    return None


def prose_in_a_scalar(value, label):
    """(True, why) when a scalar-implying label holds a scalar WRAPPED IN PROSE.

    Read the block above before changing any of this, in particular why "no
    scalar at all" deliberately does not fire and why the value is kept.
    """
    kind = scalar_kind(label)
    v = str(value or "").strip()
    if not kind or not v:
        return False, ""
    if kind == "date":
        tokens = [m.group(0) for m in _DATE_TOKEN.finditer(v)]
    elif kind in ("amount", "number"):
        tokens = [m.group(0) for m in _NUMBER_TOKEN.finditer(v)]
    else:
        tokens = [m.group(0) for m in _ANY_TOKEN.finditer(v)]
    if not tokens:
        return False, ""                      # condition 2 — see the block above
    residue = v
    if kind != "id":
        for t in sorted(tokens, key=len, reverse=True):
            residue = residue.replace(t, " ", 1)
    prose = [w for w in _WORDS.findall(residue)
             if w.islower() and w in _FUNCTION_WORDS
             and w not in _CONNECTORS[kind]]
    if not prose:
        return False, ""
    return True, (f"this cell asks for a {kind} and the answer is a sentence "
                  f"with one in it ({' '.join(sorted(set(prose)))}) — the "
                  f"value written is the model's phrasing, not the "
                  f"document's {kind}")


# NOTE: a rule requiring the value to be the whole span, or set off in it by a
# separator, was tried and rejected. It was meant to catch a value truncated at
# a line break ("NEXUS GLOBAL TRADING" where the letterhead continues "LLC").
# It demoted 250 correct cells to reach 98.4% — worse than the 99.5% without
# it — because a correct value read off a line ("First National Bank of New
# York" from "...BANK OF NEW YORK ACCOUNT STATEMENT") is structurally identical
# to a truncated one. Nothing in the span distinguishes them.


# ── the confidence vocabulary ────────────────────────────────────────────────
#
# Defined once in app/core/confidence.py — the engine, the API, the exporters
# and the UI all say the same words. In short:
#
#   HIGH        grounded AND the slot's label was authored by the USER
#   GROUNDED    grounded, but the slot's label was written by the model itself,
#               so nothing independent says the value BELONGS there
#   UNVERIFIED  no text layer existed to check any span against
#   LOW         checked and failed
#
# Read that module's docstring before changing any of this.
from app.core.confidence import (  # noqa: E402
    CONFIDENT_LEVELS, DERIVED, GROUNDED, HIGH, LOW, MEDIUM, UNVERIFIED,
)


_AMOUNT_SHAPE = re.compile(r"\d[\d,]*\.\d{2}(?!\d)")


def is_label_echo(value, row_label) -> bool:
    """The answer is the slot's own label rather than a value.

    "Net Revenue" for the slot labelled "Net Revenue", read off the line
    "Net Revenue $1,951,400". Grounding cannot catch this: the label really is
    in the document, and really is inside the span the value was read from, so
    every check passes and the sheet ends up reading "Net Revenue | Net
    Revenue". It is a distinct failure from a wrong value — nothing was
    extracted at all — and it is treated as no answer rather than written.
    """
    v, l = _flat(value), _flat(row_label)
    if not v or not l:
        return False
    if v == l:
        return True
    # "Total COGS:" / "Total COGS -" — the label with trailing punctuation.
    return v.rstrip(" :-–—") == l.rstrip(" :-–—")


def confidence_for(value, source, label, grounded, inferred=False):
    """(level, reason).

    `inferred=True` when the template was designed by inference rather than by
    the user — the value can then be GROUNDED at best, never HIGH, because
    there is no user-authored slot for it to be the right answer to.
    """
    if not grounded:
        return LOW, "value could not be grounded in the document"
    if not _single_datum(value, label):
        return LOW, "cell carries more than one piece of information"
    # I11 — a scalar label holding a scalar wrapped in prose. Demoted and
    # flagged here rather than blanked at the writer, so the reason travels
    # with the cell through `_flag` like every other demotion.
    prose, why = prose_in_a_scalar(value, label)
    if prose:
        return LOW, why
    return (GROUNDED if inferred else HIGH), ""


def _words_nc(s) -> list:
    """Flattened words with commas dropped (E12)."""
    return _flat(str(s or "").replace(",", " ")).split()


def in_line_order(text, page_texts, page=None, max_lines=8) -> bool:
    """Run E, E12: is `text` printed as an ORDERED SEQUENCE of the page's
    lines — a run of its words on one line, the next run on the very next
    line, and so on — ignoring line breaks and commas?

    That is how an address prints: `14 Weavers Yard` / `Shoreditch` /
    `London E2 7DP` / `United Kingdom`, and on an invoice with FROM and BILL
    TO side by side every one of those lines also carries the other party's
    words, so the address is never a contiguous substring of the text. Three
    or more words, at most `max_lines` consecutive lines, every line used
    contributing a run; a word the page does not print, or the parts out of
    order, fails."""
    want = _words_nc(text)
    if len(want) < 3:
        return False
    try:
        pi = int(page) - 1
    except (TypeError, ValueError):
        pi = -1
    pages = ([page_texts[pi]] if 0 <= pi < len(page_texts or []) else []) + list(page_texts or [])
    for txt in pages:
        lines = [_words_nc(ln) for ln in str(txt or "").splitlines()]
        lines = [ln for ln in lines if ln]
        for i in range(len(lines)):
            k, j = 0, i
            while k < len(want) and j < len(lines) and j < i + max_lines:
                ws, best = lines[j], 0
                for m in range(len(want) - k, 0, -1):
                    run = want[k:k + m]
                    if any(ws[s:s + m] == run for s in range(len(ws) - m + 1)):
                        best = m
                        break
                if not best:
                    break
                k += best
                j += 1
            if k == len(want) and j - i >= 2:
                return True
    return False


def _spaced_match(bare, text):
    """The printed run (with its own spaces) whose characters, spaces
    removed, are `bare` - or None."""
    pat = (r"(?<![0-9a-z])" + r"\s*".join(re.escape(ch) for ch in bare)
           + r"(?![0-9a-z])")
    m = re.search(pat, _flat(text))
    return m.group(0) if m else None


_NIL_MARK = re.compile(r"(?:^|\s)(?:\$\s*)?(?:-{1,2}|–|—|\.00|0\.00)(?=\s|$)")


def _is_zero(key) -> bool:
    try:
        return float(str(key).replace(",", "")) == 0.0
    except (TypeError, ValueError):
        return False


def _as_printed_apart(value, span, siblings=()) -> bool:
    v, text = value.split(), span.split()
    beside = {str(s).strip() for s in siblings if str(s or "").strip()}
    for i in range(len(text) - len(v) + 1):
        if text[i:i + len(v)] != v:
            continue
        if len(v) > 1 and not re.search(r"[.,$£€]", value):
            return True
        if len(v) == 1 and i and text[i - 1] in beside:
            return True
    return False


def printed_by_its_label(value, label, lines) -> bool:
    """RUN T17: the model quoted a neighbouring line, but the page prints this
    value ONCE, right after this very label (`Due: 18/07/2025`)."""
    import label_check as L
    spans = L._spans(value, lines or [])
    if len(spans) != 1 or len(L._flat(value)) < 4:
        return False
    n, i, _j = spans[0]
    left = L.left_label(lines[n], i)
    return bool(left) and (L._is(left, L._names(label)) or bool(L._words(left))
                           and L._words(left) <= L._words(label))


def verify_span(value, source, page, page_texts, record="", siblings=()):
    """(grounded, reason). An empty answer needs no grounding.

    `record` is the span of document lines this row actually occupies, when
    geometry could tell us. A value the model did not manage to quote — it
    quoted the first line of a four-line W-2 record and the value is on the
    third — is checked against that instead, which is a statement about the
    same record rather than about the document at large. The record span
    stops at the next row's line, so this can never reach into a neighbour.
    """
    if value is None or str(value).strip() == "":
        return True, "empty"
    src = _flat(source)
    if not src and not _flat(record):
        return False, "no source span given"
    if not src:
        source, src = record, _flat(record)

    haystacks = [_flat(t) for t in page_texts]
    try:
        pi = int(page) - 1
    except (TypeError, ValueError):
        pi = -1
    ordered = ([haystacks[pi]] if 0 <= pi < len(haystacks) else []) + haystacks
    if not any(src in h for h in ordered if h) and not in_line_order(
            source, page_texts, page):
        # Run Q, Q4 (job 57): a quote that dropped the PRINTED spaces
        # ("Purch.Doc.40118822" for "Purch. Doc. 40118822") is the same run
        # of characters. Matched with every space removed on both sides, and
        # only for a quote of 8+ characters, so a short fragment cannot hit
        # by accident.
        bare = src.replace(" ", "")
        m = next((m for m in (_spaced_match(bare, t) for t in page_texts) if m), None)             if len(bare) >= 8 else None
        if not m:
            # Run T1, 2b: punctuation between printed words is notation too
            # ("WIRE-OUT" printed, "WIRE OUT" quoted); 8+ letters/digits,
            # at token boundaries
            from perception import loose_find
            m = next((m for m in (loose_find(source, t, 8) for t in page_texts)
                      if m), None)
        if not m:
            return False, "source span not found in document"
        source = m

    # the value must sit inside the span it claims to come from — or, failing
    # that, inside the record that span belongs to.
    #
    # A NUMBER must be a whole printed number, differing only in notation
    # (whitespace, currency symbol, thousands separators, parentheses as
    # minus). It used to be enough for it to be a substring of the span, for
    # its digits to be a substring of the span's digits, or for it to equal a
    # span number rounded to two decimals — so against a printed `$0.04116`,
    # `0.04`, `0.041`, `$40.4` and `4042` all grounded as high: a rounded or
    # truncated answer stored as verbatim, which nothing downstream can undo.
    # The digit rule was also quietly carrying numbers the text layer splits
    # into several words; printed_numbers rejoins those instead.
    key = _number_key(value)
    for span in (source, record):
        if not str(span or "").strip():
            continue
        if key is not None:
            if any(_number_key(tok) == key for tok in printed_numbers(span)):
                return True, ""
            # Run T1, 2b: a trailing minus printed as its own token
            # ("26.08 -"): a NEGATIVE value grounds on that figure. Only in
            # this check - the figure is not counted twice anywhere else.
            if key.startswith("-") and key[1:] in _split_sign_figures(span):
                return True, ""
            # RUN T9 (stage 5): a zero is a value - it grounds on the nil
            # mark the page prints for it (`-`, `--`, an en/em dash, `$ -`)
            # or on `.00`, standing alone in its own span
            if _is_zero(key) and _NIL_MARK.search(str(span)):
                return True, ""
            # RUN T17: a number printed in pieces that is no amount (a
            # telephone `0320 9645`), written exactly as the page spaces it;
            # and a figure the JOINING of two columns hid (`20 239,62` is
            # this row's quantity 20 beside its price 239,62)
            if _as_printed_apart(str(value), str(span), siblings):
                return True, ""
            continue
        val = _flat(value)
        if val and val in _flat(span):
            return True, ""
        # E12: commas are notation in a multi-line value (`Unit 9, Quayside`)
        nc = " ".join(_words_nc(value))
        if nc and len(nc.split()) >= 3 and nc in " ".join(_words_nc(span)):
            return True, ""
        # Run T, 1: SPACING is not content. A text layer glues two printed
        # words ("WIREXFER") and the model writes them apart ("WIRE XFER"),
        # or the other way round; the characters, in order, are the same
        # run. Matched with every space removed on both sides, at token
        # boundaries, for 4+ characters so a fragment cannot hit by chance.
        bare = val.replace(" ", "")
        if len(bare) >= 4 and _spaced_match(bare, span):
            return True, ""
        # Run T1, 2b: and so is PUNCTUATION between printed words - the same
        # letters and digits in the same order, at token boundaries, 4+
        from perception import loose_find
        if loose_find(value, span, 4):
            return True, ""
        # Run T1, 2b: a description WRAPPED past its row's own figures - the
        # first line prints "... STORE 21.70 1,308.47", the next "NBR 131" -
        # is its words in order once the row's FIGURES (amounts, dates, the
        # other cells of the same row) are skipped. Only figures are
        # skipped, never a word, and only inside this span/record.
        words = [t for t in str(span).split() if not _FIGURE_TOKEN.match(t)]
        if len(words) < len(str(span).split()) and loose_find(value, " ".join(words), 8):
            return True, ""
    return False, "value not found inside its own source span"


def _split_sign_figures(span) -> set:
    """Keys of figures printed with a SEPARATE trailing hyphen ("26.08 -")."""
    out = set()
    t = _unify(str(span or ""))
    for m in re.finditer(r"(?<![\w.,])\(?[$€£]?(\d[\d,]*\.\d{1,2})\)?\s+-(?=\s|$)", t):
        k = _number_key(m.group(1))
        if k:
            out.add(k)
    # RUN T9 (stage 5 / 4.9): an OPERATOR minus printed as its own token
    # BEFORE the figure (`- 4,107.00` in an earnings summary)
    for m in re.finditer(r"(?:^|\s)[-−]\s+[$€£]?(\d[\d,]*\.\d{1,2})(?![\d,.]*\d)", t):
        k = _number_key(m.group(1))
        if k:
            out.add(k)
    return out


_FIGURE_TOKEN = re.compile(
    r"^[(\-]?[$€£¥₹]?\d[\d,]*\.\d{1,2}\)?-?$|^\d{1,2}[/.-]\d{1,2}(?:[/.-]\d{2,4})?$")


# ══════════════════════════════════════════════════════════════════════════════
# ONE REGION PER BAND
# ══════════════════════════════════════════════════════════════════════════════
#
# A band describes a SHAPE, and nothing ever chose WHICH region of the document
# carrying that shape it was bound to. The prompt asks for "one object per row
# present in the document" over every page, and every row that came back was
# kept. So the round-2 earnings release's table (page 1) and its operating-earnings table
# (page 2) — same columns, same headings — were written into one band as one
# table (round 2, I1, runs 1-3). The same-page cases that came out right (runs
# 7, 8) were right because of how the model read those pages, not because of
# any check: there was none.
#
# A region here is a PAGE. That is deliberately narrow. Within one page, nothing
# available tells a subtotal gap inside one table from the gap between two
# tables without the row-classification work of I4, and no same-page merge was
# ever observed; every confirmed merge crossed a page.
#
# THE RULE IS STRICT, AND ITS COST IS ACCEPTED. A table that genuinely
# continues onto the next page loses its continuation, visibly — a short table
# can be seen; a merged lookalike cannot. A rule letting a continuation through
# when the next page repeats the column headings was considered and rejected:
# That release's two tables carry IDENTICAL headings, so it would merge the exact
# case it exists to separate.
#
# WHICH REGION: the page the model's answer BEGINS on. Page order is not
# evidence of which table the band describes — the report has the merge going
# "in both directions" under two templates on one document — while the order
# the model answers in is its own reading of the band's meaning. A choice has
# to be made, it is named in the warning, and the warning fires every time more
# than one region matched, whether or not the choice was right.

# ── VALUE-BASED GROUNDING (Run B, B4) ────────────────────────────────────────
#
# `verify_span` checks the QUOTE the model gave and then the value inside it.
# A quote is the model's own rendering of a line, and it is wrong in ways the
# value is not: on a stamped card statement the model quoted lines with the SAMPLE
# watermark's letters in them ("EXAMPLE AIR TICKETS ETravel $412.00"), and once
# the watermark is removed from the text those quotes match nothing - while
# every value in them is printed, plainly, on one line. What has to be on the
# page is the VALUE. So when the quote fails, the line is found from the
# value(s) themselves, and that line becomes the source.

def _line_str(ln) -> str:
    return " ".join(str(w.get("text", "")) for w in ln)


def value_on_line(value, text) -> bool:
    """Is `value` printed on this line, allowing only for notation?"""
    v = str(value or "").strip()
    if not v:
        return False
    key = _number_key(v)
    if key is not None:
        return any(_number_key(tok) == key for tok in printed_numbers(text))
    from dates import parse_date
    d = parse_date(v)
    if d.ok and re.search(r"\d", v):
        for tok in re.findall(r"[0-9A-Za-z]+[/.\-][0-9A-Za-z]+[/.\-][0-9]{2,4}", text):
            dt = parse_date(tok)
            if dt.ok and dt.value == d.value:
                return True
    fv = _flat(v)
    return bool(fv) and fv in _flat(text)


def _split_line_texts(all_lines):
    """RUN T14 F5: the text of every printed line the text layer split in two.

    Words of one printed line whose tops differ by more than the line
    tolerance land on two text-layer lines: a box code printed a few points
    higher than its description (`14C` over `Executive Misc`), a year whose
    last digit is set in another font (`202` + `6`, glyphs touching). Each
    line is joined with a neighbouring line on its page that OVERLAPS it
    vertically, words in x order, and words whose glyphs touch (gap under
    0.6 pt, heights within 20%) are one word. [(joined text, text of the
    line directly below)]; cached on the list object for its lifetime."""
    key = id(all_lines)
    hit = _SPLIT_CACHE.get(key)
    if hit is not None and hit[0] is all_lines:
        return hit[1]
    out = []
    for i in range(len(all_lines) - 1):
        a, b = all_lines[i], all_lines[i + 1]
        if not a or not b or line_page(a) != line_page(b):
            continue
        try:
            at, ab = min(float(w["top"]) for w in a), max(float(w["bottom"]) for w in a)
            bt, bb = min(float(w["top"]) for w in b), max(float(w["bottom"]) for w in b)
        except (KeyError, TypeError, ValueError):
            continue
        if not (bt < ab and at < bb):
            continue
        words = sorted(list(a) + list(b), key=lambda w: float(w["x0"]))
        toks = []
        prev = None
        for w in words:
            h = float(w["bottom"]) - float(w["top"])
            if prev is not None and 0 <= float(w["x0"]) - float(prev["x1"]) < 0.6:
                ph = float(prev["bottom"]) - float(prev["top"])
                if ph > 0 and abs(h - ph) <= 0.2 * ph:
                    toks[-1] += str(w.get("text", ""))
                    prev = w
                    continue
            toks.append(str(w.get("text", "")))
            prev = w
        below = all_lines[i + 2] if i + 2 < len(all_lines) else None
        below = _line_str(below) if below and line_page(below) == line_page(a) else ""
        out.append((" ".join(toks), below))
    if len(_SPLIT_CACHE) > 64:
        _SPLIT_CACHE.clear()
    _SPLIT_CACHE[key] = (all_lines, out)
    return out


_SPLIT_CACHE: dict = {}


def on_split_line(value, source, all_lines) -> bool:
    """RUN T14 F5: `value` is a whole token of a printed line the text layer
    split in two (see `_split_line_texts`), and every word of the quote's
    first line is printed on that same line (or, for a quote running onto
    the next line, on the line directly below it)."""
    if not all_lines or not str(value or "").strip():
        return False
    first = next((p for p in str(source or "").splitlines() if p.strip()), "")
    qw = set(_words_of(first))
    if not qw:
        return False
    vkey = _number_key(value)
    multi = len(str(value).split()) > 1
    for text, below in _split_line_texts(all_lines):
        if not (qw <= set(_words_of(text)) | set(_words_of(below))
                and value_on_line(value, text)):
            continue
        # one word: it must be a WHOLE printed token, never part of one
        if multi or any(_flat(t) == _flat(value)
                        or (vkey is not None and _number_key(t) == vkey)
                        for t in text.split()):
            return True
    return False


def stacked_at_left_edge(value, all_lines, tol=2.0, max_lines=3) -> bool:
    """RUN T14 F5: `value` printed WRAPPED in a table cell - its words start
    a line and continue at the SAME left edge (± `tol` pt) on the next
    line(s) of the page, each line's part a run of adjacent words (`Direct`
    over `Deposit` under a `Document Type` heading, the row's other columns
    printed on the first line only). Two or more words, up to `max_lines`."""
    want = _words_of(value)
    if len(want) < 2 or not all_lines:
        return False
    for i, ln in enumerate(all_lines):
        if not ln:
            continue
        for k, w in enumerate(ln):
            if _words_of(w.get("text"))[:1] != want[:1]:
                continue
            x0, got, j, line, start = float(w["x0"]), [], i, ln, k
            while True:
                run = []
                for q in line[start:]:
                    run += _words_of(q.get("text"))
                    if len(got) + len(run) >= len(want):
                        break
                n = 0
                while n < len(run) and len(got) + n < len(want) and run[n] == want[len(got) + n]:
                    n += 1
                if n == 0:
                    break
                got += run[:n]
                if len(got) == len(want):
                    return j > i                  # really stacked, not one line
                j += 1
                if j >= len(all_lines) or j - i >= max_lines or not all_lines[j] \
                        or line_page(all_lines[j]) != line_page(ln):
                    break
                line = all_lines[j]
                start = next((s for s, q in enumerate(line)
                              if abs(float(q["x0"]) - x0) <= tol), None)
                if start is None:
                    break
    return False


def address_parts_printed(value, all_lines) -> bool:
    """Run F review, E12: every comma-separated part of `value` (two or more)
    is a WHOLE printed line, the lines all on one page within a block of
    len(parts) + 2 consecutive lines. Whole-line equality is the guard: a
    value assembled across side-by-side columns matches no whole line."""
    parts = [p.strip() for p in str(value or "").split(",") if p.strip()]
    if len(parts) < 2:
        return False
    flat = [_flat(_line_str(ln)) for ln in all_lines]
    hits = []
    for p in parts:
        idx = [i for i, t in enumerate(flat) if t == _flat(p)]
        if not idx:
            return False
        hits.append(idx)
    for start in hits[0]:
        page = line_page(all_lines[start])
        lo, hi = start - len(parts) - 2, start + len(parts) + 2
        if all(any(lo <= i <= hi and line_page(all_lines[i]) == page for i in idx)
               for idx in hits[1:]):
            return True
    return False


def label_row_value(value, label, source, all_lines):
    """B1 (overnight): the index of the line printing `value` beneath the
    heading that names `label`, when `source` is a LABEL ROW — a line of
    headings holding no number (job 40: "Beginning balance Withdrawals
    Deposits Ending balance" over "$18,240.12 $10,309.62 ..."). The heading
    is the phrase of adjacent words over the value; it must be the label or
    one of its aliases (engine/aliases.py), "Total" aside. None otherwise."""
    import aliases as AL
    src = _flat(source)
    if not src or printed_numbers(source):
        return None
    idx = next((i for i, ln in enumerate(all_lines) if _flat(_line_str(ln)) == src), None)
    if idx is None:
        return None
    heads = [w for w in all_lines[idx] if str(w.get("text", "")).strip()]
    groups, cur = [], []
    for w in heads:
        if cur and float(w["x0"]) - float(cur[-1]["x1"]) > 8:
            groups.append(cur)
            cur = []
        cur.append(w)
    if cur:
        groups.append(cur)
    names = {AL._norm(x) for x in [label] + AL.aliases_for(label)}
    names |= {re.sub(r"^total\s+", "", n) for n in names}
    key = _number_key(value)
    page = line_page(all_lines[idx])
    for j in (idx + 1, idx + 2):
        if j >= len(all_lines) or line_page(all_lines[j]) != page:
            break
        for w in all_lines[j]:
            t = str(w.get("text", ""))
            hit = (key is not None and any(_number_key(x) == key for x in printed_numbers(t))) \
                or (key is None and _flat(t) == _flat(value))
            if not hit:
                continue
            cx = (float(w["x0"]) + float(w["x1"])) / 2
            g = min(groups, key=lambda g: 0 if float(g[0]["x0"]) <= cx <= float(g[-1]["x1"])
                    else min(abs(cx - float(g[0]["x0"])), abs(cx - float(g[-1]["x1"]))))
            phrase = AL._norm(" ".join(str(x.get("text", "")) for x in g))
            if phrase in names:
                return j
            # the heading's words are all words of the label or an alias
            # ("Deposits" over "Total Deposits and Credits")
            filler = {"total", "and", "of", "the", "for", "&"}
            label_words = {w for n in names for w in n.split()} - filler
            heading = set(phrase.split()) - filler
            if heading and heading <= label_words:
                return j
            return None
    return None


def value_lines(value, all_lines) -> list:
    """Indices of every line on which `value` is printed."""
    return [i for i, ln in enumerate(all_lines or [])
            if ln and value_on_line(value, _line_str(ln))]


def _words_of(text) -> list:
    return [w for w in re.split(r"[^0-9a-z]+", str(text or "").casefold()) if w]


def _box_below(i, value, rest, all_lines, reach=5, slack=20.0):
    """Lines up to `reach` below line `i`, on its page, whose first word of
    `value` starts within the x-span of line i's label words (± `slack`).

    RUN T14 F5: the quote's words on line i may be SEVERAL boxes' labels
    (`FILER'S TIN` and the next box's `OMB No. 1545-2205` on one printed
    line). Each run of adjacent label words is judged as its own box, so one
    box's figure never stops another box's value from being found."""
    lab_all = [w for w in all_lines[i] if set(_words_of(w.get("text"))) & set(rest)]
    runs, cur = [], []
    for w in all_lines[i]:
        # a run breaks at a word that is not the quote's, or at a gap wider
        # than two letter heights (the next box's label on the same line)
        if cur and (w not in lab_all or float(w["x0"]) - float(cur[-1]["x1"]) > 2 * max(
                1.0, float(cur[-1].get("bottom", 0)) - float(cur[-1].get("top", 0)))):
            runs.append(cur)
            cur = []
        if w in lab_all:
            cur.append(w)
    if cur:
        runs.append(cur)
    if len(runs) <= 1:
        return _box_below_run(i, value, lab_all, all_lines, reach, slack)
    return sorted({j for run in runs
                   for j in _box_below_run(i, value, run, all_lines, reach, slack)})


def _box_below_run(i, value, lab, all_lines, reach=5, slack=20.0):
    vw = _words_of(value)
    if not lab or not vw:
        return []
    # the value's longest printed token, separators dropped ("1,000" -> 1000)
    key = max(("".join(_words_of(t)) for t in str(value).split()), key=len)
    if not key:
        return []
    x0 = min(float(w["x0"]) for w in lab)
    x1 = max(float(w["x1"]) for w in lab)
    # the box ends where the label's line prints its next word (the next
    # box's label): a money box right-aligns its amount well past the label
    right = min((float(w["x0"]) for w in all_lines[i]
                 if float(w["x0"]) > x1 and w not in lab), default=float("inf"))
    hi = max(x1 + slack, right)
    # a FORM BOX: its label's line prints no figure inside the box (a table
    # row prints its own amount beside its label: "Opening Balance 100.00")
    if any(re.search(r"\d", str(w.get("text"))) and w not in lab
           and x1 <= float(w["x0"]) < hi for w in all_lines[i]):
        return []
    allowed = set(vw)
    out = []
    for j in range(i + 1, min(i + 1 + reach, len(all_lines))):
        ln = all_lines[j]
        if not ln or line_page(ln) != line_page(all_lines[i]):
            break
        in_box = [w for w in ln if x0 - slack <= float(w["x0"]) < hi]
        if not in_box:
            continue          # a line printing only in other columns
        hit = next((w for w in sorted(in_box, key=lambda w: float(w["x0"]))
                    if key in "".join(_words_of(w.get("text")))), None)
        if hit is not None:
            # the box prints the value with nothing of its own before it - not
            # a row with its own label ("Closing Balance 170.00"); what lies to
            # its right is the next column
            if all(set(_words_of(w.get("text"))) <= allowed for w in in_box
                   if float(w["x0"]) < float(hit["x0"])):
                out.append(j)
            break
        if _BOX_LABEL.match(" ".join(str(w.get("text")) for w in in_box)):
            break             # the next box's own label: this box has ended
    return out


#: a form box's own label: its number, then words ("2 Payer made", "4 Federal")
_BOX_LABEL = re.compile(r"^\d{1,2}[a-z]?\s+[A-Za-z]")


_DATE_SHAPE = re.compile(r"^\d{1,2}[/.\-]\d{1,2}[/.\-]\d{2,4}$")


def ocr_separator_match(value, line_text):
    """Run Q Phase 3, Q4 (g): a DATE value whose digits equal a token of a
    machine-read line, differing only in separators (the OCR layer of job 62
    reads `0831/2018` for 08/31/2018). Dates only: `1,000` and `10.00` share
    their digits and are different amounts."""
    v = str(value or "").strip()
    if not _DATE_SHAPE.match(v):
        return False
    digits = re.sub(r"\D", "", v)
    return any(re.sub(r"\D", "", t) == digits and re.search(r"\d", t)
               for t in re.findall(r"[\d/.\-]{6,}", str(line_text or "")))


def quote_row_lines(value, source, all_lines):
    """Run N, N2 (review B1): the lines the QUOTE's own words identify, or
    None when the quote names no row.

    A quote the page does not hold verbatim still says which row it was read
    from: `Opening Balance 170.00` names the row printing "Opening Balance".
    Its words left over once the value's own are removed (letters only, so a
    figure cannot identify a row) must ALL appear, as whole words, on a line
    for that line to be the quote's row. No such line — a glued line break
    (`YardShoreditchLondon`), a quote that is only the value — and the quote
    names no row (None), which leaves the older re-anchoring rules to judge.
    """
    vw = set(_words_of(value))
    rest = [w for w in _words_of(source)
            if w not in vw and re.search(r"[a-z]", w) and len(w) >= 2]
    if not rest or not all_lines:
        return None
    rows = [i for i, ln in enumerate(all_lines) if ln
            and set(rest) <= set(_words_of(_line_str(ln)))]
    if rows:
        # Run Q Phase 3, Q4 (e): a FORM BOX prints its label on one line and
        # its value on the line below, inside the label's box ("PAYER'S name"
        # / "Livewell Inc.", job 79). The quote joins the two, so the line it
        # names does not print the value; the line directly below does, at
        # the label's own x. A value under another box's label is not one.
        return sorted(set(rows) | {j for i in rows
                                   for j in _box_below(i, value, rest, all_lines)})
    # Run Q, Q4 (review N2 gap): the ROW LABEL itself may wrap - "Opening" /
    # "Balance 100.00". Up to three consecutive lines name the row when
    # together they hold every word and EACH holds at least one of them, so
    # the window is the label and not a label plus an unrelated line. Every
    # line of the window is returned; value_off_its_row then judges the
    # value against that row only, never against wherever else the figure is
    # printed ("Closing / Balance 170.00").
    need = set(rest)
    out = []
    for i in range(len(all_lines)):
        for span in (2, 3):
            win = all_lines[i:i + span]
            if len(win) < span or not all(win):
                continue
            ws = [set(_words_of(_line_str(ln))) & need for ln in win]
            if all(ws) and set().union(*ws) == need:
                out.extend(range(i, i + span))
                # Run S, 3d (job 79 box 4): a FORM BOX whose label wraps over
                # the window prints its value in the box below the window's
                # last line, as Q4 (e) does for a one-line label
                out.extend(_box_below(i + span - 1, value, rest, all_lines))
                break
    return sorted(set(out)) or None


def starts_at_label(value, label, line_text) -> bool:
    """Run S, 3c: the value's first two words are printed DIRECTLY after the
    slot label's last word on this line ("Address: 12 Example Road"), not
    merely somewhere on it - a two-column row also prints the other column's
    label and value. The label's last word is the anchor, or its last two
    when the last is short ("Remit To" -> "remit to"); a template label
    whose last words the page does not print right before the value never
    anchors."""
    words = re.findall(r"[a-z0-9]+", str(label or "").casefold())
    head = str(value or "").split()[:2]
    if not words or not head:
        return False
    # a short last word ("to") is shared by other labels ("Ship To"): the
    # anchor is then the label's last two words ("remit to")
    anchor = (re.escape(words[-2]) + r"\W+" + re.escape(words[-1])
              if len(words[-1]) < 3 and len(words) >= 2 else re.escape(words[-1]))
    pat = (anchor + r"\s*:?\s+" +
           r"\s+".join(re.escape(h.casefold()) for h in head))
    return re.search(pat, str(line_text or "").casefold()) is not None


def label_printed_in(label, line_text) -> bool:
    """RUN T14 V2: the slot label's anchor (taken as `starts_at_label` takes
    it) is printed on this line as a whole word - the quote names this
    field."""
    words = re.findall(r"[a-z0-9]+", str(label or "").casefold())
    if not words:
        return False
    anchor = (re.escape(words[-2]) + r"\W+" + re.escape(words[-1])
              if len(words[-1]) < 3 and len(words) >= 2 else re.escape(words[-1]))
    return re.search(r"\b" + anchor + r"\b", str(line_text or "").casefold()) is not None


def value_off_its_row(value, source, all_lines) -> bool:
    """True when the quote names a row and the value, as a whole token, is on
    none of the lines of that row — a value read from a DIFFERENT row (a
    Closing Balance for an Opening Balance) is never grounded by moving its
    quote to wherever the figure happens to be printed."""
    rows = quote_row_lines(value, source, all_lines)
    if rows is None:
        return False
    quote = set(_words_of(source))
    vwords = set(_words_of(value))
    is_number = _number_key(value) is not None
    for i in rows:
        # the quote may wrap, below its label or above it (EXP-2024-0081
        # prints `... Example Steel, North` over `Purpose: Sampletown`): a
        # neighbouring line is part of the row only when EVERY word on it is
        # the quote's own, never a line carrying another row's label
        # (`Closing Balance 170.00`)
        block = [i]
        # Run Q, Q4 (review N2 gap): a continuation line BELOW may also carry
        # a companion column's text ("Supplier site visit Pacific Steel
        # Code A-17" under "Purpose"). It is still this row's line when it
        # BEGINS with the quote's own words not printed on the label line,
        # in order - the value continuing, then something else beside it.
        # A line carrying another row's label ("Closing Balance 170.00")
        # does not begin with this quote's words and stays out.
        own = [w for w in _words_of(source)
               if w not in set(_words_of(_line_str(all_lines[i])))]
        for step in (-1, 1):
            j = i + step
            while 0 <= j < len(all_lines) and abs(j - i) <= 3:
                ln = all_lines[j]
                if not ln:
                    break
                lw = _words_of(_line_str(ln))
                if not set(lw) <= quote:
                    if step == 1 and j == i + 1 and own and lw[:len(own)] == own:
                        block.append(j)
                    break
                block.append(j)
                j += step
        if any(value_on_line(value, _line_str(all_lines[j])) for j in block):
            return False
        if not is_number and vwords and vwords <= {
                w for j in block for w in _words_of(_line_str(all_lines[j]))}:
            return False           # a text value spelled across its own row
    return True


def reanchor_row(cells, headers, all_lines, claimed=()):
    """The first unclaimed line printing EVERY non-empty value of this row,
    or None. All of them, so a row cannot be anchored by one shared amount."""
    vals = [str(cells.get(h, "") or "").strip() for h in headers]
    vals = [v for v in vals if v]
    if not vals or not all_lines:
        return None
    for i, ln in enumerate(all_lines):
        if i in claimed or not ln:
            continue
        text = _line_str(ln)
        if all(value_on_line(v, text) for v in vals):
            return i
    return None


def page_of(source, page, all_lines, page_lines, line_no=None):
    """The FILE page a value was read from, or None when nothing can say (I2).

    Geometry first, because it is the document's own answer: the line the row
    claimed, else every line the quote could be read from. Only when geometry
    has nothing does the model's page count, and then only mapped from prompt
    numbering to file numbering — the model counts the pages it was shown,
    which is not the file's numbering once a file is split.

    A quote printed on several pages, none of which the model named, gets None
    rather than a guess: a wrong page in a source column is worse than a blank.
    """
    if line_no is not None and all_lines:
        p = line_page(all_lines[line_no])
        if p is not None:
            return p
    mapped = page_for_prompt_page(page_lines, page) if page_lines else None
    if all_lines and str(source or "").strip():
        pages = _pages_of(source_occurrences(all_lines, source), all_lines)
        if len(pages) == 1:
            return next(iter(pages))
        if pages:
            return mapped if mapped in pages else None
    return mapped



def _not_checked(pages, code, say, slots, conf_map, field_fail, field_prov,
                 flagged, row_fail):
    """Run Q (Q4, Phase 2): on `pages` there is no text layer under the
    values, so a span not found there was never checked. A value whose sole
    failure is grounding becomes UNVERIFIED with reason `code`; any other
    failed check stands. Returns how many values moved."""
    lab = {f["ref"]: f["row_label"] for f in slots["fields"]}
    moved = 0
    for ref, lv in list(conf_map.items()):
        pg = (field_prov.get(ref) or {}).get("page")
        if lv == LOW and field_fail.get(ref) == [GROUNDING_FAILED] and pg in pages:
            conf_map[ref] = UNVERIFIED
            field_fail[ref] = [code]
            moved += 1
            for f in flagged:
                if isinstance(f, dict) and f.get("ref") == lab.get(ref):
                    f["reason"] = say
    for k, (r, why) in enumerate(row_fail):
        if r.get("_confidence") == LOW and list(why) == [GROUNDING_FAILED]                 and r.get("_page") in pages:
            r["_confidence"] = UNVERIFIED
            # its columns were never checked, not checked and failed: every
            # reader turns an `_ungrounded` cell Low (review.py, the export)
            r["_unchecked"] = r.pop("_ungrounded", None) or []
            row_fail[k] = (r, [code])
            moved += 1
    return moved

def page_value_page(prov, page_origins, all_lines):
    """The file page a graded value belongs to, for its origin and its page
    gate: the page its provenance records, else the one page its quote can be
    read from, else None. A quote printed on several pages counts as native
    only when every one of them is native.
    """
    prov = prov or {}
    try:
        pg = int(prov["page"]) if prov.get("page") is not None else None
    except (TypeError, ValueError):
        pg = None
    if pg in page_origins:
        return pg
    if all_lines and str(prov.get("source") or "").strip():
        found = _pages_of(source_occurrences(all_lines, prov["source"]),
                          all_lines) & set(page_origins)
        if len(found) == 1 or (found and all(page_origins[p] == "native"
                                             for p in found)):
            return min(found)
    return None


def origin_floor(level):
    """The level a value keeps when its text is a machine's reading.

    A value that passed its checks is UNVERIFIED — never HIGH or GROUNDED,
    because the text it was checked against was itself read by a machine. A
    value that FAILED a check stays exactly what the check said: a measured
    failure is never turned into "no measurement".
    """
    return UNVERIFIED if level in CONFIDENT_LEVELS else level


#: Why a value needs review because a CHECK FAILED — never because of origin.
GROUNDING_FAILED = "grounding_failed"          # the quoted span is not on the page


#: a text value counts as printed on an OCR page when some run of the page's
#: words matches it at least this closely (OCR misreads a letter or two)
OCR_TEXT_MATCH = 0.85


def _compact(t) -> str:
    return re.sub(r"[^a-z0-9]", "", str(t or "").casefold())


def _ocr_prints(value, page_text) -> bool:
    """Is `value` printed on the page, allowing OCR misreads? The best match
    of the value against any same-length window of the page's text."""
    import difflib
    v, t = _compact(value), _compact(page_text)
    if not v:
        return True
    if v in t:
        return True
    n = len(v)
    if n < 4 or len(t) < n:
        return False
    sm = difflib.SequenceMatcher(None, v, "", autojunk=False)
    best = 0.0
    for i in range(0, len(t) - n + 1):
        sm.set_seq2(t[i:i + n])
        if sm.quick_ratio() < OCR_TEXT_MATCH:
            continue
        best = max(best, sm.ratio())
        if best >= OCR_TEXT_MATCH:
            return True
    # a label printed over two lines, figures between its halves: every word
    # of it (3+ letters) is a printed word, misreads allowed
    words = {_compact(w) for w in re.split(r"[\s/\-]+", str(page_text or ""))} - {""}
    toks = [_compact(w) for w in re.split(r"[\s/\-]+", str(value or "")) if len(_compact(w)) >= 3]
    return bool(toks) and all(
        any(w == tk or difflib.SequenceMatcher(None, tk, w).ratio() >= OCR_TEXT_MATCH
            for w in words) for tk in toks)


def merge_geometry(GS, gpages, slots, extracted_fields, field_prov, conf_map, flagged,
                   notes, tables_out, failed, confident, ocr_text=None):
    """RUN T7b (stage 3): the geometry reading of the pages in `gpages`
    ({file page: PageModel page}) merged into the model's answer, in place.
    See engine/geometry_slots.py for the rules. Returns counts."""
    stats = {"geometry_fields": 0, "geometry_kept_over_model": 0, "geometry_only": 0,
             "model_rejected": 0, "sign_flagged": 0, "geometry_rows": 0,
             "geometry_cells_over_model": 0}
    if not gpages:
        return stats
    ocr_text = ocr_text or {}

    def printed(v, pg):
        txt = GS.page_text(gpages, pg) + " " + str(ocr_text.get(pg, ""))
        return _ocr_prints(v, txt)

    label = {f["ref"]: f["row_label"] for f in slots["fields"]}
    gf = GS.read_fields(slots, gpages)
    for f in slots["fields"]:
        ref = f["ref"]
        g = gf.get(ref)
        mv = str(extracted_fields.get(ref) or "").strip()
        mpg = (field_prov.get(ref) or {}).get("page")
        gv = (g or {}).get("value")
        if gv and g["high"] and mv and not re.search(r"\d", gv)                 and GS.compact(mv).startswith(GS.compact(gv)) and GS.compact(mv) != GS.compact(gv)                 and printed(mv, g["page"]):
            # a text value wrapped onto the next printed line: geometry read
            # its first line; the model's reading agrees and goes on with
            # printed words - the longer reading is kept
            stats["geometry_fields"] += 1
            continue
        if gv and g["high"]:
            stats["geometry_fields"] += 1
            if mv and not GS.same(mv, gv):
                stats["geometry_kept_over_model"] += 1
                failed(ref, GS.REVIEW_DISAGREE)
                flagged.append(_flag(label[ref], gv,
                                     f"the page's geometry reads {gv!r} for this slot; the "
                                     f"model read {mv!r} - the geometry value is kept, check "
                                     f"which is right"))
            elif not mv:
                stats["geometry_only"] += 1
            extracted_fields[ref] = gv
            field_prov[ref] = {"source": gv, "page": g["page"], "grounded": True,
                               "machine_read": "geometry"}
            conf_map[ref] = confident
            continue
        if gv and not mv and g.get("note"):
            # read confidently except for one named doubt (a currency sign
            # read as a digit): used where the model gave nothing,
            # unverified, the doubt said. A reading with low OCR confidence
            # or a label printed twice is NOT used (geometry could not).
            stats["geometry_only"] += 1
            why = g["note"]
            extracted_fields[ref] = gv
            field_prov[ref] = {"source": gv, "page": g["page"], "grounded": True,
                               "machine_read": "geometry"}
            conf_map[ref] = UNVERIFIED
            flagged.append(_flag(label[ref], gv, why))
            if g.get("note"):
                stats["sign_flagged"] += 1
            continue
        if gv and mv and g.get("note"):
            # the page's own reading of this slot is in doubt (a currency
            # sign read as a digit): the model's value is not taken as exact
            stats["sign_flagged"] += 1
            if conf_map.get(ref) in CONFIDENT_LEVELS or conf_map.get(ref) == LOW:
                conf_map[ref] = UNVERIFIED
            flagged.append(_flag(label[ref], mv, f"{g['note']}; the model read {mv!r}"))
            continue
        if not mv or mpg not in gpages:
            continue
        # the model's TEXT on a geometry page: printed, or rejected. A figure
        # is left to grounding (an unprinted figure is Low and flagged), as
        # for table rows (RUN T6 D): OCR misreads digits too often to throw
        # a figure away on its reading alone
        if not re.search(r"\d", mv) and not printed(mv, mpg):
            stats["model_rejected"] += 1
            extracted_fields.pop(ref, None)
            field_prov.pop(ref, None)
            conf_map.pop(ref, None)
            flagged.append(_flag(label[ref], mv, "rejected: the page was read by OCR and its "
                                                 "words do not print this text - it was not "
                                                 "written"))
            notes.append(f"{label[ref]}: {mv[:40]!r} rejected - not printed on the page "
                         f"(OCR words)")
            continue
        alt = GS.sign_as_digit(mv.split()[0])
        if alt:
            stats["sign_flagged"] += 1
            if conf_map.get(ref) in CONFIDENT_LEVELS or conf_map.get(ref) == LOW:
                conf_map[ref] = UNVERIFIED
            flagged.append(_flag(label[ref], mv,
                                 f"the first character of {mv.split()[0]!r} may be a currency "
                                 f"sign read as a digit ({alt}) - check the page"))
    # bands: geometry rows first, the model's row text kept only where printed
    gb = GS.read_bands(slots, gpages, table_headers)
    for t in slots["tables"]:
        name = t["name"]
        grows = gb.get(name)
        if not grows:
            continue
        keys = table_headers(t)
        rows = tables_out.get(name) or []
        on_g = [r for r in rows if r.get("_page") in gpages or r.get("_page") is None]
        other = [r for r in rows if r not in on_g]
        used, out = set(), []
        for g in grows:
            gc = g["cells"]
            k0 = next((k for k in keys if str(gc.get(k) or "").strip()), None)
            m = None
            if k0 is not None:
                m = next((r for r in on_g if id(r) not in used
                          and GS.same(r.get(k0), gc.get(k0))), None)
            if m is None:
                stats["geometry_rows"] += 1
                row = {k: gc.get(k) or "" for k in keys}
                row.update({"_confidence": confident,
                            "_source": " | ".join(str(gc.get(k)) for k in keys if gc.get(k)),
                            "_page": g["page"], "_ungrounded": [], "_geometry": True})
                out.append(row)
                continue
            used.add(id(m))
            for k in keys:
                gv, mv = str(gc.get(k) or "").strip(), str(m.get(k) or "").strip()
                if gv and mv and not GS.same(gv, mv):
                    stats["geometry_cells_over_model"] += 1
                    flagged.append(_flag(f"{name}[{len(out)}].{k}", gv,
                                         f"the page's geometry reads {gv!r}; the model read "
                                         f"{mv!r} - the geometry value is kept, check which "
                                         f"is right"))
                    m[k] = gv
                    m["_geometry_disagrees"] = True
                elif gv and not mv:
                    m[k] = gv
            m["_ungrounded"] = [k for k in (m.get("_ungrounded") or []) if not gc.get(k)]
            out.append(m)
        for r in on_g:
            if id(r) in used:
                continue
            # a row geometry did not find: its text must be printed
            for k in keys:
                v = str(r.get(k) or "").strip()
                pg = r.get("_page")
                if v and not re.search(r"\d", v)                         and not printed(v, pg if pg in gpages else next(iter(gpages))):
                    stats["model_rejected"] += 1
                    flagged.append(_flag(f"{name}[{len(out)}].{k}", v,
                                         "rejected: the page was read by OCR and its words "
                                         "do not print this text - it was not written"))
                    r[k] = ""
            if any(str(r.get(k) or "").strip() for k in keys):
                out.append(r)
        tables_out[name] = other + out
    if any(stats.values()):
        notes.append("geometry first (pages read by OCR): " + ", ".join(
            f"{k.replace('_', ' ')} {v}" for k, v in stats.items() if v))
    return stats


def _reject_unprinted_ocr_text(tables_out, extracted_fields, field_prov, conf_map,
                               label_of_slot, all_lines):
    """RUN T6 D: [(ref, value, label)] cleared - text values on OCR-read pages
    that the page's words do not print (see the call site)."""
    text_of = {}
    for ln in all_lines or []:
        pg = line_page(ln)
        text_of[pg] = text_of.get(pg, "") + " " + _line_str(ln)
    out = []
    for name, rows in (tables_out or {}).items():
        for i, r in enumerate(rows):
            if r.get("_origin") not in ("ocr", "pre_ocr"):
                continue
            txt = text_of.get(r.get("_page"), " ".join(text_of.values()))
            for k in list(r.get("_ungrounded") or []):
                v = r.get(k)
                if v and not re.search(r"\d", str(v)) and not _ocr_prints(v, txt):
                    out.append((f"{name}[{i}].{k}", v, f"{name}[{i}].{k}"))
                    r[k] = ""
    # A FIELD is not rejected: a value OCR cannot read at all (handwriting, a
    # signature) is what the model alone can fill; ungrounded, it stays Low
    # and flagged as before. Only a table's row text must come from the page.
    return out


def _regroup_repeated_bands(slots, tables_out, all_lines):
    """RUN T6 D (f): [(note, flagged ref or None, value)].

    Bands whose column headings are the same, in template order, are the
    groups of ONE printed heading line repeated left to right (the k-th
    `Description` on that line heads the k-th band). Each row's first-column
    text is located on the page below that line; the group(s) it is printed
    under say which band(s) it can belong to. A row printed under none of its
    own band's group but under exactly one other band's group moves there
    (unless that band already holds it); a row printed only under other
    groups is removed and flagged. Rows that cannot be located are left as
    they are. TRIGGER: >= 2 bands with identical headings and a page line
    printing the first heading that many times. WRONG FIRE: identical
    headings printed in one column (stacked), not across - no such line,
    nothing moves."""
    out = []
    bands = [t for t in slots.get("tables") or [] if t.get("columns")]
    by_heads = {}
    for t in bands:
        # bands of ONE template row with the same headings, left to right
        key = (t.get("header_row"),
               tuple(_compact(c.get("header") or c.get("key")) for c in t["columns"]))
        by_heads.setdefault(key, []).append(t)
    for (_hr, key), group in by_heads.items():
        if len(group) < 2 or not key or not key[0]:
            continue
        group = sorted(group, key=lambda t: min((c.get("col") or 0) for c in t["columns"]))
        head = key[0]
        line = None
        for ln in all_lines or []:
            hits = [w for w in ln if isinstance(w, dict) and _compact(w.get("text")) == head]
            if len(hits) >= len(group):
                line = (ln, sorted(float(w.get("x0", 0)) for w in hits)[:len(group)])
                break
        if line is None:
            continue
        hl, starts = line
        page, top = line_page(hl), min(float(w.get("top", 0)) for w in hl if isinstance(w, dict))
        spans = [(starts[i] - 2.0, starts[i + 1] - 2.0 if i + 1 < len(starts) else 1e9)
                 for i in range(len(starts))]
        below = [ln for ln in all_lines or [] if line_page(ln) == page and ln
                 and min(float(w.get("top", 0)) for w in ln if isinstance(w, dict)) > top]

        def groups_of(text):
            want = _compact(text)
            found = set()
            if len(want) < 3:
                return found
            for ln in below:
                ws = [w for w in ln if isinstance(w, dict)]
                for i in range(len(ws)):
                    if not _compact(ws[i].get("text")):
                        continue          # a rule or mark read as a character
                    acc = ""
                    for j in range(i, min(len(ws), i + 8)):
                        acc += _compact(ws[j].get("text"))
                        if acc == want:
                            x = float(ws[i].get("x0", 0))
                            found |= {g for g, (a, b) in enumerate(spans) if a <= x < b}
                            break
                        if not want.startswith(acc):
                            break
            return found
        first_col = [t["columns"][0].get("key") or t["columns"][0].get("header") for t in group]
        moves = []
        for bi, t in enumerate(group):
            rows = tables_out.get(t["name"]) or []
            keep = []
            for i, r in enumerate(rows):
                label = r.get(first_col[bi])
                gs = groups_of(label) if label else set()
                if not gs or bi in gs:
                    keep.append(r)
                    continue
                if len(gs) == 1:
                    moves.append((next(iter(gs)), r, t["name"], i, label))
                else:
                    out.append((f"{t['name']}: row {label!r} removed - it is printed under "
                                f"another table's heading, not under this one",
                                f"{t['name']}[{i}].{first_col[bi]}", label))
            tables_out[t["name"]] = keep
        for gi, r, src, i, label in moves:
            dest = group[gi]
            have = {_compact(x.get(first_col[gi])) for x in tables_out.get(dest["name"]) or []}
            if _compact(label) in have:
                out.append((f"{src}: row {label!r} removed - it is printed under the "
                            f"heading of {dest['name']!r}, which already holds it",
                            f"{src}[{i}].{first_col[group.index(next(t for t in group if t['name'] == src))]}",
                            label))
                continue
            nr = {first_col[gi] if k == first_col[group.index(next(t for t in group if t['name'] == src))]
                  else k: v for k, v in r.items()}
            tables_out.setdefault(dest["name"], []).append(nr)
            out.append((f"{src}: row {label!r} moved to {dest['name']!r} - it is printed "
                        f"under that table's heading", None, label))
    return out


def _glyphs_mod():
    import glyphs
    return glyphs


#: RUN T14 F5 / R2: a checkbox answer in words -> the state it claims
_STATE_WORD = {"checked": True, "selected": True, "unchecked": False,
               "not checked": False, "not selected": False}
_STATE_MARKER = {"[x]": True, "[ ]": False, "[]": False}


def _state_marker_before(label, all_lines):
    """(state, line) for the `[X]` / `[ ]` marker printed directly before the
    first words of `label` on a line, or None (no marker there, or two
    markers before the same label saying different things)."""
    want = _words_of(label)[:2]
    if not want:
        return None
    found = []
    for ln in all_lines:
        if not ln:
            continue
        toks = [str(w.get("text", "")) for w in ln]
        for k in range(len(toks)):
            mark = toks[k].strip().casefold()
            if mark == "[" and k + 1 < len(toks) and toks[k + 1].strip() == "]":
                mark, nxt = "[ ]", k + 2
            else:
                nxt = k + 1
            if mark not in _STATE_MARKER:
                continue
            after = _words_of(" ".join(toks[nxt:nxt + 4]))
            if after[:len(want)] == want:
                found.append((_STATE_MARKER[mark], ln))
    if not found or len({s for s, _l in found}) > 1:
        return None
    return found[0]


def _mark_beside(label, all_lines):
    """RUN T6 D: the printed line on which a mark glyph sits directly beside
    the last (or the first) words of an option's label - `third party ✔`,
    `✔ Payment card` - or None. Labels wrapped over lines match on the line
    holding their last words."""
    G_ = _glyphs_mod()
    want = [re.sub(r"[^a-z0-9]", "", w.casefold()) for w in str(label or "").split()]
    want = [w for w in want if w]
    if not want:
        return None
    for ln in all_lines or []:
        toks = [str(w.get("text", "")) for w in ln if isinstance(w, dict)]
        norm = [re.sub(r"[^a-z0-9]", "", t.casefold()) for t in toks]
        for k in (2, 1):
            if len(want) < k:
                continue
            for part, after in ((want[-k:], True), (want[:k], False)):
                for i in range(len(norm) - k + 1):
                    if norm[i:i + k] != part:
                        continue
                    j = i + k if after else i - 1
                    if 0 <= j < len(toks) and G_.is_mark(toks[j]) and toks[j] not in ("x", "X"):
                        return ln
    return None
PLACEMENT_FAILED = "placement_failed"          # under another column, or across a gutter
CONTENT_CHECK_FAILED = "content_check_failed"  # grounded, but not one datum / prose in a scalar
POSSIBLE_MULTIPLE = "possible_multiple_documents"  # one record, more than one cheque?
THIN_TEXT_LAYER = "thin_text_layer"            # Gate 2c: image-covered page, OCR could not check it
OUTLINED_TEXT = "outlined_text"                # Run Q, Q4: the page draws its text as outlines
IMAGE_ONLY = "image_only"                      # Run Q Phase 2: read from a picture with no text layer
ROW_MISMATCH = "row_mismatch"                  # Run Q Phase 3 (Q7): a row disagrees with its printed record
#: Run A, A4.2 — the prefix of a flag on an EMPTY slot the page shows a value
#: for (an unplaced amount beside its label, a form's filled values not
#: placed, a label the model quoted with no value). The flag is what turns the
#: review status `empty` into `empty_flagged`.
EMPTY_FLAGGED = "empty_flagged"
# Family checks' codes (amount_mismatch, checksum_failed, ...) live with their
# validators: cheque_validators.py, registered in validators.py.


def _add(reasons, why):
    if why not in reasons:
        reasons.append(why)


def review_metadata(origin, failures=()):
    """(review_required, review_reasons): owed to the value's origin, then to
    every check it failed or could not complete, in that order."""
    reasons = [] if origin == "native" else [f"{origin}_origin"]
    for why in failures:
        _add(reasons, why)
    return bool(reasons), reasons


def _row_at(tables_out, ref):
    """The row a validator addresses as `<table>_rows[i]`, or None."""
    m = re.fullmatch(r"(.+)_rows\[(\d+)\]", str(ref))
    rows = tables_out.get(m.group(1)) if m else None
    i = int(m.group(2)) if m else 0
    return rows[i] if rows is not None and i < len(rows) else None


def _pages_of(occurrences, all_lines):
    return {p for p in (line_page(all_lines[i]) for i in occurrences)
            if p is not None}


_TOTAL_LABEL = re.compile(r"^\s*(?:grand\s+|sub[- ]?)?totals?\b[\s:]*(?:amount|due)?\s*:?\s*$",
                          re.I)


_ROW_DATE = re.compile(r"^\s*\d{1,2}[/.\-]\d{1,2}([/.\-]\d{2,4})?\s*$|^\s*\d{4}-\d{2}-\d{2}\s*$"
                       r"|^\s*[A-Za-z]{3,9}\.?\s+\d{1,2}(,?\s+\d{4})?\s*$")


def _has_date_or_amount(row, keys) -> bool:
    """Does a row carry a date or an amount of money? A bare integer is
    neither ("NBR 131" is a reference)."""
    for k in keys:
        v = str(row.get(k, "") or "").strip()
        if not v:
            continue
        if _ROW_DATE.match(v):
            return True
        if _number_key(v) is not None and (re.search(r"[.,]\d{1,2}\)?-?\s*$", v)
                                           or re.search(r"[$£€¥₹]", v)):
            return True
    return False


def attach_tail_rows(rows, keys, line_of_row, all_lines=None):
    """(rows, attached) - Run T, 2. A row with no date and no amount, read
    from the line DIRECTLY BELOW the previous row's line, is that row's
    continuation ("NBR 131" printed under a transaction), never a row of its
    own: its values are appended to the row above, column by column. Only in
    a table whose rows carry dates or amounts (at least 60% of them), and only
    with geometry (both lines known), so nothing is merged on a guess. The
    line must START RIGHT OF the row's first word: a section heading or a
    row whose amount is unreadable ("Social Security TBD") starts at the
    table's left margin like every other row, and stays a row.
    `attached`: [(row above, the tail row)]."""
    def _x(ln_no, edge):
        try:
            ln = all_lines[ln_no]
            return float(ln[0][edge]) if ln else None
        except (TypeError, IndexError, KeyError, ValueError):
            return None
    if len(rows) < 2:
        return rows, []
    dated = sum(1 for r in rows if _has_date_or_amount(r, keys))
    if dated < 0.6 * len(rows):
        return rows, []
    out, attached = [], []
    for r in rows:
        prev = out[-1] if out else None
        ln, pl = line_of_row.get(id(r)), line_of_row.get(id(prev)) if prev else None
        if (prev is not None and ln is not None and pl is not None
                and not _has_date_or_amount(r, keys) and _has_date_or_amount(prev, keys)
                and 0 < ln - pl <= 1 + len(prev.get("_tails") or [])
                and _x(ln, "x0") is not None and _x(pl, "x1") is not None
                and _x(ln, "x0") > _x(pl, "x1") + 1.0):
            for k in keys:
                v = str(r.get(k, "") or "").strip()
                if not v:
                    continue
                cur = str(prev.get(k, "") or "").strip()
                prev[k] = f"{cur} {v}" if cur else v
                if k in (r.get("_ungrounded") or []):
                    prev.setdefault("_ungrounded", [])
                    if k not in prev["_ungrounded"]:
                        prev["_ungrounded"].append(k)
            prev.setdefault("_tails", []).append(str(r.get("_source", "") or ""))
            attached.append((prev, r))
            continue
        out.append(r)
    for r in out:
        r.pop("_tails", None)
    return out, attached


_TOTAL_WORD = re.compile(r"\b(totals?|subtotal|sum|net|gross|balance due|amount due)\b", re.I)


def derive_totals(fields, extracted, conf_map, field_prov, tables_out, page_texts):
    """{ref: {"rule": "sum", "table", "column", "rows"}} - Run T, 6. A total
    field the model answered with a figure the page does NOT print (grounding
    failed, and no printed number anywhere equals it) is DERIVED, not Low,
    when it equals the sum of one column of a table's rows to the cent (two
    or more rows). The arithmetic is the check; one column must match, and a
    figure two columns could produce is still derived from the first."""
    from decimal import Decimal, InvalidOperation
    printed = set()
    for t in page_texts or []:
        for tok in printed_numbers(t):
            k = _number_key(tok)
            if k is not None:
                printed.add(k.lstrip("-"))
    out = {}
    for f in fields:
        ref, label = f.get("ref"), str(f.get("row_label") or "")
        v = extracted.get(ref)
        if not v or conf_map.get(ref) != LOW or not _TOTAL_WORD.search(label):
            continue
        key = _number_key(v)
        if key is None or key.lstrip("-") in printed:
            continue
        try:
            target = Decimal(key)
        except InvalidOperation:
            continue
        for tname, rows in (tables_out or {}).items():
            cols = [k for k in dict.fromkeys(k for r in rows for k in r)
                    if not str(k).startswith("_")]
            for col in cols:
                vals = [str(r.get(col, "") or "").strip() for r in rows]
                vals = [x for x in vals if x]
                keys = [_number_key(x) for x in vals]
                if len(keys) < 2 or any(k is None for k in keys):
                    continue
                if sum(Decimal(k) for k in keys) == target:
                    out[ref] = {"rule": "sum", "table": tname, "column": col,
                                "rows": len(keys)}
                    break
            if ref in out:
                break
    return out


_MONEY_TOKEN = re.compile(r"^\(?-?[$£€¥₹]?-?(?:\d{1,3}(?:,\d{3})+|\d+)[.,]\d{2}\)?-?$")


def unasked_amount_columns(bands, rows, line_of_row, all_lines, others=()):
    """Run T, 5 - the headings the page prints over AMOUNT columns this
    template has no column for: [heading]. Read off the document's own
    heading line (`bands.words`): a run of heading words inside no template
    column's span, over which some row of the table prints money.
    Such a column's values are written nowhere, so the caller names it in a
    visible reason instead of dropping it in silence.

    RUN T14 F5: `others` - the heading WORDS of this table and of every
    other table headed on this same heading line (bands printed side by
    side: HOURS AND EARNINGS | TAXES, three deduction bands each headed
    Description / Current / YTD). A phrase made only of such words - or of
    an OCR piece of one, `ings` of `Earnings` - is a side-by-side table's
    own heading or a repeat of this one's, not a column it is missing."""
    words = list(getattr(bands, "words", ()) or ())
    if not words or not rows:
        return []
    spans = list(bands.values())

    def taken(w):
        return any(min(b, float(w["x1"])) - max(a, float(w["x0"])) > 0 for a, b in spans)
    phrases, cur = [], []
    for w in words:
        if taken(w) or not re.search(r"[A-Za-z]", str(w.get("text", ""))):
            if cur:
                phrases.append(cur)
            cur = []
            continue
        if cur and float(w["x0"]) - float(cur[-1]["x1"]) > 8.0:
            phrases.append(cur)
            cur = []
        cur.append(w)
    if cur:
        phrases.append(cur)
    out = []
    # each row's line, and the figures the row's own values hold: a printed
    # amount some value of the row carries (the template calls its column
    # something else) is written, not lost
    pairs = [(all_lines[line_of_row[id(r)]],
              {k.lstrip("-") for k in (_number_key(str(v)) for kk, v in r.items()
                                       if not str(kk).startswith("_")) if k})
             for r in rows if id(r) in line_of_row]
    lines = [ln for ln, _held in pairs]
    if not lines:
        return []
    for ph in phrases:
        x0, x1 = float(ph[0]["x0"]), float(ph[-1]["x1"])
        if others and all(
                (k := _flat(str(w.get("text", "")))) and (k in others or (
                    len(k) >= 3 and any(k in o for o in others)))
                for w in ph):
            continue
        hits = 0
        for ln, held in pairs:
            for w in ln:
                t = str(w.get("text", ""))
                c = (float(w["x0"]) + float(w["x1"])) / 2
                k = _number_key(t)
                if _MONEY_TOKEN.match(t) and x0 - 25 <= c <= x1 + 6 and not taken(w) \
                        and (k is None or k.lstrip("-") not in held):
                    hits += 1
                    break
        if hits:
            # one amount under it is already a value written nowhere: a
            # credits column is often filled on few rows of a statement
            out.append(" ".join(str(w["text"]) for w in ph))
    return out


def fix_stacked(rows, headers, stacked, line_of_row, all_lines):
    """Run T, 4 - [(row, top heading, bottom heading)] swapped. Headings
    printed in two lines over one column ("Tran Date" over "Post Date") are
    two sub-fields of a record two lines tall: the top one's value is printed
    on the record's FIRST line, the bottom one's on its SECOND. When the
    model put each value in the other's sub-field - each found only on the
    other's line - the two are swapped back. Geometry decides; a value printed
    on both lines, or on neither, is left as answered."""
    flat = {_flat(h): h for h in headers}
    done = []
    for s_ in stacked or ():
        top, bot = flat.get(_flat(s_["top"])), flat.get(_flat(s_["bottom"]))
        if not top or not bot:
            continue
        for r in rows:
            ln = line_of_row.get(id(r))
            if ln is None or ln + 1 >= len(all_lines):
                continue
            l1, l2 = _line_str(all_lines[ln]), _line_str(all_lines[ln + 1])
            tv, bv = str(r.get(top, "") or "").strip(), str(r.get(bot, "") or "").strip()

            def where(v):
                if not v:
                    return None
                a, b = value_on_line(v, l1), value_on_line(v, l2)
                return 1 if a and not b else 2 if b and not a else None
            wt, wb = where(tv), where(bv)
            # each value on the OTHER's line (or absent), and at least one seen
            if (wt == 2 or not tv) and (wb == 1 or not bv) and (wt == 2 or wb == 1):
                r[top], r[bot] = bv, tv
                ung = r.get("_ungrounded") or []
                if ung:
                    r["_ungrounded"] = [bot if k == top else top if k == bot else k for k in ung]
                done.append((r, top, bot))
    return done


def order_grouped_rows(rows, headers, all_lines, line_of_row):
    """(rows, moved) - Run T, 3. Records printed in side-by-side column
    groups (`Number Date Amount` x3) are read EACH GROUP TOP TO BOTTOM, THEN
    LEFT TO RIGHT, which is the page's order; the model answers them line by
    line, interleaving the groups. A row's group is where its own values sit
    on its line. When every group is printed sorted by its first column
    (a number or a date), the rows are sorted by it. Rows outside a grouped
    block keep their places. `moved`: how many rows changed position."""
    import column_groups as CG
    if not rows or not all_lines:
        return rows, 0
    groups = CG.find_groups(all_lines)
    if not groups:
        return rows, 0
    from dates import parse_date
    out = list(rows)
    moved = 0
    for g in groups:
        body = set(g.get("body") or [])
        head = all_lines[g["line"]]
        p = len(head) // g["k"]
        starts = [float(head[j * p]["x0"]) for j in range(g["k"])]
        idx = [i for i, r in enumerate(out) if line_of_row.get(id(r)) in body]
        if len(idx) < 2:
            continue

        def band_of(r):
            ln = all_lines[line_of_row[id(r)]]
            vals = {_flat(str(r.get(h, "") or "")) for h in headers if str(r.get(h, "") or "").strip()}
            xs = [float(w["x0"]) for w in ln if _flat(str(w.get("text", ""))) in vals]
            if not xs:
                return 0
            x = min(xs)
            return max((j for j in range(len(starts)) if x >= starts[j] - 4.0), default=0)
        recs = [out[i] for i in idx]
        keyed = sorted(recs, key=lambda r: (band_of(r), line_of_row[id(r)]))

        def sort_key(r):
            v = str(r.get(headers[0], "") or "").strip() if headers else ""
            d = parse_date(v) if re.search(r"\d[/.\-]\d", v) else None
            if d is not None and getattr(d, "ok", False):
                return (0, d.value.toordinal())
            m = re.match(r"^\d+(?:\.\d+)?", v.replace(",", ""))
            return (1, float(m.group(0))) if m else None
        ks = [sort_key(r) for r in keyed]
        if all(k is not None for k in ks):
            per_band = {}
            for r, k in zip(keyed, ks):
                per_band.setdefault(band_of(r), []).append(k)
            if all(v == sorted(v) for v in per_band.values()):
                keyed = [r for _k, r in sorted(zip(ks, keyed), key=lambda t: t[0])]
        for i, r in zip(idx, keyed):
            if out[i] is not r:
                moved += 1
            out[i] = r
    return out, moved


def split_total_rows(rows, keys):
    """(rows, total rows) — a row is the table's OWN TOTAL only when its
    label cell is a total word ("Total", "Subtotal", "Grand Total") AND every
    amount it carries equals the sum of that column over the rows above it
    (since the previous total), to the cent per row. Vocabulary alone is not
    evidence — "Total Fuel" can be a line — and arithmetic alone is not
    either; both, or the row stays (Part 3.5). An ambiguous figure proves
    nothing and keeps the row."""
    from decimal import Decimal

    from amounts import parse_amount
    if not rows or not keys:
        return rows, []
    label = keys[0]
    kept, totals, since = [], [], []
    for row in rows:
        lab = str(row.get(label) or "").strip()
        nums = {}
        for k in keys[1:]:
            txt = str(row.get(k) or "").strip()
            if txt:
                a = parse_amount(txt)
                nums[k] = a.value if a.ok and not a.percent else None
        if _TOTAL_LABEL.match(lab) and since and nums and None not in nums.values():
            sums_ok = True
            for k, v in nums.items():
                col = []
                for r in since:
                    t = str(r.get(k) or "").strip()
                    if not t:
                        continue
                    a = parse_amount(t)
                    if not a.ok or a.percent:
                        col = None
                        break
                    col.append(a.value)
                if not col or abs(sum(col) - v) > Decimal("0.01") * len(col):
                    sums_ok = False
                    break
            if sums_ok:
                totals.append(row)
                since = []
                continue
        kept.append(row)
        since.append(row)
    return kept, totals


_OPENING_LINE = re.compile(
    r"^\s*(?:beginning|opening|previous|starting)\s+balance\b|^\s*balance\s+(?:forward|brought)\b",
    re.I)


def split_opening_rows(rows, keys, field_values):
    """(rows, opening rows) - Run B. A statement prints its opening balance as
    the first line of its transaction table ("09/01 BEGINNING BALANCE
    18,240.12"); it is not a transaction. Such a row is taken out ONLY when
    every amount it carries is already in one of the sheet's own fields (the
    template's Opening Balance), so nothing the reader needs leaves the sheet;
    any other row stays."""
    from amounts import parse_amount
    if not rows or not keys:
        return rows, []
    held = set()
    for v in field_values:
        a = parse_amount(str(v or ""))
        if a.ok and not a.percent:
            held.add(abs(a.value))
    kept, opening = [], []
    for row in rows:
        texts = [str(row.get(k) or "") for k in keys]
        if not any(_OPENING_LINE.match(t) for t in texts):
            kept.append(row)
            continue
        nums = []
        for t in texts:
            a = parse_amount(t.strip()) if t.strip() else None
            if a is not None and a.ok and not a.percent and re.search(r"\.\d{2}\b", t):
                nums.append(abs(a.value))
        if nums and all(n in held for n in nums):
            opening.append(row)
        else:
            kept.append(row)
    return kept, opening


#: A label that CLOSES a table: its own total, a net figure, a closing
#: balance. Broader than `_TOTAL_LABEL` (which must match the whole label,
#: for the arithmetic gate) because here it only decides whether a table
#: has ended at a page break.
_ENDS_TABLE = re.compile(
    r"^\s*(?:grand\s+|sub[- ]?)?totals?\b|^\s*net\s+(?:pay|income|earnings|amount)\b"
    r"|\b(?:ending|closing)\s+balance\b", re.I)

_PAGE_N_OF = re.compile(r"page\s+(\d{1,3})\s*(?:of|/)\s*(\d{1,3})", re.I)


def continued_pages(kept_page, all_lines, headers):
    """Pages after `kept_page` that the DOCUMENT says continue its table
    (Part 3.5): each is numbered as the next page of the same run ("Page 2 of
    5" after "Page 1 of 5") AND reprints the band's own heading line. Both,
    because a heading alone is what two different tables share (the earnings release's
    two earnings tables, round 2 I1), and numbering alone says nothing about
    which table a page holds. Anything less stays a different region."""
    heads = [str(h or "").strip().casefold() for h in headers or [] if str(h or "").strip()]
    if len(heads) < 2 or not all_lines:
        return set()
    by_page = {}
    for ln in all_lines:
        p = line_page(ln)
        if p is not None:
            by_page.setdefault(p, []).append(
                " ".join(str(w.get("text", "")) for w in ln if isinstance(w, dict)))

    def numbered(p):
        for t in by_page.get(p, []):
            m = _PAGE_N_OF.search(t)
            if m:
                return int(m.group(1)), int(m.group(2))
        return None

    def heading(p):
        return any(all(h in t.casefold() for h in heads) for t in by_page.get(p, []))

    out, p = set(), kept_page
    while True:
        a, b = numbered(p), numbered(p + 1)
        if not (a and b and b == (a[0] + 1, a[1]) and heading(p + 1)):
            return out
        out.add(p + 1)
        p += 1


def _heading_on(page, all_lines, headers) -> bool:
    """Does `page` print one line holding every one of the band's headings?"""
    heads = [str(h or "").strip().casefold() for h in headers or []
             if str(h or "").strip()]
    if len(heads) < 2:
        return False
    for ln in all_lines or []:
        if line_page(ln) != page:
            continue
        t = " ".join(str(w.get("text", "")) for w in ln if isinstance(w, dict)).casefold()
        if all(h in t for h in heads):
            return True
    return False


def _line_text(ln) -> str:
    """A visual line's words, casefolded, single-spaced: a comparison key."""
    return " ".join(" ".join(str(w.get("text", "")) for w in ln
                             if isinstance(w, dict)).casefold().split())


def _reprints_block(page, nxt, located, pages_by_row, all_lines) -> bool:
    """Does page `nxt` print again the heading block the band has on `page`
    — the (up to two) lines without an amount directly above the band's
    first row there? The DOCUMENT's own headings, whatever the template calls
    its columns: the earnings release prints "Fourth Quarter  Full Year" over
    "2024 2023 2024 2023" above both of its tables."""
    import source_inventory as SI
    first = None
    for (_c, _s, _p, _k, occ), pages in zip(located, pages_by_row):
        if page in pages:
            idx = [i for i in occ if line_page(all_lines[i]) == page]
            if idx:
                first = min(idx) if first is None else min(first, min(idx))
    if first is None:
        return False
    block = []
    for i in (first - 1, first - 2):
        if i < 0 or line_page(all_lines[i]) != page:
            break
        ln = all_lines[i]
        if any(SI.amount_of(w.get("text", "")) is not None for w in ln
               if isinstance(w, dict)):
            break
        block.append(_line_text(ln))
    if not block:
        return False
    nxt_lines = [_line_text(ln) for ln in all_lines if line_page(ln) == nxt]
    # Overnight A4: a single column-header line reprinted as the FIRST thing
    # on the next page is a running header — the same table, continued
    # (a two-page statement's page 2 opens with "Date Description Debit Credit
    # Balance"). A heading block printed further down the page, under a
    # title or prose of its own, is still a new table (the earnings release).
    if len(block) == 1 and block[0] in nxt_lines[:2]:
        return False
    return any(b in set(nxt_lines) for b in block)


def _date_key(v):
    m = re.match(r"^\s*(\d{1,2})[/.-](\d{1,2})(?:[/.-](\d{2,4}))?\s*$", str(v or ""))
    if not m:
        # RUN T16: a year first, or the month by name, orders too
        t = str(v or "").strip()
        n = re.match(r"^(\d{4})[/.-](\d{1,2})[/.-](\d{1,2})$", t)
        if n:
            return tuple(map(int, n.groups()))
        n = re.match(r"^(\d{1,2})[ -]([A-Za-z]{3})[a-z]*\.?[ ,-]*(\d{2,4})?$", t) or             re.match(r"^([A-Za-z]{3})[a-z]*\.?[ -](\d{1,2})(?:,? +(\d{2,4}))?$", t)
        if n:
            d, mon = (n.group(1), n.group(2)) if n.group(1).isdigit() else (n.group(2), n.group(1))
            k = "janfebmaraprmayjunjulaugsepoctnovdec".find(mon.lower())
            if k >= 0 and k % 3 == 0:
                y = int(n.group(3) or 0)
                return (y + 2000 if 0 < y < 100 else y, k // 3 + 1, int(d))
        return None
    y = int(m.group(3)) if m.group(3) else 0
    y = y + 2000 if 0 < y < 100 else y
    return (y, int(m.group(1)), int(m.group(2)))


def _dates_run_on(located, pages_by_row, last, label) -> bool:
    """RUN T10 (stage 4, a real two-page statement: 11 rows of page 2 left out): a heading
    printed again on the next page opens a NEW table - unless the rows are
    DATED and the dates run on: the rows on both sides carry a date in the
    first column, and the next page's first date is not before the last date
    of the page before (a statement reprints its headings on every page; an
    earnings release's second table of the same shape has no dated rows)."""
    def keys(page_set_pred):
        return [_date_key((cells or {}).get(label))
                for (cells, *_r), pages in zip(located, pages_by_row) if page_set_pred(pages)]
    before = keys(lambda ps: last in ps and len(ps) == 1)
    after = keys(lambda ps: ps == {last + 1})
    if len(before) < 2 or len(after) < 2:
        return False
    # RUN T17: a row or two without a date (an opening balance, the charge and
    # the total at the end) do not make the next page another table: the rows
    # at the break are dated, and nearly all of them are
    if None in before[-2:] or None in after[:2]:
        return False
    if any(sum(k is None for k in ks) > max(2 * (len(ks) > 4), len(ks) // 5) for ks in (before, after)):
        return False
    return after[0] >= before[-1]


_CONTINUED = re.compile(r"\b(?:continued|cont['’]?d|contd|cont\.|carried (?:forward|over))(?:\W|$)", re.I)


def _running_heading(last, nxt, all_lines, headers) -> bool:
    """RUN T16: page `nxt` prints the band's headings again as a RUNNING
    heading - at the top of the page, with nothing above it but lines the page
    before prints too, a page number, or a line saying "continued". The table
    goes on; a title of its own over the headings would be a new table."""
    heads = [str(h or "").strip().casefold() for h in headers or [] if str(h or "").strip()]
    prev = {_line_text(ln) for ln in all_lines or [] if line_page(ln) == last}
    above = []
    for ln in (x for x in all_lines or [] if line_page(x) == nxt):
        t = _line_text(ln)
        if len(heads) >= 2 and (all(h in t for h in heads) or (above and t in prev and sum(
                h in t for h in heads) >= 2)):
            return any(_CONTINUED.search(a) for a in above) or all(
                a in prev or re.fullmatch(r"(?:page)?[\s\d/of-]*", a) for a in above)
        above.append(t)
        if len(above) > 8:
            break
    return False


def _same_top(last, nxt, located, pages_by_row, all_lines) -> bool:
    """RUN T18: everything page `nxt` prints above the band's first row, page
    `last` prints above its own first row (page numbers aside): letterhead,
    table title, headings on however many lines. The same table goes on; a new
    table would say something new."""
    norm = lambda t: re.sub(r"\bpage\s*\d+(?:\s*(?:of|/)\s*\d+)?", "page", t)   # noqa: E731

    def top(page):
        rows = [i for (*_r, occ), ps in zip(located, pages_by_row) if page in ps
                for i in occ if line_page(all_lines[i]) == page]
        if not rows:
            return []
        return [norm(_line_text(all_lines[i])) for i in range(min(rows)) if line_page(all_lines[i]) == page]
    above, before = top(nxt), set(top(last))
    return len(above) >= 2 and all(t in before for t in above)


def select_region(located, all_lines, page_lines, headers=None):
    """(located rows kept, region report or None).

    `located` is [(cells, source, page, key, occurrences)] in the model's
    order. A row's pages are the file pages of every line its source could be
    read from; with no such line, the page the model claimed. A row carrying
    no page at all (no geometry, or a source matching nothing) is never left
    out — nothing says it belongs to another region, and it is already
    ungrounded.

    Kept rows have their occurrences narrowed to the kept page, so a line
    printed on both pages is claimed where the table actually is.
    """
    pages_by_row = []
    for _cells, _source, page, _key, occurrences in located:
        pages = _pages_of(occurrences, all_lines) if all_lines else set()
        if not pages and not occurrences:
            p = page_for_prompt_page(page_lines, page)
            pages = {p} if p is not None else set()
        pages_by_row.append(pages)

    distinct = []
    for pages in pages_by_row:
        for p in sorted(pages):
            if p not in distinct:
                distinct.append(p)
    if len(distinct) < 2:
        return located, None

    # The first row that places itself on exactly one page decides; a row
    # whose source is printed on several pages cannot.
    kept_page = next((next(iter(p)) for p in pages_by_row if len(p) == 1),
                     distinct[0])
    region = {kept_page} | continued_pages(kept_page, all_lines, headers)
    # A BAND CONTINUES ACROSS A PAGE BREAK UNTIL ITS TOTAL LINE (Run A, A8.3).
    # The strict rule above kept one page unless the document numbered its
    # pages, and gave up real rows that simply ran onto the next page — a
    # payslip's `Life Insurance` deduction and three equity lines of a
    # balance sheet were dropped. A table whose rows on its last page do not
    # end in its own total line has not ended: the NEXT page's rows are its
    # continuation. A table that did end there (the earnings release's first earnings
    # table, closed by its own total before the second one starts) keeps the
    # strict rule, and anything left out is still flagged.
    if headers:
        label = headers[0]
        last = max(region)
        while (last + 1) in distinct:
            on_last = [cells for (cells, *_r), pages in zip(located, pages_by_row)
                       if last in pages]
            if not on_last or _ENDS_TABLE.match(
                    str((on_last[-1] or {}).get(label) or "")):
                break
            # A page that prints the band's heading line again opens a NEW
            # table of the same shape (the release's page 2: the operating
            # earnings table under the same five headings). A numbered
            # continuation that reprints it is `continued_pages`' case.
            if ((_heading_on(last + 1, all_lines, headers)
                 or _reprints_block(last, last + 1, located, pages_by_row, all_lines))
                    and not _dates_run_on(located, pages_by_row, last, label)
                    and not _running_heading(last, last + 1, all_lines, headers)
                    and not _same_top(last, last + 1, located, pages_by_row, all_lines)):
                break
            # ...and its rows must LOOK like the band's rows: an amount in a
            # column where the rows before the break carry amounts. The utility bill's
            # page-4 glossary ("Meter Constant", no amount) is not the charges
            # table carrying on.
            import source_inventory as SI
            numeric = {k for c in on_last for k, v in (c or {}).items()
                       if k != label and SI.amount_of(str(v or "")) is not None}
            nxt_rows = [c for (c, *_r), pages in zip(located, pages_by_row)
                        if pages == {last + 1}]
            # RUN T16: a list of words (names, addresses, phones) carries no
            # amounts; its heading line at the top of the next page, over rows
            # as full as its own, is the same list going on
            if not numeric and nxt_rows and _running_heading(last, last + 1, all_lines, headers):
                full = lambda c: sum(bool(str(v or "").strip()) for v in (c or {}).values())   # noqa: E731
                if len(headers) >= 3 and min(map(full, nxt_rows)) >= max(3, max(map(full, on_last)) - 1):
                    region.add(last + 1)
                    last += 1
                    continue
            if not numeric or not nxt_rows or not all(
                    any(SI.amount_of(str((c or {}).get(k) or "")) is not None
                        for k in numeric) for c in nxt_rows):
                break
            region.add(last + 1)
            last += 1
    kept, left_out = [], []
    for row, pages in zip(located, pages_by_row):
        if pages and not (pages & region):
            left_out.append(row)
            continue
        cells, source, page, key, occurrences = row
        if pages:
            occurrences = [i for i in occurrences
                           if line_page(all_lines[i]) in region | {None}]
        kept.append((cells, source, page, key, occurrences))
    if not left_out:
        return located, None
    matched = sorted(region | {p for (row, pages) in zip(located, pages_by_row)
                               if pages and not (pages & region)
                               for p in pages})
    return kept, {"pages": matched, "kept_page": kept_page,
                  "kept_rows": len(kept), "left_out": len(left_out),
                  "left_out_rows": [(c, s) for c, s, *_ in left_out]}


# ══════════════════════════════════════════════════════════════════════════════
# RUN
# ══════════════════════════════════════════════════════════════════════════════

def declare_id_types(grid, slots):
    """`slots` with `id_type` copied from the template grid onto the field
    slots and table columns that declare one. New dicts: the shape (cached on
    the template data) is never mutated."""
    cells = (grid or {}).get("cells") or {}

    def kind(r, c):
        cell = cells.get(f"{r},{c}")
        return cell.get("id_type") if isinstance(cell, dict) else None
    fields = []
    for f in slots.get("fields") or []:
        k = kind(f.get("row"), f.get("col"))
        fields.append({**f, "id_type": k} if k else f)
    tables = []
    for t in slots.get("tables") or []:
        hr = t.get("header_row")
        cols = [({**c, "id_type": kind(hr, c.get("col"))} if kind(hr, c.get("col")) else c)
                for c in t.get("columns") or []]
        tables.append({**t, "columns": cols} if cols != (t.get("columns") or []) else t)
    return {**slots, "fields": fields, "tables": tables}


def template_locale(template_data):
    """The template's locale (`locale` on the template data or its grid), or
    None. A hint for reading numbers and dates, never a guess."""
    td = template_data if isinstance(template_data, dict) else {}
    grid = td.get("layout") if isinstance(td.get("layout"), dict) else {}
    return td.get("locale") or grid.get("locale") or None


def run_slot_extraction(orchestrator, file_path, template_data, binding_map,
                        page_images, doc_text, doc_text_pages, file_type,
                        default_doc_type, start, page_lines=None,
                        page_origins=None, page_numbers=None,
                        widget_values=None, unreadable=None, form_fields=None):
    """Slot-directed extraction for one file. Returns list[DocumentExtractionResult].

    `page_origins` ({file page: "native" | "ocr" | "pre_ocr"}) moves the
    scanned-document floor from the whole document to each value's own page;
    `page_numbers` is the file page of each entry of `doc_text_pages`. A
    caller passing no origins (an image upload, a direct call) keeps the
    whole-document floor exactly as before.
    """
    from orchestrator import DocumentExtractionResult

    file_path = Path(file_path)
    grid = (template_data or {}).get("layout", {}) or {}
    shape = (template_data or {}).get("shape")
    slots = enumerate_slots(grid, shape)
    if shape:
        _log("SLOT", f"{doc_ref(file_path)}: using STORED template shape")
    n_tbl_cols = sum(len(t["columns"]) for t in slots["tables"])
    _log("SLOT", f"{doc_ref(file_path)}: {len(slots['fields'])} field slots, "
                 f"{len(slots['tables'])} table(s), {n_tbl_cols} table columns")

    # Was this template designed by inference rather than by the user? If so no
    # cell can be HIGH — see the confidence vocabulary above.
    inferred = bool((template_data or {}).get("inferred"))
    confident = GROUNDED if inferred else HIGH
    if inferred:
        _log("SLOT", f"{doc_ref(file_path)}: inferred template — cells can be "
                     f"'{GROUNDED}' at best, never '{HIGH}'")

    pages = doc_text_pages or ([doc_text] if doc_text else [])
    if page_origins and len(page_images or []) >= len(pages) and independent_readers():
        _nums = list(page_numbers or range(1, len(pages) + 1))
        _org = {int(k): v for k, v in page_origins.items()}
        pages = [OcrText(t) if _org.get(n) in ("ocr", "pre_ocr") else t
                 for t, n in zip(pages, _nums)] if len(_nums) == len(pages) else pages
    # every OCR page of this document is read by the model from its picture
    # alone (two_readers compares the two readings; a page whose OCR words had
    # to be shown after all clears it)
    independent = any(isinstance(t, OcrText) for t in pages)
    OCR_TEXT_SHOWN.set([])
    import form_fields as FF
    import format_rules as FR
    if form_fields is None and widget_values and str(file_path).lower().endswith(".pdf"):
        try:
            from core.preprocessor import form_field_entries
            form_fields = form_field_entries(file_path)
        except Exception as e:                 # a hint, never fatal
            _log("SLOT", f"form field labels unreadable: {type(e).__name__}")
            form_fields = {}
    _wanted = set(page_numbers or range(1, len(pages) + 1))
    form_entries = [e for pg, es in sorted((form_fields or {}).items())
                    if int(pg) in _wanted for e in es]
    extra = FF.prompt_block(form_entries) if form_entries else ""
    # B2: match by meaning. Said only where it carries information - a slot
    # whose label is not printed but another wording of it is, or aliases the
    # template declares - so a template worded like its document is asked
    # exactly what it was asked before.
    import aliases as AL
    _lines_all = flatten_pages(page_lines) if page_lines else []
    # An INFERRED template's labels were named by the model from this very
    # document: there is no user wording to reconcile.
    wording = [] if inferred else AL.hints(slots, grid, _lines_all)
    extra += AL.prompt_block(wording)
    extra += cheque_bottom_line_hint(default_doc_type, slots, page_origins, file_type)
    extra += column_copy_hint(slots)
    # Run Q, Q2: a table printed in side-by-side column groups is named in
    # the prompt (empty, so the prompt is unchanged, when no page has one)
    import column_groups as CG
    if slots["tables"] and page_lines:
        extra += CG.prompt_hint(page_lines)
    prompt = build_prompt(slots, pages, default_doc_type, extra)

    # ── SOURCE INVENTORY + RESPONSE CONTRACT (Run A, A2/A3) ──
    # What the page holds, counted without the model, and an answer schema
    # in which every slot id and every table key is REQUIRED. Job 15 came
    # back as valid JSON with F1..F8 and no `tables` key, and the absence was
    # read as "no rows".
    import llm_contract as C
    import source_inventory as SI
    nums = list(page_numbers or range(1, len(pages) + 1))
    unread = unreadable or {}
    inventory = SI.build(page_lines or [], nums, widget_values or {},
                         page_origins or {}, unread.get("ocr_failed") or (),
                         unread.get("ocr_zero") or ())
    expected = SI.expected_rows(inventory, slots, page_lines or [], nums)
    sink = C.ATTEMPTS.get()
    attempts = sink if sink is not None else []

    def ask(p, sub, label, images=None, text=None, expect=None):
        tok = C.ATTEMPTS.set(attempts) if sink is None else None
        try:
            with C.section(label):
                parsed, resp = _llm_json(orchestrator, p, _SYSTEM,
                                         images=page_images if images is None else images,
                                         # RUN T16: no text-only second try on a scan - it
                                         # would be the OCR reading confirming itself
                                         text="" if independent else
                                         doc_text if text is None else text,
                                         response_schema=C.response_schema(sub, table_headers),
                                         max_output_tokens=output_cap(
                                             sub, expected if expect is None else expect,
                                             sum(1 for t in pages for ln in str(t).splitlines() if ln.strip())))
                if C.compact_rows():
                    parsed = C.expand_compact_rows(parsed, sub, table_headers)
                return parsed, resp
        finally:
            if tok is not None:
                C.ATTEMPTS.reset(tok)

    # ── HEAVY DOCUMENTS: one PAGE at a time for tables (Run A, A8) ──
    min_pages = int(C.setting("PAGE_CALL_MIN_PAGES", 6) or 0)
    chunked = bool(min_pages and len(pages) >= min_pages and slots["tables"]
                   and page_lines)
    page_failed = {}
    fallback_notes = []          # Run R, R4: said once `notes` exists
    # Run T1, 1a: size the call BEFORE it is made. The estimate counts the
    # lines that print a date or an amount; under 60% of the model's output
    # limit the document goes in one call, exactly as before.
    import call_sizing as CS
    call_strategy = []
    out_limit = CS.output_limit()
    est_tokens = CS.estimate_tokens(len(slots["fields"]),
                                    [_row_budget_cols(slots["tables"])] if slots["tables"] else [],
                                    [CS.page_rows(t) for t in pages])
    oversized = bool(slots["tables"]) and CS.presize() and         not CS.fits_whole(est_tokens, out_limit)
    # Run Q, Q12: A BLANK FILLABLE FORM NEEDS NO MODEL CALL. An expense template
    # (two 1885 x 1457 pt pages, 268 AcroForm widgets, none filled) failed
    # twice on staging after ~42 s with no reason. Every widget is empty and
    # the text layer prints no amount and no dated row - there is nothing to
    # read, so the document is answered "absent" for every slot and finishes
    # through the ordinary gates (blank form, READY) without asking anyone.
    blank_widgets = None
    if str(file_path).lower().endswith(".pdf") and not any(
            v for v in (widget_values or {}).values()):
        try:
            from text_layer import widget_census
            n_w, n_filled = widget_census(file_path)
            if n_w >= 10 and n_filled == 0 and not inventory["totals"].get("amounts") \
                    and not inventory["totals"].get("dated_rows") \
                    and not outlined_pages(file_path):
                # Run Q, Q4: a page DRAWING its text as outlines (the ADP
                # W-2, job 82) prints its values where the text layer cannot
                # see them - never "blank" on the text layer's word alone
                blank_widgets = n_w
        except Exception as e:                       # a shortcut, never fatal
            _log("SLOT", f"widget census unreadable: {type(e).__name__}")
    if blank_widgets:
        _log("SLOT", f"blank fillable form: {blank_widgets} widgets, none filled, "
                     f"no amount on the page - no model call")
        parsed = {"fields": {f["slot_id"]: {"value": "", "source": "", "page": 0,
                                            "status": "absent"}
                             for f in slots["fields"]},
                  "tables": {t["name"]: [] for t in slots["tables"]}}
        resp = None
    elif chunked:
        call_strategy.append(f"page at a time ({len(pages)} pages)")
        parsed, resp, page_failed = page_at_a_time(
            ask, slots, pages, page_lines, page_images or [], nums, inventory,
            default_doc_type, strategy=call_strategy)
    elif oversized:
        call_strategy.append(f"estimated answer {est_tokens} output tokens >= "
                             f"{int(CS.WHOLE_RATIO * 100)}% of the {out_limit} limit: "
                             f"sized page groups")
        _log("SIZING", call_strategy[-1])
        parsed, resp, page_failed = sized_document(
            ask, slots, pages, nums, page_images or [], default_doc_type, call_strategy)
        chunked = isinstance(parsed, dict)
    else:
        call_strategy.append(f"whole document in one call (estimated answer "
                             f"{est_tokens} of {out_limit} output tokens)")
        _log("SIZING", call_strategy[-1])
        parsed, resp = ask(prompt, slots, "fields+tables")
        # Run R, R4 (job 133): a whole-document call that failed TRANSIENTLY
        # - a 5-page merchant statement timed out at 120 s, twice, under the 6-page
        # threshold for page calls - is asked again a page at a time, each
        # call a fifth of the answer. A refused request (400) is ours to fix
        # and is not retried smaller.
        if (not isinstance(parsed, dict) and slots["tables"] and page_lines
                and len(pages) >= 2
                and getattr(resp, "error_kind", None) in C.RETRYABLE_TRANSPORT):
            _log("SLOT", "whole-document call failed "
                         f"({getattr(resp, 'error_kind', None)}) - asking a page at a time")
            parsed, resp, page_failed = page_at_a_time(
                ask, slots, pages, page_lines, page_images or [], nums, inventory,
                default_doc_type)
            if isinstance(parsed, dict):
                chunked = True
                fallback_notes.append("the whole-document call failed (" + (
                    C.failure_story(attempts) or "a transient error")
                    + "); the document was asked a page at a time instead")
        # Run T1, 1a: a whole-document answer that did not fit (MAX_TOKENS,
        # unparseable, a request too long, or the page-at-a-time fallback
        # failing too) is asked again in SIZED pieces - halved down to one
        # page, a page split by row ranges - never the same request again.
        if (not isinstance(parsed, dict) and slots["tables"]
                and CS.splittable_kind(resp)):
            call_strategy.append("whole-document call failed ("
                                 f"{getattr(resp, 'error_kind', None)}): sized pieces")
            _log("SIZING", call_strategy[-1])
            parsed, resp2, page_failed = sized_document(
                ask, slots, pages, nums, page_images or [], default_doc_type,
                call_strategy)
            resp = resp2 or resp
            if isinstance(parsed, dict):
                chunked = True
                fallback_notes.append("the whole-document answer did not fit one "
                                      "call; the document was asked in smaller "
                                      "pieces instead")
    if not isinstance(parsed, dict):
        _log("SLOT", "no parseable response — failing the document")
        from app.api.routes.extract import _fail
        err = str(getattr(resp, "error", "") or "") if resp is not None else ""
        kind = getattr(resp, "error_kind", None) if resp is not None else None
        ours = C.SERVICE_DOWN.get(kind)      # RUN T17: not the document's fault
        why = "Slot extraction returned no usable JSON"
        if resp is not None and not getattr(resp, "success", False):
            why += f" — the model call failed: {err or 'no error given'}"
        failed_r = _fail(file_path.name, ours or why)
        failed_r.extracted_data = {
            "document_state": "FAILED", "failure_kind": kind or C.INVALID_JSON,
            "failure_reason": ours or C.failure_story(attempts) or why,
            "diagnostics": {"attempts": attempts,
                            "usage": C.summarise(attempts),
                            "call_strategy": call_strategy,
                            "inventory": inventory["totals"],
                            "pages": {str(n): "failed" for n in nums}}}
        failed_r.extraction_response = resp
        return [failed_r]

    # ── FORM-FIELD LANE (Run B, B1) ──
    # A filled widget is one value in one box under its own printed label:
    # better evidence than anything the model can pair up from the flattened
    # text. A slot the model left empty, answered with the same value in
    # another notation, or (on a strong match) contradicted, takes the
    # widget's value. It is MACHINE-READ from the file - recorded as such in
    # its provenance and notes - and never reported as missing.
    machine_read = {}
    if form_entries and slots["fields"]:
        answers0 = parsed.get("fields")
        if not isinstance(answers0, dict):
            answers0 = parsed["fields"] = {}
        for f in slots["fields"]:
            entry, strong = FF.match(f["row_label"], form_entries)
            if entry is None:
                continue
            had = _answer_value(answers0.get(f["slot_id"]))
            agrees = bool(had) and FF.same_value(had, entry["value"])
            if had and not agrees and not strong:
                continue                      # a weak match never overrules
            machine_read[f["slot_id"]] = {
                "entry": entry, "model": "" if agrees else had}
            answers0[f["slot_id"]] = {"value": entry["value"],
                                      "source": entry["value"],
                                      "page": entry["page"]}
        if machine_read:
            _log("SLOT", f"{doc_ref(file_path)}: {len(machine_read)} slot(s) "
                         f"filled from the PDF's form fields")

    # Validate BEFORE anything becomes a cell. Missing slot ids whose label
    # the page does not print are not worth a second call — the document
    # simply has no such field.
    # RUN T6 D: an empty table is a miss only when the page has candidate
    # rows this answer's own field values do not account for
    _fv = [((a or {}).get("value") if isinstance(a, dict) else a)
           for a in ((parsed or {}).get("fields") or {}).values()]         if isinstance(parsed, dict) else None
    if _fv is not None:
        expected = SI.expected_rows(inventory, slots, page_lines or [], nums, field_values=_fv)
    contract_first = C.check_answer(parsed, slots, resp, expected)
    C.note_contract(attempts, *C.counts(parsed, slots))
    printed = {f["slot_id"] for f in slots["fields"]
               if any(SI.label_lines(ln, f["row_label"]) for ln in (page_lines or []))}
    retry_ids, retry_tables = [], []
    for fl in contract_first:
        if fl["kind"] == C.MISSING_SLOT:
            retry_ids += [s for s in fl["slots"] if s in printed or not page_lines]
        elif fl["kind"] in (C.MISSING_TABLE, C.EMPTY_TABLE) and not chunked:
            retry_tables += fl["tables"]
    # Empty answers the page contradicts (unplaced amount beside the label,
    # a form's filled values not placed, a label quoted with no value).
    pre = SI.coverage(inventory, slots,
                      {f["ref"]: _answer_value((parsed.get("fields") or {}).get(f["slot_id"]))
                       for f in slots["fields"]
                       if _answer_value((parsed.get("fields") or {}).get(f["slot_id"]))},
                      {t["name"]: [r.get("cells", r) for r in _table_rows_of(parsed, t, slots)]
                       for t in slots["tables"]},
                      parsed.get("fields"), page_lines or [], nums,
                      form_lane=bool(form_entries) or bool(blank_widgets),
                      form_entries=form_entries)
    ref_to_id = {f["ref"]: f["slot_id"] for f in slots["fields"]}
    # B3 (overnight): a fillable form whose every filled figure is already in
    # a cell confirms its empty tables itself — no second request for them.
    form_says_empty = bool(pre.get("form_confirms_empty"))
    if form_says_empty:
        retry_tables = []
    # Run G review (item 8): on a fillable form a band no FILLED box belongs
    # to is confirmed empty by the form — no second request, no reason
    unbacked_tables = set()
    if form_entries:
        unbacked_tables = {t["name"] for t in slots["tables"]
                           if not SI.band_widget_backed(t, form_entries)}
        retry_tables = [n for n in retry_tables if n not in unbacked_tables]
    if form_entries:
        # an empty BOX on a fillable form is the form saying the slot is
        # empty; only a slot a filled widget matches is worth asking again
        def _backed(sid):
            f = next((x for x in slots["fields"] if x["slot_id"] == sid), None)
            if f is None:
                return True
            entry, _strong = FF.match(f["row_label"], form_entries)
            return bool(entry and str(entry.get("value") or "").strip())
        retry_ids = [sid for sid in retry_ids if _backed(sid)]
    retry_ids += [ref_to_id[r] for r in pre["flag_slots"] if r in ref_to_id]
    retry_ids = list(dict.fromkeys(retry_ids))
    retry_tables = list(dict.fromkeys(retry_tables))
    if blank_widgets:
        # Run Q, Q12: every box of the form is empty - nothing to ask again
        retry_ids, retry_tables = [], []
    contract_after = contract_first
    if retry_ids or retry_tables:
        sub = {"fields": [f for f in slots["fields"] if f["slot_id"] in retry_ids],
               "tables": [t for t in slots["tables"] if t["name"] in retry_tables]}
        labels = [f["row_label"] for f in sub["fields"]] + \
                 [f'table "{t["name"]}"' for t in sub["tables"]]
        _log("SLOT", f"{doc_ref(file_path)}: targeted second request for "
                     f"{len(sub['fields'])} slot(s) and {len(sub['tables'])} table(s)")
        p2 = build_prompt(sub, pages, default_doc_type, extra) + (
            "\n\nSECOND REQUEST. Your previous answer left out these, or left "
            "them empty while the page prints a value for them: "
            + "; ".join(labels) + ". The page image is attached. Answer ONLY "
            "these slots and tables. Read every row of each table. If a value "
            "really is not on the page, give \"\" with status \"absent\".")
        parsed2, resp2 = ask(p2, sub, "retry:" + ",".join(
            (["fields"] if sub["fields"] else []) + [t["name"] for t in sub["tables"]]))
        if isinstance(parsed2, dict):
            parsed = C.merge_answers(parsed, parsed2, retry_ids, retry_tables)
            C.note_contract(attempts, *C.counts(parsed2, sub))
        contract_after = C.check_answer(parsed, slots, resp, expected)

    # ── LOST PAGE RECOVERY (overnight A4) ──
    # One call over a two-page statement came back with page 1's 37 rows and
    # nothing of page 2's 11; the gate then reported page 2's amounts and
    # repaired nothing. Before any completeness reason: a page the inventory
    # shows holding rows of a band's kind, with none (or under half) of them
    # in the answer, is asked again ON ITS OWN, at most
    # PAGE_RECOVERY_MAX_CALLS times per document; its rows are merged in page
    # order, a reprinted header row is never a row, and the gate then judges
    # the merged answer — so a page still missing still raises its reason.
    recovered_notes, not_recovered = [], []
    if page_lines and slots["tables"] and not chunked and isinstance(parsed, dict):
        parsed = recover_lost_pages(ask, parsed, slots, pages, page_lines,
                                    page_images or [], nums, inventory,
                                    default_doc_type, recovered_notes,
                                    not_recovered)

    # Declared identifier kinds (`id_type` on a value cell or a table
    # heading) — attached AFTER the prompt is built, so a declaration never
    # changes what the model is asked (Part 1.6).
    slots = declare_id_types(grid, slots)
    by_id = {f["slot_id"]: f for f in slots["fields"]}
    # I2 — where each field value was read from: {ref: {source, page, grounded}}.
    # `grounded` is None when the value never reached span verification (it was
    # set aside for a different reason, which its flag names).
    field_prov = {}
    extracted_fields, conf_map, flagged, notes = {}, {}, [], list(recovered_notes)
    notes.extend(fallback_notes)
    if blank_widgets:
        notes.append(f"blank fillable form: {blank_widgets} form fields, none "
                     f"filled, and no amount printed - the model was not asked")
    ungrounded = 0
    misplaced = 0
    dropped = 0
    empty_rows = 0
    total_rows = 0
    tail_rows = 0           # Run T, 2: continuation lines joined to their row
    unasked_columns = {}    # Run T, 5: printed amount columns the template lacks
    printed_renames = {}    # Run T (owner): inferred column -> the page's heading
    stacked_swaps = 0       # Run T, 4: stacked sub-field values put back
    stacked_pairs = None    # Run T, 4: headings printed in two lines (lazy)
    off_schema_keys = 0
    merged_columns = 0
    overprinted = 0
    unwitnessed = 0
    reanchored = 0          # B4: quotes replaced by the line printing the value
    opening_rows = 0        # opening-balance lines left out of a transaction table
    duplicate_total_rows = 0  # a total line repeating its own slot (Run C, C4.1)
    copied_cols = 0           # a column copied from another column (Run E, E9)
    all_lines = flatten_pages(page_lines)
    regions_warned = []
    # WHICH CHECK FAILED, per value. A value made low by a failed check used
    # to say so only in `flagged_fields`; its own provenance carried no reason,
    # so a reader of one value could not tell "checked and failed" from
    # "never checked". {ref: [reason]} for fields; [(row, [reason])] for rows.
    field_fail, row_fail = {}, []

    def failed(ref, why):
        _add(field_fail.setdefault(ref, []), why)

    # PLACEMENT FOR FIELD SLOTS (I9). This check used to run on table rows
    # only — one call site, inside the table loop — so a key/value template
    # got no positional verdict of any kind. That is most of what a user
    # draws, and the column a value sits under is most of its meaning.
    #
    # A field slot carries the heading of the column it was drawn in, so it
    # can be checked by exactly the rule a table row is: find where the
    # document prints that heading, and see whether the value sits under it.
    field_headers = [f.get("col_header", "") for f in slots["fields"]]
    field_bands = (column_bands(all_lines, field_headers)
                   if (all_lines and any(field_headers)) else {})
    if field_bands:
        _log("PLACE", "field slots: column bands read from the document for "
                      f"{sorted(field_bands)}")

    # A TEMPLATE COLUMN THE DOCUMENT NEVER NAMES (I9). `column_bands` returning
    # nothing was treated as "no verdict", which is correct as a placement
    # decision and silent as a report. The user drew a column meaning
    # something; if the document does not say it anywhere, nothing chose which
    # source column filled it except position, and that is worth saying out
    # loud rather than leaving to be discovered in the spreadsheet.
    if all_lines:
        declared = list(field_headers)
        for t in slots["tables"]:
            declared += [c.get("header", "") for c in (t.get("columns") or [])]
            declared += [f.get("header", "") for f in (t.get("fields") or [])]
        # Run B, B8: a heading the document words differently is not missing
        # ("Running Balance" against a printed "Balance", "Item Description"
        # against "Description"), and a column nothing was placed under has
        # nothing to warn about. Both used to flag: job 19 (a correct PO) and
        # every bank, W-2 and card statement carried this flag, so none of
        # them could ever be approve-only. The check now keeps the headings
        # printed neither literally nor by an alias, and reports - below, once
        # the tables are read - only those that actually received a value.
        import aliases as AL
        unprinted_cols = [h for h in unprinted_headers(all_lines, declared)
                          if not AL.printed_by_meaning(all_lines, h)]
    else:
        unprinted_cols = []

    # ── field slots ──
    # Run F: an answer that is printed and still not data (a fill-in blank,
    # and the kinds real_data.py lists) is REFUSED here, before anything is
    # written.
    import real_data as RD
    from validators import family_of as _family_of
    _family = _family_of(default_doc_type)
    _specimen = RD.specimen_document(pages)
    _sample = _specimen or RD.sample_document(pages)
    refused = []                         # [(slot, value, why)]
    offered = 0                          # non-empty answers the model gave
    answers = parsed.get("fields") or {}
    if isinstance(answers, dict):
        for sid, ans in answers.items():
            slot = by_id.get(str(sid).strip())
            if slot is None:
                notes.append(f"answer for unknown slot id {sid!r} discarded")
                continue
            if isinstance(ans, dict):
                value, source, page = ans.get("value", ""), ans.get("source", ""), ans.get("page", 0)
            else:
                value, source, page = ans, "", 0
            if str(value).strip() == "":
                continue
            # Run Q, Q6: dummy text (XX,XXX.00, 00/00/00, YOUR CITY, <Name>,
            # a printed label used as a value) is not a value. EMPTY, with a
            # note and NO flag: the document shows nothing was filled there.
            _spaced = _respace(value, all_lines) or value
            if RD.printed_label_as_value(value, pages) or (
                    RD.placeholder_value(_spaced, _sample)
                    and not RD.printed_on_page(value, pages)):
                notes.append(f'{slot["row_label"]}: {str(value)[:40]!r} is placeholder '
                             f"text, not a value - left empty")
                continue
            if RD.placeholder_value(_spaced, _sample):
                # RUN T6 D (the owner's rule: a value the page prints in the
                # slot is extracted): placeholder-shaped text the form PRINTS
                # (`YOUR CITY, YOUR STATE, ZIP` on a sample) is kept as printed
                # and owes a look - never emptied silently
                _add(field_fail.setdefault(slot["ref"], []), RD.PLACEHOLDER_PRINTED)
                notes.append(f'{slot["row_label"]}: {str(value)[:40]!r} looks like '
                             f"placeholder text; kept because the page prints it here")
            offered += 1
            _why_not = RD.refusal(value, source, slot["row_label"], family=_family,
                                  page_texts=pages, specimen=_specimen)
            if _why_not:
                refused.append((slot, value, _why_not))
                notes.append(f'{slot["row_label"]}: answer {str(value)[:40]!r} '
                             f"refused — {_why_not}")
                continue
            mr = machine_read.get(slot["slot_id"])
            if mr and str(value) == mr["entry"]["value"]:
                e = mr["entry"]
                field_prov[slot["ref"]] = {
                    "source": f'form field "{(e["label"] or e.get("extra") or "").strip()}"',
                    "page": e["page"], "grounded": True,
                    "machine_read": "form_field"}
                extracted_fields[slot["ref"]] = value
                conf_map[slot["ref"]] = confident
                notes.append(f'{slot["row_label"]}: machine-read from the PDF '
                             f'form field' + (f' (the model read {mr["model"]!r})'
                                              if mr["model"] else ""))
                continue
            if is_label_echo(value, slot["row_label"]):
                notes.append(f'{slot["row_label"]}: the model returned the '
                             f"slot's own label instead of a value — dropped")
                continue
            field_prov[slot["ref"]] = {
                "source": source,
                "page": page_of(source, page, all_lines, page_lines),
                "grounded": None}

            # RUN T6 D: A CHECK MARK IS GROUNDED BY ITS PRINTED GLYPH AND ITS
            # POSITION. A tick drawn in a symbol font is printed as a mark, not
            # as the letter X the answer uses, so the quote never spells "X":
            # a mark answer is grounded when a printed mark sits directly
            # beside this option's own label words on a printed line.
            if all_lines and _glyphs_mod().is_mark(value):
                hit = _mark_beside(slot["row_label"], all_lines)
                if hit is not None:
                    field_prov[slot["ref"]].update(
                        source=_line_str(hit), grounded=True,
                        page=page_of(_line_str(hit), 0, all_lines, page_lines))
                    extracted_fields[slot["ref"]] = "X"
                    conf_map[slot["ref"]] = confident
                    continue

            # RUN T14 F5 / R2: a checkbox STATE answer ("checked" /
            # "unchecked") is grounded by the `[X]` / `[ ]` marker printed
            # (or written in from the form widget) directly before this
            # option's own label - when the marker says the same state. The
            # model's word is kept; a state the marker contradicts is left
            # to the checks below (it stays ungrounded and flagged).
            if all_lines and _STATE_WORD.get(str(value).strip().casefold()) is not None:
                hit = _state_marker_before(slot["row_label"], all_lines)
                if hit is not None and hit[0] == _STATE_WORD[str(value).strip().casefold()]:
                    field_prov[slot["ref"]].update(
                        source=_line_str(hit[1]), grounded=True,
                        page=page_of(_line_str(hit[1]), 0, all_lines, page_lines))
                    extracted_fields[slot["ref"]] = value
                    conf_map[slot["ref"]] = confident
                    continue

            # LAST 4 (Run B, B3): exactly four digits, and the suffix of an
            # account / card number the page prints - checked against the
            # page, not the model's quote.
            if all_lines and FR.is_last4_slot(slot["row_label"]):
                status, fixed4, line4 = FR.check_last4(value, all_lines,
                                                       slot["row_label"])
                if status in ("ok", "corrected"):
                    field_prov[slot["ref"]].update(
                        source=line4, grounded=True,
                        page=page_of(line4, 0, all_lines, page_lines))
                    if status == "corrected":
                        field_prov[slot["ref"]]["machine_corrected"] = str(value)
                        notes.append(f'{slot["row_label"]}: machine-corrected '
                                     f'{str(value)!r} to {fixed4!r}, the last four '
                                     f'digits of the number the page prints')
                    extracted_fields[slot["ref"]] = fixed4
                    conf_map[slot["ref"]] = confident
                    continue
                if status == "ambiguous":
                    flagged.append(_flag(
                        slot["row_label"], value,
                        "the page prints more than one account/card number "
                        "and nothing says which one these last four belong to"))
                    extracted_fields[slot["ref"]] = value
                    conf_map[slot["ref"]] = LOW
                    failed(slot["ref"], CONTENT_CHECK_FAILED)
                    continue

            # ONE JOIN RULE (D9). A field's value is the document's own words,
            # in reading order, joined by a single space. The join used to be
            # whatever the model returned, and it returned three different
            # things for ONE field on ONE document — INV-2024-0031's Notes came
            # back truncated, joined with a literal newline, and joined with a
            # space across cached runs, with adjacent fields disagreeing inside
            # a single run. The words are at known positions, so the join is
            # re-derived rather than trusted. Nothing is added and nothing
            # dropped: the run of words must spell exactly what the model
            # claimed. A value matching no run is left alone.
            if all_lines:
                canon = canonical_value(value, all_lines)
                if canon:
                    fixed, crossed = canon
                    if fixed != value:
                        notes.append(f'{slot["row_label"]}: re-joined from the '
                                     f"document's own words")
                        value = fixed
                    if crossed:
                        # The run jumped a column gutter, so two side-by-side
                        # blocks were merged into one value. Which half was
                        # wanted is not knowable here, so it is reported rather
                        # than trimmed.
                        merged_columns += 1
                        flagged.append(_flag(
                            slot["row_label"], value,
                            "value runs across a column gutter — two "
                            "side-by-side blocks were merged into one answer"))
                        extracted_fields[slot["ref"]] = value
                        conf_map[slot["ref"]] = LOW
                        failed(slot["ref"], PLACEMENT_FAILED)
                        continue
                elif not matches_loosely(value, all_lines) and not in_line_order(
                        value, pages, page) and not address_parts_printed(value, all_lines)                         and not stacked_at_left_edge(value, all_lines)                         and not figure_glued_to_label(value, all_lines):
                    # (E12: a value printed as an ordered run of consecutive
                    # lines — an address beside another party's — IS spelled
                    # by the page, commas and line breaks aside.)
                    # NO RUN OF WORDS ON THE PAGE SPELLS THIS, even allowing
                    # for renotation. `canonical_value` has always known that
                    # and the answer was dropped on the floor: the branch read
                    # `if canon:` and a None fell through to be reported like
                    # any grounded value.
                    #
                    # The exit exists for values that are DERIVED rather than
                    # read — a reformatted number, a date rewritten to ISO —
                    # so it is kept for anything that matches a run once
                    # punctuation is ignored (`$7,750.00` against a printed
                    # `7,750.00`). What is left is a string assembled from
                    # words that are not next to each other, which is the
                    # shape of a flattening artifact.
                    #
                    # MICR is unaffected: those slots are filled in a separate
                    # pass below and never reach this code.
                    unwitnessed += 1
                    flagged.append(_flag(
                        slot["row_label"], value,
                        "no run of words on the page spells this value — it "
                        "was assembled from words that are not adjacent"))
                    extracted_fields[slot["ref"]] = value
                    conf_map[slot["ref"]] = LOW
                    failed(slot["ref"], GROUNDING_FAILED)
                    continue

                # TWO TEXTS PRINTED OVER ONE ANOTHER (I7). The characters of
                # both interleave, and pdfplumber returns the interleaving as a
                # single word — so the flattened text, the word boxes and
                # `canonical_value` all agree the string is on the page. It is
                # not: nothing printed it. Only the character geometry can say
                # so, and it says so plainly.
                #
                # The value is KEPT. Which of the two overprinted texts was
                # wanted is not recoverable, and a visible wrong cell beats an
                # invisible missing one — the same trade already made for a
                # misplaced value.
                if overprinted_value(value, all_lines):
                    overprinted += 1
                    flagged.append(_flag(
                        slot["row_label"], value,
                        "two texts are printed over one another here, so this "
                        "string is the two of them interleaved rather than "
                        "anything the page prints"))
                    extracted_fields[slot["ref"]] = value
                    conf_map[slot["ref"]] = LOW
                    failed(slot["ref"], GROUNDING_FAILED)
                    continue

            ok, why = verify_span(value, source, page, pages)
            if not ok and why == "value not found inside its own source span"                     and printed_by_its_label(value, slot["row_label"], all_lines):
                ok, why = True, ""
            # (a quote printed verbatim on one line is its own row already)
            off_row = (bool(all_lines) and why in ("", "source span not found in document")
                       and not (ok and any(_flat(source) in _flat(_line_str(ln))
                                           for ln in all_lines if ln))
                       and value_off_its_row(value, source, all_lines))
            if off_row:
                # Run S, 3c (job 62): a value that STARTS on a row its quote
                # names and continues down its own column (D9, no gutter
                # crossed) is on its row - "Address: 12 Example Road" /
                # "Sampletown, ST 00000" / "Country", printed beside another
                # column that also has an "Address:" label
                _rows = quote_row_lines(value, source, all_lines) or []
                _canon = canonical_value(value, all_lines)
                if _canon and not _canon[1] and any(
                        starts_at_label(value, slot["row_label"], _line_str(all_lines[r]))
                        for r in _rows):
                    off_row = False
                elif _canon and not _canon[1] and _rows and (
                        not label_printed_in(slot["row_label"], source)
                        or starts_at_label(value, slot["row_label"], source)):
                    # (RUN T14 V2: not when the quote prints this slot's own
                    # label with another value after it - the other column's
                    # wrapped value runs through the same rows)
                    # RUN T14 F5: a value WRAPPED in its own column beside its
                    # label block (a form's title printed over four lines to
                    # the right of `Form 1099-K (Rev. March 2024)`) is on no
                    # one line, but its in-column words run THROUGH the rows
                    # the quote names: with those rows' words taken away the
                    # page no longer spells it. A value printed elsewhere
                    # still spells without them and stays off its row.
                    _gone = set(_rows)
                    _strip = [[] if k in _gone else ln for k, ln in enumerate(all_lines)]
                    if canonical_value(value, _strip) is None:
                        off_row = False
            if off_row:
                ok = False
                # Run N, N2: the quote names its row and that row does not
                # print the value — the figure was taken from another row.
                why = ("the value is not printed on the row its quote names "
                       "— it was read from a different row")
            if not ok and all_lines and why == "source span not found in document":
                # Run N, N2: a quote naming its row re-anchors only to that row.
                rows = quote_row_lines(value, source, all_lines)
                # B4: grounding is about the VALUE. A quote the page does not
                # hold is replaced by the line that prints the value -
                # preferring one that also carries a word of the slot's label.
                # A quote the page DOES hold with the value not in it stays
                # ungrounded: that is a value taken from somewhere else.
                cands = value_lines(value, all_lines)
                if rows is not None:
                    cands = [i for i in cands if i in rows]
                if cands:
                    lab = [w for w in re.split(r"[^0-9a-z]+", slot["row_label"].casefold())
                           if len(w) >= 3]
                    pick = next((i for i in cands if any(
                        w in _line_str(all_lines[i]).casefold() for w in lab)), cands[0])
                    source = _line_str(all_lines[pick])
                    ok, why = verify_span(value, source, 0, pages)
                    if ok:
                        reanchored += 1
                        field_prov[slot["ref"]].update(
                            source=source, reanchored=True,
                            page=page_of(source, 0, all_lines, page_lines, pick))
                        if rows is not None and pick not in rows[:1]:
                            # Run Q Phase 3, Q4 (e): the row the QUOTE named
                            # (a form box's label line), kept as the witness
                            # that the value belongs to this slot
                            field_prov[slot["ref"]]["quoted_row"] = " ".join(
                                _line_str(all_lines[r]) for r in rows if r != pick)[:300]
            if not ok and all_lines and why == "source span not found in document" \
                    and (in_line_order(value, pages, page) or canonical_value(value, all_lines)
                         or stacked_at_left_edge(value, all_lines)):
                # B1 (overnight): the QUOTE is not on the page but the VALUE is,
                # as an ordered run of the page's own words across lines. The
                # model glued the line breaks ("14 Weavers YardShoreditchLondon",
                # job 42): its quote is wrong, its value is not. Low is for a
                # value neither its quote nor the page holds.
                source = value
                ok, why = verify_span(value, source, 0, pages)
                if not ok and (canonical_value(value, all_lines)
                               or stacked_at_left_edge(value, all_lines)):
                    # spelled by the page's own words in reading order within
                    # its column (D9), though the flattened line also carries
                    # the neighbouring box ("YOUR CITY, ... ZIP 14a Other")
                    ok, why = True, ""
                if ok:
                    reanchored += 1
                    field_prov[slot["ref"]].update(source=source, reanchored=True)
            if not ok and all_lines and why == "value not found inside its own source span":
                # B1: the quote is the LABEL ROW of a column-heading layout
                # ("Beginning balance Withdrawals Deposits Ending balance",
                # job 40) and the value is printed on the line beneath, under
                # the heading that names this slot. Grounded by that line.
                below = label_row_value(value, slot["row_label"], source, all_lines)
                if below is not None:
                    ok, why = verify_span(value, source, 0, pages,
                                          record=_line_str(all_lines[below]))
                    if ok:
                        reanchored += 1
                        field_prov[slot["ref"]].update(
                            source=f"{source} / {_line_str(all_lines[below])}",
                            reanchored=True,
                            page=page_of(_line_str(all_lines[below]), 0, all_lines,
                                         page_lines, below))
            if not ok and all_lines and any(
                    o in ("ocr", "pre_ocr") for o in (page_origins or {}).values()):
                # Run Q Phase 3, Q4 (g): a machine-read layer that dropped a
                # date's separator (`0831/2018`). Grounded against that line;
                # the page's own floor keeps the value unverified.
                _hit = next((i for i, ln in enumerate(all_lines) if ln
                             and (page_origins or {}).get(line_page(ln)) in ("ocr", "pre_ocr")
                             and ocr_separator_match(value, _line_str(ln))), None)
                if _hit is not None:
                    ok, why = True, ""
                    field_prov[slot["ref"]].update(source=_line_str(all_lines[_hit]),
                                                   ocr_separators=True)
            if not ok and all_lines and address_parts_printed(value, all_lines):
                # Run F review, E12: a complete address the model put in a
                # different order — every comma part a whole printed line of
                # one block on one page.
                ok, why = True, ""
            if not ok and all_lines and why == "value not found inside its own source span":
                # Run S, 3c (job 62): two columns of fields side by side, each
                # value wrapping inside its OWN column ("Title: Senior
                # Example" / "Analyst"). The quote is the
                # flattened line, which interleaves the other column, so the
                # value is not contiguous in it; the in-column reading (D9)
                # spells it exactly, without crossing a gutter, and its first
                # words follow the slot's own label in the quote.
                _canon = canonical_value(value, all_lines)
                _words = str(value).split()
                if _canon and not _canon[1] and len(_words) >= 2 \
                        and starts_at_label(value, slot["row_label"], source):
                    ok, why = True, ""
                    field_prov[slot["ref"]]["in_column"] = True
                elif set(_words_of(value)) <= set(_words_of(source)) \
                        and stacked_at_left_edge(value, all_lines):
                    # RUN T14 F5: the quote is the wrapped cell's two lines
                    # (`Direct My Bank Checking 2,694.01` / `Deposit`) and
                    # the value is stacked at one left edge within them
                    ok, why = True, ""
                    field_prov[slot["ref"]]["in_column"] = True
            if not ok and why != ("the value is not printed on the row its quote names "
                                  "— it was read from a different row") \
                    and on_split_line(value, source, all_lines):
                ok, why = True, ""               # RUN T14 F5: one printed line, split
            field_prov[slot["ref"]]["grounded"] = ok
            lvl, reason = confidence_for(value, source, slot["row_label"], ok,
                                         inferred=inferred)
            extracted_fields[slot["ref"]] = value
            conf_map[slot["ref"]] = lvl
            if not ok:
                ungrounded += 1
            if lvl not in CONFIDENT_LEVELS:
                flagged.append(_flag(slot["row_label"], value, reason or why))
                failed(slot["ref"], GROUNDING_FAILED if not ok
                       else CONTENT_CHECK_FAILED)
            # TYPE CHECK (Run B, B3): flag, never drop or coerce.
            t_ok, t_norm, t_why = FR.check_type(value, slot["row_label"])
            if t_norm is not None:
                field_prov[slot["ref"]]["normalised"] = t_norm
            if not t_ok and FR.figure_misread(value) and (
                    FR.slot_type(slot["row_label"]) == "money"
                    or FR._NUMBER_LABEL.search(str(slot["row_label"] or ""))):
                # Run Q Phase 3 (Q8): letters or symbols INSIDE a figure are
                # a misreading, not the page's notation - a failed check
                # (Low) at any level, flagged with the confusable reading.
                # The value is kept as read, never rewritten.
                if lvl in CONFIDENT_LEVELS or lvl == UNVERIFIED:
                    conf_map[slot["ref"]] = LOW
                    failed(slot["ref"], CONTENT_CHECK_FAILED)
                flagged.append(_flag(slot["row_label"], value, t_why))
            elif not t_ok and lvl in CONFIDENT_LEVELS:
                # Like an UNREADABLE check: said out loud, level not moved -
                # the string may be exactly what the page prints ("n/a").
                flagged.append(_flag(slot["row_label"], value, t_why))
            head = slot.get("col_header", "")
            if field_bands and head and lvl in CONFIDENT_LEVELS:
                line = find_line(all_lines, source)
                for _k, why_p in check_placement(
                        {head: value}, [{"key": head, "header": head}],
                        line, field_bands):
                    misplaced += 1
                    ungrounded += 1
                    conf_map[slot["ref"]] = LOW
                    failed(slot["ref"], PLACEMENT_FAILED)
                    flagged.append(_flag(slot["row_label"], value, why_p))

    # ── MICR decomposition ──
    # A cheque's routing and account numbers are printed only inside the MICR
    # band, and the model returns that band whole: asked for a routing number
    # it answers "A021000021A C7743882201C 001847D". No prompt fixes that,
    # because the band is not prose — it is E-13B, with a sentinel character
    # delimiting each field, so it is PARSED instead (engine/micr.py). The
    # routing number is checked against the ABA checksum before it is used.
    #
    # Only slots the model left EMPTY are filled, so a real answer is never
    # overwritten, and each derived value is grounded against the band itself —
    # the digits are verbatim on the page — by the same rule as any other.
    micr_line = find_micr_line(pages)
    if micr_line:
        parts = parse_micr(micr_line)
        for slot in slots["fields"]:
            if slot["ref"] in extracted_fields:
                continue
            role = field_role(slot["row_label"])
            value = parts.get(f"{role}_number") if role else None
            if not value:
                continue
            ok, why = verify_span(value, micr_line, 0, pages)
            field_prov[slot["ref"]] = {
                "source": micr_line,
                "page": page_of(micr_line, 0, all_lines, page_lines),
                "grounded": ok}
            lvl, reason = confidence_for(value, micr_line, slot["row_label"], ok,
                                         inferred=inferred)
            extracted_fields[slot["ref"]] = value
            conf_map[slot["ref"]] = lvl
            if not ok:
                ungrounded += 1
            if lvl not in CONFIDENT_LEVELS:
                flagged.append(_flag(slot["row_label"], value, reason or why))
                failed(slot["ref"], GROUNDING_FAILED if not ok
                       else CONTENT_CHECK_FAILED)
        if parts:
            _log("MICR", f"{doc_ref(file_path)}: band decomposed into "
                         f"{len(parts)} field(s)")
        # Run S, 4d: the band is evidence of its own. An ANSWERED routing,
        # account or cheque number that differs from what the band encodes is
        # Low and flagged with both readings - neither is silently preferred.
        if parts:
            import micr_reader as MR
            for slot in slots["fields"]:
                ref = slot["ref"]
                role = field_role(slot["row_label"])
                v = extracted_fields.get(ref)
                if not role or not str(v or "").strip():
                    continue
                if str((field_prov.get(ref) or {}).get("source") or "") == micr_line:
                    continue                      # filled from the band itself
                for _role, answered, band_v in MR.check_against(
                        {f"{role}_number": v}, parts):
                    conf_map[ref] = LOW
                    failed(ref, CONTENT_CHECK_FAILED)
                    flagged.append(_flag(
                        slot["row_label"], v,
                        f"the MICR band encodes {band_v!r} as the {_role}, but the "
                        f"answer read {answered!r} - check which the cheque prints"))

    # ── TWO READINGS OF ONE PICTURE (Run S, 4d; engine/reading_agreement.py) ──
    # On a machine-read page the model reads the image and grounding reads
    # the OCR words. A value that did not ground, where the OCR reading holds
    # a near-identical figure in its place, is flagged with BOTH readings -
    # neither is preferred, nothing is rewritten.
    if all_lines and any(o in ("ocr", "pre_ocr") for o in (page_origins or {}).values()):
        import reading_agreement as RA
        for slot in slots["fields"]:
            ref = slot["ref"]
            v = extracted_fields.get(ref)
            if not str(v or "").strip() or (field_prov.get(ref) or {}).get("grounded"):
                continue
            near = RA.near_reading(v, all_lines)
            if near:
                if conf_map.get(ref) in CONFIDENT_LEVELS:
                    conf_map[ref] = LOW
                failed(ref, GROUNDING_FAILED)
                flagged.append(_flag(
                    slot["row_label"], v,
                    f"the page's OCR reading has {near!r} where the answer reads "
                    f"{v!r} - the two readings of the image disagree"))

    # ── WHOSE VALUE IS IT (Run S, 3a; engine/party_fit.py) ──
    # Grounding proves a string is printed, not whose it is: the issuer's own
    # contact (printed on several pages, or spelling the letterhead) in a
    # slot that asks for the customer's is Low and flagged, never blanked.
    import party_fit as PF
    for slot in slots["fields"]:
        ref = slot["ref"]
        v = extracted_fields.get(ref)
        if not str(v or "").strip() or conf_map.get(ref) == LOW:
            continue
        why = PF.misowned(slot["row_label"], v, pages)
        if why:
            conf_map[ref] = LOW
            failed(ref, CONTENT_CHECK_FAILED)
            flagged.append(_flag(slot["row_label"], v, why))

    # ── WHICH SLOT A VALUE BELONGS TO (overnight A1, engine/ownership.py) ──
    # A box value printed in another box, an X under another option of the
    # same box, and one value in two non-alias slots of which only one is
    # witnessed: the wrong copy is cleared (said in a note) and the slot is
    # left plainly empty, because the page leaves it blank.
    if all_lines:
        import ownership as OW
        _rewritten, _ambiguous = [], []
        _cleared = OW.settle_fields(slots["fields"], extracted_fields, conf_map,
                                    field_prov, all_lines, notes, _rewritten,
                                    _ambiguous)
        # Run N, N4: an X the page leaves between two options — visible, Low.
        for _ref, _why in _ambiguous:
            _f = next((x for x in slots["fields"] if x["ref"] == _ref), None)
            if _f is None:
                continue
            conf_map[_ref] = LOW
            flagged.append(_flag(_f["row_label"], extracted_fields.get(_ref, ""), _why))
            failed(_ref, CONTENT_CHECK_FAILED)
            notes.append(f'{_f["row_label"]}: {_why}')
        # A value trimmed to its own box or given back its printed space is
        # graded again from scratch: the flag the longer string earned (more
        # than one piece of information) belonged to the string, not the slot.
        for _f in slots["fields"]:
            if _f["ref"] not in _rewritten or _f["ref"] in _cleared:
                continue
            _v = extracted_fields[_f["ref"]]
            _p = field_prov.setdefault(_f["ref"], {})
            _ok = bool(_p.get("grounded")) or matches_loosely(_v, all_lines)
            _p["grounded"] = _ok
            _lvl, _why = confidence_for(_v, _p.get("source", ""), _f["row_label"],
                                        _ok, inferred=inferred)
            conf_map[_f["ref"]] = _lvl
            flagged[:] = [x for x in flagged if not (isinstance(x, dict)
                                                     and x.get("ref") == _f["row_label"])]
            field_fail.pop(_f["ref"], None)
            if _lvl not in CONFIDENT_LEVELS:
                flagged.append(_flag(_f["row_label"], _v, _why))
                failed(_f["ref"], CONTENT_CHECK_FAILED)
        if _cleared:
            _gone = {f["row_label"] for f in slots["fields"] if f["ref"] in _cleared}
            flagged[:] = [x for x in flagged
                          if not (isinstance(x, dict) and x.get("ref") in _gone)]
            for _r in _cleared:
                field_fail.pop(_r, None)

    # ── MORE ENTRIES THAN SLOTS (Run B, B5) ──
    # A box holding several stacked entries (W-2 Box 14: 1,600.00 H and
    # 52.00 X) against a template with one cell for it lost every entry but
    # the one the model chose, silently. An extra entry goes into the next
    # EMPTY slot of the same box when the template has one; otherwise it is
    # kept in the diagnostics and the field is flagged in a plain sentence.
    overflow = []
    if page_lines:
        import form_fields as _FF
        for f in slots["fields"]:
            val = extracted_fields.get(f["ref"])
            if not str(val or "").strip():
                continue
            entries = []
            for pl in page_lines:
                entries = SI.stacked_entries(pl, f["row_label"], val)
                if entries:
                    break
            if len(entries) < 2:
                continue
            box = _FF.box_id(f["row_label"])
            siblings = [g for g in slots["fields"] if g is not f and box
                        and _FF.box_id(g["row_label"]) == box
                        and g["ref"] not in extracted_fields]
            name = f"Box {box}" if box else f["row_label"]
            for n_e, e in enumerate(entries[1:]):
                nth = ("second", "third", "fourth", "fifth")[min(n_e, 3)]
                shown = f'{e["amount"]} {e["code"]}'.strip()
                if siblings:
                    g = siblings.pop(0)
                    extracted_fields[g["ref"]] = shown
                    conf_map[g["ref"]] = confident
                    field_prov[g["ref"]] = {"source": shown, "page": None,
                                            "grounded": True, "overflow_of": f["row_label"]}
                    notes.append(f'{name}: further entry {shown!r} placed in '
                                 f'{g["row_label"]!r}')
                    continue
                overflow.append({"slot": f["row_label"], "amount": e["amount"],
                                 "code": e["code"]})
                flagged.append(_flag(
                    f["row_label"], shown,
                    f"{name} has a {nth} entry {shown} that has no slot"))

    # ── A FORM TITLE THE PAGE PRINTS (overnight A5) ──
    # Job 54: Form Type came back empty, unflagged, on a page printing its
    # answer. One distinct printed title fills the slot, grounded on the line
    # that prints it; several are reported by the completeness gate with the
    # titles as evidence (the slot cannot choose between them).
    if all_lines:
        _titles = SI.form_titles(all_lines)
        if len(_titles) == 1:
            for f in slots["fields"]:
                if f["ref"] in extracted_fields or not SI.FORM_TYPE_LABEL.match(f["row_label"]):
                    continue
                title, line = _titles[0]
                title = title[len("Form "):]          # "1099-INT", as gold writes it
                extracted_fields[f["ref"]] = title
                conf_map[f["ref"]] = confident
                field_prov[f["ref"]] = {"source": line, "grounded": True,
                                        "page": page_of(line, 0, all_lines, page_lines),
                                        "machine_read": "form_title"}
                notes.append(f'{f["row_label"]}: {title!r} read from the form title '
                             f"the page prints")

    unanswered = [f for f in slots["fields"] if f["ref"] not in extracted_fields]
    if unanswered:
        notes.append(f"{len(unanswered)} field slot(s) returned no value: "
                     + ", ".join(f["row_label"] for f in unanswered[:8]))

    # ── table slots ──
    tables_out, row_counts, incomplete = {}, {}, set()
    # Run R, R1: group lines above rows and subtotals below them, read off
    # the text layer once; used only by a band that has the group's column
    import row_groups as RG
    row_groups_found = RG.detect(all_lines) if all_lines else None
    group_noun = RG.group_noun(all_lines) if row_groups_found else None
    # Run S, 1b: the group line's identifier and name, each with its column
    group_cols = (RG.group_columns(row_groups_found, all_lines)
                  if row_groups_found else None)
    inferred_headers = {}
    subtotals_out = {}
    # Run R, R2/R3: what the document prints and this result does not hold,
    # in plain sentences - written into the export's Results sheet and Legend
    not_captured = []
    resp_tables = parsed.get("tables") or {}
    if isinstance(resp_tables, dict):
        for t in slots["tables"]:
            raw = resp_tables.get(t["name"])
            if raw is None and len(slots["tables"]) == 1 and len(resp_tables) == 1:
                raw = next(iter(resp_tables.values()))  # model renamed the table
            if not isinstance(raw, list):
                continue
            headers = table_headers(t)
            # A2: a row of a box-coded table (`Box 12 Codes`) whose amounts are
            # printed in a DIFFERENT box is never placed in this band; the
            # owning box's own slot reports any entry it has no room for.
            if all_lines:
                import ownership as OW
                raw, _foreign = OW.foreign_box_rows(t["name"], raw, headers, all_lines)
                for _row, _owner in _foreign:
                    notes.append(f'{t["name"]}: a row printed in box {_owner} '
                                 f"was not placed in this table")
                    _cells = _row.get("cells") if isinstance(_row.get("cells"), dict) else _row
                    _shown = " ".join(str(v) for k, v in (_cells or {}).items()
                                      if not str(k).startswith("_") and str(v or "").strip())
                    # Run G review (batch 1, item 3): VISIBLY — the entry
                    # belongs to box {_owner}, which has no room for it here
                    flagged.append(_flag(
                        f'{t["name"]}[not this box]', _shown,
                        f"{_shown} is printed in box {_owner}, not in this table; "
                        f"it has no slot here (extra entry)"))
            # PLACEMENT (D6). Grounding says the value is in the document; it
            # cannot say the value belongs in THIS column, because a flattened
            # line carries no columns. The document's own heading line does:
            # where it prints a heading this band also has, that heading's
            # x-span is the column, and a value whose span sits under a
            # DIFFERENT column is misplaced however well it grounds. A Debit
            # written into the Credit column quotes the same source line and
            # passes every other check there is.
            #
            # The check is opportunistic on purpose. A band whose headings the
            # document does not print gets no bands and no verdict — calling a
            # placement wrong on a guessed column would demote correct values,
            # which is the failure this is meant to prevent.
            bands = column_bands(all_lines, headers) if all_lines else {}
            if stacked_pairs is None:
                from text_layer import stacked_headings
                stacked_pairs = stacked_headings(all_lines) if all_lines else []
            if bands:
                # B2 (overnight): each column's own alignment in this table's
                # rows, so a value is judged by where its column's values sit
                # and not only by the heading printed over them.
                set_column_anchors(bands, raw, t.get("columns") or [], all_lines)
            if bands:
                # a count only: a band's name and headings are template text
                _log("PLACE", f"column bands read from the document for "
                              f"{len(bands)} heading(s)")
            # ROW IDENTITY IS POSITIONAL, NOT TEXTUAL.
            #
            # This used to key a row on the TEXT of its source span and drop
            # every later row quoting the same words. That is only correct if
            # the document prints those words once. Two rows legitimately
            # quoting one line is ordinary — a group header, a repeated column
            # heading, a document that simply prints the same line twice — and
            # in a file holding twenty invoices the identifying lines repeat by
            # construction: measured on five merged invoices, 9 lines repeat
            # and 33 rows become deletable; five payslips, 11 and 43. It scales
            # linearly with the number of documents in the file, and the whole
            # point of the product is putting many documents in one file.
            #
            # A row is now identified by WHICH document line it was read from.
            # Each row claims one occurrence; a row that can claim a free
            # occurrence is a real row however many others quote the same text.
            # Only a row claiming a line every copy of which is already spoken
            # for is a duplicate — which is exactly the fabricated-row case the
            # dedup existed for, stated precisely instead of approximately.
            #
            # Without geometry (the image path, or a caller that passes no
            # page_lines) identity falls back to the source PLUS the row's own
            # values, so two different rows quoting one line still both survive.
            # That is weaker — it cannot catch a hallucinated variant of a real
            # row — and it is why `page_lines` is worth threading through.
            #
            # CLAIMING IS A PASS OF ITS OWN, because a record's extent is only
            # known once the NEXT record has claimed its line. A row's cells
            # are verified against the line the model quoted and, failing that,
            # against the lines between this row's line and the next one's —
            # which is what a record spanning several printed lines needs, and
            # cannot reach into a neighbouring record.
            seen_rows, claimed_lines, rows_out = set(), set(), []
            located = []
            # Run N, N5: the quote the MODEL gave each row, before re-anchoring
            # rewrites it — what the fragment merge asks "same record?" of.
            quote_of_cells, quote_of_row = {}, {}
            line_of_row = {}
            for r in raw:
                if not isinstance(r, dict):
                    continue
                cells = r.get("cells") if isinstance(r.get("cells"), dict) else r
                source, page = r.get("source", ""), r.get("page", 0)
                quote_of_cells[id(cells)] = str(source or "")
                key = _flat(source)
                occurrences = (source_occurrences(all_lines, source)
                               if (all_lines and key) else [])
                if all_lines and not occurrences:
                    # B4: the quote is on no line; find the line from the
                    # row's own values and read the row from THAT line.
                    taken = {o for *_x, occ in located for o in occ[:1]}
                    li = reanchor_row(cells, headers, all_lines, taken)
                    if li is not None:
                        reanchored += 1
                        source = _line_str(all_lines[li])
                        key = _flat(source)
                        occurrences = source_occurrences(all_lines, source)
                located.append((cells, source, page, key, occurrences))

            # ONE REGION PER BAND (round 2, I1). See `select_region`.
            # Page-at-a-time rows were each asked of ONE page that prints
            # (or continues) the band, so they are bound to a region by
            # construction; only the single-call answer needs choosing.
            located, region = (located, None) if chunked else select_region(
                located, all_lines, page_lines,
                headers=([c.get("header") for c in t.get("columns") or []]
                         or table_headers(t)))
            if region:
                shown_pages = ", ".join(str(p) for p in region["pages"])
                left = region["left_out"]
                regions_warned.append({"table": t["name"], **{
                    k: v for k, v in region.items() if k != "left_out_rows"}})
                flagged.append(_flag(
                    f'{t["name"]}[regions]',
                    f'{len(region["pages"])} regions matched, on pages '
                    f'{shown_pages}; kept page {region["kept_page"]}',
                    f'{len(region["pages"])} regions of the document match '
                    f'this table (pages {shown_pages}). Only the one on page '
                    f'{region["kept_page"]} — where the answer began — was '
                    f'written; {left} row(s) from the other page(s) were left '
                    f'out rather than appended. If the table genuinely '
                    f'continues across pages, those rows are missing.'))
                notes.append(
                    f'{t["name"]}: {len(region["pages"])} regions matched on '
                    f'pages {shown_pages}; kept page {region["kept_page"]}, '
                    f'left out {left} row(s)')
                for cells, source in region["left_out_rows"]:
                    shown = " | ".join(
                        f"{h}={cells.get(h)}" for h in headers
                        if str(cells.get(h, "") or "").strip()) or str(source)[:60]
                    flagged.append(_flag(
                        f'{t["name"]}[not bound]', shown,
                        "row read from a different region of the document "
                        "than the one this table was bound to"))

            claims = []
            used_words = {}          # line index -> word indices rows took
            for cells, source, page, key, occurrences in located:
                free = None
                if occurrences:
                    free = next((i for i in occurrences
                                 if i not in claimed_lines), None)
                    vals = [cells.get(h, "") for h in headers]
                    if free is not None:
                        claimed_lines.add(free)
                        took = place_values(all_lines[free], vals,
                                            used_words.get(free, set()))
                        used_words.setdefault(free, set()).update(took or ())
                    else:
                        # Run R, R2 (job 95): a line printing SEVERAL records
                        # side by side ("4416 07/08/19 $100.00 4419* 07/08/19
                        # $266.00 4420 ...") is claimed once per record. A
                        # row whose every value sits on words of the line no
                        # earlier row took is another record, not a copy; a
                        # row needing a word already taken is the duplicate
                        for i in occurrences:
                            took = place_values(all_lines[i], vals,
                                                used_words.get(i, set()),
                                                strict=True)
                            if took:
                                free = i
                                used_words.setdefault(i, set()).update(took)
                                break
                    duplicate = free is None
                else:
                    ident = (key, tuple(sorted(
                        (h, str(cells.get(h, "") or "")) for h in headers)))
                    duplicate = bool(key) and ident in seen_rows
                    seen_rows.add(ident)
                claims.append((cells, source, page, free, duplicate))

            later = sorted(i for _c, _s, _p, i, _d in claims if i is not None)
            # RUN T14 F5: a table's heading line is printed ABOVE its rows. The
            # bands were read from the best heading line anywhere in the
            # document; one printed AFTER this table's first row is another
            # table's heading (a statement's summary judged against a later
            # page's `Date Amount Description`), so the bands are read again
            # from the lines before the first row - none there, no verdict.
            if (bands and later and getattr(bands, "line_index", None) is not None
                    and bands.line_index > later[0]):
                bands = column_bands(all_lines[:later[0]], headers)
                if bands:
                    set_column_anchors(bands, raw, t.get("columns") or [], all_lines)
            for cells, source, page, line_no, duplicate in claims:
                record = ""
                if line_no is not None and all_lines:
                    nxt = next((i for i in later if i > line_no), None)
                    record = record_span(all_lines, line_no, nxt)
                    # Run Q, Q4 (job 72): a group line printed ABOVE the row
                    # ("410022 HOLLOWAY PARTS" over its invoice lines)
                    # belongs to the record too - up to 3 lines back, on the
                    # same page, and never reaching a line another row was
                    # read from, so it cannot borrow a neighbour's value.
                    prv = max((i for i in later if i < line_no), default=-1)
                    pg0 = line_page(all_lines[line_no])
                    above = [i for i in range(max(prv + 1, line_no - 3), line_no)
                             if line_page(all_lines[i]) == pg0]
                    if above:
                        record = record_span(all_lines, above[0], above[-1] + 1) + chr(10) + record
                if duplicate:
                    # VISIBLY. A dropped row appeared only in validation_notes:
                    # not flagged, not in needs_review, not in the confidence
                    # map, invisible in the app and in the export. A silent
                    # deletion is worse than a duplicate row, because nothing
                    # tells the reader to go and look.
                    dropped += 1
                    shown = " | ".join(
                        f"{h}={cells.get(h)}" for h in headers
                        if str(cells.get(h, "") or "").strip()) or str(source)[:60]
                    flagged.append(_flag(
                        f'{t["name"]}[dropped]', shown,
                        "row dropped: it was read from a document line that "
                        "another row already used, and the document prints "
                        "that line only once"))
                    notes.append(
                        f'{t["name"]}: dropped a row claiming an already-used '
                        f"source line: {str(source)[:60]!r}")
                    continue
                # OFF-SCHEMA KEYS (I4). The `cells.get(h, "")` below is an
                # EXACT lookup over this band's column keys, so a key the model
                # returned that this template has no column for is discarded
                # here — and was discarded with nothing recorded. That is the
                # same loss as a dropped row one level down, and it is why the
                # drop depends on template shape at all: change the template's
                # columns and you change which of the model's cells survive.
                #
                # Reported once per ROW rather than once per key. The live run
                # (tests/harness/i4.py: 23 runs, 39 bands, 227 rows) produced
                # zero off-schema keys, including on 17 legitimately reworded
                # bands, so a per-key flag would have been affordable too — but
                # a row is the unit a reader can act on, and one flag naming
                # three lost keys is worth more than three naming one each.
                lost = [k for k in cells
                        if k not in headers and not str(k).startswith("_")
                        and k not in ("source", "page", "cells")
                        and str(cells.get(k) or "").strip()]
                if lost:
                    off_schema_keys += len(lost)
                    flagged.append(_flag(
                        f'{t["name"]}[unused keys]',
                        " | ".join(f"{k}={cells.get(k)}" for k in lost),
                        f"the model answered this row with column name(s) the "
                        f"table does not have ({', '.join(lost)}), so those "
                        f"values were not written. This table's columns are: "
                        f"{', '.join(headers)}"))
                row, row_conf = {}, confident
                unverified_cols = []
                misplaced_cols, level_before = [], None
                row_why = []
                # Run S, 1e (job 138): a GROUP column's value is printed on the
                # group line above the row, not on the row's own line, so it
                # is checked against that line. Every other column is still
                # checked against the row's own record only.
                group_text, group_keys_t = None, set()
                if row_groups_found is not None and line_no is not None:
                    _g = row_groups_found.of_line(line_no)
                    if _g is not None:
                        group_text = _line_str(all_lines[_g.line])
                        _names = {str(group_noun or "").casefold()} | {
                            c["name"].casefold() for c in (group_cols["ident"],
                                                           group_cols["name"]) if c}
                        group_keys_t = {h for h in headers
                                        if str(h).casefold() in _names}
                for h in headers:
                    v = cells.get(h, "")
                    if v is None:
                        v = ""
                    if str(v).strip() == "" or is_label_echo(v, h):
                        row[h] = ""
                        continue
                    ok, why = verify_span(v, source, page, pages, record,
                                          [cells.get(x) for x in headers if x != h])
                    if not ok and group_text and (h in group_keys_t or not _AMOUNT_SHAPE.search(
                            str(v))):
                        # RUN T10 (stage 4, real vendor list: 63 flags): a group
                        # KEY the model wrote in a column named otherwise
                        # (`Vendor Number` beside `Vendor ID`) is printed on the
                        # group line too; any non-amount value is checked
                        # against that line (an amount never is: a group line
                        # holds no row's figure)
                        ok, why = verify_span(v, group_text, page, pages, group_text)
                    if not ok and on_split_line(v, source, all_lines):
                        ok, why = True, ""       # RUN T14 F5: one printed line, split
                    lvl, reason = confidence_for(v, source, h, ok,
                                                 inferred=inferred)
                    row[h] = v
                    if not ok:
                        ungrounded += 1
                        unverified_cols.append(h)
                    if lvl not in CONFIDENT_LEVELS:
                        # Run T, 1: a cell that did not ground is Low ON ITS
                        # OWN (`_ungrounded` names it; the review and the
                        # export read it per cell). It used to make the whole
                        # row Low, so a description written "WIRE XFER" over
                        # a printed "WIREXFER" marked the row's right date,
                        # amount and balance Low too. A content-check failure
                        # still marks the row, and so does a row none of
                        # whose values grounded (below).
                        if ok:
                            row_conf = LOW
                            _add(row_why, CONTENT_CHECK_FAILED)
                        flagged.append(_flag(
                            f'{t["name"]}[{len(rows_out)}].{h}', v,
                            reason or why))
                filled_cols = [h for h in headers if str(row.get(h, "")).strip()]
                if filled_cols and set(filled_cols) <= set(unverified_cols):
                    # nothing in this row is on the page as quoted: the row
                    # itself is in doubt, not one of its cells
                    row_conf = LOW
                    _add(row_why, GROUNDING_FAILED)
                if bands and not getattr(bands, "repeated", False) and t.get("orientation") != "columns":
                    line = (all_lines[line_no] if line_no is not None
                            else find_line(all_lines, source))
                    for bad_key, why in check_placement(
                            row, t.get("columns") or [], line, bands):
                        # RUN T16: printed under exactly one other column of this
                        # table, whose cell is empty: that is where it goes
                        to = own_column(row, bad_key, t.get("columns") or [], line, bands)
                        if to is not None:
                            row[to], row[bad_key] = row[bad_key], ""
                            notes.append(f'{t["name"]}: {row[to]!r} was answered under '
                                         f"{bad_key!r} and is printed under {to!r}; moved there")
                            continue
                        # RUN T16: which cell, and what the others' level is
                        misplaced_cols.append(bad_key)
                        if row_conf != LOW:
                            level_before = row_conf
                        row_conf = LOW
                        _add(row_why, PLACEMENT_FAILED)
                        ungrounded += 1
                        misplaced += 1
                        flagged.append(_flag(
                            f'{t["name"]}[{len(rows_out)}].{bad_key}',
                            row.get(bad_key, ""), why))
                if not any(str(v).strip() for v in row.values()):
                    # I4 — VISIBLY. The gate STAYS: a row with nothing in any
                    # column this template has is not a row of this table, and
                    # emitting it would put a blank line into every sheet whose
                    # model returns a trailing empty object. What changes is
                    # that it used to go in silence — no flag, no note, no
                    # counter, no review state — which is the same fault the
                    # duplicate drop was fixed for. Nothing told the reader to
                    # go and look, and a template that silently loses a section
                    # total looks exactly like one that had none.
                    empty_rows += 1
                    shown = " | ".join(
                        f"{k}={v}" for k, v in cells.items()
                        if k not in ("source", "page", "cells")
                        and not str(k).startswith("_")
                        and str(v or "").strip()) or str(source)[:60]
                    flagged.append(_flag(
                        f'{t["name"]}[empty]', shown,
                        "row dropped: none of its values landed in a column "
                        "this table has, so every cell of it would be blank"))
                    notes.append(
                        f'{t["name"]}: dropped a row whose values fill none of '
                        f"this table's columns: {shown[:80]!r}")
                    continue
                row["_confidence"] = row_conf
                # I2 — the quote this row was read from and its file page.
                # Underscore keys are metadata to every reader of a row.
                row["_source"] = source
                row["_page"] = page_of(source, page, all_lines, page_lines,
                                       line_no)
                if unverified_cols:
                    row["_ungrounded"] = unverified_cols
                if misplaced_cols and level_before:
                    row["_misplaced"] = {"columns": misplaced_cols, "level": level_before}
                if row_why:
                    row_fail.append((row, row_why))
                quote_of_row[id(row)] = quote_of_cells.get(id(cells), source)
                if line_no is not None:
                    line_of_row[id(row)] = line_no
                rows_out.append(row)
            rows_out, tails = attach_tail_rows(rows_out, table_headers(t), line_of_row,
                                               all_lines)
            rows_out, _moved = order_grouped_rows(rows_out, table_headers(t), all_lines,
                                                  line_of_row)
            if _moved:
                notes.append(f'{t["name"]}: {_moved} row(s) of side-by-side column '
                             f"groups put in the page's order (each group top to "
                             f"bottom, then left to right)")
            if stacked_pairs:
                for _r, top, bot in fix_stacked(rows_out, table_headers(t), stacked_pairs,
                                                line_of_row, all_lines):
                    notes.append(f'{t["name"]}: {top!r} and {bot!r} are printed stacked; '
                                 f"a row's two values were each on the other's line and "
                                 f"were put back under their own heading")
                    stacked_swaps += 1
            if bands and t.get("orientation") != "columns":
                # RUN T14 F5: other tables headed on this same line (side by side)
                _others = []
                for _t2 in slots["tables"]:
                    if _t2 is t:
                        continue
                    # headed on this line: two or more of its headings
                    # (as whole words) are printed on this heading line
                    _line_w = {_flat(str(w.get("text", ""))) for w in getattr(bands, "words", ())}
                    _h2 = [_flat(c.get("header")) for c in (_t2.get("columns") or [])]
                    if sum(1 for h in _h2 if h and h in _line_w) >= 2:
                        _others += [_flat(x) for c in (_t2.get("columns") or [])
                                    for x in str(c.get("header") or "").split()]
                if _others:
                    _others += [_flat(x) for h in headers for x in str(h or "").split()]
                _others = {x for x in _others if x}
                missing_cols = unasked_amount_columns(bands, rows_out, line_of_row, all_lines,
                                                      others=_others)
                if missing_cols:
                    unasked_columns[t["name"]] = missing_cols
                    flagged.append(_flag(
                        f'{t["name"]}[columns not in template]', ", ".join(missing_cols),
                        f"the page prints amount column(s) {', '.join(missing_cols)} "
                        f"that this template has no column for; their values were "
                        f"not written. Add the column(s) to the template to keep them"))
                    notes.append(f'{t["name"]}: printed amount column(s) not in the '
                                 f"template: {', '.join(missing_cols)}")
            for above, tail in tails:
                shown = " | ".join(f"{k}={v}" for k, v in tail.items()
                                   if not str(k).startswith("_") and str(v).strip())
                notes.append(f'{t["name"]}: a line with no date and no amount '
                             f"({shown[:60]!r}) continues the row above it; "
                             f"joined to that row, not a row of its own")
            tail_rows += len(tails)
            rows_out, totals = split_total_rows(rows_out, table_headers(t))
            for row in totals:
                shown = " | ".join(f"{k}={v}" for k, v in row.items()
                                   if not str(k).startswith("_") and str(v).strip())
                flagged.append(_flag(
                    f'{t["name"]}[total row]', shown,
                    "row left out: it is the table's own total — each of its "
                    "amounts equals the sum of the rows above it"))
                notes.append(f'{t["name"]}: left out its total line ({shown[:80]!r}); '
                             f"the arithmetic shows it sums the rows above it")
            total_rows += len(totals)
            rows_out, opening = split_opening_rows(
                rows_out, table_headers(t), extracted_fields.values())
            for row in opening:
                shown = " | ".join(f"{k}={v}" for k, v in row.items()
                                   if not str(k).startswith("_") and str(v).strip())
                notes.append(f'{t["name"]}: left out its opening-balance line '
                             f'({shown[:80]!r}); its amount is already in the '
                             f"sheet's own opening balance field")
            opening_rows += len(opening)
            # Run C, C4.1: the table's own total line returned as a row AND
            # filled into the template's total slot under the table. Dropped
            # only when the amounts agree, so the slot still holds it; said
            # in a note and counted. Disagreeing amounts are the validator's
            # (total_row_validators.total_row_mismatch): both kept, both low.
            rows_out, dup_totals = split_duplicate_totals(
                t, rows_out, slots["tables"], slots["fields"], extracted_fields)
            for row in dup_totals:
                shown = " | ".join(f"{k}={v}" for k, v in row.items()
                                   if not str(k).startswith("_") and str(v).strip())
                notes.append(f'{t["name"]}: left out a row repeating a total the '
                             f"sheet already holds in its own slot below the "
                             f"table ({shown[:80]!r})")
            duplicate_total_rows += len(dup_totals)
            # Run E, E9: a column filled by copying another column of the same
            # row (Memo = Description on every row, the page printing no memo)
            # is CLEARED — the document never said it — and said visibly, once
            # per column; the source column is untouched.
            for col, src in copied_columns(
                    rows_out, table_headers(t),
                    lambda h: bool(_lines_all) and AL.phrase_printed(_lines_all, h)):
                n = sum(1 for r in rows_out if str(r.get(col, "") or "").strip())
                for r in rows_out:
                    if str(r.get(col, "") or "").strip():
                        r[col] = ""
                copied_cols += 1
                flagged.append(_flag(
                    f'{t["name"]}[{col}]', "",
                    f"column cleared: on all {n} rows it held a copy of the same "
                    f"row's {src!r}, and the document prints no {col!r} of its "
                    f"own — fill it only from the document"))
                notes.append(f'{t["name"]}: cleared column {col!r} — every value '
                             f'was a copy of the same row\'s {src!r} ({n} rows)')
            # A6 (overnight): ONE entity answered as fragments. Job 48 split
            # a W-2's single state/local line over three rows - PA, state ID
            # and wages; state tax and local wages; local tax and locality.
            # Rows after the band's one keyed row, with no key and columns
            # disjoint from everything before them, are that row's parts.
            import ownership as OW
            rows_out, _merged = OW.merge_fragment_rows(
                rows_out, headers, quotes=lambda _r: quote_of_row.get(id(_r)))
            if _merged:
                notes.append(f'{t["name"]}: {_merged} fragment row(s) merged into '
                             f"the one entity row they complete")
            if row_groups_found is not None and t.get("orientation") != "columns":
                by_name = {str(h).casefold(): h for h in headers}
                id_col, name_col = group_cols["ident"], group_cols["name"]
                id_key = by_name.get(id_col["name"].casefold()) if id_col else None
                name_key = by_name.get(name_col["name"].casefold())
                gk = None
                if id_key or name_key:
                    gk = id_key or name_key
                    subs, gflags, gnotes = RG.apply(
                        rows_out, line_of_row, row_groups_found, None, headers,
                        confident, LOW, split_keys=(id_key, name_key))
                    if (template_data or {}).get("inferred"):
                        for key, col in ((id_key, id_col), (name_key, name_col)):
                            if key and col and col["inferred"]:
                                inferred_headers.setdefault(
                                    t["name"], {})[key] = RG.INFERRED_NAME
                else:
                    gk = next((h for h in headers
                               if str(h).casefold() == group_noun.casefold()), None)
                    if gk:
                        subs, gflags, gnotes = RG.apply(
                            rows_out, line_of_row, row_groups_found, gk, headers,
                            confident, LOW)
                if gk:
                    for ref, val, why in gflags:
                        flagged.append(_flag(f'{t["name"]}.{ref}', val, why))
                    notes.extend(f'{t["name"]}: {n}' for n in gnotes)
                    subtotals_out[t["name"]] = (gk, subs)
            if (template_data or {}).get("inferred") and all_lines \
                    and t.get("orientation") != "columns":
                # Run T (owner): no-template headers are the page's own
                import printed_names as PN
                _skip = set((inferred_headers.get(t["name"]) or {}))
                if row_groups_found is not None:
                    _skip |= {c["name"] for c in (group_cols.get("ident"), group_cols.get("name"))
                              if c}
                _ren, _unp = PN.column_renames(headers, bands, rows_out, line_of_row,
                                               all_lines, skip=_skip)
                if _ren:
                    printed_renames[t["name"]] = _ren
                    notes.append(f'{t["name"]}: column(s) named as the page prints them: '
                                 + ", ".join(f"{a!r} -> {b!r}" for a, b in _ren.items()))
                for h in _unp:
                    inferred_headers.setdefault(t["name"], {}).setdefault(h, PN.NO_HEADING)
            tables_out[t["name"]] = rows_out
            row_counts[t["name"]] = len(rows_out)
            if len(rows_out) + len(totals) + len(dup_totals) < len(raw):
                incomplete.add(t["name"])

    # A TEMPLATE COLUMN THE DOCUMENT NEVER NAMES, BY ANY WORDING, THAT
    # NONETHELESS RECEIVED VALUES (I9, narrowed in Run B, B8). Only position
    # can have chosen what went there, and that is worth saying out loud.
    if unprinted_cols:
        filled = set()
        for t in slots["tables"]:
            for c in (t.get("columns") or []) + (t.get("fields") or []):
                key = c.get("key") or c.get("header")
                if any(str(r.get(key, "") or "").strip()
                       for r in tables_out.get(t["name"], [])):
                    filled.add(c.get("header"))
        for f in slots["fields"]:
            if f.get("col_header") and str(extracted_fields.get(f["ref"], "")).strip():
                filled.add(f["col_header"])
        hit = [h for h in unprinted_cols if h in filled]
        if hit:
            shown = ", ".join(repr(m) for m in hit[:6])
            notes.append(
                f"{len(hit)} template column heading(s) are not printed "
                f"anywhere in this document ({shown}) — values under them were "
                f"placed by position, not by what the heading means")
        if hit and (template_data or {}).get("inferred"):
            # RUN T14 F5: with NO template the model named these columns
            # from what they hold - position did not choose them; the page
            # simply prints no heading. Each such heading carries the
            # 'prints no heading - please check it' mark instead of a flag.
            import printed_names as PN
            for t in slots["tables"]:
                for c in t.get("columns") or []:
                    if c.get("header") in hit:
                        inferred_headers.setdefault(t["name"], {}).setdefault(
                            c.get("header"), PN.NO_HEADING)
        elif hit:
            flagged.append(_flag(
                "template columns", shown,
                "these column headings do not appear in the document, so "
                "nothing but position decided which source column filled them"))

    # ── CROSS-FIELD CHECKS, by document family (validators.py) ──
    # The family's registered validators, applied by one rule set: FAIL makes
    # each affected value exactly low with the check's reason; UNREADABLE adds
    # the reason and moves no level; PASS is evidence only. A family with
    # nothing registered runs nothing. Run after the tables, so a check may
    # read rows; a row is addressed `<table>_rows[i]`.
    check_notice, check_validation, check_review = {}, {}, False
    row_notice = []
    locale = template_locale(template_data)
    from rules import rules_of
    for res in run_checks(default_doc_type, CheckContext(
            slots["fields"], extracted_fields, pages,
            tables=slots["tables"], rows=tables_out, incomplete=incomplete,
            locale=locale, rules=rules_of(template_data),
            value_pages={ref: (field_prov.get(ref) or {}).get("page")
                         for ref in extracted_fields},
            page_numbers=page_numbers, lines=[] if inferred else list(all_lines or []))):
        for ref, ev in res.evidence.items():
            if ref in field_prov:
                field_prov[ref].update(ev)
        for ref in res.slots:
            row = _row_at(tables_out, ref)
            if row is not None:
                if res.status == FAIL:
                    row["_confidence"] = LOW
                    hit = next((w for rr, w in row_fail if rr is row), None)
                    if hit is None:
                        row_fail.append((row, [res.reason]))
                    else:
                        _add(hit, res.reason)
                elif res.status == UNREADABLE:
                    row_notice.append((row, res.reason))
                continue
            if ref not in extracted_fields:
                continue
            if res.status == FAIL:
                conf_map[ref] = LOW
                failed(ref, res.reason)
            elif res.status == UNREADABLE:
                _add(check_notice.setdefault(ref, []), res.reason)
        flagged.extend(_flag(*f) for f in res.flags)
        notes.extend(res.notes)
        check_validation.update(res.validation)
        check_review = check_review or res.needs_review

    total_cells = len(extracted_fields) + sum(
        len([v for k, v in r.items() if not k.startswith("_") and str(v).strip()])
        for rows in tables_out.values() for r in rows)
    if merged_columns:
        notes.append(f"{merged_columns} value(s) run across a column gutter — "
                     f"two side-by-side blocks merged into one answer")
    if dropped:
        notes.append(f"{dropped} table row(s) were dropped as duplicates — see "
                     f"the flagged rows")
    if empty_rows:
        notes.append(f"{empty_rows} table row(s) were dropped because none of "
                     f"their values landed in a column the template has — see "
                     f"the flagged rows")
    if off_schema_keys:
        notes.append(f"{off_schema_keys} value(s) came back under a column "
                     f"name no table in this template has, and were not "
                     f"written — see the flagged rows")
    if misplaced:
        notes.append(f"{misplaced} value(s) sit under a different column "
                     f"in the document than the slot they were written to")
    if overprinted:
        notes.append(f"{overprinted} value(s) were read off a region where two "
                     f"texts are printed over one another — the string is the "
                     f"two of them interleaved, not anything the page prints")
    if unwitnessed:
        notes.append(f"{unwitnessed} value(s) are spelled by no run of words on "
                     f"the page — they were assembled from words that are not "
                     f"adjacent")
    _log("SLOT", f"filled {len(extracted_fields)}/{len(slots['fields'])} field slots, "
                 f"table rows {row_counts}, {ungrounded} ungrounded value(s), "
                 f"{misplaced} misplaced, {dropped} dropped, "
                 f"{empty_rows} empty, {off_schema_keys} off-schema key(s), "
                 f"{overprinted} overprinted, {unwitnessed} unwitnessed")

    # ── RUN T7b: GEOMETRY FIRST ON PAGES READ BY OCR (engine/geometry_slots.py) ──
    # GEOMETRY_SLOT_FILL = off | scans | all. On the chosen pages a slot the
    # page geometry fills confidently is used (the model's different reading
    # named in a flag); the model fills only what geometry could not, and
    # model text the page's words do not print is rejected.
    import geometry_slots as GS
    _gnums = GS.wanted_pages(GS.mode(), {int(k): v for k, v in (page_origins or {}).items()},
                             page_numbers)
    geometry_stats = {}
    if _gnums and not independent and str(file_path).lower().endswith(".pdf"):
        try:
            _gpages = GS.pages_of(file_path, _gnums)
        except Exception as e:                    # evidence, never a reason to fail
            _gpages = {}
            notes.append(f"geometry reading not run ({type(e).__name__})")
        _otext = {}
        for ln in all_lines or []:
            _otext[line_page(ln)] = _otext.get(line_page(ln), "") + " " + _line_str(ln)
        geometry_stats = merge_geometry(GS, _gpages, slots, extracted_fields, field_prov,
                                        conf_map, flagged, notes, tables_out, failed,
                                        confident, _otext)
    # PAGE ORIGIN. Which page each graded value was read from, and so where its
    # text came from. Decided before the gates, which count the levels the
    # checks produced — not the levels the floor below replaces them with.
    origin_mode = bool(page_origins)
    if origin_mode:
        page_origins = {int(k): v for k, v in page_origins.items()}
        numbers = list(page_numbers or sorted(page_origins))
        page_text = {n: pages[i] for i, n in enumerate(numbers) if i < len(pages)}
        thin = {n for n in page_origins
                if len(str(page_text.get(n, "")).strip()) < 50}
        floored_pages = thin | {n for n, o in page_origins.items() if o != "native"}
        field_page = {ref: page_value_page(field_prov.get(ref), page_origins,
                                           all_lines)
                      for ref in conf_map}
        row_page = [(r, page_value_page({"page": r.get("_page"),
                                         "source": r.get("_source")},
                                        page_origins, all_lines))
                    for rows in tables_out.values() for r in rows]
        page_gates = {}
        for n in sorted(page_origins):
            levels = ([lv for ref, lv in conf_map.items() if field_page[ref] == n]
                      + [r.get("_confidence") for r, pg in row_page if pg == n])
            low_n = sum(1 for lv in levels if lv == LOW)
            ratio_n = (low_n / len(levels)) if levels else 0.0
            page_gates[n] = {
                "origin": page_origins[n],
                "graded_cells": len(levels),
                "low_confidence_cells": low_n,
                "low_confidence_ratio": round(ratio_n, 4),
                "review_gate": ratio_n > 0.30,
                "text_floor": n in thin,
            }

        def page_floored(pg):
            # A value nothing can place is floored whenever the document has
            # any floored page: unplaced is not the same as native.
            return pg in floored_pages if pg is not None else bool(floored_pages)

    # DOCUMENT-LEVEL GATE — a document where more than 30% of cells are low
    # confidence is sent for manual review as a whole, rather than handing the
    # user a wall of per-cell warnings to work through.
    low_cells = sum(1 for v in conf_map.values() if v == LOW)
    low_cells += sum(1 for rows in tables_out.values() for r in rows
                     if r.get("_confidence") == LOW)
    graded = len(conf_map) + sum(len(r) for r in tables_out.values())
    low_ratio = (low_cells / graded) if graded else 0.0
    review_gate = low_ratio > 0.30
    if review_gate:
        notes.append(f"{low_cells} of {graded} cells ({low_ratio:.0%}) are low "
                     f"confidence — this document needs manual review")

    # "medium" at DOCUMENT level is a genuine mixed state — mostly grounded, one
    # or two values not — not a claim about a check that never ran. That is
    # UNVERIFIED, below.
    overall = confident if ungrounded == 0 else (MEDIUM if ungrounded <= 2 else LOW)
    if review_gate:
        overall = LOW
    if origin_mode:
        # THE FLOOR IS PER PAGE. A value read off a page whose text did not
        # come from the PDF's own text layer, or off a page with under 50
        # characters of text, is floored; a value read off a native page in the
        # same file keeps what its checks earned. It used to be one bit for the
        # whole file, so one scanned page took `high` from every digital page
        # beside it, and a blank scan floored a native page.
        conf_map = {ref: (origin_floor(lv) if page_floored(field_page[ref]) else lv)
                    for ref, lv in conf_map.items()}
        # Table rows were never floored at all: a row read off a scan kept
        # `high`. Same rule as a field.
        for r, pg in row_page:
            if page_floored(pg):
                r["_confidence"] = origin_floor(r["_confidence"])
        for origin, what in (("ocr", "no usable text layer — read by OCR, a "
                                     "machine's reading of the page image"),
                             ("pre_ocr", "the text layer is an embedded OCR "
                                         "layer (invisible text over a page "
                                         "image), a machine's reading rather "
                                         "than the document's own words")):
            those = sorted(n for n, o in page_origins.items() if o == origin)
            if those:
                notes.append(f"page {', '.join(map(str, those))}: {what}; "
                             f"values read from it are unverified")
        if floored_pages >= set(page_origins):
            overall = UNVERIFIED
        elif overall in CONFIDENT_LEVELS and (
                any(page_floored(pg) for pg in field_page.values())
                or any(page_floored(pg) for _r, pg in row_page)):
            overall = MEDIUM
    elif file_type in ("scanned_pdf", "image") or len(doc_text.strip()) < 50:
        # No text layer to check any span against. Every cell here was reported
        # as "medium" before Phase 8, which implied a verification that never
        # happened; UNVERIFIED says what is actually true.
        overall = UNVERIFIED
        notes.append("No text layer — spans could not be verified against the "
                     "document; values that passed their checks are "
                     "unverified, and values that failed them stay low")
        conf_map = {k: origin_floor(v) for k, v in conf_map.items()}
        for rows in tables_out.values():
            for r in rows:
                r["_confidence"] = origin_floor(r["_confidence"])

    # Run Q, Q2: side-by-side column groups. (a) A DAILY BALANCE block's
    # lines are running balances, not transactions: left out of a
    # transaction table with a note. (b) A grouped record no row carries is
    # named in a flag with the page's own count. (c) A row read from below a
    # DIFFERENT printed account number is flagged, never filed silently.
    import column_groups as CG
    if page_lines and tables_out:
        _tx = {t["name"] for t in slots["tables"] if re.search(
            r"withdraw|debit|deposit|credit|description|check", " ".join(
                str(h) for h in table_headers(t)), re.I)}
        _missing, _bal = CG.reconcile(page_lines, tables_out, _tx)
        for tname, hit in _bal.items():
            ids = {id(r) for r in hit}
            tables_out[tname] = [r for r in tables_out[tname] if id(r) not in ids]
            notes.append(f"{tname}: left out {len(hit)} daily-balance line(s) - a "
                         f"DAILY BALANCE SUMMARY is a running balance per date, "
                         f"not a transaction")
            import source_inventory as SI
            _figs = [str(r.get(k) or "") for r in hit for k in r
                     if not str(k).startswith("_") and SI.amount_of(str(r.get(k) or "")) is not None
                     and not re.search(r"\d{1,2}/\d{1,2}", str(r.get(k) or ""))]
            not_captured.append(
                f"{len(hit)} daily balance line(s) are left out of table {tname!r}: "
                f"a daily balance summary is a running balance per date, not a "
                f"transaction ({', '.join(_figs[:8])}"
                + (f" and {len(_figs) - 8} more" if len(_figs) > 8 else "") + ").")
        _tgt = next((t["name"] for t in slots["tables"] if t["name"] in _tx),
                    next(iter(tables_out), None))
        for pi, heading, k, total, lost in _missing:
            n = nums[pi] if pi < len(nums) else pi + 1
            flagged.append(_flag(
                f"{_tgt}[side-by-side]", "; ".join(lost)[:200],
                f"page {n} prints {total} records in {k} side-by-side column "
                f"groups ({heading!r}); {len(lost)} of them are not in the "
                f"sheet: {'; '.join(lost)[:160]}"))
            not_captured.append(
                f"Page {n} prints {total} records side by side ({heading!r}); "
                f"{len(lost)} of them are not in the sheet: {'; '.join(lost)[:200]}.")
        _other = CG.other_account_lines(page_lines)
        if _other:
            _at = {}
            for (pi, li), acct in _other.items():
                _at.setdefault(pi, []).append((_flat(_line_str(page_lines[pi][li])), acct))
            def _acct_of(r):
                src = _flat(r.get("_source"))
                if not src:
                    return False           # no source: neither this account nor another
                pg = r.get("_page")
                pis = [i for i, nn in enumerate(nums) if nn == pg] or list(_at)
                return next((a for pi in pis for l, a in _at.get(pi, [])
                             if src in l or (l and l in src)), None)
            _acct = {tn: [_acct_of(r) for r in rows] for tn, rows in tables_out.items()}
            # RUN T14 F5: a table EVERY row of which is read from one other
            # account's section is that section's own table (a linked loan's
            # TRANSACTIONS printed on its own page), when another table holds
            # rows of the statement's own account: its rows are where they
            # belong. A table mixing accounts, or the only table holding rows,
            # is still flagged.
            _own_elsewhere = {tn: any(a is None for on, accs in _acct.items() if on != tn
                                      for a in accs) for tn in _acct}
            for tname, rows in tables_out.items():
                accs = _acct[tname]
                if (accs and all(accs) and len(set(accs)) == 1
                        and _own_elsewhere.get(tname)):
                    notes.append(f"{tname}: every row is read from the section of "
                                 f"account {accs[0]} - kept as that section's table")
                    continue
                for r, acct in zip(rows, accs):
                    if acct:
                        r["_confidence"] = "low"
                        shown = " | ".join(f"{k}={v}" for k, v in r.items()
                                           if not str(k).startswith("_") and str(v).strip())
                        flagged.append(_flag(
                            f"{tname}[other account]", shown[:200],
                            f"read from the section of account {acct}, not this "
                            f"statement's account - check it belongs in this table"))
    # Run Q, Q10: restore the PRINTED spacing of a glued word ("QUICKBITE" ->
    # "QUICK BITE") in the final values - after grounding and confidence, so
    # neither is affected; a note says which values were re-spaced.
    _label_of_ref = {f["ref"]: f["row_label"] for f in slots["fields"]}
    for ref in list(extracted_fields):
        sp = _respace(extracted_fields[ref], all_lines)
        if sp:
            notes.append(f"{_label_of_ref.get(ref, ref)}: printed spacing restored "
                         f"({str(extracted_fields[ref])[:30]!r} -> {sp[:30]!r})")
            extracted_fields[ref] = sp
    for tname, rows in tables_out.items():
        for r in rows:
            for k in [k for k in r if not str(k).startswith("_")]:
                sp = _respace(r.get(k), all_lines)
                if sp:
                    r[k] = sp

    # Run Q, Q6: a table cell holding placeholder text is emptied too - the
    # same rule as a field, with a note and no flag.
    for tname, rows in tables_out.items():
        for r in rows:
            for k in [k for k in r if not str(k).startswith("_")]:
                if RD.placeholder_value(r.get(k), _sample) and                         RD.printed_on_page(r.get(k), pages):
                    # RUN T6 D: printed in the cell - kept as printed, owes a look
                    notes.append(f"{tname}: {str(r[k])[:40]!r} under {k!r} looks like "
                                 f"placeholder text; kept because the page prints it")
                    row_notice.append((r, RD.PLACEHOLDER_PRINTED))
                elif RD.placeholder_value(r.get(k), _sample):
                    notes.append(f"{tname}: {str(r[k])[:40]!r} under {k!r} is "
                                 f"placeholder text, not a value - left empty")
                    r[k] = ""
                    if isinstance(r.get("_ungrounded"), list) and k in r["_ungrounded"]:
                        r["_ungrounded"].remove(k)

    # ── IS ANY OF IT DATA? (Run F, real_data.py) ──
    label_by_ref = {f["ref"]: f["row_label"] for f in slots["fields"]}
    rows_kept = sum(len(rs) for rs in tables_out.values())
    # F1: a BLANK FORM answered anyway. When the pages are labels and blanks
    # and NOT ONE answered value grounds, the answers are inventions: they
    # are cleared with their per-slot flags, and the document says once that
    # it holds no data. One grounded value and this does not apply — the
    # ordinary flags stand.
    blank_cleared = []
    if (extracted_fields and not rows_kept and RD.blank_form_pages(pages)
            and not any(verify_span(v, v, 0, pages)[0] or in_line_order(v, pages)
                        for v in extracted_fields.values())):
        for ref in list(extracted_fields):
            blank_cleared.append(label_by_ref.get(ref, ref))
            extracted_fields.pop(ref, None)
            conf_map.pop(ref, None)
            field_prov.pop(ref, None)
            field_fail.pop(ref, None)
        gone = set(blank_cleared)
        flagged[:] = [f for f in flagged if f.get("ref") not in gone]
        ungrounded = 0
        notes.append(f"blank form: {len(gone)} answer(s) cleared — no answered "
                     f"value is printed on these labels-and-blanks pages")
    # F5: a label printed in two or more STATEMENTS on one page. Nothing on
    # the slot says which statement it means, so the value is low and the
    # ambiguity is said — the stricter of "choose one" and "flag it", because
    # a choice made silently is the failure being fixed.
    col_by_ref = {f["ref"]: f.get("col_header", "") for f in slots["fields"]}
    for ref in list(extracted_fields):
        lab = label_by_ref.get(ref, "")
        under = RD.statements_printing(lab, page_lines)
        head = col_by_ref.get(ref, "")
        if under and head and RD.value_under_statement(
                lab, extracted_fields[ref], head, page_lines):
            # Run F review: the template's own column names the statement
            # (`Total` under `Income Statement` / `Statement of Retained
            # Earnings`) and the value is printed there — not ambiguous.
            under = []
        if under:
            flagged.append(_flag(
                lab, extracted_fields[ref],
                f"ambiguous: {lab!r} is printed in {len(under)} statements on "
                f"this page ({'; '.join(under[:3])}) — check which statement "
                f"this value belongs to"))
            conf_map[ref] = LOW
            failed(ref, CONTENT_CHECK_FAILED)
    # Refusals are visible where other data survives; where nothing does,
    # the document-level "No data found" below says it once.
    no_data = (offered or any(isinstance(v, list) and v for v in
                              (parsed.get("tables") or {}).values())) \
        and not extracted_fields and not rows_kept and (refused or blank_cleared)
    if not no_data:
        for slot, value, why in refused:
            flagged.append(_flag(slot["row_label"], value, f"refused: {why}"))
    no_data_text = ""
    if no_data:
        kinds = sorted({why for _s, _v, why in refused}
                       | ({"invented values on a blank form"} if blank_cleared else set()))
        no_data_text = ("No data found: the document holds no filled values for "
                        "this template — every answer offered was refused ("
                        + "; ".join(kinds) + "), so nothing was extracted.")

    # Run Q, Q4 (job 82, ADP W-2): a page that DRAWS its text as outlines
    # (glyph-sized vector paths, more of them than text characters) has no
    # text layer under its values, so a span not found there was never
    # checked - it is UNVERIFIED with its own reason, not Low. Only a value
    # whose sole failure is grounding moves; any other failed check stands.
    _is_pdf = str(file_path).lower().endswith(".pdf")
    _outl = outlined_pages(file_path) if _is_pdf else set()
    # Run Q Phase 3 (Q7, a sample 1099-B): a table drawn as outlines on a page
    # that ALSO has a text layer. Nothing can ground its values, so each row
    # is compared with the page's geometry instead - the printed record in
    # the same position, its check boxes, and where it prints anything at
    # all (outline_check). A row that disagrees is Low (`row_mismatch`),
    # never moved to "not checked"; a row that agrees joins the outlined
    # rule below. No records, or a row count that differs: no verdict.
    if _is_pdf:
        import outline_check as _OC
        _ol = _OC.outline_pages(file_path)
        for _t in slots["tables"] if _ol else ():
            _name, _keys = _t["name"], table_headers(_t)
            _rows = tables_out.get(_name) or []
            for _pg in sorted(_ol):
                _here = [r for r in _rows if isinstance(r, dict) and r.get("_page") == _pg]
                _verdict = _OC.check_rows(file_path, _pg, _keys, _here)
                for _r, _probs in zip(_here, _verdict or ()):
                    if not _probs:
                        continue
                    _r["_confidence"] = LOW
                    _i = _rows.index(_r)
                    for _k, _why in _probs:
                        flagged.append(_flag(f"{_name}[{_i}].{_k}", _r.get(_k, ""), _why))
                    _k2 = next((k for k, (rr, _w) in enumerate(row_fail) if rr is _r), None)
                    if _k2 is None:
                        row_fail.append((_r, [ROW_MISMATCH]))
                    else:
                        row_fail[_k2] = (_r, list(row_fail[_k2][1]) + [ROW_MISMATCH])
        _outl = _outl | _ol
    # Run Q Phase 2 (job 66, OU check stub): a NATIVE page printing a picture
    # that has no text layer over it - the stub is an image on a page of
    # explanatory text. A value not found in the text layer was read off the
    # picture and never checked: unverified with its own reason, not Low.
    # Same rule as outlines: only a value whose SOLE failure is grounding.
    _pics = {p for p in (image_only_pages(file_path) if _is_pdf else set())
             if (page_origins or {}).get(p, "native") == "native"} - _outl
    for _pages, _code, _say, _note in (
            (_outl, OUTLINED_TEXT,
             "this page draws its text as outlines, so there is no text layer to "
             "check the value against - compare it with the page",
             "text drawn as outlines"),
            (_pics, IMAGE_ONLY,
             "this value was read from a picture on the page, which has no text "
             "layer to check it against - compare it with the page",
             "a picture with no text layer")):
        if _pages and _code == OUTLINED_TEXT:
            # Run Q Phase 3 (Q8): the WHOLE page has no text layer, so every
            # value on it owes the same look. ONE page-level item says so -
            # "verify this page against the image" - instead of the same
            # amber flag on every cell. Each value keeps its honest level
            # (unverified, reason outlined_text); review.py reads that reason
            # alone as `page_check`, carried by this one item.
            for _pg in sorted(_pages):
                _moved = _not_checked({_pg}, _code, _say, slots, conf_map, field_fail,
                                      field_prov, flagged, row_fail)
                if not _moved:
                    continue
                _moved_refs = {f"{_t['name']}[{_i}]."
                               for _t in slots["tables"]
                               for _i, _r in enumerate(tables_out.get(_t["name"]) or [])
                               if isinstance(_r, dict) and _r.get("_page") == _pg
                               and _r.get("_confidence") == UNVERIFIED
                               and "_unchecked" in _r}
                flagged[:] = [f for f in flagged
                              if not (isinstance(f, dict) and (
                                  f.get("reason") == _say
                                  or (str(f.get("ref", "")).startswith(tuple(_moved_refs))
                                      and "could not be grounded" in str(f.get("reason"))))) ]
                _item = (f"verify this page against the image - page {_pg} draws "
                         f"its text as outlines, so there is no text layer to check "
                         f"its {_moved} value(s) against")
                flagged.append(_flag(f"page {_pg}", "", _item))
                notes.append(f"page {_pg}: {_item}")
        elif _pages:
            _moved = _not_checked(_pages, _code, _say, slots, conf_map, field_fail,
                                  field_prov, flagged, row_fail)
            if _moved:
                notes.append(f"page {', '.join(map(str, sorted(_pages)))}: {_note} - "
                             f"{_moved} value(s) could not be checked against a "
                             f"text layer and are unverified, not low")

    # ── DERIVED TOTALS (Run T, 6) ──
    # A total the page does not print, which the model computed, is checked
    # by arithmetic: equal to the sum of a column of the rows it totals, it
    # is DERIVED - not Low, and not presented as read from the page.
    for ref, d in derive_totals(slots["fields"], extracted_fields, conf_map, field_prov,
                                tables_out, pages).items():
        label = next((f["row_label"] for f in slots["fields"] if f["ref"] == ref), ref)
        conf_map[ref] = DERIVED
        field_prov.setdefault(ref, {})["derived"] = d
        field_fail[ref] = [x for x in field_fail.get(ref, []) if x != GROUNDING_FAILED]
        # every reason it was Low says where on the page it was (not) read;
        # it is printed nowhere, and the arithmetic is the check
        flagged[:] = [fl for fl in flagged if fl.get("ref") not in (ref, label)]
        notes.append(f"{label}: not printed on the page; {extracted_fields[ref]!r} is the sum "
                     f"of {d['column']!r} over {d['rows']} rows of {d['table']!r} "
                     f"(checked), marked derived")

    # PER-VALUE ORIGIN AND REVIEW (Gate 2). On EVERY value, native or not, so
    # a reader never has to guess what an absent key means. The only reasons
    # recorded here are owed to origin; a native value carries none.
    if origin_mode:
        machine = [o for o in ("ocr", "pre_ocr") if o in page_origins.values()]

        def origin_of(pg):
            if pg is not None:
                return page_origins[pg]
            # Unplaced, in a document with machine-read pages: assume the
            # value is one of them. Unplaced is not native.
            return machine[0] if machine else "native"
    else:
        legacy_floored = (file_type in ("scanned_pdf", "image")
                          or len(doc_text.strip()) < 50)

        def origin_of(_pg):
            return "ocr" if legacy_floored else "native"

    value_origins = []
    for ref, p in field_prov.items():
        origin = origin_of(field_page.get(ref) if origin_mode else None)
        p["origin"] = origin
        p["review_required"], p["review_reasons"] = review_metadata(
            origin, field_fail.get(ref, []) + check_notice.get(ref, []))
        if ref in conf_map:
            value_origins.append(origin)
    for rows in tables_out.values():
        for r in rows:
            pg = next((pg for rr, pg in row_page if rr is r), None) \
                if origin_mode else None
            origin = origin_of(pg)
            r["_origin"] = origin
            r["_review_required"], r["_review_reasons"] = review_metadata(
                origin, list(next((w for rr, w in row_fail if rr is r), ()))
                + [why for rr, why in row_notice if rr is r])
            value_origins.append(origin)
    # RUN T6 D: ON A PAGE READ BY OCR, TEXT THE PAGE'S WORDS DO NOT PRINT IS
    # REJECTED, never written (table rows). With no text layer the model reads
    # the picture, and a template slot invites it to produce what the
    # template expects - a row label the page does not print. A text cell (no
    # digit) of a table row that no run of the page's OCR words spells -
    # allowing OCR misreads (similarity >= OCR_TEXT_MATCH) - is cleared and
    # flagged. Figures are left to grounding; fields keep the Low flag.
    # RUN T6 D (f): bands printed side by side under the SAME headings
    # (`Description | Current | YTD` three times across) - each row belongs to
    # the group whose heading it is printed under, never another's
    for msg, ref, value in _regroup_repeated_bands(slots, tables_out, all_lines):
        notes.append(msg)
        if ref is not None:
            flagged.append(_flag(ref, value, msg))
    _rejected = [] if independent else _reject_unprinted_ocr_text(
        tables_out, extracted_fields, field_prov, conf_map,
        {f["ref"]: f["row_label"] for f in slots["fields"]}, all_lines)
    for ref, value, label in _rejected:
        flagged.append(_flag(label, value, "rejected: the page was read by OCR and its "
                                           "words do not print this text - it was not "
                                           "written"))
        notes.append(f"{label}: {str(value)[:40]!r} rejected - not printed on the page "
                     f"(OCR words)")
    # ── COMPLETENESS (Run A, A3/A4) ──
    # The extraction against what the page holds. A slot the page shows a
    # value for and the extraction left empty is EMPTY AND FLAGGED; a slot
    # whose label the page does not print stays plain empty and is listed as
    # absent — GL Account and PO number must not make noise.
    cov = SI.coverage(inventory, slots, extracted_fields, tables_out,
                      parsed.get("fields"), page_lines or [], nums,
                      form_lane=bool(form_entries) or bool(blank_widgets),
                      form_entries=form_entries)
    label_of = {f["ref"]: f["row_label"] for f in slots["fields"]}
    # B6: the TOTAL cell carries both numbers. The slot holding the printed
    # total is flagged when the template has one; otherwise the table is.
    for m in cov.get("row_sums") or []:
        printed = {_number_key(p) for p in m["printed"]}
        ref = next((label_of[r] for r, v in extracted_fields.items()
                    if r in label_of and _number_key(v) in printed), None)
        flagged.append(_flag(
            ref or f'{m["table"]}[total]', ", ".join(m["printed"][:3]),
            f'the {m["rows"]} extracted rows sum to {m["row_sum"]} in column '
            f'{m["column"]!r}, but the page prints a total of '
            f'{", ".join(m["printed"][:3])} - a row may be missing or wrong'))
    for ref, why in cov["flag_slots"].items():
        flagged.append(_flag(label_of.get(ref, ref), "", f"{EMPTY_FLAGGED}: {why}"))
    # Run R, R4 (job 129): one reason once - two bands of one name (an
    # inferred template naming two tables "Income Summary") said each twice
    attention = list(dict.fromkeys(cov["reasons"]))
    not_captured.extend(cov.get("not_captured") or [])
    # Run Q, Q5: A BLANK FORM IS DONE, NOT A PROBLEM. Every slot empty, no
    # row, no completeness reason at all (each is evidence: an amount or a
    # word beside a label, a filled widget left out, a value-like token after
    # a printed caption) and no amount anywhere on the page left unplaced. It
    # finishes READY with one plain note, never NEEDS_ATTENTION.
    blank_form = (bool(slots["fields"]) and not extracted_fields
                  and not any(tables_out.values()) and not cov["flag_slots"]
                  # an amount anywhere on the page, placed nowhere, is a
                  # figure the form may hold: never call that form blank
                  and not cov.get("unplaced_amount_count")
                  and not no_data_text and not page_failed
                  and not attention
                  and any(str(p or "").strip() for p in pages))
    if blank_form:
        notes.append("This form is blank: every slot is empty and the page "
                     "prints only its labels.")
    if no_data_text:
        attention.insert(0, no_data_text)
    for n, why in sorted(page_failed.items()):
        attention.append(
            f"The field slots could not be extracted ({why}); only table rows "
            f"were read." if n == 0 else
            f"Page {n} could not be extracted ({why}); the table rows printed "
            f"on it are missing. The other pages were kept.")
    # Run N, N6: a lost page the recovery cap did not reach, by name. Raised
    # unless the final answer holds rows read from that page after all.
    # Run Q, Q1c: "holds rows" means the SAME test the planner used to call
    # the page deficient - at least half its candidate rows. One surviving
    # row used to excuse the page, so a page reading 1 of 4 was silent.
    for n, names, cand in not_recovered:
        have = sum(1 for x in names for r in (tables_out.get(x) or [])
                   if isinstance(r, dict) and r.get("_page") == n)
        if have * 2 >= cand:
            continue
        held = (f"the answer holds only {have} of them" if have
                else "the answer left them out")
        attention.append(
            f"Page {n} was not recovered: it prints about {cand} rows of table "
            f"{', '.join(repr(x) for x in names)}, {held}, and "
            f"the limit of page recovery requests (PAGE_RECOVERY_MAX_CALLS) was "
            f"reached before page {n}. Its rows are missing.")
    for fl in contract_after:
        if fl["kind"] in (C.MISSING_TABLE, C.EMPTY_TABLE) and not blank_form and not (
                form_says_empty and cov.get("form_confirms_empty")) and any(
                x not in unbacked_tables for x in fl["tables"]):
            names = ", ".join(repr(x) for x in fl["tables"] if x not in unbacked_tables)
            attention.append(f"The model's answer did not include the rows of "
                             f"table {names}, and a second request did not "
                             f"return them either.")
    for name, rr in cov["rows"].items():
        for n in rr["no_matching_table"]:
            if len(nums) > 1:
                notes.append(f"no matching table on page {n} (table {name!r})")
    # ── CONSERVATION (Run S, 1a) ──
    # Every number printed at a structural position (a table-row cell, a
    # group header, a total, a labelled field's value) is held by a value of
    # this result, named by a reason above, or named here. See conservation.py.
    try:
        import conservation as CV
        _said = (list(attention) + list(not_captured) + list(notes)
                 + [f"{f.get('value', '')} {f.get('reason', '')}" for f in flagged
                    if isinstance(f, dict)])
        _band_pages = {n for r in (cov.get("rows") or {}).values()
                       for n in r.get("matching_pages") or []}
        _cons = CV.check(page_lines or [], nums,
                         CV.output_values(extracted_fields, tables_out,
                                          {k: v[1] for k, v in subtotals_out.items()}),
                         _said, templated=not (template_data or {}).get("inferred"),
                         band_pages=_band_pages if slots.get("tables") else set())
        attention.extend(_cons["attention"])
        not_captured.extend(_cons["not_captured"])
        conservation_report = {"tokens": _cons["tokens"],
                               "missing": len(_cons["missing"]),
                               "excluded_by_template": _cons["excluded"]}
        # RUN T18: a line standing in the columns of a table's rows and held
        # by none of them (row_coverage.py) - said once, not twice
        import row_coverage as RC
        for _name, _pg, _miss in RC.lost(
                page_lines or [], nums,
                [{"name": t["name"], "headers": table_headers(t),
                  "rows": [(r.get("_page"), _row_text(r)) for r in tables_out.get(t["name"]) or []
                           if isinstance(r, dict)]
                  + [(r.get("_page"), _row_text(r))
                     for r in (subtotals_out.get(t["name"]) or (0, ()))[1] if isinstance(r, dict)]}
                 for t in slots["tables"]],
                [(p or {}).get("source") for p in field_prov.values()] + _said + list(extracted_fields.values()),
                {n for n, o in (page_origins or {}).items() if o != "native"}):
            conservation_report["lost_rows"] = conservation_report.get("lost_rows", 0) + len(_miss)
            attention.append(RC.sentence(_name, _pg, _miss))
    except Exception as e:     # the check never costs the document its result
        _log("CONSERVE", f"conservation check skipped: {e!r}")
        conservation_report = {"error": repr(e)}
    values_need_review = (
        bool(ungrounded) or review_gate or bool(dropped) or bool(merged_columns)
        or bool(regions_warned) or bool(empty_rows) or bool(off_schema_keys)
        or check_review or bool(cov["flag_slots"]))
    for t in attention:
        notes.append(f"NEEDS ATTENTION: {t}")

    needs_review = (bool(ungrounded) or bool(unanswered) or review_gate
                    or bool(dropped) or bool(merged_columns)
                    or bool(regions_warned)
                    or bool(empty_rows) or bool(off_schema_keys)
                    or bool(total_rows)
                    or check_review
                    # THE REVIEW INVARIANT: any value that requires review
                    # makes the document require review — every reason code,
                    # fields and rows alike, no exceptions (amount_unreadable
                    # used to be one). tests/test_review_invariant.py.
                    or any(field_prov[ref]["review_required"]
                           for ref in extracted_fields if ref in field_prov)
                    or any(r.get("_review_required")
                           for rows in tables_out.values() for r in rows)
                    # Scans always need review: a machine's reading is
                    # unverified however well it grounds, and a page that
                    # yielded nothing is a page nobody has read.
                    or any(o != "native" for o in value_origins)
                    or (origin_mode and any(o != "native"
                                            for o in page_origins.values())))

    r = DocumentExtractionResult(filename=file_path.name)
    r.document_type = default_doc_type
    r.success = True
    r.processing_time_ms = int((time.time() - start) * 1000)

    # The label-keyed projection. A label two slots share (a matrix template's
    # `Principal` under 2023 and under 2024) used to collapse to one entry, so
    # the second value vanished from everything that reads by label — the
    # results grid, the combined and per-file exports, the flat table. Such a
    # label is qualified by its column heading, or by its cell reference when
    # the heading does not separate it. A label used once is unchanged.
    label_uses = {}
    for f in slots["fields"]:
        label_uses[f["row_label"]] = label_uses.get(f["row_label"], 0) + 1
    kv = {}
    for ref, v in extracted_fields.items():
        slot = next((f for f in slots["fields"] if f["ref"] == ref), None)
        key = slot["row_label"] if slot else ref
        if slot and label_uses.get(key, 0) > 1:
            head = str(slot.get("col_header") or "").strip()
            key = f"{key} ({head})" if head else f"{key} [{ref}]"
        if key in kv:
            key = f"{key} [{ref}]"
        kv[key] = {"value": v, "confidence": conf_map.get(ref, confident), "ref": ref}

    ed = {
        "document_type": default_doc_type,
        "overall_confidence": overall,
        "extraction_method": "slot_directed",
        "layout_sections": {},
        "extracted_fields": extracted_fields,
        # Kept apart from `extracted_data`, which a cell edit overwrites whole.
        "field_provenance": {ref: field_prov[ref] for ref in extracted_fields
                             if ref in field_prov},
        "extracted_data": kv,
        "table_rows": [],
        "slot_map": {
            "fields": [{k: f[k] for k in ("slot_id", "ref", "row_label", "section")}
                       for f in slots["fields"]],
            "tables": [_table_map(t) for t in slots["tables"]],
        },
        "validation": {
            "flagged_count": len(flagged),
            "flagged_fields": flagged,
            # Run S, 1a: structural tokens printed / not held by any value
            "conservation": conservation_report,
            "confidence_map": conf_map,
            "ungrounded_count": ungrounded,
            "misplaced_count": misplaced,
            "reanchored_count": reanchored,
            "overflow_entries": overflow,
            # B2.2: labels the page does not print word for word (information).
            "label_wording": AL.diagnostics(slots, all_lines),
            "opening_row_count": opening_rows,
            "duplicate_total_row_count": duplicate_total_rows,
            "copied_column_count": copied_cols,
            # What the family's validators record at document level
            # (routing_checksum, micr_band_unreadable, ...).
            **check_validation,
            "dropped_row_count": dropped,
            # I4 — a row dropped because none of its values reached a column
            # this template has, and the values discarded for being keyed with
            # a column name it does not have.
            "empty_row_count": empty_rows,
            # Part 3.5 — a table's own total line, left out on arithmetic
            "total_row_count": total_rows,
            "attached_tail_count": tail_rows,
            "unasked_columns": unasked_columns,
            "stacked_swaps": stacked_swaps,
            "off_schema_key_count": off_schema_keys,
            # One entry per band that more than one region matched:
            # {table, pages, kept_page, kept_rows, left_out}.
            "regions": regions_warned,
            "unbound_row_count": sum(r["left_out"] for r in regions_warned),
            "merged_column_count": merged_columns,
            "overprinted_count": overprinted,
            "unwitnessed_count": unwitnessed,
            "low_confidence_cells": low_cells,
            "graded_cells": graded,
            "low_confidence_ratio": round(low_ratio, 4),
            "document_needs_review": review_gate,
            "grounded_count": max(0, total_cells - ungrounded),
            # RUN T7b: what the geometry-first reading did (empty when off)
            **({"geometry": {k: v for k, v in geometry_stats.items() if v}}
               if any((geometry_stats or {}).values()) else {}),
            # {file page: origin} and {file page: that page's own gate}, for
            # the pages this result was extracted from.
            **({"independent_readers": True} if independent and not OCR_TEXT_SHOWN.get() else {}),
            **({"page_origins": dict(page_origins), "page_gates": page_gates}
               if origin_mode else {}),
        },
        "validation_notes": notes,
        "needs_review": needs_review,
        # Run Q, Q5: every slot empty and nothing printed to fill them
        **({"blank_form": True,
            "blank_form_note": "This form is blank: every slot is empty and the "
                               "page prints only its labels."} if blank_form else {}),
        "template_type": "slot",
        "template_regions": {"primary_mode": "slot"},
        # Phase 3 — when the template was inferred rather than chosen, the grid
        # travels with the result so export can write a proper sheet for it and
        # the UI can offer "save this as a template".
        "inferred_template": (template_data or {}).get("inferred"),
        "inferred_grid": ((template_data or {}).get("layout")
                          if (template_data or {}).get("inferred") else None),
        "shape_signature": (template_data or {}).get("shape_signature"),
        # I5 — {cell_ref: {source, page}} for every inferred label the page
        # actually prints. Recorded, never required; a label the document does
        # not print simply has no entry. See extractor._label_provenance.
        "inferred_label_provenance": (
            (template_data or {}).get("inferred_label_provenance")
            if (template_data or {}).get("inferred") else None),
        "raw_llm_responses": [getattr(resp, "raw_text", "")] if resp else [],
    }
    for name, rows in tables_out.items():
        ed[f"{name}_rows"] = rows
    if not_captured:
        ed["not_captured"] = not_captured
    field_renames = {}
    if (template_data or {}).get("inferred") and all_lines:
        # Run T (owner): an inferred field label the page does not print is
        # replaced by the label printed before its value, or marked inferred
        import printed_names as PN
        for f in slots["fields"]:
            ref, label = f["ref"], f["row_label"]
            if not str(extracted_fields.get(ref) or "").strip() \
                    or PN.printed_anywhere(label, all_lines):
                continue
            # RUN T18: on a scan a label read with a letter wrong is printed all the same
            if (field_prov.get(ref) or {}).get("origin") in ("ocr", "pre_ocr") \
                    and PN.printed_nearly(label, all_lines):
                continue
            new = PN.field_label(extracted_fields[ref],
                                 (field_prov.get(ref) or {}).get("source"), all_lines)
            new = new or PN.total_line(extracted_fields[ref], (field_prov.get(ref) or {}).get("source"), all_lines)
            if new and PN.says_less(new, label):
                continue                     # `TOTAL` for what is known to be Total Taxes
            if new and new.casefold() != str(label).casefold() and not any(
                    g["row_label"].casefold() == new.casefold() for g in slots["fields"]) \
                    and new.casefold() not in {x.casefold() for x in field_renames.values()}:
                field_renames[ref] = new
                notes.append(f"{label!r} named as the page prints it: {new!r}")
            else:
                inferred_headers.setdefault("_fields", {}).setdefault(label, PN.NO_LABEL)
    if inferred_headers:
        # Run S, 1b: column names the engine chose (the page prints none);
        # the export marks the header cell, never the values under it
        ed["inferred_headers"] = inferred_headers
    if printed_renames or field_renames:
        import printed_names as PN
        PN.apply(ed, printed_renames, field_renames)
    for name, (gk, subs) in subtotals_out.items():
        ed[f"{name}_group_key"] = gk
        ed[f"{name}_subtotals"] = subs

    # ── STATE AND DIAGNOSTICS (Run A, A0/A4/A8) ──
    # READY: nothing outstanding. NEEDS_REVIEW: values to confirm.
    # NEEDS_ATTENTION: the page holds something the extraction does not — a
    # missing table or section, unplaced amounts, unread pages. FAILED is set
    # where the call itself failed, above. `needs_review` keeps its old
    # meaning for every older reader; `document_state` is the new truth.
    ed["attention"] = [{"id": f"att-{i + 1}", "text": t, "disposition": None}
                       for i, t in enumerate(attention)]
    ed["document_state"] = ("NEEDS_ATTENTION" if attention else
                            "NEEDS_REVIEW" if (values_need_review or any(
                                o != "native" for o in value_origins)) else
                            "READY")
    if attention:
        ed["needs_review"] = True
    usage = C.summarise(attempts)
    from_page = {}
    for ref, p in ed["field_provenance"].items():
        if p.get("page") is not None:
            from_page[p["page"]] = from_page.get(p["page"], 0) + 1
    for rows in tables_out.values():
        for row in rows:
            if row.get("_page") is not None:
                from_page[row["_page"]] = from_page.get(row["_page"], 0) + 1
    ledger = {}
    for n in nums:
        pg = inventory["pages"].get(n) or {}
        if pg.get("unreadable") or n in page_failed:
            ledger[str(n)] = "failed"
        elif from_page.get(n) or pg.get("amounts") or pg.get("widget_values")                 or pg.get("dated_rows") or pg.get("item_rows"):
            ledger[str(n)] = "processed"
        else:
            ledger[str(n)] = "processed_empty"
    ed["diagnostics"] = {
        "attempts": attempts,
        "usage": usage,
        "call_strategy": call_strategy,
        "contract": {"first": contract_first, "after": contract_after,
                     "retried_slots": retry_ids, "retried_tables": retry_tables},
        "inventory": inventory["totals"],
        "coverage": {k: cov[k] for k in ("reasons", "flag_slots", "absent",
                                          "empty_bands", "widget_values",
                                          "widget_unplaced", "unplaced_amounts",
                                          "unplaced_amount_count", "rows")},
        "pages": ledger,
    }
    if resp is not None and usage["total_tokens"] is not None:
        # tokens_used is what the worker stores: every attempt of this
        # document, thinking tokens included.
        try:
            resp.tokens_used = usage["total_tokens"]
        except AttributeError:
            pass
    r.extracted_data = ed
    r.extraction_response = resp
    _log("RESULT", f"slot-directed: {len(kv)} fields, "
                   f"{sum(len(v) for v in tables_out.values())} table rows, {overall}")
    return [r]
