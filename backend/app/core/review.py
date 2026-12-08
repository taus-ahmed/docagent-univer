"""
Review — what a person must still check, decided in ONE place.

The engine marks every value with a confidence level and, where something is
owed, `review_required` plus `review_reasons` (docs/OCR-READER-SEAM-DESIGN.md
§12). This module turns that into the three things the review screen and the
export both need, so the two can never disagree:

* `REASONS` — every reason code, as a short label and a longer explanation.
  An unknown code is never hidden: `reason_text` falls back to the raw code.
* `value_status` — the review status of one value: `verified`, `grounded`,
  `unverified`, `low`, `edited`, `empty_flagged`, `empty` or `unknown`, and
  whether it is still UNRESOLVED.
* `document_values` / `summarise` — every value of a stored result, and the
  counts the screen and the export header show.

A value is unresolved when it needs a person and no person has dealt with it:
its level is `unverified`, `low` or unrecognised, or it is empty and flagged,
or it carries `review_required` — and it has been neither edited nor marked
reviewed (on the value, or the whole document). `verified` and `grounded`
values that owe nothing are resolved by the checks themselves.

Review marks live inside the stored result (`extraction_json`), so no schema
change is needed: `field_provenance[ref]["reviewed"]`, a row's `_reviewed`,
and `review.document_reviewed` for a whole document.
"""
from __future__ import annotations

from typing import Any, Iterable, Optional

from app.core.confidence import DERIVED, EDITED, GROUNDED, HIGH, LOW, UNVERIFIED

