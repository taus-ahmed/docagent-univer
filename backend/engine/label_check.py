"""A real value from the WRONG field (RUN T16, phase 3).

Grounding proves a value is on the page, not that it answers the label it is
written under: the subtotal, quoted correctly, under "Total". This check reads
the words printed beside a value - on its line before it, or right above it -
and flags the value when the page itself says it belongs to another label:

  * the words beside it are ANOTHER label of this template, or
  * the template's label is printed elsewhere with a different value of the
    same kind beside it, and the words beside this value are not that label.

Both must hold at EVERY place the value is printed. A value with no words
beside it, or beside words that share one with its label (or a known synonym,
engine/aliases.py), is left alone. The value keeps its level and place: it is
flagged, never moved or dropped. Nothing here calls a model.

`completeness` counts, in plain words, what a template asked for and got.
"""
from __future__ import annotations

import re

from validators import ANY, UNREADABLE, CheckResult, register

REASON = "wrong_label"
_FIGURE = re.compile(r"^[($€£¥₹\s-]*\d[\d,.\s]*\)?\s*(?:%|-|CR|DR)?$", re.I)
_DATE = re.compile(r"\d{1,4}[/.-]\d{1,2}[/.-]\d{1,4}|\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b.*\d", re.I)
_SMALL = {"the", "of", "and", "for", "a", "an", "to", "in", "on", "no", "number", "num", "s", "your", "this", "is"}


def _flat(s):
    return re.sub(r"[^0-9a-z]+", "", str(s or "").casefold())


def _name(s):
    return re.sub(r"[^0-9a-z%]+", " ", str(s or "").casefold().replace("#", " no ")).strip()


def _words(s):
    return {w for w in _name(s).split() if w not in _SMALL and not w.isdigit()}


def kind(v):
    t = str(v or "").strip()
    return "figure" if _FIGURE.match(t) else "date" if _DATE.search(t) and len(t) < 25 else "text"


def _text(ws):
    return " ".join(str(w.get("text", "")) for w in ws).strip()


def _spans(value, lines):
    """[(line index, first word, last word)] wherever `value` is printed whole."""
    want, out = _flat(value), []
    if len(want) < 2:
        return out
    for n, ln in enumerate(lines):
        toks = [_flat(w.get("text")) for w in ln]
        for i in range(len(ln)):
            acc = ""
            for j in range(i, len(ln)):
                acc += toks[j]
                if acc == want:
                    out.append((n, i, j))
                    break
                if not want.startswith(acc):
                    break
    return out


def _height(w):
    return max(4.0, float(w["bottom"]) - float(w["top"]))


def left_label(ln, i):
    """The words printed on the line just before word `i`, or ''."""
    run, x = [], float(ln[i]["x0"])
    limit = 25 * _height(ln[i])                 # from the label to its value
    for w in reversed(ln[:i]):
        t = str(w.get("text", ""))
        if not re.search(r"[A-Za-z]", t):
            if not run and not re.search(r"\d", t):
                x = float(w["x0"])              # a "$", a ":", a row of dots
                continue
            break
        if x - float(w["x1"]) > (limit if not run else 1.6 * _height(w)):
            break
        run.append(w)
        x = float(w["x0"])
        if len(run) == 7:
            break
    return _text(reversed(run))


def above_label(lines, n, i, j):
    """The words printed right above words i..j of line n, or ''."""
    ln = lines[n]
    x0, x1, top, h = float(ln[i]["x0"]), float(ln[j]["x1"]), float(ln[i]["top"]), _height(ln[i])
    for up in reversed(lines[max(0, n - 6):n]):
        if not up or (up[0].get("page") is not None and up[0].get("page") != ln[i].get("page")):
            continue
        gap = top - max(float(w["bottom"]) for w in up)
        if gap > 2.2 * h:
            return ""
        hit = [k for k, w in enumerate(up) if float(w["x0"]) < x1 and float(w["x1"]) > x0]
        if not hit and -0.5 * h <= gap:
            t = _box_label(up, x0, x1, h)
            if t:
                return t
        if not hit or gap < -0.5 * h:
            continue
        a, b = hit[0], hit[-1]
        while a > 0 and float(up[a]["x0"]) - float(up[a - 1]["x1"]) < 0.8 * h:
            a -= 1
        while b + 1 < len(up) and float(up[b + 1]["x0"]) - float(up[b]["x1"]) < 0.8 * h:
            b += 1
        t = _text(up[a:b + 1])
        return t if re.search(r"[A-Za-z]{2}", t) else ""
    return ""


def _is(printed, names) -> bool:
    """The printed words are one of `names`, with or without a box number
    before it (`5 Wages paid`) and more words after it (`3 Penalties of ...`)."""
    t = _name(printed)
    bare = re.sub(r"^[0-9]{1,2}[a-z]? ", "", t)
    return t in names or bare in names or (bare != t and any(len(x) > 3 and bare.startswith(x + " ") for x in names))


