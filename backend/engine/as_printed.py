"""As Printed (RUN T7, AP1-AP9): the document as printed, in one sheet.

Reads the PageModel (perception v6: words, lines, boxes, edges) and nothing
else; writes a LayoutDoc (`layout_doc.py`) that `app/services/
excel_as_printed.py` renders. Same words, nothing added: every kept page word
is in exactly one cell, and every word left out is listed with its reason.

THE STEPS (docs/HOW_LAYOUT_ENGINE_WORKS.md has the full table)

  document pass (first)
    D1 furniture   - lines repeated at one place on >= 3 pages (the T5 rule,
                     `structure_engine.page_furniture`) and a page's watermark;
                     left out, listed with the reason
    D2 roles       - the geometry plan of each page (`structure_geometry.
                     fallback_plan`, with the previous page's table carried)
                     names each line's block: table, kv, title, note, ...; a
                     line the plan calls markup is left out and listed
  per page
    P1 cells       - each line cut at gaps wider than the page's gutter and at
                     drawn box edges; AP3 splits a label from its value
                     (`structure_engine.split_pairs`: colon, label + one
                     value-shaped figure; never `Suite 4`, `PO Box 220`, a
                     city and ZIP, a name)
    P2 boxes       - a drawn box holding one column of text lines is ONE cell
                     (rowspan over its lines, AP4); paragraphs (AP6,
                     `structure_geometry.paragraph_run`) are one wrapped cell
    P3 alignment   - in a box: by where the text sits in it; without one: a
                     figure is right-aligned, text left-aligned, and a cell
                     sharing its right edge (not its left) with the cells
                     above/below it is right-aligned (AP2)
    P4 rows        - text baselines; a gap over 1.5 line heights is ONE blank
                     row (AP4); one blank row between pages (AP8)
  document grid
    G1 columns     - `grid_solver.solve` over every cell of every page: one
                     column set for the document, so a table continued on the
                     next page keeps its columns (AP1, AP8)
    G2 bars        - a filled box with text, at least 3x as wide as tall and
                     not white, is a bar: its cells cover the bar, the fill and
                     bold are kept; table header fills likewise (AP5)
"""
from __future__ import annotations

import re
import statistics

import grid_solver as GS
import layout_doc as LD
import page_model as PM

#: AP1 starting tolerance: 1.5 average character widths (a character is
#: about half the font size wide)
EDGE_TOL_CHARS = 1.5
#: AP4: a vertical gap over this many line heights is one blank row
BLANK_ROW_GAP = 1.5
#: AP5: a bar is at least this many times as wide as it is tall
BAR_RATIO = 3.0
#: a fill lighter than this (every channel) is white paper, never copied
WHITE = 0.97
#: AP8: a document grid wider than this is reported
MAX_COLUMNS = 60


def _rgb(col):
    if not col:
        return None
    if len(col) == 1:
        return (col[0],) * 3
    if len(col) == 3:
        return tuple(col)
    if len(col) == 4:
        c, m, y, k = col
        return ((1 - c) * (1 - k), (1 - m) * (1 - k), (1 - y) * (1 - k))
    return None


def hex_fill(col):
    rgb = _rgb(col)
    if rgb is None or min(rgb) >= WHITE:
        return None
    return "".join(f"{max(0, min(255, round(v * 255))):02X}" for v in rgb)


def dark(col) -> bool:
    rgb = _rgb(col)
    return bool(rgb) and (0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]) < 0.45


_FIGURE = re.compile(r"^[(+\-−]?[$€£¥₹]?\d[\d,.]*\)?-?%?$")


def is_figure(text) -> bool:
    t = str(text or "").replace(" ", "")
    return bool(_FIGURE.match(t)) and any(ch.isdigit() for ch in t)


