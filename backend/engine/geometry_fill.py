"""Template slots filled from page GEOMETRY (RUN T7, Stage 5).

The slot filler's model answer is checked against - and, on a scanned page,
completed by - what the page's own geometry says, read from the PageModel
only (words with positions, drawn boxes; `page_model.py`, scan lines from
`scan_lines.py`). No model, no file.

  field   `Label:` + value     the label's words found on the page (letters
                               compared loosely, OCR misreads allowed); the
                               value is the words that follow it on its line,
                               inside the same drawn box, up to the next
                               `Label:` - nothing there is a BLANK slot
  matrix  row label x heading  the words on the row label's line inside the
                               heading's column (the heading's box, or the
                               span halfway to the neighbouring headings)
  band    a table              its headings found in ONE drawn section (the
                               k-th section printing them, for side-by-side
                               tables under the same headings); each line
                               under them, up to a TOTAL line or the
                               section's end, cut into the headings' columns

Every value is made of page words only (their ids are returned); a value
the geometry cannot find is None, never guessed.
"""
from __future__ import annotations

import re

import page_model as PM

_NUM = re.compile(r"^[(\-+$]?[$]?[\d,.]*\d[\d,.]*\)?-?%?$")


def _k(t) -> str:
    return re.sub(r"[^0-9a-z]", "", str(t or "").casefold())


def _close(a: str, b: str) -> bool:
    """Two keys equal, one OCR character apart (`Withholdng`), or `a` the
    start of `b` cut short by something drawn over it (`gro` for `gross`,
    `deductio` for `deductions`: at least 3 letters and half the word)."""
    if a == b:
        return True
    if len(a) >= 3 and len(a) * 2 >= len(b) and (b.startswith(a) or b.endswith(a)):
        return True
    if not a or not b or abs(len(a) - len(b)) > 1 or min(len(a), len(b)) < 4:
        return False
    i = 0
    while i < min(len(a), len(b)) and a[i] == b[i]:
        i += 1
    return a[i + 1:] == b[i + 1:] or a[i + 1:] == b[i:] or a[i:] == b[i + 1:]


