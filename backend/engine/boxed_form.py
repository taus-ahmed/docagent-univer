"""RUN T7b (stage 2): a flattened boxed form, read by its drawn boxes.

A tax form (W-2, 1099, 1098 and the like) is a grid of DRAWN boxes; each
box prints a small box code and name (the label) and, when the box is
filled, the value. On a flattened form every word is a text word, so the
widget test in `form_boxes` never fires and the line-by-line reading glued
one box's label to the next box's value - and dropped values typed in a
colour as "markup". Here:

  * the boxes are PageModel's (`page["boxes"]`: filled cells and the cells
    the ruling closes) - every drawn box, the blank ones too;
  * every word belongs to the SMALLEST box holding its centre;
  * a word is a VALUE word when it is printed in the page's fill-in style:
    a style (font, size, colour) that no box's label starts with and that
    is the style of the non-label words of several boxes - or a word typed
    in a saturated colour over the form (perception `markup`);
  * the page is read this way only when at least BOXED_MIN boxes print a
    label AND a value in two styles - a ruled table (one style per cell)
    or a statement does not qualify.

A box is one unit (label, value); a box printing several labels, each on
its own line starting with a capital or a box code, with values between,
gives one unit per label. A blank box is a label with no value - kept, and
written label-only (never dropped, never flagged). A label line starting in
lower case continues the label above it (a wrapped box name).

Nothing here reads vocabulary: only boxes, word positions and print style.
"""
from __future__ import annotations

from form_boxes import _CURRENCY

#: boxes holding a label and a value in two styles before a page is a form
BOXED_MIN = 4
#: a fill-in style is the value style of at least this many boxes
FILL_MIN_BOXES = 3
_MARKS = {"[X]", "[ ]", "✔", "✓", "✗", "☐", "☑", "☒"}


def _font_family(f) -> str:
    f = str(f or "")
    return f.split("+", 1)[1] if "+" in f[:8] else f


def _colour_class(col) -> str:
    """Neutral (black or any grey) is one class; a saturated colour is its
    dominant channel. Two greys a printer cannot tell apart are one style."""
    if col is None:
        return "k"
    if isinstance(col, (int, float)):
        return "k"
    try:
        c = [float(x) for x in col]
    except (TypeError, ValueError):
        return "k"
    if len(c) == 4:                                 # CMYK
        k = c[3]
        c = [(1 - c[0]) * (1 - k), (1 - c[1]) * (1 - k), (1 - c[2]) * (1 - k)]
    if len(c) != 3 or max(c) - min(c) < 0.3:
        return "k"
    return "rgb"[c.index(max(c))]


def _family(font) -> str:
    """The font family without its weight or slant: `Arial-BoldMT`,
    `Arial` -> `arial`; `HelveticaNeueLTStd-Bd` -> `helveticaneueltstd`."""
    f = _font_family(font).split("-")[0].split(",")[0]
    return f.casefold()


def _same_but_weight(a, b) -> bool:
    return _family(a[0]) == _family(b[0]) and abs(a[1] - b[1]) < 0.5 and a[2] == b[2]


def word_style(w) -> tuple:
    return (_font_family(w.get("font")), round(float(w.get("size") or 0) * 2) / 2,
            _colour_class(w.get("color")))


def field_boxes(page) -> list:
    """PageModel boxes that can be a form's field: at least 4 pt each way and
    under a quarter of the page (the outer frame is no field); a box drawn
    twice (a fill and its ruling) is one box."""
    area = float(page.get("width") or 612) * float(page.get("height") or 792)
    out = []
    for b in page.get("boxes") or []:
        w, h = b["x1"] - b["x0"], b["bottom"] - b["top"]
        if w >= 4 and h >= 4 and w * h < 0.25 * area:
            out.append((round(b["x0"], 1), round(b["top"], 1), round(b["x1"], 1),
                        round(b["bottom"], 1)))
    uniq = []
    for b in sorted(out, key=lambda b: (b[2] - b[0]) * (b[3] - b[1])):
        if not any(all(abs(p - q) <= 1.5 for p, q in zip(b, u)) for u in uniq):
            uniq.append(b)
    return uniq


def _area(b):
    return (b[2] - b[0]) * (b[3] - b[1])


#: boxes this close (points) are one form: a grid drawn as separate boxes
#: with a gutter between them is still one form
FORM_GAP = 10.0


