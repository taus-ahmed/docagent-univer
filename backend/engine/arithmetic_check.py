"""RUN T9 (stage 6): machine-read values checked by arithmetic.

A page that is a picture (a scan, or a picture under an invisible OCR text
layer) gives values a machine read: every one is `unverified`, and such a
file can never be approved without review. Arithmetic printed on the SAME
document can stand behind them:

  * when one value equals the exact sum of two to four OTHER values of the
    document (`Gross = Regular + Other`, `Net + Deductions = Gross`), to the
    cent, every value in that relation is `arithmetic` - "Checked by
    arithmetic", a confident level with its own note (never silent);
  * when a relation would hold if ONE of its values were longer - the value
    as read is the END of the number the arithmetic needs (`12` read where
    `$712` is printed with the `7` under a drawn annotation) - the derived
    number is written, marked `derived`, and FLAGGED for review naming both
    the printed fragment and the derived value;
  * anything the arithmetic does not confirm stays `unverified`.

Zeros never take part (0 makes any sum hold). A relation needs at least
three distinct non-zero values; a value equal to a single other value is no
relation. Values are field values (`extracted_data.extracted_fields` with
their level in `validation.confidence_map`).
"""
from __future__ import annotations

import itertools
import re
from decimal import Decimal, InvalidOperation

ARITHMETIC = "arithmetic"
DERIVED = "derived"
UNVERIFIED = "unverified"
MAX_TERMS = 4
MAX_VALUES = 24


def _amount(v):
    t = str(v if v is not None else "").strip()
    if not t or re.search(r"[A-Za-z]", t):
        return None
    neg = t.startswith("(") and t.endswith(")") or t.startswith("-") or t.endswith("-")
    digits = re.sub(r"[^\d.]", "", t)
    if not digits or digits.count(".") > 1 or not re.search(r"\d", digits):
        return None
    if "." not in digits and not re.search(r"[$€£¥]", t):
        return None                 # money only: a bare integer could be a count or an id
    try:
        d = Decimal(digits)
    except InvalidOperation:
        return None
    return -d if neg else d


def relations(values: dict) -> list:
    """[(target ref, [term refs])] - each exact sum among `values`
    ({ref: Decimal}) of 2..MAX_TERMS distinct non-zero terms."""
    items = [(r, v) for r, v in values.items() if v is not None and v != 0]
    items = items[:MAX_VALUES]
    out = []
    for tr, tv in items:
        others = [(r, v) for r, v in items if r != tr]
        for n in range(2, MAX_TERMS + 1):
            for combo in itertools.combinations(others, n):
                if sum((v for _r, v in combo), Decimal(0)) == tv:
                    out.append((tr, [r for r, _v in combo]))
    return out


def _fragment_of(needed: Decimal, read: Decimal) -> bool:
    """`read` is the END of `needed` as printed digits (a cut-off figure):
    `12.00` of `712.00`, never equal, never shorter by nothing."""
    a = str(abs(needed)).replace(".", "")
    b = str(abs(read)).replace(".", "")
    return len(a) > len(b) and a.endswith(b) and needed > 0 and read > 0


def apply(results) -> list:
    for r in results or []:
        ed = getattr(r, "extracted_data", None)
        if isinstance(ed, dict):
            check(ed)
    return results