def printed_format(text, value, fmt, order=None):
    """AP9: the Excel format that SHOWS a typed value the way the page
    prints it - a date in its printed notation (`14 Mar 2031` stays
    `dd mmm yyyy`, `03/01/31` stays two-digit), an explicit plus kept."""
    t = str(text or "").strip()
    if hasattr(value, "year"):
        m = re.fullmatch(r"(\d{1,2})([/.\-])(\d{1,2})[/.\-](\d{2}|\d{4})", t)
        if m:
            sep, yy = m.group(2), "yy" if len(m.group(4)) == 2 else "yyyy"
            dm = str(order or "").lower().startswith("d")
            return f"dd{sep}mm{sep}{yy}" if dm else f"mm{sep}dd{sep}{yy}"
        if re.fullmatch(r"\d{1,2} [A-Za-z]{3}\.? \d{4}", t):
            return "dd mmm yyyy"
        if re.fullmatch(r"\d{1,2} [A-Za-z]{4,} \d{4}", t):
            return "dd mmmm yyyy"
        if re.fullmatch(r"[A-Za-z]{3}\.? \d{1,2}, \d{4}", t):
            return "mmm d, yyyy"
        if re.fullmatch(r"[A-Za-z]{4,} \d{1,2}, \d{4}", t):
            return "mmmm d, yyyy"
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", t):
            return "yyyy-mm-dd"
        return fmt
    if isinstance(value, (int, float)) and fmt and "," in fmt and "," not in t:
        # RUN T7b: printed without thousands separators (an invoice or
        # cheque number, `1050.00`): shown without them, as printed
        fmt = fmt.replace("#,##0", "0")
    if isinstance(value, (int, float)) and fmt and t.startswith("+") and ";" not in fmt:
        return '"+"' + fmt + ";-" + fmt
    return fmt


# ── document pass ────────────────────────────────────────────────────────────

def _excluded_lines(perc):
    """{page: {line_id: reason}} - furniture, watermarks and markup."""
    import structure_engine as S
    import structure_geometry as G
    furn = S.page_furniture(perc)
    out, plans, prev = {}, {}, None
    for page in perc.get("pages") or []:
        if not page.get("lines"):
            continue
        ex = {}
        for ln in page["lines"]:
            if ln["id"] in furn:
                ex[ln["id"]] = furn[ln["id"]]
        ex.update(S._watermark_lines(page))
        fb = G.fallback_plan(page, prev, known_furniture=set(furn))
        for ig in fb.get("ignored") or []:
            why = str(ig.get("reason") or "")
            if ig.get("line_id") and ("markup" in why or "furniture" in why or "page number" in why):
                ex.setdefault(ig["line_id"], why)
        plans[page["page"]] = fb
        tabs = [r for r in fb["regions"] if r["kind"] == "table"]
        prev = tabs[-1] if tabs else prev
        out[page["page"]] = ex
    return out, plans


def _table_columns(plan):
    """{line_id: the table's columns} for the header and body lines of every
    table the page plan found (not its group heading lines, which span)."""
    out = {}
    for r in (plan or {}).get("regions") or []:
        if r["kind"] != "table" or not r.get("columns") or len(r["columns"]) < 2:
            continue
        groups = set(r.get("group_header_line_ids") or [])
        heads = set(r.get("header_line_ids") or [])
        for lid in list(r.get("line_ids") or []) + list(heads):
            if lid not in groups:
                out[lid] = (r["columns"], r.get("labels") if lid in heads
                            and len(heads) == 1 else None)
    return out


#: a block kind in plain words (the reason a LayoutDoc block carries)
BLOCK_REASONS = {
    "table": "a table: lines whose words line up in the same columns",
    "kv": "label and value pairs",
    "form": "a form: labels in drawn boxes with their values",
    "title": "a title line",
    "heading": "a heading line",
    "note": "a note or footnote",
    "paragraph": "running sentences (a paragraph)",
    "text": "printed text with no other structure",
}


def _regions(plan):
    """{line_id: (region id, kind)} from a page plan."""
    out = {}
    for r in _positional(plan):
        for lid in list(r.get("line_ids") or []) + list(r.get("header_line_ids") or []):
            out[lid] = (r["id"], r["kind"])
    return out


