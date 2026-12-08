"""THE EXTRACTION AS A THIRD READER of a scanned page (RUN T18, phase 4).

Organized and As Printed are laid out from the OCR words of a page. The job
has also read that page with the model, for Download Excel; those values are
used here, at no cost: no model is called.

`match` finds, for a value the extraction wrote, the OCR words that stand where
it is printed: on the line that holds the rest of its row (or its label), in
the column of the other rows' values. `two_readers` then decides:

  the same figure but for a point, a comma or a letter that looks like a digit,
  or another reading agrees        the extraction's, said in a comment, no colour
  two OCR readings agree against it   theirs
  all differ                       the extraction's, flagged with every reading

A value is never moved to a place its own row does not stand at."""
from __future__ import annotations

import re
import statistics
from difflib import SequenceMatcher

from two_readers import norm, number

_LIKE = str.maketrans({"O": "0", "o": "0", "Q": "0", "D": "0", "l": "1", "I": "1", "|": "1", "i": "1", "!": "1",
                       "S": "5", "s": "5", "B": "8", "Z": "2", "z": "2", "G": "6", "q": "9", "g": "9", "A": "4"})


def digits(t) -> str:
    return re.sub(r"\D", "", str(t or ""))


def is_figure(v) -> bool:
    return number(v) is not None and not re.search(r"[A-Za-z]", re.sub(r"(?i)\b(?:[A-Z]{3}|cr|dr)\b", "", str(v)))


def well_formed(t) -> bool:
    """A figure as figures are printed."""
    return bool(re.fullmatch(r"[-($£€]*(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d{1,2})?[)%-]*", str(t).strip()))


def same_but_marks(t, v) -> bool:
    """The same digits, but for points, commas, and letters that look like a
    digit (`1.006.50` / 1,006.50; `4om` / 40m; `13-4.00` / 134.00)."""
    t, v = str(t), str(v)
    if norm(t) == norm(v):
        return True
    if is_figure(v):
        return digits(t.translate(_LIKE)) == digits(v) and len(re.sub(r"[^0-9A-Za-z]", "", t)) == len(digits(v))
    if re.search(r"\d", v):
        return norm(t.translate(_LIKE)) == norm(v.translate(_LIKE))
    return False


def _sim(t, v) -> int:
    """How surely the OCR text `t` is a reading of the figure `v`: 3 the same
    number, 2 the same digits, 1 a digit or two apart, 0 anything else."""
    a, b = number(t), number(v)
    if a is not None and abs(abs(a) - abs(b)) < 1e-6:
        return 3
    d, n = digits(str(t).translate(_LIKE)), digits(v)
    if len(n) >= 3 and (d == n or digits(t) == n):
        return 2                             # a letter or a tick may stand against it (`19.11V`)
    from reading_agreement import _edits
    cap = 2 if len(n) >= 6 else 1
    return 1 if len(n) >= 3 and d and _edits(d, n, cap) <= cap else 0


def _run(words, value, floor=0.62):
    """(share of letters alike, the run of words that reads most like it)."""
    want, k, best = norm(value), len(str(value).split()), (0.0, [])
    if len(want) < 2:
        return best
    for size in range(max(1, k - 2), k + 3):
        for i in range(len(words) - size + 1):
            got = norm("".join(w["text"] for w in words[i:i + size]))
            if not got or abs(len(got) - len(want)) > 0.5 * len(want):
                continue
            s = SequenceMatcher(None, want, got, autojunk=False)
            if s.quick_ratio() > max(floor, best[0]) and s.ratio() > max(floor, best[0]):
                best = (s.ratio(), words[i:i + size])
    return best


class Match:
    """`words` of the page (OCR), read as `value` by the extraction. No words:
    the page's OCR read nothing there; `box` is where."""

    def __init__(self, words, value, sure, box=None, like=None):
        self.words, self.value, self.sure, self.box, self.like = words, str(value).strip(), sure, box, like


def _value_like(t) -> bool:
    return bool(re.search(r"\d", str(t)))


def _records(ed, page_no):
    """[(group, [(column, value)])]: the rows of every table on this page, and
    each single value with its label."""
    out = []
    prov = ed.get("field_provenance") or {}
    for f in (ed.get("slot_map") or {}).get("fields") or []:
        v = str((ed.get("extracted_fields") or {}).get(f.get("ref")) or "").strip()
        pg = (prov.get(f.get("ref")) or {}).get("page")
        if v and "\n" not in v and pg in (None, page_no):
            out.append((None, [("label", str(f.get("row_label") or "")), ("value", v)]))
    for k, rows in ed.items():
        if not (str(k).endswith("_rows") and isinstance(rows, list)):
            continue
        for r in rows:
            if isinstance(r, dict) and r.get("_page") in (None, page_no):
                cells = [(c, str(v).strip()) for c, v in r.items() if not str(c).startswith("_")
                         and isinstance(v, (str, int, float)) and str(v).strip() and "\n" not in str(v)]
                if cells:
                    out.append((k, cells))
    return out