#: code -> (label, tooltip). The label fits a badge; the tooltip says what
#: happened and what to check. Keep in step with §12 of
#: docs/OCR-READER-SEAM-DESIGN.md (tests/test_review_reasons.py enforces it).
REASONS: dict[str, tuple[str, str]] = {
    "placeholder_printed": (
        "Placeholder text printed on the form",
        "The form prints text that looks like a placeholder (YOUR CITY, XX,XXX.00) in "
        "this box. It is kept exactly as printed; check whether the form was filled."),
    "ocr_origin": (
        "Read from a scan, please verify",
        "The page had no text layer and was read by OCR. A misread character "
        "would still match the OCR text, so compare this value with the image."),
    "readings_disagree": (
        "Two readings of the scan differ; the other one",
        "The page is a picture. It was read twice and the two readings are not the same; "
        "the other reading is in brackets. Compare this value with the image."),
    "one_reading_only": (
        "Only one of two readings found this",
        "The page is a picture. It was read twice and the second reading does not show this "
        "value. Compare it with the image."),
    "other_row": (
        "The page prints this on another line",
        "The page is a picture. It prints this row's name and these figures on different "
        "lines. Compare the whole row with the image."),
    "pre_ocr_origin": (
        "Read from an embedded OCR layer",
        "The page's text is a scanner's OCR reading laid over an image, not "
        "the document's own text. Compare this value with the image."),
    "grounding_failed": (
        "Not found on the page as quoted",
        "The words the value was read from could not be found on the page, "
        "or were assembled from words that are not next to each other."),
    "wrong_label": (
        "Perhaps another field's value",
        "The words printed beside this value are not the label the template asks for. Compare it with the page."),
    "second_opinion": (
        "Asked twice, two answers",
        "The document was asked about this value a second time, in other words, and gave a different answer (shown). Compare both with the page."),
    "placement_failed": (
        "Sits under a different column",
        "The value is printed under another column than the one it was "
        "written to, or it joins two side-by-side blocks."),
    "content_check_failed": (
        "More than one piece of information",
        "The cell holds something besides the value it asks for, such as an "
        "email address, a phone number or a sentence around a date or amount."),
    "checksum_failed": (
        "Routing number failed its check digit",
        "These nine digits fail the ABA routing-number checksum, so they "
        "cannot be a routing number as read."),
    "routing_checksum_failed": (
        "Not a valid routing number",
        "A routing number is exactly nine digits that pass the ABA checksum. "
        "This value is not, so it is probably another number from the "
        "cheque's bottom line in the wrong slot."),
    "possible_swap": (
        "Routing and account may be swapped",
        "The routing value fails the routing-number check and the account "
        "value passes it. The suggested correction is in the reason; nothing "
        "was moved."),
    "cheque_number_missing": (
        "Cheque number empty",
        "The cheque's bottom line carries a 3-6 digit group shaped like a "
        "cheque number, and this slot is empty."),
    "cheque_number_mismatch": (
        "Cheque number differs from the top right",
        "The cheque number in this slot is not the number printed at the "
        "cheque's top right."),
    "total_row_mismatch": (
        "Total line disagrees with the total slot",
        "The table holds a total line with the same label as a total below "
        "the table, and the two amounts differ. Both are kept."),
    "assets_not_equal_liabilities_plus_equity": (
        "The document's own totals do not balance",
        "Total assets and total liabilities & equity differ by more than "
        "rounding. The difference is in the reason."),
    "amount_mismatch": (
        "Amount in figures and in words disagree",
        "The cheque's amount in figures and its amount in words both read "
        "clearly and do not match. Either could be wrong."),
    "amount_unreadable": (
        "Figures/words check could not be completed",
        "One of the cheque's two amounts could not be read with certainty, so "
        "they could not be compared."),
    "micr_band_unreadable": (
        "MICR line could not be read",
        "The cheque's MICR band is there but none of its digits could be "
        "read, so the routing and account numbers are not confirmed by it."),
    "totals_mismatch": (
        "Invoice totals do not add up",
        "The line items do not sum to the subtotal, or subtotal + charges + "
        "tax - discount does not equal the total (within one cent)."),
    "totals_unreadable": (
        "Invoice totals could not be checked",
        "A value the totals check needs is not a plain amount (for example "
        "'TBD' or a percentage)."),
    "balance_mismatch": (
        "Statement balances do not add up",
        "Opening balance + credits - debits does not equal the closing "
        "balance, or a row's balance does not follow from the one before it."),
    "balance_unreadable": (
        "Statement balances could not be checked",
        "A value the balance check needs is not a plain amount (for example "
        "'12.00 CR')."),
    "payslip_mismatch": (
        "Payslip totals do not add up",
        "Gross pay - total deductions does not equal net pay, or the listed "
        "deductions do not sum to the total deductions (within one cent)."),
    "payslip_unreadable": (
        "Payslip totals could not be checked",
        "A value the payslip check needs is not a plain amount."),
    "receipt_mismatch": (
        "Receipt totals do not add up",
        "The items do not sum to the subtotal, or subtotal + tax + tip/fees - "
        "discount does not equal the total (within one cent)."),
    "receipt_unreadable": (
        "Receipt totals could not be checked",
        "A value the receipt check needs is not a plain amount."),
    "outlined_text": (
        "Text drawn as outlines, please verify",
        "This page draws its text as vector outlines, so there is no text "
        "layer to check the value against. Compare it with the page."),
    "row_mismatch": (
        "Does not match the printed record",
        "This row disagrees with the record printed in the same position: a "
        "value where the page prints nothing, a printed value left empty, or a "
        "check box answered differently from the box on the page."),
    "image_only": (
        "Read from a picture on the page, please verify",
        "This value was read from a picture printed on the page. The picture "
        "has no text layer to check the value against. Compare it with the page."),
    "thin_text_layer": (
        "Page text may be incomplete",
        "An image covers this page and its text layer could not be compared "
        "with an OCR reading, so the text may carry only part of the page."),
    "possible_multiple_documents": (
        "May contain more than one document",
        "The engine could not establish how many documents (or cheques) "
        "this record holds and kept it as one rather than guess a split. The "
        "notes say at which page a new one may begin."),
    "possible_duplicate": (
        "Possible duplicate",
        "Another record in this batch looks like the same cheque (same bank, "
        "account and serial number). Check it was not scanned twice."),
    "number_ambiguous": (
        "Number format is ambiguous",
        "This could be a thousands separator or a decimal point, and nothing on the document says which. The text is kept as printed; set the template's or firm's locale, or check the value."),
    "minor_units_mismatch": (
        "Decimals do not fit the currency",
        "The amount has more or fewer decimal places than its currency uses. Check the amount and the currency."),
    "date_ambiguous": (
        "Day and month could be swapped",
        "This date reads one way in the US and another elsewhere, and nothing on the document says which. Check it, or set the template's or firm's locale."),
    "date_unreadable": (
        "Date in another script",
        "The date uses digits the engine does not read. Check it against the document."),
    "non_english_text": (
        "Not English — not checked",
        "This value was read from text in another language or script. The engine's checks only understand English, so compare it with the document."),
    "currency_mismatch": (
        "Amounts in different currencies",
        "These amounts are added or compared, but they are in different currencies. Check which currency each one is in."),
    "currency_ambiguous": (
        "Currency unclear",
        "These amounts may be in different currencies (for example US and Canadian dollars). Check the currency of each."),
    "iban_invalid": (
        "IBAN is not valid",
        "The IBAN fails its length or check-digit test, so at least one character is wrong."),
    "swift_invalid": (
        "SWIFT/BIC is not valid",
        "The SWIFT/BIC code is not in the right format or names no country."),
    "sort_code_invalid": (
        "Sort code is not valid",
        "A UK sort code is six digits (12-34-56)."),
    "gstin_invalid": (
        "GSTIN is not valid",
        "The GSTIN fails its format or its check character, so at least one character is wrong."),
    "pan_invalid": (
        "PAN is not valid",
        "The PAN is not in the right format."),
    "pan_gstin_mismatch": (
        "PAN does not match the GSTIN",
        "A GSTIN contains its holder's PAN; these two do not agree, so one of them is wrong."),
    "ifsc_invalid": (
        "IFSC is not valid",
        "An IFSC is 4 letters, a zero, then 6 letters or digits."),
    "vat_format_invalid": (
        "VAT number format is wrong",
        "This VAT number does not have the format its country prefix requires."),
    "trn_invalid": (
        "TRN is not valid",
        "A UAE TRN is 15 digits."),
    "ein_invalid": (
        "EIN is not valid",
        "A US EIN is nine digits (12-3456789) with an assigned prefix."),
    "category_uncertain": (
        "Category not certain",
        "No single category rule fits this row. Choose its category, or add a rule to the template or firm list."),
    "row_count_mismatch": (
        "Transaction count does not match",
        "The statement says how many transactions it has, and a different number of rows was read. A row may have been missed or added."),
    "rule_failed": (
        "Template rule failed",
        "A check written into this template did not hold for these values (the rule's name follows). One of them is probably wrong."),
    "rule_unreadable": (
        "Template rule not checked",
        "A check written into this template could not be applied to these values (the rule's name follows), so they were not checked by it."),
    "void_marker": (
        "Marked void or copy",
        "The document is stamped VOID, SPECIMEN, COPY or similar. Its values are shown for checking only."),
    "paid_marker": (
        "Stamped PAID",
        "The document is stamped PAID. Check it has not already been settled before acting on it."),
    "redacted_or_obscured": (
        "Painted over or unreadable",
        "Part of the page is blacked out or too dark to read. This value may be there but could not be read, and nothing was guessed."),
}