def _positional(plan):
    """The plan's regions As Printed uses. A `form` region (a boxed form's
    label/value units, RUN T7b) is a Regular reading: As Printed places the
    same words where they are printed, so it is not used here."""
    return [r for r in (plan or {}).get("regions") or [] if r.get("kind") != "form"]


def _roles(plan):
    """{line_id: block kind} from a page plan."""
    out = {}
    for r in _positional(plan):
        for lid in r.get("line_ids") or []:
            out[lid] = r["kind"]
        for lid in r.get("header_line_ids") or []:
            out[lid] = "table_header"
        for lid in r.get("group_header_line_ids") or []:
            out[lid] = "group_heading"
    return out


# ── per page: cells ──────────────────────────────────────────────────────────

def _label_cuts(ws, labels):
    """A table's heading line cut at its own column labels: the word
    indexes where a label starts, when the words spell the labels in order
    (`UNIT PRICE` is one heading); None when they do not."""
    import re as _re

    def k(t):
        return _re.sub(r"[^0-9a-z]", "", str(t).casefold())
    want = [k(x) for x in labels if k(x)]
    cuts, i, acc, start = set(), 0, "", 0
    for j, w in enumerate(ws):
        if i >= len(want):
            return None
        if not acc:
            start = j
        acc += k(w["text"])
        if acc == want[i]:
            cuts.add(start)
            acc, i = "", i + 1
        elif not want[i].startswith(acc):
            return None
    return cuts if i == len(want) and not acc else None


def _in_label(ws, k) -> bool:
    """Word k continues a label that ends in a colon (`DUE DATE:`): every
    word from the one before it up to the colon word is letters only."""
    if k == 0:
        return False
    for j in range(k, min(len(ws), k + 4)):
        t = ws[j]["text"]
        if not re.fullmatch(r"[A-Za-z][A-Za-z.'/&-]*:?", t):
            return False
        if t.endswith(":"):
            return bool(re.fullmatch(r"[A-Za-z][A-Za-z.'/&-]*", ws[k - 1]["text"]))
    return False


def _segments(page, line, boxes, gut, cols=None, labels=None):
    """The line cut at gaps wider than the gutter, where the next word lies
    in another drawn box, and - on a line of a table the geometry found -
    where the next word is in another of the table's columns (a fixed-width
    report separates its columns by ONE space)."""
    import structure_geometry as G
    ws = G._words_of(page, line)
    cuts = _label_cuts(ws, labels) if labels else None
    out, cur, cur_box, cur_col = [], [], None, None
    for k, w in enumerate(ws):
        b = PM.box_at(boxes, w["x0"], w["top"], w["x1"], w["bottom"], tol=1.5)
        col = G.column_of(w, cols) if cols else None
        if cuts is not None:
            by_col = k in cuts
        else:
            by_col = bool(cols) and col != cur_col and not _in_label(ws, k)
        if cur and (w["x0"] - cur[-1]["x1"] > gut or b is not cur_box or by_col
                    or _rule_between(page, cur[-1], w)):
            out.append((cur, cur_box))
            cur = []
        cur_col = col
        if not cur:
            cur_box = b
        cur.append(w)
    if cur:
        out.append((cur, cur_box))
    return out


def _rule_between(page, a, b) -> bool:
    """RUN T7b: a drawn vertical rule passes between word `a` and the next
    word `b` on their line (a heading bar filled as ONE box but ruled into
    cells): two words a rule separates are never one cell."""
    lo, hi = a["x1"], b["x0"]
    if hi - lo < 0.5:
        return False
    mid = (max(a["top"], b["top"]) + min(a["bottom"], b["bottom"])) / 2
    for y0, y1, x in ((page.get("edges") or {}).get("v") or []):
        if lo - 0.5 <= x <= hi + 0.5 and min(y0, y1) - 0.5 <= mid <= max(y0, y1) + 0.5:
            return True
    return False


def _split_label_value(seg):
    """AP3: [(words, role)] - the label/value split of one segment."""
    import structure_engine as S
    try:
        parts = S.split_pairs(seg)
    except Exception:
        parts = [(seg, "text")]
    out = []
    for ws, role in parts:
        if not ws:
            continue
        if role == "sep":
            # a separator mark printed between pairs is a printed word: it
            # stays, as its own small cell
            out.append((ws, "text"))
        else:
            out.append((ws, role))
    return out