def _box_label(up, x0, x1, h):
    """A row of boxes prints its labels at the left of each box and the
    figures at the right, so a figure stands under no word at all. Its label
    is the last one of the row starting left of it, when the next starts
    right of it. '' when the line is not two or more labels, a gap apart."""
    runs = [[up[0]]]
    for a, b in zip(up, up[1:]):
        if float(b["x0"]) - float(a["x1"]) < 1.5 * h:
            runs[-1].append(b)
        else:
            runs.append([b])
    if len(runs) < 2 or not all(re.search(r"[A-Za-z]{2}", _text(r)) for r in runs):
        return ""
    left = [r for r in runs if float(r[-1]["x1"]) <= x0]
    return _text(left[-1]) if left and x0 - float(left[-1][-1]["x1"]) <= 25 * h else ""


def _names(label):
    """The label's own name and its known synonyms."""
    from aliases import aliases_for
    return {_name(label)} | {_name(a) for a in aliases_for(label)}


def _beside(lines, label_names):
    """Values printed right after one of `label_names` on a line."""
    out = []
    for ln in lines:
        for i, w in enumerate(ln):
            if re.search(r"\d", str(w.get("text", ""))) and _name(left_label(ln, i)) in label_names:
                out.append(str(w.get("text", "")).strip(":"))
    return out


def wrong_label(label, value, lines, others=(), context=""):
    """The other label the page prints beside `value`, or None."""
    own = _names(label)
    own_words = set().union(*(_words(n) for n in own)) | _words(context)
    spans = _spans(value, lines)
    if not spans or not own_words:
        return None
    seen = []
    for n, i, j in spans:
        near = [x for x in (left_label(lines[n], i), above_label(lines, n, i, j)) if x]
        if not near or any(_is(x, own) for x in near):
            return None
        seen.append(near)
    shares = any(_words(x) & own_words for near in seen for x in near)
    first = seen[0][0]
    other = {}
    for o in others:
        if _name(o) not in own:
            other.update({x: o for x in _names(o)})
    if not shares:
        hits = [next((x for x in near if _is(x, other)), None) for near in seen]
        if all(hits):
            return hits[0]
    k = kind(value)
    if k in ("figure", "date"):
        mine = [v for v in _beside(lines, own) if kind(v) == k and _flat(v) != _flat(value)]
        if mine and all(left_label(lines[n], i) for n, i, _j in spans):
            return first
    return None


def _any(f):
    return register(ANY, f)


@_any
def label_adjacency(ctx):
    lines = getattr(ctx, "lines", None) or []
    out = []
    labels = {f["ref"]: str(f.get("row_label") or "") for f in ctx.fields or []}
    for f in ctx.fields or []:
        ref, label = f["ref"], labels[f["ref"]]
        value = str((ctx.values or {}).get(ref) or "").strip()
        if not value or not label or f.get("col_header") or "\n" in value:
            continue
        page = (ctx.value_pages or {}).get(ref)
        on = [ln for ln in lines if ln and (page is None or ln[0].get("page") in (None, page))]
        others = [t for r, t in labels.items() if r != ref and t
                  and _flat((ctx.values or {}).get(r)) != _flat(value)]
        x = wrong_label(label, value, on, others, str(f.get("section") or ""))
        if x:
            said = f"value found next to '{x[:60]}', template asks for '{label.rstrip(':')[:60]}'"
            out.append(CheckResult("label_adjacency", UNREADABLE, [ref], f"{REASON}:{said}",
                                   flags=[(label, value, said)], needs_review=True))
    return out


def completeness(ed) -> dict:
    """{"asked", "filled", "absent", "flagged", "rows", "left_out", "text"}."""
    sm, fields = ed.get("slot_map") or {}, ed.get("extracted_fields") or {}
    v, prov = ed.get("validation") or {}, ed.get("field_provenance") or {}
    asked = [f.get("ref") for f in sm.get("fields") or [] if f.get("ref")]
    filled = [r for r in asked if str(fields.get(r) or "").strip()]
    conf = v.get("confidence_map") or {}
    flagged = sum(1 for r in filled if conf.get(r) in ("low", "unverified") or (prov.get(r) or {}).get("review_required"))
    rows = cells = 0
    for t in sm.get("tables") or []:
        got = ed.get(f"{t.get('name')}_rows") or []
        rows += len(got)
        for r in got:
            if isinstance(r, dict) and (r.get("_review_required") or r.get("_confidence") in ("low", "unverified")):
                cells += 1
    left = sum(int(v.get(k) or 0) for k in ("dropped_row_count", "unbound_row_count", "empty_row_count"))
    say = []
    if asked:
        n = len(asked) - len(filled)
        say.append(f"The template asks for {len(asked)} value{'s' * (len(asked) != 1)}: {len(filled)} filled in, "
                   f"{n} left empty because the document does not show {'it' if n == 1 else 'them'}, "
                   f"{flagged} to check.")
    if sm.get("tables"):
        say.append(f"Table rows: {rows} written" + (f", {cells} to check" if cells else "") + ".")
    why = [f"{v[k]} {w}" for k, w in (("dropped_row_count", "repeated"), ("unbound_row_count", "from another table"),
                                      ("empty_row_count", "with nothing this template asks for")) if v.get(k)]
    if why:
        say.append(f"{left} row{'s were' if left != 1 else ' was'} left out: {', '.join(why)}.")
    return {"asked": len(asked), "filled": len(filled), "absent": len(asked) - len(filled), "flagged": flagged,
            "rows": rows, "rows_flagged": cells, "left_out": left, "text": " ".join(say)}