def reason_text(code: str) -> tuple[str, str]:
    """(label, tooltip) for a code; an unknown code shows itself. A declared
    rule's code carries the rule's name (`rule_failed:lines_sum`), shown in
    the label."""
    if code in REASONS:
        return REASONS[code]
    base, _, name = str(code).partition(":")
    if name and base in REASONS:
        label, tip = REASONS[base]
        return (f"{label} ({name})", tip)
    return (f"Needs review ({code})",
            f"Reason code '{code}' has no description yet. The value still "
            f"needs review.")


#: status -> (label, meaning). The status is what the badge and the export
#: show; the level is the engine's claim it is derived from.
STATUSES: dict[str, tuple[str, str]] = {
    "verified": ("Verified", "Found on the page as quoted, under a label you wrote."),
    "grounded": ("Grounded", "Found on the page as quoted; the label was named by the model."),
    "unverified": ("Unverified", "Machine-read (a scan or an image); compare with the page."),
    "page_check": ("Verify the page", "On a page with no text layer (text drawn as "
                   "outlines): verify the whole page against its image, once."),
    "low": ("Low", "A check failed; this value is probably wrong."),
    "edited": ("Edited", "Typed by a person."),
    "arithmetic": ("Checked by arithmetic", "Machine-read, and confirmed by an exact sum "
                   "printed on the same document, to the cent."),
    "empty_flagged": ("Empty, flagged", "Nothing was extracted, and something says a value was expected."),
    "empty": ("Empty", "Nothing was extracted."),
    "unknown": ("Unknown", "The value carries no recognised confidence level."),
}

#: the one reason a value's review is carried by its page (Run Q Phase 3)
PAGE_CHECK_REASON = "outlined_text"

_LEVEL_STATUS = {HIGH: "verified", GROUNDED: "grounded", UNVERIFIED: "unverified",
                 LOW: "low", EDITED: "edited", DERIVED: "derived",
                 "arithmetic": "arithmetic"}
_NEEDS_PERSON = {"unverified", "low", "empty_flagged", "unknown"}


#: Run G, G4: what a reviewer said about ONE value. Stored on the value's
#: review mark (`field_provenance[ref]["reviewed"]["disposition"]`, or a
#: row's `_reviewed_cells[column]["disposition"]`) with who and when, and
#: logged in `edit_log`.
#:
#:   accepted_as_is   the value is right as extracted
#:   corrected        the reviewer typed the right value (edit + accept, one step)
#:   confirmed_empty  the document really has no value here; the slot is
#:                    cleared, its flag is set aside, and the export shows a
#:                    plain empty cell
VALUE_DISPOSITIONS = {
    "accepted_as_is": "Accepted as is",
    "corrected": "Corrected",
    "confirmed_empty": "Confirmed empty",
}