def _box_is_cell(box, segs_in_box):
    """A drawn box holding ONE column of text (every piece starting at about
    one left edge, one piece per printed line) is one cell."""
    if box is None or not segs_in_box:
        return False
    lines = {}
    for s in segs_in_box:
        lines.setdefault(s["line"], []).append(s)
    if any(len(v) > 1 for v in lines.values()):
        return False
    if len(lines) < 2:
        return False
    x0s = [s["x0"] for s in segs_in_box]
    return max(x0s) - min(x0s) <= 6.0 or all(abs(
        (s["x0"] + s["x1"]) / 2 - (box["x0"] + box["x1"]) / 2) <= 6.0 for s in segs_in_box)


def _align_in_box(seg, box):
    lg = seg["x0"] - box["x0"]
    rg = box["x1"] - seg["x1"]
    if lg > 3 and rg > 3 and abs(lg - rg) <= max(3.0, 0.15 * (box["x1"] - box["x0"])):
        return "center"
    return "right" if rg < lg else "left"


def page_cells(page, excluded, roles, gut=None, table_cols=None, regions=None):
    """The cells of one page (before the document grid): each with its
    words, extent, box, alignment, line and role; plus the left-out words."""
    import structure_geometry as G
    gut = G.gutter(page) if gut is None else gut
    boxes = PM.boxes_of(page)
    lines = sorted(page.get("lines") or [], key=lambda ln: (ln["top"], ln["x0"]))
    by_id = {w["id"]: w for w in page.get("words") or []}
    page.setdefault("_by_id", by_id)
    left_out, segs = [], []
    feats = {ln["id"]: G.features(page, ln, gut) for ln in lines}
    para_of = {}
    i = 0
    while i < len(lines):
        j = G.paragraph_run(lines, [feats[ln["id"]] for ln in lines], i) \
            if lines[i]["id"] not in excluded else i
        if j > i + 0:
            if j - i >= 2:
                for k in range(i, j):
                    para_of[lines[k]["id"]] = lines[i]["id"]
            i = j
        else:
            i += 1
    for li, ln in enumerate(lines):
        if ln["id"] in excluded:
            for wid in ln["word_ids"]:
                if wid in by_id:
                    left_out.append({"page": page["page"], "id": wid, "text": by_id[wid]["text"],
                                     "reason": excluded[ln["id"]]})
            continue
        role = roles.get(ln["id"], "text")
        region = (regions or {}).get(ln["id"], ("", role))[0]
        if ln["id"] in para_of:
            ws = [by_id[w] for w in ln["word_ids"] if w in by_id]
            segs.append({"words": ws, "line": li, "box": None, "role": "paragraph",
                         "para": para_of[ln["id"]], "region": "para:" + para_of[ln["id"]]})
            continue
        cols, labels = (table_cols or {}).get(ln["id"]) or (None, None)
        for ws, box in _segments(page, ln, boxes, gut, cols, labels):
            pieces = _split_label_value(ws) if box is None or len(ws) > 1 else [(ws, "text")]
            for pws, prole in pieces:
                segs.append({"words": pws, "line": li, "box": box, "region": region,
                             "role": role if prole == "text" else f"{role}:{prole}"})
    for s in segs:
        s["x0"] = min(w["x0"] for w in s["words"])
        s["x1"] = max(w["x1"] for w in s["words"])
        s["top"] = min(w["top"] for w in s["words"])
        s["bottom"] = max(w["bottom"] for w in s["words"])
        s["text"] = " ".join(w["text"] for w in s["words"])
        s["size"] = statistics.median([float(w.get("size") or 10) for w in s["words"]])
        s["baseline"] = lines[s["line"]]["baseline"]
        s["page"] = page["page"]
    segs = _wrapped_cells(segs)
    # P2: a box holding one column of lines is one cell; a paragraph is one
    by_box = {}
    for s in segs:
        if s["box"] is not None:
            by_box.setdefault(id(s["box"]), []).append(s)
    merged = []
    gone = set()
    for k, group in by_box.items():
        box = group[0]["box"]
        inside = [b for b in boxes if b is not box and b["x0"] >= box["x0"] - 0.5
                  and b["x1"] <= box["x1"] + 0.5 and b["top"] >= box["top"] - 0.5
                  and b["bottom"] <= box["bottom"] + 0.5]
        ids = {id(s) for s in group}
        intruders = [s for s in segs if id(s) not in ids
                     and box["x0"] <= (s["x0"] + s["x1"]) / 2 <= box["x1"]
                     and box["top"] <= (s["top"] + s["bottom"]) / 2 <= box["bottom"]]
        if not inside and not intruders and _box_is_cell(box, group):
            group.sort(key=lambda s: s["line"])
            merged.append(_join(group, "\n", box=box))
            gone.update(id(s) for s in group)
    paras = {}
    for s in segs:
        if s.get("para"):
            paras.setdefault(s["para"], []).append(s)
    for pid, group in paras.items():
        group.sort(key=lambda s: s["line"])
        c = _join(group, " ", box=None)
        c["role"] = "paragraph"
        c["wrap"] = True
        merged.append(c)
        gone.update(id(s) for s in group)
    out = [s for s in segs if id(s) not in gone] + merged
    out.sort(key=lambda s: (s["line"], s["x0"]))
    return out, left_out