def _lines(page):
    """Printed rows: every word grouped by BASELINE, a row taking a word
    within 0.6 of the text size of its own median baseline and not
    overlapping a word already in it (an OCR reading jitters a few points
    around one printed line, and a value under a ring drawn over the page
    sits off its label's baseline). Cached on the page."""
    if page.get("_gf_rows") is not None:
        return page["_gf_rows"]
    ws = sorted(page.get("words") or [], key=lambda w: (w["baseline"], w["x0"]))
    rows = []
    for w in ws:
        size = max(float(w.get("size") or 8), 4.0)
        best = None
        for r in rows[-6:]:
            base = sorted(o["baseline"] for o in r)[len(r) // 2]
            if abs(w["baseline"] - base) <= 0.6 * size and all(
                    w["x1"] <= o["x0"] + 1.0 or w["x0"] >= o["x1"] - 1.0 for o in r):
                if best is None or abs(w["baseline"] - base) < best[0]:
                    best = (abs(w["baseline"] - base), r)
        if best:
            best[1].append(w)
        else:
            rows.append([w])
    out = [sorted(r, key=lambda w: w["x0"]) for r in rows]
    out.sort(key=lambda r: sorted(o["baseline"] for o in r)[len(r) // 2])
    page["_gf_rows"] = out
    return out


def find_phrase(page, phrase, within=None):
    """[(line index, [words])] where the words of `phrase` are printed in a
    row on one line (letters compared loosely)."""
    want = [_k(t) for t in str(phrase).split() if _k(t)]
    if not want:
        return []
    hits = []
    for li, ws in enumerate(_lines(page)):
        keys = [_k(w["text"]) for w in ws]
        for s in range(len(ws)):
            j, k, used = s, 0, []
            while k < len(want) and j < len(ws):
                if not keys[j]:
                    j += 1
                    continue
                if _close(keys[j], want[k]):
                    used.append(ws[j])
                    j += 1
                    k += 1
                elif keys[j] and want[k].startswith(keys[j]) and j + 1 < len(ws) \
                        and _close(keys[j] + keys[j + 1], want[k]):
                    used += [ws[j], ws[j + 1]]
                    j += 2
                    k += 1
                else:
                    break
            if k == len(want) and (within is None or _inside(used, within)):
                hits.append((li, used))
    return hits


def _inside(ws, box, tol=2.0):
    return all(box["x0"] - tol <= w["x0"] and w["x1"] <= box["x1"] + tol
               and box["top"] - tol <= w["top"] and w["bottom"] <= box["bottom"] + tol
               for w in ws)


def _box_of(page, ws):
    x0 = min(w["x0"] for w in ws)
    x1 = max(w["x1"] for w in ws)
    t = min(w["top"] for w in ws)
    b = max(w["bottom"] for w in ws)
    return PM.box_at(PM.boxes_of(page), x0, t, x1, b, tol=2.0)


def _section_of(page, ws):
    """The LARGEST drawn box holding the words that is still smaller than
    half the page: a table's section, not one of its cells."""
    boxes = PM.boxes_of(page)
    area = float(page.get("width") or 612) * float(page.get("height") or 792)
    hits = [b for b in boxes if _inside(ws, b) and
            (b["x1"] - b["x0"]) * (b["bottom"] - b["top"]) < 0.5 * area]
    return max(hits, key=lambda b: (b["x1"] - b["x0"]) * (b["bottom"] - b["top"])) if hits else None


def _value(words):
    return {"value": " ".join(w["text"] for w in words), "word_ids": [w["id"] for w in words]} \
        if words else None


def field(page, label):
    """The value printed right of `label` on its line, inside the label's
    drawn box, up to the next `Label:`; None when the label is not printed;
    {"value": None} when it is printed with nothing after it."""
    hits = find_phrase(page, label)
    if not hits:
        return None
    li, used = hits[0]
    lines = _lines(page)
    base = sum(w["baseline"] for w in used) / len(used)
    size = max(float(used[-1].get("size") or 8), 4.0)
    # the label's own line, and words printed level with it that the OCR
    # put on a line of their own (a value a few points off the baseline)
    lt = min(w["top"] for w in used)
    lb = max(w["bottom"] for w in used)

    def level(w):
        # on the label's baseline, or a box (a ring drawn round a value makes
        # the OCR box tall) covering most of the label's own line
        if abs(w["baseline"] - base) <= 0.6 * size:
            return True
        ov = min(w["bottom"], lb) - max(w["top"], lt)
        return ov >= 0.7 * (lb - lt) and w["bottom"] - w["top"] <= 4 * (lb - lt)
    ws = sorted([w for ln in lines for w in ln if level(w)], key=lambda w: w["x0"])
    box = _box_of(page, used)
    out = []
    for w in ws:
        if w["x0"] <= used[-1]["x1"] + 0.5:
            continue
        if box is not None and not _inside([w], box):
            break
        if out and w["text"].endswith(":") and not _NUM.match(w["text"]):
            break                                   # the next label starts
        if not out and w["text"].endswith(":") and not _NUM.match(w["text"]):
            break
        out.append(w)
    return _value(out) or {"value": None, "word_ids": []}


def _columns(head_words):
    """[(x0, x1, align)] column spans from heading words, left to right:
    each column runs halfway to its neighbours' headings."""
    hs = sorted(head_words, key=lambda w: w["x0"])
    out = []
    for i, w in enumerate(hs):
        lo = (hs[i - 1]["x1"] + w["x0"]) / 2 if i else w["x0"] - 400
        hi = (w["x1"] + hs[i + 1]["x0"]) / 2 if i + 1 < len(hs) else w["x1"] + 400
        out.append((lo, hi))
    return out


def matrix(page, row_label, col_header, siblings=()):
    """The value where `row_label`'s line crosses `col_header`'s column.
    `siblings`: the other headings of the same heading row (they bound the
    column)."""
    ch = find_phrase(page, col_header)
    rl = find_phrase(page, row_label)
    if not ch or not rl:
        return None
    hli, hws = ch[0]
    lines = _lines(page)
    # the heading row cut into its headings at gaps wider than a word space
    # (a heading a mark half-erased, `TA` for TOTAL TAXES, still holds its
    # place); the value is the row's word whose centre is NEAREST this
    # heading's centre among all of them
    hl = [w for w in lines[hli] if w["text"] not in _RULE_ART]
    groups, cur = [], []
    for w in hl:
        size = max(float(w.get("size") or 8), 4.0)
        if cur and w["x0"] - cur[-1]["x1"] > 1.6 * size and w not in hws and cur[-1] not in hws:
            groups.append(cur)
            cur = []
        elif cur and (w in hws) != (cur[-1] in hws):
            groups.append(cur)
            cur = []
        cur.append(w)
    if cur:
        groups.append(cur)
    centres = [(min(w["x0"] for w in g) + max(w["x1"] for w in g)) / 2 for g in groups]
    k = next(i for i, g in enumerate(groups) if any(w in hws for w in g))
    below = [x for x in rl if x[0] > hli]
    if not below:
        return None
    rli, rws = below[0]
    out = []
    for w in lines[rli]:
        if w in rws or w["text"] in _RULE_ART:
            continue
        cx = (w["x0"] + w["x1"]) / 2
        near = min(range(len(centres)), key=lambda i: abs(centres[i] - cx))
        if near == k and (_NUM.match(w["text"]) or not any(_NUM.match(x["text"])
                                                           for x in lines[rli])):
            out.append(w)
    _ = siblings
    return _value(out) or {"value": None, "word_ids": []}


_RULE_ART = {"|", "||", "[", "]", "l"}


def _title_words(page, sec, lines):
    """The text printed at the top of a drawn section (its title row)."""
    if sec is None:
        return ""
    # the title strip printed just ABOVE the section (its own ruled cell),
    # else the section's own first row
    above = []
    for ws in lines:
        mine = [w for w in ws if sec["x0"] - 2 <= (w["x0"] + w["x1"]) / 2 <= sec["x1"] + 2
                and w["bottom"] <= sec["top"] + 2
                and w["top"] >= sec["top"] - 3 * max(float(w.get("size") or 8), 4.0)]
        above += mine            # every row just above (a title over a stacked heading)
    if above:
        return " ".join(w["text"] for w in above)
    for ws in lines:
        mine = [w for w in ws if _inside([w], sec)]
        if mine:
            return " ".join(w["text"] for w in mine)
    return ""


def _strips(page, ws):
    """[(x0, x1)] the parts of a printed row between the vertical rules that
    cross it (ruled pieces from the PageModel's edges, and `|` words)."""
    if not ws:
        return []
    top = min(w["top"] for w in ws)
    bot = max(w["bottom"] for w in ws)
    cuts = [x for y0, y1, x in (page.get("edges") or {}).get("v") or []
            if y0 <= bot and y1 >= top]
    cuts += [(w["x0"] + w["x1"]) / 2 for w in ws if w["text"] in ("|", "||")]
    lo = min(w["x0"] for w in ws) - 1
    hi = max(w["x1"] for w in ws) + 1
    xs = sorted({round(x, 1) for x in cuts if lo < x < hi})
    edges = [lo] + xs + [hi]
    return [(a, b) for a, b in zip(edges, edges[1:]) if b - a > 5]


def band(page, headings, occurrence=0, stop=r"^total", title=None):
    """Rows of a table whose column headings are `headings` (template order):
    the drawn section printing the LAST word of each heading on one line (or
    two lines a scan's reading jitters apart) - the one whose own printed
    title matches `title` (the band's name), else the `occurrence`-th.
    Returns [{"values": {heading: value}, "word_ids": ...}], or None."""
    lasts = [str(h).split()[-1] for h in headings]
    base_lines = _lines(page)
    # a heading row may be read as two rows a few points apart: each row
    # together with the next one, when they are that close
    lines = []
    for i, ws in enumerate(base_lines):
        lines.append(ws)
    joined = []
    for i, ws in enumerate(base_lines):
        if i + 1 < len(base_lines):
            nxt = base_lines[i + 1]
            size = max(float(ws[0].get("size") or 8), 4.0)
            b0 = sorted(w["baseline"] for w in ws)[len(ws) // 2]
            b1 = sorted(w["baseline"] for w in nxt)[len(nxt) // 2]
            if b1 - b0 <= 1.6 * size:
                joined.append((i, sorted(ws + nxt, key=lambda w: w["x0"])))
                continue
        joined.append((i, ws))

    def heading_row(ws):
        keys = [_k(w["text"]) for w in ws]
        got, pos = [], 0
        for h in lasts:
            kh = _k(h)
            j = next((j for j in range(pos, len(ws)) if _close(keys[j], kh)), None)
            if j is None:
                return None
            got.append(ws[j])
            pos = j + 1
        return got
    # the headings are looked for INSIDE each drawn section on its own (side-
    # by-side tables under the same headings stay apart); a page with no
    # drawn sections is one section
    area = float(page.get("width") or 612) * float(page.get("height") or 792)
    sections = [b for b in PM.boxes_of(page)
                if (b["x1"] - b["x0"]) * (b["bottom"] - b["top"]) < 0.5 * area] or [None]
    per_section = []
    for sec in sections:
        for li, ws in list(enumerate(lines)) + joined:
            mine = [w for w in ws if (sec is None or _inside([w], sec))
                    and w["text"] not in _RULE_ART]
            got = heading_row(mine) if len(mine) >= len(lasts) else None
            if got:
                li = max(base_lines.index(next(r for r in base_lines if w in r)) for w in got)
                per_section.append((li, got, sec))
                break
    def strips():
        # a heading row cut at the vertical rules that cross it - ruled pieces
        # in the PageModel, or a rule the OCR read as `|` - each strip a
        # section of its own (a scan's rule broken by a mark drawn over it
        # closes no drawn cell)
        out = []
        for _li, ws in list(enumerate(lines)) + joined:
            for strip in _strips(page, ws):
                mine = [w for w in ws if strip[0] <= (w["x0"] + w["x1"]) / 2 <= strip[1]
                        and w["text"] not in _RULE_ART]
                got = heading_row(mine) if len(mine) >= len(lasts) else None
                if got:
                    top = min(w["top"] for w in got)
                    li2 = max(base_lines.index(next(r for r in base_lines if w in r))
                              for w in got)
                    out.append((li2, got, {"x0": strip[0], "x1": strip[1], "top": top - 1.0,
                                           "bottom": float(page.get("height") or 792),
                                           "virtual": True}))
        return out

    def ordered(cands):
        # one candidate per heading row position, the smallest section
        best = {}
        for li, got, sec in cands:
            k = (li, round(got[0]["x0"]))
            if k not in best or (sec is not None and (best[k][2] is None or
                                 (sec["x1"] - sec["x0"]) * (sec["bottom"] - sec["top"]) >
                                 (best[k][2]["x1"] - best[k][2]["x0"]) *
                                 (best[k][2]["bottom"] - best[k][2]["top"]))):
                best[k] = (li, got, sec)
        return sorted(best.values(), key=lambda x: (x[0], x[1][0]["x0"]))

    def by_title(cands):
        # the section whose own printed title is the band's name (letters
        # compared loosely: `before_tax_deductions` / `BEFORE-TAX DEDUCTIONS`)
        want = _k(title)
        for cand in cands:
            got_title = _k(_title_words(page, cand[2], base_lines))
            if want and got_title and (want in got_title or got_title in want) \
                    and len(got_title) >= 0.6 * len(want):
                return cand
        return None

    drawn = ordered([c for c in per_section if c[2] is not None])
    pick = None
    if title:
        pick = by_title(drawn) or by_title(ordered(strips()))
        if pick is None:
            return None              # no section titled so: never another table's rows
    else:
        cands = drawn or ordered(strips()) or ordered(per_section)
        if occurrence >= len(cands):
            return None
        pick = cands[occurrence]
    li, heads, sec = pick
    spans = _columns(heads)
    if sec is not None:
        spans[0] = (sec["x0"] - 1, spans[0][1])
        spans[-1] = (spans[-1][0], sec["x1"] + 1)
    rows = []
    head_ids = {w["id"] for w in heads}
    for ln in base_lines[li + 1:]:
        mine = [w for w in ln if spans[0][0] <= (w["x0"] + w["x1"]) / 2 <= spans[-1][1]
                and (sec is None or _inside([w], sec)) and w["text"] not in _RULE_ART
                and w["id"] not in head_ids]
        if not mine:
            if sec is not None and ln and min(w["top"] for w in ln) > sec["bottom"]:
                break
            continue
        if any(re.search(stop.lstrip("^"), _k(w["text"])) for w in mine[:2]):
            break                                   # the table's TOTAL row ends it
        texts_only = not any(_NUM.match(w["text"]) for w in mine)
        if texts_only and rows:
            prev = rows[-1]
            gap = min(w["top"] for w in mine) - prev["_bottom"]
            if gap <= 0.8 * max(float(mine[0].get("size") or 8), 4.0) \
                    and headings[0] in prev["values"]:
                # a description wrapped onto the next printed line
                prev["values"][headings[0]] += " " + " ".join(w["text"] for w in mine)
                prev["word_ids"].setdefault(headings[0], []).extend(w["id"] for w in mine)
                prev["_bottom"] = max(w["bottom"] for w in mine)
                continue
        if texts_only:
            continue                                # a note, not a record
        row, ids = {}, {}
        for w in mine:
            cx = (w["x0"] + w["x1"]) / 2
            ci = next((i for i, (lo, hi) in enumerate(spans) if lo <= cx <= hi), None)
            if ci is None:
                continue
            # text left of the first numeric column is the description
            if ci > 0 and not _NUM.match(w["text"]) and 0 in [i for i in range(len(spans))] \
                    and not any(_NUM.match(x["text"]) for x in mine if x["x1"] <= w["x0"]):
                ci = 0
            h = headings[ci]
            row[h] = (row[h] + " " + w["text"]) if h in row else w["text"]
            ids.setdefault(h, []).append(w["id"])
        if row:
            rows.append({"values": row, "word_ids": ids,
                         "_bottom": max(w["bottom"] for w in mine)})
    for r in rows:
        r.pop("_bottom", None)
    return rows