def value_status(value: Any, level: Optional[str], *, review_required: bool = False,
                 reasons: Iterable[str] = (), flagged: bool = False,
                 reviewed: bool = False, disposition: Optional[str] = None) -> dict:
    """The review status of one value.

    `resolved` is False while a person still owes it a look."""
    reasons = [str(r) for r in (reasons or [])]
    if disposition == "confirmed_empty":
        # A person checked: nothing belongs here. An empty value that owes
        # nothing, whatever the machine expected.
        return {"status": "empty", "reasons": reasons, "review_required": False,
                "reviewed": True, "resolved": True, "disposition": disposition}
    empty = value is None or str(value).strip() == ""
    if level == EDITED:
        status = "edited"
    elif empty:
        status = "empty_flagged" if (flagged or review_required or reasons) else "empty"
    else:
        status = _LEVEL_STATUS.get(str(level or ""), "unknown")
    if status == "unverified" and PAGE_CHECK_REASON in reasons and set(reasons) <= {
            PAGE_CHECK_REASON, "ocr_origin"}:
        # Run Q Phase 3 (Q8): on a page with no text layer at all, every value
        # owes the same look, and ONE page-level item ("verify this page
        # against the image") carries it - not an amber flag per cell. Only
        # when that is the value's sole reason (with the OCR origin an
        # outlined page read by OCR implies); any other reason stands.
        status, review_required = "page_check", False
    owes = status in _NEEDS_PERSON or bool(review_required)
    resolved = status == "edited" or bool(reviewed) or bool(disposition) or not owes
    return {"status": status, "reasons": reasons, "review_required": bool(review_required),
            "reviewed": bool(reviewed) or bool(disposition), "resolved": resolved,
            "disposition": disposition}


def _mark_disposition(mark) -> Optional[str]:
    d = mark.get("disposition") if isinstance(mark, dict) else None
    return d if d in VALUE_DISPOSITIONS else None


def cell_mark(row: dict, col: str):
    """The per-cell review mark of a table cell (Run G), or None."""
    cells = row.get("_reviewed_cells") if isinstance(row, dict) else None
    m = cells.get(col) if isinstance(cells, dict) else None
    return m if isinstance(m, dict) else None


def row_cell_review(row: dict, col: str, level):
    """(level, review_required, reasons) of one cell of a row (RUN T16).

    A row says what it owes as a WHOLE (`_review_required`, `_review_reasons`).
    A row that also carries `_cell_reasons` ({column: [reason]}) has said
    which cells its doubt is about, so the others owe nothing: the row's own
    reasons then count for every cell only when they are in `_row_reasons`.
    `_cell_levels` ({column: level}) is a cell's own level, when it differs."""
    row = row if isinstance(row, dict) else {}
    cells = row.get("_cell_reasons")
    level = (row.get("_cell_levels") or {}).get(col, level)
    mis = row.get("_misplaced")
    if isinstance(mis, dict) and not isinstance(cells, dict) and col not in (mis.get("columns") or []) \
            and level == LOW and col not in (row.get("_ungrounded") or [])             and not any(ch.isdigit() for ch in str(row.get(col) or "").rsplit(" ", 1)[-1]):
        # RUN T16: a figure under the wrong column puts the row's FIGURES in
        # doubt (one of them took its place), not its words
        rest = [r for r in row.get("_review_reasons") or [] if r != "placement_failed"]
        if not rest:
            return mis.get("level"), False, []
    if not isinstance(cells, dict):
        return level, bool(row.get("_review_required")), row.get("_review_reasons") or []
    reasons = list(dict.fromkeys(list(row.get("_row_reasons") or []) + list(cells.get(col) or [])))
    return level, bool(reasons), reasons


def table_keys(ed: dict) -> list[tuple[str, str]]:
    """(table name, result key) for every table of a stored result."""
    out, seen = [], set()
    for t in ((ed.get("slot_map") or {}).get("tables") or []):
        name = str(t.get("name") or "table")
        key = f"{name}_rows"
        if key not in seen:
            out.append((name, key)); seen.add(key)
    for key, rows in ed.items():
        if (isinstance(key, str) and key.endswith("_rows") and key not in seen
                and isinstance(rows, list) and rows):
            out.append((key[: -len("_rows")], key)); seen.add(key)
    return out


def _flagged_labels(ed: dict) -> set[str]:
    flags = (ed.get("validation") or {}).get("flagged_fields") or []
    return {str(f.get("ref")) for f in flags if isinstance(f, dict) and f.get("ref")}