def _wrapped_cells(segs):
    """AP4: a cell's text wrapped onto the next printed line is ONE cell
    merged down. TRIGGER: a line holding exactly one piece, of words with no
    figure, starting at the left edge (within 2 pt) of a text piece on the
    line just above (at most 1.3 line heights), which shares its region and
    holds other pieces too (a record whose description wrapped:
    `... SERVICE CHARGE` over `REF 77`). WRONG FIRE: a one-piece line
    printed tight under a record's first column that is its own row."""
    by_line = {}
    for s in segs:
        by_line.setdefault(s["line"], []).append(s)
    gone = set()
    for li in sorted(by_line):
        cur = by_line[li]
        prev = by_line.get(li - 1)
        if len(cur) != 1 or not prev or len(prev) < 2:
            continue
        s = cur[0]
        if not re.search(r"[A-Za-z]{2,}", s["text"]):
            continue                     # marks and codes (`[ ]`) are not wrapped words
        if s.get("box") is not None or s.get("role") == "paragraph" or is_figure(s["text"]) \
                or any(ch.isdigit() for ch in s["text"]) and len(s["words"]) == 1:
            continue
        above = next((p for p in prev if abs(p["x0"] - s["x0"]) <= 2.0
                      and not is_figure(p["text"]) and p.get("box") is None
                      and p.get("region") == s.get("region")), None)
        if above is None or s["baseline"] - above["baseline"] > 1.3 * max(s["size"], 1.0):
            continue
        above["words"] = above["words"] + s["words"]
        above["text"] = above["text"] + "\n" + s["text"]
        above["x1"] = max(above["x1"], s["x1"])
        above["bottom"] = max(above["bottom"], s["bottom"])
        above["last_line"] = s["line"]
        above["wrap"] = True
        gone.add(id(s))
    return [s for s in segs if id(s) not in gone]


def _join(group, sep, box):
    ws = [w for s in group for w in s["words"]]
    by_line = {}
    for s in group:
        by_line.setdefault(s["line"], []).append(s)
    text = sep.join(" ".join(s["text"] for s in sorted(v, key=lambda s: s["x0"]))
                    for _l, v in sorted(by_line.items()))
    return {"words": ws, "line": group[0]["line"], "last_line": group[-1]["line"],
            "box": box, "role": group[0]["role"], "text": text,
            "region": group[0].get("region", ""),
            "x0": min(s["x0"] for s in group), "x1": max(s["x1"] for s in group),
            "top": min(s["top"] for s in group), "bottom": max(s["bottom"] for s in group),
            "size": statistics.median([s["size"] for s in group]),
            "baseline": group[0]["baseline"], "page": group[0]["page"],
            "wrap": True}