def _lines(p):
    """[(mid, words left to right)] one for every line the page's words make."""
    out = []
    ws = [w for w in p.get("words") or [] if w.get("origin") == "ocr"]
    mids = sorted({round((w["top"] + w["bottom"]) / 2, 1) for w in ws})
    h = statistics.median([w["bottom"] - w["top"] for w in ws]) if ws else 8.0
    last = None
    for m in mids:
        if last is not None and m - last < 0.25 * h:
            continue
        last = m
        row = sorted((w for w in ws if abs((w["top"] + w["bottom"]) / 2 - m) < 0.5 * h), key=lambda w: w["x0"])
        if row:
            out.append((m, row))
    return out, h


def _keys(t):
    t = str(t)
    return {x for x in ([norm(a) for a in t.split()] + ([digits(t)] if is_figure(t) else [])) if len(x) >= 2}


def _on_line(cells, words):
    """(points, most points, {column: (how sure, words)}): the record read on
    this one line."""
    got, used, pts, most = {}, set(), 0.0, 0.0
    for c, v in cells:                       # words first: they say which record it is
        if is_figure(v):
            continue
        w8 = 2.0 if len(re.findall(r"[A-Za-z]", v)) >= 3 else 1.0
        most += w8
        s, run = _run([w for w in words if id(w) not in used], v)
        if run and not any(b["x0"] - a["x1"] > 4 * (a["bottom"] - a["top"]) for a, b in zip(run, run[1:])):
            got[c] = (s, run)
            used |= {id(w) for w in run}
            pts += w8 * s
    figs = [(c, v) for c, v in cells if is_figure(v)]
    most += len(figs)
    left = [w for w in words if id(w) not in used]
    pairs = sorted(((_sim(w["text"], v), c, w) for c, v in figs for w in left), key=lambda x: -x[0])
    byval = {}
    for c, v in figs:
        byval.setdefault(number(v), []).append(c)
    for val, cs in byval.items():
        if len(cs) < 2:
            continue                         # the same figure in two columns: left to right
        ws = [w for w in left if _sim(w["text"], f"{val:.2f}" if val != int(val) else next(
            v for c, v in figs if c == cs[0])) >= 1]
        if len(ws) == len(cs):
            for c, w in zip(cs, sorted(ws, key=lambda w: w["x0"])):
                got[c] = (_sim(w["text"], dict(figs)[c]), [w])
                used.add(id(w))
    for s, c, w in pairs:
        if s and c not in got and id(w) not in used:
            got[c] = (s, [w])
            used.add(id(w))
    for c, _v in figs:                       # `368` `72`: one figure read as two words
        if c in got and got[c][0] == 3:
            continue
        v = dict(figs)[c]
        for a, b in zip(left, left[1:]):
            if b["x0"] - a["x1"] < 0.6 * (a["bottom"] - a["top"]) and not {id(a), id(b)} & used \
                    and re.search(r"\d", a["text"]) and digits(a["text"] + b["text"]) == digits(v):
                got[c] = (2, [a, b])
                used |= {id(a), id(b)}
                break
    pts += sum({3: 1.0, 2: 0.8, 1: 0.4}.get(got[c][0], 0) for c, _v in figs if c in got)
    return pts, most, got