def document_reviewed(ed: dict) -> bool:
    return bool((ed.get("review") or {}).get("document_reviewed"))


def document_values(ed: dict) -> list[dict]:
    """Every value of a stored result with its status, fields first, then
    each table's cells in row order. A legacy result with no slot map
    contributes its label projection only."""
    if not isinstance(ed, dict):
        return []
    doc_ok = document_reviewed(ed)
    flagged = _flagged_labels(ed)
    cmap = (ed.get("validation") or {}).get("confidence_map") or {}
    prov = ed.get("field_provenance") or {}
    fields = ed.get("extracted_fields") or {}
    labels = {str(f.get("ref")): f.get("row_label") or f.get("ref")
              for f in ((ed.get("slot_map") or {}).get("fields") or []) if f.get("ref")}
    out = []
    refs = list(labels) + [r for r in fields if r not in labels]
    if refs:
        for ref in refs:
            p = prov.get(ref) or {}
            label = labels.get(ref, ref)
            v = fields.get(ref, "")
            st = value_status(v, _image_level(ed, cmap.get(ref)),
                              review_required=bool(p.get("review_required")),
                              reasons=p.get("review_reasons") or [],
                              flagged=label in flagged or ref in flagged,
                              reviewed=doc_ok or bool(p.get("reviewed")),
                              disposition=_mark_disposition(p.get("reviewed")))
            out.append({"kind": "field", "ref": ref, "label": label, "value": v,
                        "level": cmap.get(ref), "page": p.get("page"),
                        "source": p.get("source"), **st})
    else:
        for label, e in (ed.get("extracted_data") or {}).items():
            if not isinstance(e, dict):
                continue
            st = value_status(e.get("value"), e.get("confidence"),
                              flagged=label in flagged, reviewed=doc_ok)
            out.append({"kind": "field", "ref": e.get("ref"), "label": label,
                        "value": e.get("value"), "level": e.get("confidence"),
                        "page": None, "source": None, **st})
    for name, key in table_keys(ed):
        for i, row in enumerate(ed.get(key) or []):
            if not isinstance(row, dict):
                continue
            ungrounded = set(row.get("_ungrounded") or [])
            edited = set(row.get("_edited") or [])
            for col, v in row.items():
                if str(col).startswith("_"):
                    continue
                level, req, why = row_cell_review(row, col, LOW if col in ungrounded
                                                  else row.get("_confidence"))
                level = _image_level(ed, EDITED if col in edited else level)
                cm = cell_mark(row, col)
                st = value_status(v, level, review_required=req, reasons=why,
                                  reviewed=doc_ok or bool(row.get("_reviewed")) or bool(cm),
                                  disposition=_mark_disposition(cm))
                if st["status"] in ("empty", "empty_flagged"):
                    continue          # a blank cell in a row is not a value
                out.append({"kind": "cell", "table": name, "row": i, "column": col,
                            "row_id": row.get("_row_id"),
                            "ref": None, "label": f"{name} row {i + 1}: {col}",
                            "value": v, "level": level, "page": row.get("_page"),
                            "source": row.get("_source"), **st})
    out.extend(category_values(ed, doc_ok))
    return out


def category_values(ed: dict, doc_ok: bool = False) -> list[dict]:
    """The categories the option assigned (engine/categorize.py), as values
    with the SAME status rules as any other: a rule hit is `grounded`, a model
    guess `unverified` (owes review), "Uncategorized" carries its reason. A
    category is resolved when its row (or the document) is marked reviewed."""
    out = []
    keys = dict(table_keys(ed))
    for name, entries in (ed.get("categories") or {}).items():
        rows = ed.get(keys.get(name, f"{name}_rows")) or []
        for e in entries or []:
            if not isinstance(e, dict) or not isinstance(e.get("row"), int):
                continue
            row = rows[e["row"]] if 0 <= e["row"] < len(rows) and isinstance(rows[e["row"]], dict) else {}
            reasons = list(e.get("reasons") or [])
            st = value_status(e.get("category"), e.get("level"),
                              review_required=bool(reasons) or e.get("by") == "model",
                              reasons=reasons, reviewed=doc_ok or bool(row.get("_reviewed")))
            how = {"rule": f"{e.get('rule')} rule matched {e.get('matched')!r}",
                   "model": "suggested by the model, not checked"}.get(e.get("by"), e.get("note", ""))
            out.append({"kind": "category", "table": name, "row": e["row"], "column": "Category",
                        "ref": None, "label": f"{name} row {e['row'] + 1}: Category",
                        "value": e.get("category"), "level": e.get("level"),
                        "page": row.get("_page"), "source": how, **st})
    return out