# ── alignment (AP2) ──────────────────────────────────────────────────────────

def _alignments(cells):
    for c in cells:
        if c.get("box") is not None:
            c["align"] = _align_in_box(c, c["box"])
        elif c.get("role") == "paragraph":
            c["align"] = "left"
        elif is_figure(c["text"]):
            c["align"] = "right"
        else:
            c["align"] = "left"
    # a text cell that shares its RIGHT edge with >= 2 cells of other lines
    # nearby, and its left edge with none, is right-aligned
    free = [c for c in cells if c.get("box") is None and c.get("role") != "paragraph"]
    for c in free:
        if c["align"] != "left":
            continue
        same_r = [o for o in free if o is not c and o["line"] != c["line"]
                  and abs(o["x1"] - c["x1"]) <= 1.0 and abs(o["top"] - c["top"]) < 200]
        same_l = [o for o in free if o is not c and o["line"] != c["line"]
                  and abs(o["x0"] - c["x0"]) <= 1.0 and abs(o["top"] - c["top"]) < 200]
        if len(same_r) >= 2 and not same_l:
            c["align"] = "right"


# ── the document ─────────────────────────────────────────────────────────────

def build(perc: dict, name: str = "") -> dict:
    """The As Printed LayoutDoc of a perception."""
    import organized_layout as OL
    import structure_engine as S
    ldoc = {"kind": "as_printed", "sheets": [], "excluded": [], "flags": []}
    if not perc or not perc.get("pages"):
        ldoc["flags"].append("nothing to lay out: the document has no read pages")
        return ldoc
    excluded, plans = _excluded_lines(perc)
    order = S._order(perc)
    all_cells, page_rows = [], []
    sizes = [float(ln["size"]) for p in perc["pages"] for ln in p.get("lines") or []
             if ln.get("size")]
    body = statistics.median(sizes) if sizes else 10.0
    for page in perc["pages"]:
        ldoc["excluded"] += [{"page": page["page"], "text": r.get("text"),
                              "reason": "; ".join(r.get("reasons") or []) or "background"}
                             for r in page.get("removed") or []]
        if page.get("needs_ocr"):
            ldoc["flags"].append(f"page {page['page']}: no text layer and not read by OCR - "
                                 f"not laid out")
            continue
        if not page.get("lines"):
            continue
        if page.get("boxes") is None:
            ldoc["flags"].append(f"page {page['page']}: stored before drawn boxes were read; "
                                 f"filled boxes are not known (ruled cells rebuilt)")
        cells, left = page_cells(page, excluded.get(page["page"], {}),
                                 _roles(plans.get(page["page"])),
                                 table_cols=_table_columns(plans.get(page["page"])),
                                 regions=_regions(plans.get(page["page"])))
        ldoc["excluded"] += [{"page": x["page"], "text": x["text"], "reason": x["reason"]}
                             for x in left]
        _alignments(cells)
        page_rows.append((page, cells))
        all_cells += cells
    if not all_cells:
        ldoc["flags"].append("nothing to lay out: no printed text kept")
        return ldoc
    # P4 rows: per page, from baselines; one blank row for a wide gap; one
    # blank row between pages
    row0 = 0
    for page, cells in page_rows:
        if not cells:
            continue
        lines = sorted({c["line"] for c in cells} | {c.get("last_line", c["line"]) for c in cells})
        ln_by = {}
        for c in cells:
            ln_by.setdefault(c["line"], []).append(c)
        page_lines = sorted(page["lines"], key=lambda ln: (ln["top"], ln["x0"]))
        # rows: printed lines on one baseline share a row; rows go down the
        # page by BASELINE (a large heading's top is above a small line's)
        rows, cur, last_base, last_bottom, pitch = {}, row0 - 1, None, None, []
        for li in sorted(lines, key=lambda i: (page_lines[i]["baseline"], page_lines[i]["x0"])):
            ln = page_lines[li]
            size = float(ln.get("size") or body)
            if last_base is not None and abs(ln["baseline"] - last_base) <= 0.4 * size:
                rows[li] = cur
                continue
            if last_bottom is not None and ln["top"] - last_bottom > BLANK_ROW_GAP * size:
                cur += 1                         # ONE blank row, never more
            cur += 1
            rows[li] = cur
            last_base, last_bottom = ln["baseline"], ln["bottom"]
        for c in cells:
            c["row"] = rows[c["line"]]
            c["rowspan"] = rows[c.get("last_line", c["line"])] - c["row"] + 1
        row0 = cur + 2                           # one blank row between pages
    # G1: one grid for the document
    tol = EDGE_TOL_CHARS * 0.5 * body
    micro = 0.5 * body
    # a box holding several pieces on one line gives its LEFT edge to the
    # first piece and its RIGHT edge to the last; the pieces between are
    # anchored by their own text like unboxed text
    in_box = {}
    for c in all_cells:
        if c.get("box") is not None:
            in_box.setdefault((c["page"], c["row"], id(c["box"])), []).append(c)
    for group in in_box.values():
        group.sort(key=lambda c: c["x0"])
        for k, c in enumerate(group):
            c["box_part"] = "whole" if len(group) == 1 else "first" if k == 0 else \
                "last" if k == len(group) - 1 else "middle"
            if len(group) > 1 and c["align"] == "center":
                c["align"] = "right" if is_figure(c["text"]) else "left"
    solver_in = []
    for c in all_cells:
        d = {"row": c["row"], "x0": c["x0"], "x1": c["x1"], "align": c["align"]}
        part = c.get("box_part")
        if part == "whole":
            d.update(left=c["box"]["x0"], right=c["box"]["x1"], boxed=True)
        else:
            if c["align"] == "right":
                d["right"] = c["x1"]
            elif c["align"] == "left":
                d["left"] = c["x0"]
            if part == "first":
                d["left"] = c["box"]["x0"]
            elif part == "last":
                d["right"] = c["box"]["x1"]
        solver_in.append(d)
    lines_x, spans = GS.solve(solver_in, tol=tol, micro=micro)
    ncols = len(lines_x) - 1
    if ncols > MAX_COLUMNS:
        ldoc["flags"].append(f"the document grid needs {ncols} columns (over {MAX_COLUMNS})")
    out_cells, fills = [], []
    # R8: the label printed just before a value on its row says whether the
    # value is an identifier (`Policy No: 7788` stays text)
    before = {}
    by_row = {}
    for c in all_cells:
        by_row.setdefault((c["page"], c["row"]), []).append(c)
    for cs in by_row.values():
        cs.sort(key=lambda c: c["x0"])
        for a, b in zip(cs, cs[1:]):
            if not any(ch.isdigit() for ch in a["text"]):
                before[id(b)] = a["text"]
    for c, (col, span) in zip(all_cells, spans):
        label = before.get(id(c))
        val, fmt = OL.typed(re.sub(r"(^|\s)([$€£¥₹]) (?=[\d.,(-]*\d)", r"\1\2", c["text"]),
                            order, label) if "\n" not in c["text"] else (c["text"], None)
        if c.get("role") == "paragraph":
            val, fmt = c["text"], None
        val, as_text, _cut = S.safe_text(val)
        ws = c["words"]
        cell = {"row": c["row"], "col": col, "rowspan": c.get("rowspan", 1), "colspan": span,
                "value": val, "text": c["text"], "word_ids": [w["id"] for w in ws],
                "bold": bool(ws) and all(w.get("bold") for w in ws if w["text"].strip()),
                "italic": bool(ws) and all(w.get("italic") for w in ws),
                "size": OL.sheet_size(c["size"], body), "align": c["align"],
                "role": c.get("role", "text"), "page": c["page"],
                "region": c.get("region", ""),
                "x0": round(c["x0"], 1), "x1": round(c["x1"], 1)}
        fmt = printed_format(c["text"], val, fmt, order)
        if fmt:
            cell["number_format"] = fmt
        if as_text:
            cell["as_text"] = True
        if c.get("wrap") or "\n" in c["text"]:
            cell["wrap"] = True
        box = c.get("box")
        if box is not None and box.get("fill"):
            hx = hex_fill(box["fill"])
            wide = (box["x1"] - box["x0"]) >= BAR_RATIO * (box["bottom"] - box["top"])
            header = c.get("role") in ("table_header",) or cell["bold"]
            if hx and (wide or header):
                cell["fill"] = hx
                cell["reason"] = ("a filled bar on the page" if wide else
                                  "a filled table heading on the page")
                if dark(box["fill"]):
                    cell["font_color"] = "FFFFFF"
        out_cells.append(cell)
    _bars(out_cells, all_cells, lines_x, fills)
    _settle(out_cells, ldoc["flags"])
    widths = [lines_x[i + 1] - lines_x[i] for i in range(ncols)]
    sheet = {"name": name, "blocks": [], "col_widths": widths, "fills": fills,
             "row_heights": {}, "grid_x": [round(x, 1) for x in lines_x]}
    for c in out_cells:
        h = c["size"] * 1.35
        sheet["row_heights"][c["row"]] = max(sheet["row_heights"].get(c["row"], 0), h)
    # blocks: one per page region the geometry found, in sheet order
    by_block = {}
    for c in out_cells:
        by_block.setdefault((c["page"], c.get("region") or ""), []).append(c)
    for (pg, rid), cs in sorted(by_block.items(),
                                key=lambda kv: (kv[0][0], min((c["row"], c["col"]) for c in kv[1]))):
        kind = (cs[0].get("role") or "text").split(":")[0]
        kind = {"table_header": "table", "group_heading": "table"}.get(kind, kind)
        sheet["blocks"].append({"kind": kind, "page": pg, "region": rid,
                                "reason": BLOCK_REASONS.get(kind, BLOCK_REASONS["text"]),
                                "cells": cs})
    ldoc["sheets"].append(sheet)
    return ldoc