def match(p, ed) -> list:
    """[Match] for the values the extraction read on page `p`."""
    if not isinstance(ed, dict):
        return []
    recs = _records(ed, p["page"])
    lines, h = _lines(p)
    if not recs or not lines:
        return []
    keys = [set().union(*(_keys(w["text"]) for w in ws)) for _m, ws in lines]
    found = []                               # (group, cells, line index, got, points, most)
    by_group = {}
    for g, cells in recs:
        by_group.setdefault(g, []).append(cells)
    for g, rows in by_group.items():
        taken, floor = set(), -1.0
        for cells in rows:
            want = set().union(*(_keys(v) for _c, v in cells))
            best = None
            for i, (m, ws) in enumerate(lines):
                if not want & keys[i] or (g is not None and (m <= floor or i in taken)):
                    continue
                pts, most, got = _on_line(cells, ws)
                if g is None and "value" not in got:
                    continue
                if pts >= 0.5 * most and (best is None or pts > best[0] + 0.05):
                    best = (pts, most, got, i)
            if best is None:
                continue
            pts, most, got, i = best
            if g is not None:
                taken.add(i)
                # a table is read downwards; a doubtful row does not set the place
                if pts >= 0.7 * most:
                    floor = lines[i][0] - 0.1
            found.append((g, cells, i, got, pts / most))
    cols = {}                                # (group, column) -> right edges of its sure figures
    for g, cells, _i, got, _s in found:
        for c, v in cells:
            if g is not None and c in got and got[c][0] == 3 and is_figure(v) \
                    and all(_c in got for _c, x in cells if is_figure(x) and number(x) == number(v)):
                cols.setdefault((g, c), []).append((got[c][1][0]["x0"], got[c][1][-1]["x1"]))
    for g, cells, _i, got, _s in found:      # the same figure in two columns: each to its own
        for c, v in cells:
            if c not in got or not is_figure(v) or got[c][0] == 3 and (g, c) not in cols:
                continue
            x = got[c][1][-1]["x1"]
            far = lambda k: abs(x - statistics.median(b for _a, b in cols[(g, k)])) if (g, k) in cols else None
            twins = [k for k, u in cells if k != c and k not in got and is_figure(u) and number(u) == number(v)
                     and far(k) is not None]
            if far(c) is not None and far(c) > 2 * h and twins and min(map(far, twins)) < 2 * h:
                got[min(twins, key=far)] = got.pop(c)
    out, claimed, holes = [], set(), []
    sure_ids = {id(w) for _g, cells, _i, got, _s in found for c, v in cells
                if c in got and is_figure(v) and got[c][0] >= 2 for w in got[c][1]}
    for g, cells, i, got, share in sorted(found, key=lambda x: -x[4]):
        for c, v in cells:
            fig = is_figure(v)
            zone = cols.get((g, c)) or []
            if c == "label" and g is None and not ed.get("inferred_template"):
                continue                     # the user's own words are no reading of the page
            if c in got:
                s, run = got[c]
                if any(id(w) in claimed for w in run):
                    continue
                if fig and len(zone) >= 3 and abs(run[-1]["x1"] - statistics.median(x1 for _x0, x1 in zone)) > 3 * h \
                        and s < 3:
                    continue                 # a figure of another column
                claimed |= {id(w) for w in run}
                out.append(Match(run, v, share if g is not None else min(share, 0.9)))
            elif fig and len(zone) >= 2 and share >= 0.6:
                x1 = statistics.median(b for _a, b in zone)
                x0 = min(a for a, _b in zone)
                at = [w for w in lines[i][1] if w["x1"] > x0 - 0.5 * h and w["x0"] < x1 + h]
                if not at:
                    if max(b for _a, b in zone) - min(b for _a, b in zone) < 1.5 * h:
                        holes.append((v, (x0, x1), lines[i][1]))
                elif len(at) == 1 and id(at[0]) not in claimed | sure_ids and not well_formed(at[0]["text"]) \
                        and len(at[0]["text"]) <= len(v) + 2:
                    claimed.add(id(at[0]))
                    near = [w for w in lines[i][1] if w is not at[0] and _value_like(w["text"])] or [at[0]]
                    out.append(Match(at, v, share, (max(x0, x1 - 0.62 * h * len(v)), at[0]["top"], x1, at[0]["bottom"]),
                                     min(near, key=lambda w: abs(w["x1"] - x1))))
    # a value with no label beside it: the one run of words that reads almost like it
    placed = {m.value for m in out}
    for g, cells in recs:
        v = cells[-1][1]
        if g is not None or v in placed or re.search(r"\d\W?\d", v) or len(norm(v)) < 6:
            continue
        hits = []
        for _m, ws in lines:
            s, run = _run([w for w in ws if id(w) not in claimed], v, 0.8)
            if run and s < 1 and not any({id(w) for w in run} & {id(w) for w in r} for _s, r in hits):
                hits.append((s, run))
            elif s == 1:
                hits = [None, None]          # it is read as it is, somewhere
                break
        if len(hits) == 1:
            claimed |= {id(w) for w in hits[0][1]}
            out.append(Match(hits[0][1], v, 0.6))
    for v, (x0, x1), ws in holes:
        near = min(ws, key=lambda w: abs(w["x1"] - x0))
        out.append(Match([], v, 0, (max(x0, x1 - 0.62 * h * len(v)), min(w["top"] for w in ws),
                                    x1, max(w["bottom"] for w in ws)), near))
    return out