# ── lookups for the export writers ───────────────────────────────────────────
#: Writers that lay values out by template address (the legacy form, table,
#: mixed and layout writers, the combined and per-file sheets) ask for ONE
#: value's status at the moment they write it. These gather the inputs; the
#: status itself is `value_status`, the function the screen uses.

_MISSING = object()


def _image_level(ed: dict, level):
    """An image upload has no text layer: nothing in it was checked, whatever
    level a legacy record carries. An edit is still an edit."""
    if ed.get("image_upload") and level != EDITED:
        return UNVERIFIED
    return level


def field_status(ed: Any, ref: Optional[str] = None, label: Optional[str] = None,
                 value: Any = _MISSING) -> dict:
    """The status of one field value, found by template ref and/or label."""
    ed = ed if isinstance(ed, dict) else {}
    cmap = (ed.get("validation") or {}).get("confidence_map") or {}
    prov = ed.get("field_provenance") or {}
    fields = ed.get("extracted_fields") or {}
    inner = ed.get("extracted_data") or {}
    entry = inner.get(label) if label is not None else None
    if not isinstance(entry, dict):
        entry = None
        if ref is not None:
            entry = next((e for e in inner.values() if isinstance(e, dict)
                          and str(e.get("ref")) == str(ref)), None)
    if ref is None and entry:
        ref = entry.get("ref")
    p = prov.get(ref) if ref is not None else None
    p = p if isinstance(p, dict) else {}
    level = cmap.get(ref) if ref is not None else None
    if level is None and entry:
        level = entry.get("confidence")
    if p.get("edited"):
        level = EDITED
    level = _image_level(ed, level)
    if value is _MISSING:
        value = fields.get(ref) if ref in fields else (entry or {}).get("value", "")
    if isinstance(value, dict):
        value = value.get("value", "")
    flagged = _flagged_labels(ed)
    return value_status(value, level,
                        review_required=bool(p.get("review_required")),
                        reasons=p.get("review_reasons") or [],
                        flagged=str(ref) in flagged or (label is not None and str(label) in flagged),
                        reviewed=document_reviewed(ed) or bool(p.get("reviewed")),
                        disposition=_mark_disposition(p.get("reviewed")))


def row_cell_status(ed: Any, row: Any, col: str) -> dict:
    """The status of one table cell, from the row dict it was written from.
    A legacy row with no `_confidence` is `unknown`, which needs review."""
    ed = ed if isinstance(ed, dict) else {}
    row = row if isinstance(row, dict) else {}
    v = row.get(col, "")
    level = row.get("_confidence")
    if isinstance(v, dict):
        level = v.get("confidence") or level
        v = v.get("value", "")
    if col in set(row.get("_ungrounded") or []):
        level = LOW
    level, req, why = row_cell_review(row, col, level)
    if col in set(row.get("_edited") or []):
        level = EDITED
    level = _image_level(ed, level)
    cm = cell_mark(row, col)
    return value_status(v, level, review_required=req, reasons=why,
                        reviewed=document_reviewed(ed) or bool(row.get("_reviewed")) or bool(cm),
                        disposition=_mark_disposition(cm))


def layout_values(ed: Any) -> list[dict]:
    """The values of a LEGACY layout result (`layout_sections`), which the
    layout writer exports and `document_values` does not list: no review
    route can address them, but an export must still count and mark them."""
    out = []
    ls = ed.get("layout_sections") if isinstance(ed, dict) else None
    for name, sec in (ls.items() if isinstance(ls, dict) else []):
        for i, row in enumerate((sec or {}).get("rows") or [] if isinstance(sec, dict) else []):
            if not isinstance(row, dict) or row.get("value") in (None, ""):
                continue
            st = row_cell_status(ed, {"value": row.get("value"),
                                      "_confidence": row.get("confidence")}, "value")
            out.append({"kind": "cell", "table": f"layout:{name}", "row": i,
                        "column": "value", "ref": None,
                        "label": f"{name} row {i + 1}", "value": row.get("value"),
                        "level": row.get("confidence"), "page": None,
                        "source": None, **st})
    return out


def export_values(ed: Any) -> list[dict]:
    """Every value an export can write: `document_values` plus legacy layout
    rows. What the Legend sheet counts."""
    return document_values(ed) + layout_values(ed)