def _bars(out_cells, src_cells, lines_x, fills):
    """AP5: a bar's fill covers the bar from edge to edge, even where it
    prints no text; its text cells already span it (they are boxed)."""
    seen = set()
    for c, s in zip(out_cells, src_cells):
        box = s.get("box")
        if box is None or not c.get("fill") or id(box) in seen:
            continue
        seen.add(id(box))
        c0 = min(range(len(lines_x)), key=lambda i: abs(lines_x[i] - box["x0"]))
        c1 = min(range(len(lines_x)), key=lambda i: abs(lines_x[i] - box["x1"]))
        if c1 > c0:
            fills.append({"row": c["row"], "col": c0, "rowspan": c.get("rowspan", 1),
                          "colspan": c1 - c0, "fill": c["fill"]})


def _settle(cells, flags):
    """Check c: no two cells on one sheet position. Every cell keeps its
    own first position; a span that would run into another cell's first
    position, or into a span already settled, is shortened (never a cell
    moved). Two cells with ONE first position are flagged (should not
    happen: the grid solver separates the cells of a row)."""
    anchors = {}
    for c in cells:
        k = (c["row"], c["col"])
        if k in anchors:
            flags.append(f"page {c['page']}: `{c['text'][:40]}` shares a sheet position with "
                         f"`{anchors[k]['text'][:40]}`")
        else:
            anchors[k] = c
    taken = {}

    def free(c, p):
        return p not in taken and (p not in anchors or anchors[p] is c)
    for c in sorted(cells, key=lambda c: (c["row"], c["col"])):
        cs = 1
        while cs < c.get("colspan", 1) and free(c, (c["row"], c["col"] + cs)):
            cs += 1
        c["colspan"] = cs
        rs = 1
        while rs < c.get("rowspan", 1) and all(free(c, (c["row"] + rs, c["col"] + k))
                                               for k in range(cs)):
            rs += 1
        c["rowspan"] = rs
        for p in LD.positions(c):
            taken.setdefault(p, c)