def forms(boxes) -> list:
    """Boxes grouped into forms: connected by touching or by a gap of at
    most FORM_GAP."""
    boxes = list(boxes)
    parent = list(range(len(boxes)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for i, a in enumerate(boxes):
        for j in range(i + 1, len(boxes)):
            b = boxes[j]
            if a[0] <= b[2] + FORM_GAP and b[0] <= a[2] + FORM_GAP                     and a[1] <= b[3] + FORM_GAP and b[1] <= a[3] + FORM_GAP:
                parent[find(i)] = find(j)
    groups = {}
    for i, b in enumerate(boxes):
        groups.setdefault(find(i), []).append(b)
    return sorted(groups.values(), key=lambda g: min(b[1] for b in g))


def _overlapping(boxes) -> bool:
    """A form's boxes tile the page: two boxes either nest or meet at an
    edge. Callouts laid over a picture of a page cross each other; when more
    than OVERLAP_SHARE of the boxes cross another by more than a fifth of the
    smaller one, the boxes are not a form."""
    crossing = set()
    for i, a in enumerate(boxes):
        for b in boxes[i + 1:]:
            ix = min(a[2], b[2]) - max(a[0], b[0])
            iy = min(a[3], b[3]) - max(a[1], b[1])
            if ix <= 1 or iy <= 1:
                continue
            small = min(_area(a), _area(b))
            nest = (a[0] - 1 <= b[0] and b[2] <= a[2] + 1 and a[1] - 1 <= b[1] and b[3] <= a[3] + 1)                 or (b[0] - 1 <= a[0] and a[2] <= b[2] + 1 and b[1] - 1 <= a[1] and a[3] <= b[3] + 1)
            if not nest and ix * iy > 0.2 * small:
                crossing.update((a, b))
    return len(crossing) > OVERLAP_SHARE * len(boxes)


#: share of boxes crossing another before a page's boxes are not a form
OVERLAP_SHARE = 0.1


def smallest_box(w, boxes):
    cx, cy = (w["x0"] + w["x1"]) / 2, (w["top"] + w["bottom"]) / 2
    best = None
    for b in boxes:
        if b[0] - 0.5 <= cx <= b[2] + 0.5 and b[1] - 0.5 <= cy <= b[3] + 0.5:
            if best is None or _area(b) < _area(best):
                best = b
    return best


def reading(ws) -> list:
    """Words in printed lines (by baseline), top to bottom, left to right."""
    lines = []
    for w in sorted(ws, key=lambda w: (w["baseline"], w["x0"])):
        if lines and abs(w["baseline"] - lines[-1][0]["baseline"]) <= 0.4 * (w.get("size") or 8):
            lines[-1].append(w)
        else:
            lines.append([w])
    return [sorted(ln, key=lambda w: w["x0"]) for ln in lines]


def plain(w) -> bool:
    """Not a currency sign, a check mark or a bullet: a word that can start
    a label (it holds a letter or a digit)."""
    t = w["text"]
    return (t not in _CURRENCY and t not in _MARKS and not w.get("checkbox")
            and any(ch.isalnum() for ch in t))


#: a fill-in value is short: at most this many printed lines, each at most
#: VALUE_WORDS words (an address is three short lines; a paragraph is not a
#: value), and a box label at most LABEL_LINES lines
VALUE_LINES, VALUE_WORDS, LABEL_LINES = 4, 10, 4


def _is_field(labs, vs) -> bool:
    """A box holding a label then a fill-in value: both short, and the value
    printed no smaller than the label (a form's labels are its small print;
    a heading over a paragraph is the other way round)."""
    if not labs or not vs:
        return False
    lv, ll = reading(vs), reading(labs)
    if len(lv) > VALUE_LINES or any(len(ln) > VALUE_WORDS for ln in lv) or len(ll) > LABEL_LINES:
        return False
    ls = sorted(float(w.get("size") or 0) for w in labs)[len(labs) // 2]
    vsz = sorted(float(w.get("size") or 0) for w in vs)[len(vs) // 2]
    return vsz >= 0.95 * ls


def _figure_values(ws) -> list:
    """RUN T11 R2: FIGURES printed in a box in a print other than the box's
    label (its first word's print) - smaller ones too (`1600.00 14H` / `52.00
    14X` in 5.2 pt under `14 Other` in 6 pt bold) - and the short box codes
    printed on their lines in the same print. The fill-in size floor below
    exists for labels set in tiny pieces (a vertical `Code`), which are text,
    not figures."""
    import as_printed as AP
    from form_boxes import _amount_like, _short_code, in_words
    cand = [w for w in ws if plain(w) and not w.get("markup")]
    if not cand:
        return []
    first = next(w for ln in reading(cand) for w in ln)
    lab = word_style(first)
    figs = [w for w in cand if word_style(w) != lab and _amount_like(w["text"]) and not in_words(w, cand)]
    if not figs:
        return []
    prints = {word_style(w) for w in figs}
    out = list(figs)
    for w in cand:
        if w in out or word_style(w) not in prints or not _short_code(w["text"]):
            continue
        if any(abs(w["baseline"] - f["baseline"]) <= 0.4 * (w.get("size") or 8) for f in figs):
            out.append(w)
    return out


def boxed_values(page):
    """(word id -> box, set of VALUE word ids, boxes) for a flattened boxed
    form, or None when the page is not one."""
    if any(w.get("origin") == "widget" for w in page.get("words") or []):
        return None                         # a fillable form: the widget path reads it
    if any(w.get("origin") == "ocr" for w in page.get("words") or []):
        return None                         # OCR words carry no font: no style to read
    boxes = field_boxes(page)
    if len(boxes) < BOXED_MIN or _overlapping(boxes):
        return None
    word_box, by_box = {}, {}
    for w in page["words"]:
        b = smallest_box(w, boxes)
        if b is None:
            continue
        word_box[w["id"]] = b
        by_box.setdefault(b, []).append(w)
    label_styles, rest = set(), {}
    for b, ws in by_box.items():
        # the label is the box's SMALL print: its first word among the
        # smallest words (a value printed level with or above its label must
        # not make the value's style a label style)
        cand = [w for w in ws if plain(w) and not w.get("markup")]
        if not cand:
            continue
        small = min(float(w.get("size") or 0) for w in cand)
        first = next(w for ln in reading(cand) for w in ln
                     if float(w.get("size") or 0) <= small + 0.5)
        ls = word_style(first)
        label_styles.add(ls)
        for st in {word_style(w) for w in ws if plain(w) and not w.get("markup")} - {ls}:
            rest.setdefault(st, set()).add(b)
    # what is typed into a form is never smaller than the form's own labels
    # (a label set in tiny pieces - a vertical "Code" - is label, not value)
    sizes = sorted(st[1] for st in label_styles)
    floor = 0.9 * sizes[len(sizes) // 2] if sizes else 0.0
    # and differs from every label style by more than its weight: another
    # size, colour or font family (a bold box letter beside a regular box
    # name is one label printed in two weights)
    fill = {st for st, bs in rest.items() if st not in label_styles
            and len(bs) >= FILL_MIN_BOXES and st[1] >= floor
            and not any(_same_but_weight(st, ls) for ls in label_styles)}
    vals, two, fields = set(), 0, 0
    for ws in by_box.values():
        vs = [w for w in ws if w.get("markup") or (plain(w) and word_style(w) in fill)]
        fv = _figure_values(ws)
        vs += [w for w in fv if w not in vs]
        labs = [w for w in ws if plain(w) and w not in vs]
        if not vs or not labs:
            continue
        two += 1
        # RUN T11 R2: amounts (with their codes) in another print are values
        # at any size; the size test below is for words that are not figures
        only_figs = bool(fv) and all(any(w is f for f in fv) for w in vs)             and len(reading(vs)) <= VALUE_LINES
        if only_figs or _is_field(labs, vs):
            fields += 1
            vals.update(w["id"] for w in vs)
    # most boxes printing two styles must be label-and-value boxes
    if fields < BOXED_MIN or fields * 2 < two:
        return None
    return word_box, vals, boxes


def _box_code(t) -> bool:
    """A box code: up to 3 characters, starting with a digit (`9`, `12a`)."""
    return 0 < len(t) <= 3 and t[0].isdigit() and t.isalnum()


def starts_label(ln) -> bool:
    """A label line that starts a new unit inside a box: its first letter
    is a capital, or it starts with a short box code (`b`, `12a`, `5`)
    followed by a capitalised word."""
    t = [w["text"] for w in ln if plain(w)]
    if not t:
        return False
    if t[0][:1].isupper():
        return True
    return len(t) >= 2 and len(t[0]) <= 3 and t[0][:1].isalnum() and t[1][:1].isupper()


def segments(ln, gap_ratio=0.9, min_gap=4.0) -> list:
    """A printed line cut where the gap between two words is wide (a
    column's worth, not a word space)."""
    out = []
    for w in ln:
        if out and w["x0"] - out[-1][-1]["x1"] > max(min_gap, gap_ratio * (w.get("size") or 8)):
            out.append([w])
        elif out:
            out[-1].append(w)
        else:
            out.append([w])
    return out


def _seg_of(seg, label_segs) -> int:
    """The label segment a value segment sits under: the most x overlap,
    else the last one starting left of it."""
    x0, x1 = seg[0]["x0"], seg[-1]["x1"]
    best, ov = None, 0.0
    for k, ls in enumerate(label_segs):
        o = min(x1, ls[-1]["x1"]) - max(x0, ls[0]["x0"])
        if o > ov:
            best, ov = k, o
    if best is not None:
        return best
    left = [k for k, ls in enumerate(label_segs) if ls[0]["x0"] <= x0 + (seg[0].get("size") or 8)]
    return left[-1] if left else 0


def box_units(b, ws, vals) -> list:
    """The units of one box: [{"box", "label_ids", "value_ids", "dropped_ids"}].

    A label line printing several labels apart (`15 State   Employer's
    state ID number`) with the values printed apart under them is one unit
    per label, each value under its own label."""
    units, cur = [], None
    for ln in reading(ws):
        labs = [w for w in ln if w["id"] not in vals and plain(w)]
        vs = [w for w in ln if w["id"] in vals]
        other = [w for w in ln if not plain(w) and w["id"] not in vals]
        # RUN T14 R2: a label that is a bare box code (`9`, a blank shaded
        # box whose dividing rule is not drawn) ends at the next label line
        # that starts with a box code of its own (`11 Nonqualified plans`)
        bare = cur is not None and not cur["v"] and len(cur["l"]) == 1             and _box_code(cur["l"][0]["text"]) and len(labs) >= 2             and _box_code(labs[0]["text"]) and starts_label(labs)
        if cur is None or bare or (labs and not vs and cur["v"] and starts_label(labs)):
            cur = {"l": [], "v": [], "o": [], "top": min(w["top"] for w in ln),
                   "segs": segments(labs) if labs and not vs else [], "sv": {}}
            units.append(cur)
        cur["l"] += labs
        cur["o"] += other
        if vs and len(cur["segs"]) >= 2 and not labs:
            vsegs = segments(vs)
            ks = [_seg_of(sg, cur["segs"]) for sg in vsegs]
            if len(set(ks)) >= 2 or cur["sv"]:
                for k, sg in zip(ks, vsegs):
                    cur["sv"].setdefault(k, []).extend(sg)
                continue
        cur["v"] += vs
    out = []
    for i, u in enumerate(units):
        bot = units[i + 1]["top"] if i + 1 < len(units) else b[3]
        top = u["top"] if i else b[1]
        signs = [w for w in u["o"] if w["text"] in _CURRENCY]
        marks = [w for w in u["o"] if w["text"] not in _CURRENCY]
        if u["sv"] and not u["v"] and len(u["l"]) == sum(len(s) for s in u["segs"]):
            segs = u["segs"]
            for k, ls in enumerate(segs):
                x1 = segs[k + 1][0]["x0"] - 0.5 if k + 1 < len(segs) else b[2]
                x0 = b[0] if k == 0 else ls[0]["x0"] - 0.5
                vv = u["sv"].get(k, [])
                out.append({"box": [x0, top, x1, bot], "label_ids": [w["id"] for w in ls]
                            + ([w["id"] for w in marks] if k == 0 else []),
                            "value_ids": ([w["id"] for w in signs] if vv and k == 0 else [])
                            + [w["id"] for w in vv],
                            "dropped_ids": [w["id"] for w in signs]
                            if k == 0 and not vv else []})
            continue
        if u["sv"]:
            u["v"] = [w for k in sorted(u["sv"]) for w in u["sv"][k]] + u["v"]
        out.append({"box": [b[0], top, b[2], bot],
                    "label_ids": [w["id"] for w in u["l"] + marks],
                    "value_ids": ([w["id"] for w in signs] if u["v"] else [])
                    + [w["id"] for w in u["v"]],
                    "dropped_ids": [] if u["v"] else [w["id"] for w in signs]})
    return out


def _apart_pieces(ln, gs, g, by_id) -> bool:
    """RUN T14 R2: the line, cut where words stand apart (`segments`), is
    pieces wholly in boxes of form `g` and pieces wholly outside every box
    - at least one of each, none mixing the two or touching another form."""
    ws = [(by_id[i], gg) for i, gg in zip(ln["word_ids"], gs) if i in by_id]
    gmap = {id(w): gg for w, gg in ws}
    segs = segments(sorted((w for w, _ in ws), key=lambda w: w["x0"]))
    kinds = set()
    for seg in segs:
        k = {gmap[id(w)] for w in seg}
        if len(k) != 1 or (k != {g} and k != {None}):
            return False
        kinds |= k
    return kinds == {g, None}


def _loose_pieces(rest) -> list:
    """Words of a form's line printed outside its boxes, as (label words,
    value words) per piece standing apart. A piece printed `Label: value`
    (a word ending in a colon, words after it) is that label and value;
    any other piece is label-only, as before."""
    out = []
    for seg in segments(sorted(rest, key=lambda w: w["x0"])):
        cut = next((k for k, w in enumerate(seg[:-1]) if w["text"].endswith(":")), None)
        out.append((seg[:cut + 1], seg[cut + 1:]) if cut is not None else (seg, []))
    return out


def regions(page) -> list:
    """Like `form_boxes.form_regions`, for a flattened boxed form: one
    region per group of touching boxes; [] when the page is not one. A
    line belongs to a form only when every word of it sits in boxes of that
    form; a line printed partly outside every box stays the page's own."""
    got = boxed_values(page)
    if got is None:
        return []
    word_box, vals, boxes = got
    by_id = {w["id"]: w for w in page["words"]}
    groups = forms(boxes)
    gof = {b: gi for gi, g in enumerate(groups) for b in g}
    line_group, loose = {}, {}
    for ln in page["lines"]:
        gs = [gof.get(word_box.get(i)) for i in ln["word_ids"]]
        boxed = [g for g in gs if g is not None]
        if not boxed:
            continue
        g = max(set(boxed), key=boxed.count)
        # a line belongs to the form most of its words sit in; its words
        # outside that form's boxes are label-only fields of it (printed
        # beside the boxes, e.g. a copy legend) - as for a fillable form
        # RUN T14 R2: or when the line is the form's pieces and pieces
        # printed apart, outside every box (a text line running from a box
        # across the margin to text beside the form: the W-2's `E 4107.00`
        # and `Social Security Number: XXX-XX-0000`, `312.40 551177` and
        # `PAGE 01 OF 01`) - no piece mixes boxed and unboxed words
        most = boxed.count(g) * 2 >= len(gs)
        if not most and not _apart_pieces(ln, gs, g, by_id):
            continue
        line_group[ln["id"]] = g
        rest = [by_id[i] for i, gg in zip(ln["word_ids"], gs) if gg != g and i in by_id]
        if rest:
            # a piece printed beside the form on a box's line sits on that
            # box's sheet row (its top is the box's), never a row of its own
            anchor = None if most else next(i for i, gg in zip(ln["word_ids"], gs) if gg == g)
            loose.setdefault(g, []).extend([(rest, [], None)] if most else
                                           [(l, v, anchor) for l, v in _loose_pieces(rest)])
    out = []
    for gi, group in enumerate(groups):
        line_ids = [ln["id"] for ln in page["lines"] if line_group.get(ln["id"]) == gi]
        if not line_ids:
            continue
        in_lines = [i for ln in page["lines"] if ln["id"] in line_ids for i in ln["word_ids"]]
        fl = []
        for b in sorted(group, key=lambda b: (b[1], b[0])):
            ws = [by_id[i] for i in in_lines if word_box.get(i) == b and i in by_id]
            if ws:
                fl += box_units(b, ws, vals)
        for ws, vs, anchor in loose.get(gi, []):
            signs = [w for w in ws if w["text"] in _CURRENCY]
            ws = [w for w in ws if w not in signs]
            if not ws:
                fl.append({"box": [0, 0, 0, 0], "label_ids": [], "value_ids": [],
                           "dropped_ids": [w["id"] for w in signs]})
                continue
            top = min(w["top"] for w in ws + vs)
            if anchor is not None:
                top = next((f["box"][1] for f in fl if anchor in f.get("label_ids", [])
                            + f.get("value_ids", [])), top)
            fl.append({"box": [min(w["x0"] for w in ws + vs), top,
                               max(w["x1"] for w in ws + vs), max(w["bottom"] for w in ws + vs)],
                       "label_ids": [w["id"] for w in ws], "value_ids": [w["id"] for w in vs],
                       "dropped_ids": [w["id"] for w in signs], "beside": anchor is not None})
        if fl:
            out.append({"line_ids": line_ids, "fields": fl})
    return out