def summarise(values: list[dict]) -> dict:
    """Counts for a header line: how many values still need a person."""
    unresolved = [v for v in values if not v["resolved"]]
    return {"values": len(values),
            "needs_review": len(unresolved),
            "low": sum(1 for v in unresolved if v["status"] == "low"),
            "unverified": sum(1 for v in unresolved if v["status"] == "unverified"),
            "empty_flagged": sum(1 for v in unresolved if v["status"] == "empty_flagged"),
            # Run Q, Q13: a value the machine called LOW that a person then
            # accepted as it stands (a value mark, or the whole-document
            # mark) - never a corrected one, which is "edited". Jobs 57, 64
            # and 66 read "Nothing needs review" with wrong values accepted
            # this way, and nothing said how many.
            "accepted_after_low": sum(1 for v in values
                                      if v["resolved"] and v["status"] == "low")}


def template_counts(eds) -> dict | None:
    """RUN T17: what a template asked for and what became of it, over a job's
    documents: {"asked", "filled", "absent", "flagged", "rows"}. An empty cell
    nobody flagged is one the document does not have. None when no document
    was read with a template."""
    out = {"asked": 0, "filled": 0, "absent": 0, "flagged": 0, "rows": 0}
    used = False
    for ed in eds:
        if not isinstance(ed, dict) or ed.get("template_type") != "slot"                 or ed.get("inferred_template") or ed.get("inferred_grid"):
            continue
        used = True
        for v in document_values(ed):
            if v["kind"] != "field":
                out["flagged"] += not v["resolved"]
                continue
            out["asked"] += 1
            out["filled"] += bool(str(v["value"] or "").strip())
            out["flagged"] += not v["resolved"]
            out["absent"] += not str(v["value"] or "").strip() and v["resolved"]
        out["rows"] += sum(len(ed.get(k) or []) for _n, k in table_keys(ed))
    return out if used else None


# ── completeness: attention reasons and the document state (Run A, A4/A5) ──
#
# `ed["attention"]` holds one item per NEEDS_ATTENTION reason the engine found
# (a table that came back empty while the page shows rows, an amount on the
# page that is in no cell, a page that could not be read). Each is a plain
# sentence and a `disposition`, None until a reviewer says what is true:
#
#   confirmed_absent  — the reviewer checked: the document really lacks it
#   entered_manually  — the reviewer has entered (or will enter) it by hand
#
# Marking the DOCUMENT reviewed never sets an attention reason aside: it is
# refused while any is open. A value-level mark never touches them either.

DISPOSITIONS = {
    "confirmed_absent": "Confirmed absent from the document",
    "entered_manually": "Entered by hand",
}


def attention_items(ed: Any) -> list[dict]:
    if not isinstance(ed, dict):
        return []
    return [a for a in (ed.get("attention") or []) if isinstance(a, dict)]


def attention_open(ed: Any) -> list[dict]:
    return [a for a in attention_items(ed) if not a.get("disposition")]


def document_state(ed: Any, failed: bool = False) -> str:
    """READY / NEEDS_REVIEW / NEEDS_ATTENTION / FAILED for one stored result.

    Derived on every read from what is stored, so a disposition or an edit
    moves it at once. A stored result from before Run A has no `attention`
    and is NEEDS_REVIEW or READY on its values alone."""
    if failed or not isinstance(ed, dict) or not ed             or ed.get("document_state") == "FAILED":
        return "FAILED"
    if attention_open(ed):
        return "NEEDS_ATTENTION"
    if summarise(export_values(ed))["needs_review"]:
        return "NEEDS_REVIEW"
    return "READY"


def unsettled(ed: Any) -> int:
    """How many things on a stored result still need a person: unresolved
    values (a whole-document review mark resolves them) plus open
    completeness reasons. ONE count behind the stored `reviewed` /
    `needs_review` columns, the approve route, `document_state` and the
    export's DRAFT name (Run G, G4): 0 means settled, nothing else does."""
    ed = ed if isinstance(ed, dict) else {}
    return summarise(export_values(ed))["needs_review"] + len(attention_open(ed))


def apply_dispositions(ed: dict, items: Iterable[dict], stamp: dict) -> list[str]:
    """Record a reviewer's disposition per attention item, in place. Returns
    the ids it could not find (the caller answers 404). A disposition is
    stored with who and when; nothing is deleted."""
    by_id = {str(a.get("id")): a for a in attention_items(ed)}
    missing = []
    for it in items or []:
        aid = str((it or {}).get("id") or "")
        choice = str((it or {}).get("choice") or "")
        a = by_id.get(aid)
        if a is None or choice not in DISPOSITIONS:
            missing.append(aid or "?")
            continue
        a["disposition"] = {"choice": choice,
                            "note": str((it or {}).get("note") or "")[:500],
                            **stamp}
    return missing