def check(ed: dict) -> dict:
    """Marks `ed` in place; returns a report {confirmed, derived}."""
    fields = ed.get("extracted_fields") or {}
    v = ed.setdefault("validation", {})
    conf = v.setdefault("confidence_map", {})
    # table cells of machine-read rows take part too, as `band#row#column`
    cells = {}
    for key, rows in ed.items():
        if not (str(key).endswith("_rows") or key == "table_rows") or not isinstance(rows, list):
            continue
        for i, row in enumerate(rows):
            if not isinstance(row, dict) or row.get("_confidence") != UNVERIFIED:
                continue
            for col, val in row.items():
                if str(col).startswith("_"):
                    continue
                a = _amount(val)
                if a is not None:
                    cells[f"{key}#{i}#{col}"] = (row, col, a)
    unv = {ref for ref, lvl in conf.items() if lvl == UNVERIFIED} | set(cells)
    report = {"confirmed": [], "derived": []}
    if not unv:
        return report
    vals = {ref: _amount(fields.get(ref)) for ref in fields}
    vals = {ref: x for ref, x in vals.items() if x is not None}
    vals.update({ref: a for ref, (_row, _col, a) in cells.items()})
    for ref in cells:
        conf.setdefault(ref, UNVERIFIED)
    notes = ed.setdefault("validation_notes", [])
    confirmed = {}
    enough = len([x for x in vals.values() if x != 0]) >= 3
    for target, terms in (relations(vals) if enough else []):
        group = [target] + terms
        if not any(g in unv for g in group):
            continue
        say = (f"{target} {fields.get(target)} = "
               + " + ".join(f"{t} {fields.get(t)}" for t in terms))
        for g in group:
            confirmed.setdefault(g, say)
    for ref, say in confirmed.items():
        if ref in cells:
            row, col, _a = cells[ref]
            row.setdefault("_arithmetic", []).append(col)
            report["confirmed"].append(ref)
            continue
        if conf.get(ref) == UNVERIFIED:
            conf[ref] = ARITHMETIC
            report["confirmed"].append(ref)
            prov = (ed.get("field_provenance") or {}).get(ref)
            if isinstance(prov, dict):
                prov["arithmetic"] = say
    if report["confirmed"]:
        notes.append(f"checked by arithmetic: {len(report['confirmed'])} machine-read "
                     f"value(s) confirmed by an exact sum printed on the document")
    # a row whose every figure the arithmetic confirmed is confirmed
    for ref in set(cells):
        row = cells[ref][0]
        figs = [c for c, x in row.items() if not str(c).startswith("_") and _amount(x)]
        if figs and set(figs) <= set(row.get("_arithmetic") or []):
            row["_confidence"] = ARITHMETIC
    for ref in cells:
        conf.pop(ref, None)
    # a cut-off value recovered by arithmetic: derived, and flagged. A value
    # with words around it (annotation text printed over it was read in)
    # offers its LAST figure as the fragment the page shows
    read = {}
    for ref in fields:
        if conf.get(ref) != UNVERIFIED:
            continue
        a = vals.get(ref)
        if a is None:
            m = re.search(r"(\$?\d[\d,]*(?:\.\d+)?)\s*$", str(fields.get(ref) or ""))
            a = _amount(m.group(1) if m and "$" in m.group(1) else
                        ("$" + m.group(1)) if m else None)
        if a is not None and a != 0:
            read[ref] = a
    pending = list(read)
    for ref in pending:
        others = {r: x for r, x in vals.items() if r != ref and x != 0 and r in fields
                  and conf.get(r) in (ARITHMETIC, UNVERIFIED, "high", "grounded")}
        found, needs = None, set()
        items = list(others.items())[:MAX_VALUES]
        for tr, tv in items:
            rest = [(r, x) for r, x in items if r != tr]
            for n in range(1, MAX_TERMS):
                for combo in itertools.combinations(rest, n):
                    need = tv - sum((x for _r, x in combo), Decimal(0))
                    if _fragment_of(need, read[ref]):
                        needs.add(need)
                        found = found or (need, tr, [r for r, _x in combo])
        if not found or len(needs) != 1:
            continue        # no answer, or more than one: the value stays unverified
        need, tr, terms = found
        printed = fields.get(ref)
        fields[ref] = f"{need:.2f}"
        conf[ref] = DERIVED
        report["derived"].append(ref)
        v.setdefault("flagged_fields", []).append({
            "ref": ref, "value": fields[ref],
            "reason": (f"derived by arithmetic: the page shows {printed!r} (cut off or "
                       f"covered), and {tr} {fields.get(tr)} - "
                       + " - ".join(f"{t} {fields.get(t)}" for t in terms)
                       + f" = {fields[ref]}; check the page")})
        notes.append(f"{ref}: {printed!r} as read; {fields[ref]} derived by arithmetic "
                     f"and flagged for review")
    # the label view carries the same levels
    for lab, ent in (ed.get("extracted_data") or {}).items():
        if isinstance(ent, dict) and ent.get("ref") in conf:
            ent["confidence"] = conf[ent["ref"]]
            if ent.get("ref") in report["derived"]:
                ent["value"] = fields[ent["ref"]]
    v["arithmetic_confirmed_count"] = len(report["confirmed"])
    v["arithmetic_derived_count"] = len(report["derived"])
    return report