def token_pairs(words, value):
    """[(words, the extraction's text for them)]: what differs, word by word."""
    a, b = [norm(w["text"]) for w in words], str(value).split()
    out = []
    for op, i0, i1, j0, j1 in SequenceMatcher(None, a, [norm(x) for x in b], autojunk=False).get_opcodes():
        if op == "equal" or i1 == i0 or j1 == j0:
            continue
        if i1 - i0 == j1 - j0:
            out += [([words[i0 + k]], b[j0 + k]) for k in range(i1 - i0)]
        else:
            out.append((words[i0:i1], " ".join(b[j0:j1])))
    return [(ws, t) for ws, t in out
            if norm("".join(w["text"] for w in ws)) != norm(t) or len(ws) != len(t.split())]


# ── what is to be written instead ───────────────────────────────────────────

class Change:
    """`words` (OCR) to be written as `text`. kind: "marks" the same figure or
    code but for its marks; "figure", "code", "word": another reading; "hole":
    nothing was read there."""

    def __init__(self, words, text, kind, box=None, like=None):
        self.words, self.text, self.kind, self.box, self.like = words, text, kind, box, like


def _as_figure(old, v) -> str:
    """The extraction's figure as it goes in the place of `old`: without a
    currency the OCR reads in a word of its own."""
    v = str(v).strip()
    if not re.search(r"[A-Za-z]", old):
        v = re.sub(r"(?i)^[a-z]{2,3}\s*(?=[\d(-])|\s*\b[a-z]{2,3}\.?$", "", v).strip()
    if not re.search(r"[$£€]", old):
        v = re.sub(r"[$£€]\s?", "", v)
    return v


_DATED = re.compile(r"\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b|\d[/.-]\d{1,2}[/.-]\d", re.I)


def changes(matches) -> list:
    """[Change]: one word is changed once."""
    out, seen = [], set()

    def add(ws, text, kind, like=None, box=None):
        if not any(id(w) in seen for w in ws):
            seen.update(id(w) for w in ws)
            out.append(Change(ws, text, kind, box, like))
    for m in matches:
        if not m.words:
            out.append(Change([], m.value, "hole", m.box, m.like))
            continue
        old = "".join(w["text"] for w in m.words)
        if is_figure(m.value):
            s, new = _sim(old, m.value), _as_figure(old, m.value)
            if old == new or (s == 3 and not re.search(r"[A-Za-z√✓]", old)):
                continue                     # the same number, and nothing stuck to it
            add(m.words, new, "marks" if s >= 2 else "figure", m.like, m.box)
            continue
        toks = m.value.split()
        one_to_one = len(m.words) == len(toks)
        dated = bool(re.search(r"\d{4}", m.value) and _DATED.search(m.value))
        for w, t in zip(m.words, toks) if one_to_one else ():
            if norm(w["text"]) == norm(t) and w["text"] != t and (
                    (dated and re.search(r"\d", t))         # `08.` / 08, in a date
                    or (re.search(r"\d\W\d", t) and re.search(r"\d\W\d", w["text"]))):   # `0410.1` / 0410-1
                add([w], t, "marks")
        alike = SequenceMatcher(None, norm("".join(w["text"] for w in m.words)), norm(m.value), autojunk=False).ratio()

        def cap(b, most=0.6 if alike >= 0.85 and one_to_one else 0.34):
            return max(1, int(most * len(b)))
        for ws, t in token_pairs(m.words, m.value):
            k = m.words.index(ws[0])
            if k and len(ws) == 1 and norm(m.words[k - 1]["text"] + ws[0]["text"]) == norm(t):
                ws = [m.words[k - 1], ws[0]]         # `1` `100`: 1100
            old = "".join(w["text"] for w in ws)
            a, b = norm(old), norm(t)
            if not a or not b:
                continue
            if a == b:
                if len(ws) > 1 and re.search(r"\d", t) and " " not in t:
                    add(ws, t, "marks")      # `1` `100`
            elif re.search(r"\d", t) and not (digits(old) == digits(t) and len(re.sub(r"[^a-z]", "", b)) >= 4):
                if same_but_marks(old, t):
                    add(ws, t, "marks")
                elif len(b) >= 3 and _edits(a, b, 2) <= 2:
                    add(ws, t, "code")
            elif len(b) >= 3 and _edits(a, b, cap(b)) <= cap(b):
                tail = re.search(r"[:.,;*]+$", ws[-1]["text"])
                add(ws, t + tail[0] if tail and not re.search(r"\W$", t) else t, "word")
    return out


def _edits(a, b, cap):
    from reading_agreement import _edits as e
    return e(a, b, cap)