# ── export marks ─────────────────────────────────────────────────────────────
#: Fill per status in an exported sheet (ARGB). A value that owes nothing has
#: no fill; every other status is coloured AND explained in a cell comment, so
#: the mark survives a black-and-white print and a colour-blind reader.
EXPORT_FILLS = {
    "low": "FFFFC7CE",            # red
    "unverified": "FFFFEB9C",     # amber
    "unknown": "FFFFEB9C",
    "empty_flagged": "FFD9D9D9",  # grey
    "needs_review": "FFFFEB9C",   # a confident level that still owes a look
    "edited": "FFE4DFEC",         # lavender
    "reviewed": "FFE2EFDA",       # pale green
}


#: RUN T16: what is true of the DOCUMENT (a stamp, its date style, its
#: language). One note says it; the values it is about are right as printed
#: and keep their plain look, with the note as their comment.
DOCUMENT_REASONS = {"void_marker", "paid_marker", "non_english_text", "possible_multiple_documents",
                    "possible_duplicate", "date_ambiguous", "currency_ambiguous", "number_ambiguous",
                    "placeholder_printed", "balance_unreadable"}
#: past this share of coloured values a sheet says so once and keeps only the
#: strong marks (a failed check, two readings that differ, a machine reading)
FLAG_BUDGET = 0.10


def document_only(st: dict) -> bool:
    """The value's sole doubt is one about the whole document."""
    return (st["status"] in ("verified", "grounded") and bool(st.get("reasons"))
            and {str(r).partition(":")[0] for r in st["reasons"]} <= DOCUMENT_REASONS)


def document_notes(ed) -> list[str]:
    """The document-level doubts of one result, each once, in plain words."""
    seen = {}
    for v in document_values(ed if isinstance(ed, dict) else {}):
        if v.get("resolved"):
            continue
        for r in v.get("reasons") or []:
            base = str(r).partition(":")[0]
            if base in DOCUMENT_REASONS:
                seen[base] = seen.get(base, 0) + 1
    return [f"{reason_text(b)[0]}: {reason_text(b)[1]} ({n} value{'s' * (n != 1)})" for b, n in seen.items()]


def export_mark(st: dict) -> Optional[tuple[str, str, Optional[str]]]:
    """(row status word, fill, comment text) for one exported value, or None
    when the value is clean (verified or grounded, nothing owed).

    Run G: a value a reviewer CONFIRMED EMPTY is a clean empty cell, and a
    value a reviewer CORRECTED is final — lavender (typed by a person, as the
    Legend says) with no warning comment. The comment text is None then."""
    status = st["status"]
    disposition = st.get("disposition")
    if disposition == "confirmed_empty":
        return None
    if disposition == "corrected" and status == "edited":
        return ("Edited", EXPORT_FILLS["edited"], None)
    reasons = [reason_text(r)[0] for r in st.get("reasons") or []]
    why = ("; ".join(reasons)) if reasons else STATUSES.get(status, (status, ""))[1]
    if status == "edited":
        return ("Edited", EXPORT_FILLS["edited"], "EDITED BY HAND — typed by a person, "
                "not extracted.")
    if status == "page_check" and not st.get("reviewed"):
        # no fill: the page-level item carries the look, the note says so
        return ("Verify page", None, "VERIFY THE PAGE — this value is on a page "
                "with no text layer (its text is drawn as outlines), so it was not "
                "checked; compare the page with its image once.")
    if st["resolved"]:
        if st.get("reviewed") and (status in _NEEDS_PERSON or st.get("review_required")):
            return ("Reviewed", EXPORT_FILLS["reviewed"],
                    f"REVIEWED by a person. Machine status was "
                    f"{STATUSES.get(status, (status,))[0]}: {why}")
        return None
    if document_only(st):
        return ("Needs review", None, f"NOTE — {why}")
    key = status if status in EXPORT_FILLS else "needs_review"
    label = STATUSES.get(status, (status,))[0]
    return ("Needs review", EXPORT_FILLS[key], f"NEEDS REVIEW — {label}: {why}")


#: The legend sheet, one row per mark.
LEGEND = [
    ("No fill", None, "Verified or grounded: found on the page as quoted, nothing owed."),
    ("Red", EXPORT_FILLS["low"], "Low: a check failed; the value is probably wrong."),
    ("Amber", EXPORT_FILLS["unverified"], "Unverified or needs review: machine-read "
     "(a scan or an image), or a check could not be completed."),
    ("Grey", EXPORT_FILLS["empty_flagged"], "Empty, flagged: nothing was extracted where "
     "a value was expected."),
    ("Lavender", EXPORT_FILLS["edited"], "Edited by hand."),
    ("Pale green", EXPORT_FILLS["reviewed"], "Reviewed and accepted by a person."),
]
