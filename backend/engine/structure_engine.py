"""Structure engine (Run T1, Stage 3): a page laid out as a careful person
would type it - compact grids per region, one header row per table, every
value under its own heading, real types, nothing invented, nothing printed
lost, no background text.

The old Organized layout made every distinct left edge on the PAGE a sheet
column, so a statement page became nine columns with empty rows and values
under the wrong heading. Here each REGION gets its own compact grid, and
regions are stacked in page order one blank row apart.

    perception (Stage 2)   words, lines, removed background
          │
    geometry proposal      structure_geometry.proposal: candidate rows,
          │                blocks, candidate column boundaries (code)
    PLAN                   the model CONFIRMS / MERGES / LABELS the proposal
          │                (3b), or code builds it (3d fallback)
    validate (3c)          ids, overlaps, every line accounted for, and no
          │                boundary the geometry does not support unless the
          │                plan names the contradiction
    place (3e)             compact grids, formats, types, formula-safe text
          │
    verify (3f)            every kept word placed exactly once; plan vs
                           fallback agreement; table arithmetic

The model never supplies page TEXT: every cell's text is the perception's
words. The plan says only which lines form which region and where columns
fall, and the plan is small.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import re
import statistics
from collections import Counter
from typing import Callable, Optional

import structure_geometry as G

PLAN_VERSION = 1
PROMPT_VERSION = "t1-structure-1"

KINDS = ("title", "kv", "table", "note", "side", "furniture", "form_copy", "form")
EXCLUDED_KINDS = {"note": "note text (not copied)",
                  "side": "chart or side panel (not copied)",
                  "furniture": "page header/footer (not copied)",
                  "form_copy": "a duplicate copy of the form (not copied)"}
#: a geometry boundary and a plan boundary agree within this many points
BOUNDARY_TOL = 4.0
#: a page with more lines than this is planned in line-range pieces
MAX_LINES_PER_CALL = 160
EXCEL_CELL_MAX = 32767

REASON_NO_PERCEPTION = "no_perception"
REASON_NO_TEXT = "no_text_layer"
#: an OCR'd page whose character-weighted confidence is under this is flagged
#: for a person to check (never marked Low: the structure layer judges layout)
OCR_TRUST_REVIEW = 0.80
REASON_PLAN_INVALID = "plan_invalid_fallback_used"
REASON_NO_PLAN = "no_stored_plan_fallback_used"
REASON_PLAN_DISAGREES = "model_plan_disagreed_geometry_used"


# ══════════════════════════════════════════════════════════════════════════
# 3a — the plan schema
# ══════════════════════════════════════════════════════════════════════════
#
# {"version": 1, "page": n, "source": "model" | "fallback",
#  "regions": [{"id", "kind" (KINDS), "line_ids": [...],
#               "anchor": "A12"                       (set by placement),
#               # tables only:
#               "header_line_ids": [...],
#               "columns": [{"x0", "x1", "align"?}], "labels": [...],
#               "column_groups": k,      # one table printed k times across
#               "stacked_header": bool,  # a second heading line (sub-fields)
#               "group_header_line_ids": [...],  # ID + name lines, carried
#               "carried_line_ids": [...],       # running / carried-over lines
#               "continued": bool,       # headers printed on an earlier page
#              }],
#  "ignored": [{"line_id", "reason"}],
#  "contradictions": [{"region", "x", "why"}]}   # named breaks with geometry

def plan_schema_doc() -> str:
    """The plan format as the model is told it."""
    return (
        '{"regions": [{"id": "r1", "kind": "title|kv|table|note|side|furniture|form_copy", '
        '"line_ids": ["L1", ...], "header_line_ids": ["L5"], '
        '"columns": [{"x0": 40.0, "x1": 120.0}], "column_groups": 1, '
        '"stacked_header": false, "group_header_line_ids": [], '
        '"carried_line_ids": [], "continued": false}], '
        '"ignored": [{"line_id": "L9", "reason": "..."}], '
        '"contradictions": [{"region": "r3", "x": 212.0, "why": "..."}]}')


# ══════════════════════════════════════════════════════════════════════════
# 3c — the validator
# ══════════════════════════════════════════════════════════════════════════

def validate(plan, page, prop=None) -> list:
    """Every problem with `plan` for `page`, as sentences; [] when valid.

    Checked: every id exists; no line in two regions; every line assigned
    or ignored with a reason; regions do not overlap on the page; a table
    has columns; and every boundary between two of a table's columns is a
    boundary the GEOMETRY proposes (an alley or a shared right edge), or a
    column edge of the proposal - a boundary the page does not support is
    a contradiction, and allowed only when the plan names it."""
    errs = []
    if not isinstance(plan, dict) or not isinstance(plan.get("regions"), list):
        return ["the plan is not an object with a regions list"]
    ids = {ln["id"] for ln in page["lines"]}
    by = {ln["id"]: ln for ln in page["lines"]}
    seen = {}
    rids = set()
    for r in plan["regions"]:
        if not isinstance(r, dict):
            errs.append("a region is not an object")
            continue
        rid = r.get("id")
        if rid in rids:
            errs.append(f"region id {rid} is used twice")
        rids.add(rid)
        if r.get("kind") not in KINDS:
            errs.append(f"region {rid} has unknown kind {r.get('kind')!r}")
        for lid in r.get("line_ids") or []:
            if lid not in ids:
                errs.append(f"region {rid} names line {lid}, which does not exist")
            elif lid in seen:
                errs.append(f"line {lid} is in two regions ({seen[lid]} and {rid})")
            else:
                seen[lid] = rid
        for key in ("header_line_ids", "group_header_line_ids", "carried_line_ids"):
            for lid in r.get(key) or []:
                if lid not in (r.get("line_ids") or []):
                    errs.append(f"region {rid}: {key} names {lid}, not one of its lines")
        if r.get("kind") == "table":
            cols = r.get("columns") or []
            if not cols:
                errs.append(f"table {rid} has no columns")
            elif any(not isinstance(c, dict) or "x0" not in c or "x1" not in c
                     for c in cols):
                errs.append(f"table {rid}: every column needs x0 and x1")
    ign = {}
    for it in plan.get("ignored") or []:
        lid = (it or {}).get("line_id")
        if lid not in ids:
            errs.append(f"ignored line {lid} does not exist")
        elif not str((it or {}).get("reason") or "").strip():
            errs.append(f"ignored line {lid} has no reason")
        elif lid in seen:
            errs.append(f"line {lid} is both ignored and in region {seen[lid]}")
        else:
            ign[lid] = it["reason"]
    missing = [lid for lid in ids if lid not in seen and lid not in ign]
    if missing:
        errs.append("lines not assigned or ignored: " + ", ".join(sorted(missing, key=_lnum)[:20]))
    # regions must not overlap: two regions' boxes may share y only when
    # they are side by side
    boxes = []
    for r in plan["regions"]:
        ls = [by[i] for i in r.get("line_ids") or [] if i in by]
        if ls:
            boxes.append((r.get("id"), min(l["x0"] for l in ls), max(l["x1"] for l in ls),
                          min(l["top"] for l in ls), max(l["bottom"] for l in ls)))
    for i, a in enumerate(boxes):
        for b in boxes[i + 1:]:
            if a[1] < b[2] - 1 and b[1] < a[2] - 1 and a[3] < b[4] - 1 and b[3] < a[4] - 1:
                errs.append(f"regions {a[0]} and {b[0]} overlap on the page")
    errs += geometry_contradictions(plan, page, prop)["unnamed"]
    return errs


def _lnum(lid):
    m = re.search(r"(\d+)$", str(lid))
    return int(m.group(1)) if m else 0


def geometry_contradictions(plan, page, prop=None) -> dict:
    """{"named": [...], "unnamed": [...]}: table column boundaries the
    geometry does not support. A boundary is supported when it lies within
    BOUNDARY_TOL of a proposed boundary or proposed column edge of a block
    sharing the table's lines. Named = the plan lists it in
    `contradictions` (accepted, and flagged); unnamed = invalid."""
    prop = prop or G.proposal(page)
    named, unnamed = [], []
    said = [(c.get("region"), float(c.get("x") or 0)) for c in plan.get("contradictions") or []
            if isinstance(c, dict)]
    for r in plan.get("regions") or []:
        if not isinstance(r, dict) or r.get("kind") != "table":
            continue
        cols = [c for c in r.get("columns") or [] if isinstance(c, dict) and "x0" in c]
        if len(cols) < 2:
            continue
        lids = set(r.get("line_ids") or [])
        support = []
        for b in prop["blocks"]:
            if lids & set(b["line_ids"]) and b.get("columns"):
                support += [bd["x"] for bd in b["columns"]["boundaries"]]
                for c in b["columns"]["columns"]:
                    support += [c["x0"], c["x1"]]
        if not support:
            # the page proposes no columns for these lines at all; recompute
            # from the region's own row lines
            by = {ln["id"]: ln for ln in page["lines"]}
            dws = [G._words_of(page, by[i]) for i in lids if i in by]
            geo = G.columns_for(dws, (), G.gutter(page), G.word_gap(page))
            support = [bd["x"] for bd in geo["boundaries"]] + \
                [e for c in geo["columns"] for e in (c["x0"], c["x1"])]
        cols = sorted(cols, key=lambda c: float(c["x0"]))
        for a, b in zip(cols, cols[1:]):
            x = (float(a["x1"]) + float(b["x0"])) / 2
            if any(abs(x - s) <= BOUNDARY_TOL or float(a["x1"]) - BOUNDARY_TOL <= s <=
                   float(b["x0"]) + BOUNDARY_TOL for s in support):
                continue
            hit = any(rid == r.get("id") and abs(sx - x) <= BOUNDARY_TOL * 2
                      for rid, sx in said)
            msg = (f"table {r.get('id')}: a column boundary at x={x:.1f} that no "
                   f"alley or right edge on the page supports")
            (named if hit else unnamed).append(msg)
    return {"named": named, "unnamed": unnamed}


# ══════════════════════════════════════════════════════════════════════════
# 3b — the request
# ══════════════════════════════════════════════════════════════════════════

SYSTEM = ("You describe the STRUCTURE of one document page. You never copy or "
          "rewrite its text. Answer with JSON only.")


def build_request(page, prop, line_ids=None, carry=None) -> str:
    """The prompt: the numbered lines with coordinates, the geometry's own
    proposal (blocks, candidate column boundaries), and the plan format.
    The model confirms, merges or labels; it does not invent boundaries."""
    want = set(line_ids) if line_ids else None
    out = [f"Page {page['page']} ({page.get('width', 0):.0f} x "
           f"{page.get('height', 0):.0f} pt). Its printed lines, top to bottom, as "
           "id [x0-x1, top] text:"]
    for ln in page["lines"]:
        if want is not None and ln["id"] not in want:
            continue
        out.append(f"{ln['id']} [{ln['x0']:.0f}-{ln['x1']:.0f}, {ln['top']:.0f}] {ln['text']}")
    out.append("")
    out.append("PROPOSAL computed from the geometry (blocks separated by white "
               "space; candidate column boundaries are x positions no row's ink "
               "crosses, or shared right edges of right-aligned numbers):")
    for b in prop["blocks"]:
        if want is not None and not (set(b["line_ids"]) & want):
            continue
        s = f"{b['id']}: lines {b['line_ids'][0]}..{b['line_ids'][-1]}"
        if b.get("columns"):
            cols = "; ".join(f"[{c['x0']:.0f}-{c['x1']:.0f}{' right' if c['align'] == 'right' else ''}]"
                             for c in b["columns"]["columns"])
            s += f"; table-like, candidate columns {cols}"
            if b.get("header_line_ids"):
                s += f"; heading line {b['header_line_ids'][0]}"
        out.append(s)
    if prop.get("side_split"):
        out.append(f"A vertical alley at x={prop['side_split']:.0f} separates a side zone.")
    if carry:
        out.append(f"Context from the previous part of this page: {carry}")
    out.append("")
    out.append("RULES")
    out.append("- Put EVERY line id in exactly one region, or in 'ignored' with a reason.")
    out.append("- Table columns must be candidate columns, or adjacent candidates MERGED "
               "(x0 of the first, x1 of the last). Do not invent a boundary. If the "
               "page truly needs one the proposal lacks, list it in 'contradictions' "
               "with its x and why.")
    out.append("- Exclude note/paragraph text (kind note), charts and side panels "
               "(side), page headers/footers (furniture), duplicate form copies (form_copy).")
    out.append("- A heading printed several times across one table (the same headings "
               "repeated side by side) is ONE table: give column_groups = the repeat count.")
    out.append("- Lines that only carry a group identifier and name go in "
               "group_header_line_ids; a second heading line under the first sets "
               "stacked_header; a table whose headings were printed on an earlier "
               "page is continued.")
    out.append("Answer with exactly this JSON shape:")
    out.append(plan_schema_doc())
    return "\n".join(out)


def plan_key(file_hash, model, page_no) -> str:
    return hashlib.sha256(f"{file_hash}|{model}|{PROMPT_VERSION}|{PLAN_VERSION}|{page_no}"
                          .encode()).hexdigest()


def _normalize_plan(plan: dict) -> None:
    """Auto-repair a model plan in place before validation.

    T3 S3: on a page with many group headers the model often
    puts lines into ``group_header_line_ids`` but forgets to also list them
    in ``line_ids``.  The validator correctly requires a region's
    header/group/carried lines to be in ``line_ids`` too; 19-20 such
    omissions on one page trigger 19-20 problems and cause an unnecessary
    second call + fallback.  Since a group-header line IS part of its
    region, adding it to ``line_ids`` is correct, not permissive.
    """
    for r in (plan.get("regions") or []):
        if not isinstance(r, dict):
            continue
        lids = r.setdefault("line_ids", [])
        lid_set = set(lids)
        for key in ("header_line_ids", "group_header_line_ids", "carried_line_ids"):
            for lid in (r.get(key) or []):
                if lid not in lid_set:
                    lids.append(lid)
                    lid_set.add(lid)


def ask_plan(ask: Callable, page, prop=None, log=lambda s: None) -> dict:
    """{"plan", "source", "errors", "attempts"} for one page.

    ``ask(prompt, line_ids)`` makes ONE model call and returns
    ``(parsed, resp)``. A page with more than MAX_LINES_PER_CALL lines is
    planned in line-range pieces through call_sizing.ask_adaptive (halved
    on a size failure) and the pieces' regions merged. An invalid plan is
    asked ONCE more with its errors named; still invalid -> the
    deterministic fallback, with the errors kept."""
    import call_sizing as CS
    prop = prop or G.proposal(page)
    ids = [ln["id"] for ln in page["lines"]]
    chunks = [ids[i:i + MAX_LINES_PER_CALL] for i in range(0, len(ids), MAX_LINES_PER_CALL)] \
        or [[]]
    calls = {"n": 0}

    by_line = {ln["id"]: ln for ln in page["lines"]}

    def chunk_text(k):
        # the piece as its printed lines, so a row-range split cuts at a
        # line that starts a row (call_sizing.row_cut reads dates/amounts)
        return "\n".join(f"{lid} {by_line[lid]['text']}" for lid in chunks[k])

    def ids_of(pg, text):
        if text is None:
            return [lid for k in pg for lid in chunks[k]]
        return [ln.split(" ", 1)[0] for ln in text.splitlines() if ln.strip()]

    def plan_of(extra=""):
        pieces, failed = [], {}
        for k in range(len(chunks)):
            def one(pg, text=None, carry=None, part=None):
                calls["n"] += 1
                lids = ids_of(pg, text)
                return ask(build_request(page, prop, lids, carry=carry) + extra, lids)
            res = CS.ask_adaptive(one, [k], page_text=chunk_text)
            pieces += res["pieces"]
            failed.update(res["failed"])
        if failed:
            return None, f"pieces failed: {sorted(failed)}"
        merged = {"regions": [], "ignored": [], "contradictions": []}
        single = len(pieces) == 1
        for n, (_pg, _part, parsed) in enumerate(pieces):
            pre = "" if single else f"p{n + 1}"
            for r in parsed.get("regions") or []:
                if isinstance(r, dict):
                    merged["regions"].append({**r, "id": f"{pre}{r.get('id')}"})
            merged["ignored"] += [i for i in parsed.get("ignored") or [] if isinstance(i, dict)]
            merged["contradictions"] += [
                {**c, "region": f"{pre}{c.get('region')}"}
                for c in parsed.get("contradictions") or [] if isinstance(c, dict)]
        return merged, None

    plan, why = plan_of()
    if plan is not None:
        _normalize_plan(plan)
    errors = validate(plan, page, prop) if plan is not None else [why or "no plan"]
    if errors:
        # T3 S3: log the first 10 specific problems, not just the count,
        # so the owner can see which validator rule fires most.
        first10 = errors[:10]
        log(f"page {page['page']}: plan invalid ({len(errors)} problem(s)); "
            f"first {min(10, len(errors))}: {'; '.join(first10)[:300]}; "
            f"asked once more")
        extra = ("\n\nYOUR PREVIOUS PLAN WAS INVALID:\n- " + "\n- ".join(errors[:30]) +
                 "\nFix every problem and answer the whole plan again.")
        plan, why = plan_of(extra)
        if plan is not None:
            _normalize_plan(plan)
        errors2 = validate(plan, page, prop) if plan is not None else [why or "no plan"]
        if errors2:
            log(f"page {page['page']}: plan still invalid; deterministic fallback used")
            return {"plan": G.fallback_plan(page), "source": "fallback",
                    "errors": errors2, "first_errors": errors, "calls": calls["n"],
                    "plan_source": "fallback"}
        errors = []
    plan = {"version": PLAN_VERSION, "page": page["page"], "source": "model", **plan}
    out = {"plan": plan, "source": "model", "errors": [], "calls": calls["n"],
           "named": geometry_contradictions(plan, page, prop)["named"],
           "plan_source": "model"}
    if errors:    # first attempt had errors but second succeeded
        out["first_plan_errors"] = errors
    return out


# ══════════════════════════════════════════════════════════════════════════
# 3e — placement
# ══════════════════════════════════════════════════════════════════════════

def _a1(row, col) -> str:
    from openpyxl.utils import get_column_letter
    return f"{get_column_letter(col + 1)}{row + 1}"


def safe_text(v):
    """Text a spreadsheet must never read as a formula: = + - @ at the start
    of a TEXT value. The cell is marked `text` for the writer, never
    altered. Over-long text is cut at Excel's cell limit (and said)."""
    if not isinstance(v, str):
        return v, False, False
    cut = len(v) > EXCEL_CELL_MAX
    if cut:
        v = v[:EXCEL_CELL_MAX]
    return v, v[:1] in ("=", "+", "-", "@"), cut


def _style(words, body):
    import organized_layout as OL
    sizes = [w.get("size") or body for w in words]
    bold = any(w.get("bold") for w in words) and all(
        w.get("bold") for w in words if w["text"].strip())
    known = [w for w in words if str(w.get("text") or "").strip()
             and not w.get("style_unknown")]
    # RUN T20 P4: the page's bold for the cell = most of its words (a bullet
    # or a footnote mark printed plain does not unbold a bold line)
    page_bold = sum(1 for w in known if w.get("bold")) * 2 > len(known)
    from as_printed import text_colour
    st = {"bold": bold,
          "italic": all(w.get("italic") for w in words) if words else False,
          "size": OL.sheet_size(statistics.median(sizes) if sizes else body, body),
          # RUN T20 P4: what the page prints - the writer's font follows it
          "pt": OL.printed_pt(statistics.median(sizes)) if words else None,
          "font_color": text_colour(words) if words else None}
    if known:
        st["page_bold"] = page_bold
    return st


def _style_from_print(c, pool, body):
    """RUN T20 P4 (attempt 2, G2): a heading cell written from a label TEXT
    (no words of its own in its column) takes its font from the words of
    POOL that print that text word for word, in reading order. Style only
    (pt, page bold, colour): the words stay counted where they were, the
    cell's word ids are not changed. No such run: the old rule stays."""
    if c.get("pt") or not isinstance(c.get("value"), str):
        return
    from fidelity_invariants import _spelling_run, norm
    t = norm(c["value"])
    if not t:
        return
    pool = sorted(pool, key=lambda w: (round(float(w["top"])), float(w["x0"])))
    run = _spelling_run(pool, t)
    if not run or norm("".join(str(w["text"]) for w in run)) != t:
        return
    st = _style(run, body)
    for k in ("pt", "page_bold", "font_color"):
        if k in st:
            c[k] = st[k]


#: marks a page prints after a token to point at a footnote (`4419*`)
FOOTNOTE_MARKS = {"*", "**", "†", "‡", "§"}


def join_words(words) -> str:
    """The words of a cell as one text: one space between words, except a
    footnote mark printed right after a figure or code (a token with a
    digit, within half the text size) is part of it - `1004` `*` is
    `1004*`, as the page shows it. A mark after a word (`TOTAL ***`) is
    decoration and keeps its space."""
    out = ""
    prev = None
    for w in words:
        t = w["text"]
        if prev is not None and t in FOOTNOTE_MARKS and prev["text"] not in FOOTNOTE_MARKS \
                and any(ch.isdigit() for ch in prev["text"]) \
                and float(w["x0"]) - float(prev["x1"]) <= 0.5 * float(w.get("size") or 10):
            out += t
        else:
            out += (" " if out else "") + t
        prev = w
    return out


def _cell(row, col, words, body, order, label=None, text=None, **kw):
    import organized_layout as OL
    t = join_words(words) if text is None else text
    # a currency sign printed apart from its figure is one value: `$ 6` is `$6`
    t = re.sub(r"(^|\s)([$€£¥₹]) (?=[\d.,(-]*\d)", r"\1\2", t)
    if words and all(w.get("_ident") for w in words):
        label = "ID"                   # RUN T14 R4: the page labels it an identifier
    val, fmt = OL.typed(t, order, label)
    if fmt:
        # RUN T20 P5 (I2): Organized shows a value as the page prints it -
        # the SAME rule As Printed uses (a date in its printed notation, no
        # thousands separator the page does not print)
        import as_printed as AP
        fmt = AP.printed_format(t, val, fmt, order)
    glued = False
    if isinstance(val, (int, float)) and not isinstance(val, bool) and _two_figures(t):
        # RUN T6 A2: a numeric cell equals ONE printed figure. Two figures
        # printed apart (`42` and `7.25`) are never read as one number
        # (427.25): the cell keeps its text and verification says so
        val, fmt, glued = t, None, True
    val, as_text, cut = safe_text(val)
    c = {"row": row, "col": col, "value": val, "text": t, **_style(words, body),
         "word_ids": [w["id"] for w in words]}
    if glued:
        c["glued"] = True
    if fmt:
        c["number_format"] = fmt
    if as_text:
        c["as_text"] = True
    if cut:
        c["truncated"] = True
    c.update(kw)
    # the old layout's cell vocabulary, so one instrument measures both
    c["kind"] = {"header": "header", "label": "label", "group": "value",
                 "value": "value"}.get(c.get("role"), "text")
    return c


#: one printed figure: an amount, a count, a date, a code of digits
_FIGURE_TOKEN = re.compile(r"[(+\-−]?[$€£¥₹]?\d[\d,./\-]*%?\)?")
#: a figure that is a value on its own, whatever its label: an amount with
#: its decimals, a date with a four-digit year, a run of >= 7 digits
_VALUE_FIGURE = re.compile(
    r"[(+\-−]?[$€£¥₹]?(?:\d{1,3}(?:[,.]\d{3})+|\d+)[.,]\d{2}\)?"
    r"|\d{1,2}[/.\-]\d{1,2}[/.\-]\d{4}|\d{4}-\d{2}-\d{2}|\d{7,}")
#: a small count (`Count of Parcels 6`): a value only after a label of
#: three or more words
_COUNT_FIGURE = re.compile(r"\d{1,3}")
#: a mark printed between two label/value pairs on one line
_PAIR_SEPARATORS = {"·", "•", "|", "•", "·"}
_LABEL_WORD = re.compile(r"[^\W\d_][^\d]*")


def _label_ok(lab) -> bool:
    """Words that can be a label: each starts with a letter and holds no
    digit, none ends in a comma (an address line), no sentence ends inside
    it, at most 8 words, and not one three-letter capitalised code (`USD`
    is a currency, not a label)."""
    if not lab or len(lab) > 8:
        return False
    texts = [w["text"] for w in lab]
    if not all(_LABEL_WORD.fullmatch(t) for t in texts) or any(t.endswith(",") for t in texts):
        return False
    if any(len(t) > 3 and t.endswith(".") and n[:1].isupper() for t, n in zip(texts, texts[1:])):
        return False
    return not (len(texts) == 1 and len(texts[0]) == 3 and texts[0].isupper())


def _label_figure_pairs(seg):
    """RUN T6 A2 (R2): a piece with no colon that is a label then ONE figure
    that is a value on its own (`Start £1,020.45`, `Sorting 0912873465`,
    `Collected On 03/14/2031`, `Count of Parcels 6`) is a label and its value;
    pieces joined by a separator mark (`Ledger 1 · Branch 11-22-33`)
    are one pair each, any figure, the mark counted but never a cell.
    TRIGGER: label words (`_label_ok`) then exactly one figure of
    `_VALUE_FIGURE` shape - or a 1-3 digit count after >= 3 label words, of
    which at most one starts lower-case. WRONG FIRE: a name ending in an
    amount or a long number (`Plan 2024.50`, `Ref 12345678`) is split in two.
    Left whole: `Box 18`, `Form 1120`, `June 2021`, `PO Box 17867`, a city
    and ZIP code, a rate (`18.000%`), a piece starting with its figure
    (`7 entries`). None when the piece is not of that shape."""
    if len(seg) < 2:
        return None
    if len(seg) >= 3 and G.is_furniture(" ".join(w["text"] for w in seg[-3:])):
        # RUN T14 (V2): a piece ending in a counter (`SHEET 1 OF 1`,
        # `Statement 2 of 4`) is one text - its last number is the count's
        # end, not a value of `SHEET 1 OF`
        return None
    parts, cur, seps = [], [], []
    for w in seg:
        if w["text"] in _PAIR_SEPARATORS:
            parts.append(cur)
            seps.append(w)
            cur = []
        else:
            cur.append(w)
    parts.append(cur)
    out = []
    for i, part in enumerate(parts):
        if len(part) < 2:
            return None
        lab, fig = part[:-1], part[-1]["text"].replace("–", "-")
        if not _label_ok(lab):
            return None
        if len(parts) > 1:
            if not _FIGURE_TOKEN.fullmatch(fig):
                return None
        elif not (_VALUE_FIGURE.fullmatch(fig) or (
                _COUNT_FIGURE.fullmatch(fig) and len(lab) >= 3
                and sum(1 for w in lab if w["text"][:1].islower()) <= 1)):
            return None
        if i:
            out.append(([seps[i - 1]], "sep"))
        out.append((lab, "label"))
        out.append((part[-1:], "value"))
    return out


_THOUSANDS_GROUP = re.compile(r"\d{3}(?:[.,]\d+)?[)%]?")


def _two_figures(t) -> bool:
    """True when `t` holds two figures separated by white space - not one
    figure whose thousands are grouped by spaces (`1 234,56`)."""
    # RUN T14 R4: a figure the text layer split AT its decimal point
    # (`- 336 .50`, `-75. 00`) is one figure, as As Printed reads it
    t = re.sub(r"(\d)\.\s+(?=\d)|(\d)\s+\.(?=\d)", lambda m: (m.group(1) or m.group(2)) + ".", t)
    toks = [x for x in t.split() if any(ch.isdigit() for ch in x)]
    # RUN T18: `12.53 492` is two: grouped thousands begin with one to three digits
    return len(toks) >= 2 and not (re.fullmatch(r"[^\d.,]*\d{1,3}", toks[0])
                                   and all(_THOUSANDS_GROUP.fullmatch(x) for x in toks[1:]))


def split_pairs(seg, in_row=False) -> list:
    """[(words, role)] for one segment: EVERY `Label:` in it starts a pair,
    not only the first (`Ref: AB-12 Date: 01/02/2030 - 01/03/2030`
    is two pairs). A later label runs back from its colon word to just after
    the last word of the value before it that carries a digit; with no digit
    to stop at, the label is the colon word alone (`Blue Ltd Phone:`
    keeps `Blue Ltd` as the value)."""
    got = _split_pairs(seg)
    if in_row and len(got) == 2 and got[1][1] == "value" and not got[0][0][-1]["text"].endswith(":")             and _COUNT_FIGURE.fullmatch(got[1][0][0]["text"]):
        # RUN T17: a row of a list (`04000 | Juniper Row Studio 0 | Active`):
        # its cells are cut by its columns; a name ending in a number is one
        got = [(seg, "text")]
    return _operators_apart(got)


#: RUN T21 7B: switch for `colon_prefix` (off = a colon word always takes
#: the words after it as its value)
COLON_PREFIX = True


def colon_prefix(pieces, line_segs, seg, line_starts=None) -> list:
    """RUN T21 7B: a label that OPENS with a colon word (`Less: Accum.
    Depreciation    $118,800`) is one label when its line holds nothing but
    this piece and, right of it, one figure: the figure is the line's value,
    so the words after the colon are the rest of the label, not a value of
    their own. Only a split into exactly [label ending in a colon, value with
    no digit]; a line with more pieces, a value with a digit, or text in place
    of the figure keeps the pair. `line_segs` is the line's segments (word
    lists) in reading order, `seg` the one `pieces` was split from.

    FIX CI RED 2 (switch COLON_PREFIX_EDGE): `line_starts` is the left x of
    every printed line of the page. Words after the colon that start where
    at least COLON_EDGE_LINES other lines start stand at a printed column
    edge (a heading's `Less:` at the label edge, `Accumulated depreciation`
    at the items' indent edge): two texts side by side, two columns (T15 L2),
    not one label. The labels the rule was made for continue at a word space
    (0.28 of the type size on all six measured) where no other line starts."""
    if not COLON_PREFIX or len(pieces) != 2 or len(line_segs) != 2 or line_segs[0] is not seg:
        return pieces
    (lab, r0), (val, r1) = pieces
    if r0 != "label" or r1 != "value" or not lab or not val or not lab[-1]["text"].endswith(":"):
        return pieces
    if COLON_PREFIX_EDGE and line_starts is not None:
        x = min(w["x0"] for w in val)
        if sum(1 for s in line_starts if abs(s - x) <= COLON_EDGE_TOL) >= COLON_EDGE_LINES:
            return pieces
    if any(ch.isdigit() for w in val for ch in w["text"]):
        return pieces
    if not _FIGURE_TOKEN.fullmatch("".join(w["text"] for w in line_segs[1])):
        return pieces
    # a figure set far larger than the label (a callout's marker number
    # beside a small-print paragraph) is no value of this line
    def _size(ws):
        return statistics.median(float(w.get("size") or 10) for w in ws)
    if _size(line_segs[1]) > COLON_PREFIX_SIZE * _size(seg):
        return pieces
    return [(list(seg), "label")]


#: RUN T21 7B: the figure of `colon_prefix` is at most this many times the
#: label's type size (a value is set in the size of its line, give or take
#: a bold total; a marker is not)
COLON_PREFIX_SIZE = 1.5

def line_starts(page, lines=None) -> list:
    """FIX CI RED 2: the left x of every printed line of `page` (or of
    `lines`): the line's own `x0`, else its leftmost word's."""
    by_id = {w["id"]: w for w in page.get("words") or []}
    out = []
    for ln in (page.get("lines") or []) if lines is None else lines:
        if ln.get("x0") is not None:
            out.append(ln["x0"])
            continue
        xs = [by_id[i]["x0"] for i in ln.get("word_ids") or [] if i in by_id]
        if xs:
            out.append(min(xs))
    return out


#: FIX CI RED 2: switch for the column-edge condition of `colon_prefix`
#: (off = run 76's rule as it was); a column edge is a left x that at least
#: COLON_EDGE_LINES printed lines start at, within COLON_EDGE_TOL points
COLON_PREFIX_EDGE = True
COLON_EDGE_LINES = 2
COLON_EDGE_TOL = 1.0


#: RUN T9 (4.9): signs printed as operators of a summary (`- 4,107.00`,
#: `+ 1600.00`, `= 48,736.35`)
OPERATORS = {"+", "-", "−", "=", "–"}
#: a minus or dash nearer to its figure than this (in type sizes) is a word
#: space away from it: the figure's own sign, never an operator
SIGN_GAP = 0.4


def _operators_apart(pieces) -> list:
    """A piece that opens with an operator printed as its OWN word, a space
    before a figure, is two pieces: the operator (a cell of its own) and the
    figure - never a minus glued into the number. A sign touching its figure
    (`-45.00`, one word) is the number's own sign and stays.
    RUN T21: so does a minus one word space before it (`Deposit  – $10,000`):
    cut off, it was dropped as a separator and a credit read as a charge."""
    out = []
    for ws, role in pieces:
        if len(ws) >= 2 and ws[0]["text"] in OPERATORS and _FIGURE_TOKEN.fullmatch(ws[1]["text"]) \
                and ws[1]["x0"] - ws[0]["x1"] >= float(ws[1].get("size") or 10) * (
                    0.2 if ws[0]["text"] in "+=" or ws[1]["text"][:1] in "(+-−" else SIGN_GAP):
            out.append(([ws[0]], "text"))
            out.append((ws[1:], role))
        else:
            out.append((ws, role))
    return out


def _bold_label_pair(seg):
    """RUN T21 (P1): a piece with no colon whose first words are bold and all
    the others are not, with a gap wider than a word space where the weight
    changes (half the type size), is a label and its value (a bold `Doc. Date`
    before `Jan 2, 2025`). CAUSE: the value was set close to the longest label
    of its list, so the gap was under the page's gutter and only figures of
    one word were cut from their label. WRONG FIRE: a sentence that opens with
    bold words and an unusually wide space. None when not of that shape, and
    when any weight was MEASURED from ink rather than named by a font (a scan,
    or a text page whose fonts say nothing): there the weight is a guess.
    RUN T22 step 4: one rule for every page - the old extra test on the
    word's origin is gone; a reader's bold always carries `bold_measured`
    (ink_weight.mark), so a scan takes the branch a digital page with
    ink-measured bold already took."""
    if len(seg) < 2 or any(w.get("bold_measured") for w in seg):
        return None
    k = next((i for i, w in enumerate(seg) if not w.get("bold")), 0)
    if not k or any(w.get("bold") for w in seg[k:]) or not _label_ok(seg[:k]):
        return None
    if sum(len(w["text"]) for w in seg[:k]) < 3:
        return None                          # a box letter before its label (`b  Employer ...`)
    if seg[k]["x0"] - seg[k - 1]["x1"] < 0.5 * float(seg[k].get("size") or 10):
        return None
    return [(seg[:k], "label"), (seg[k:], "value")]


def _split_pairs(seg) -> list:
    colons = [i for i, w in enumerate(seg) if w["text"].endswith(":") and len(w["text"]) > 1]
    if not colons:
        return _label_figure_pairs(seg) or _bold_label_pair(seg) or [(seg, "text")]
    marks = [i for i, w in enumerate(seg) if 0 < i < len(seg) - 1 and w["text"] in _PAIR_SEPARATORS]
    if marks:
        # RUN T21 P3 (I22): a mark printed only to separate facts (`<address>
        # | <label>: <id>`) ends the piece before it; a label never runs back
        # across it, and each piece is read on its own, the mark counted with
        # the piece after it and never a cell
        out, prev = [], 0
        for k in marks + [len(seg)]:
            if k > prev:
                if prev:
                    out.append(([seg[prev - 1]], "sep"))
                out += _split_pairs(seg[prev:k])
            prev = k + 1
        return out
    out = []
    start = 0
    if colons[0] >= 1 and _WHOLE_AMOUNT.fullmatch(seg[0]["text"]) and seg[1]["text"][:1].isalpha():
        # RUN T21 (P2): an amount printed right before a label (`661.25
        # TOTAL:`) ends the pair before it; it is no word of this label
        out.append((seg[:1], "value"))
        start = 1
    for n, k in enumerate(colons):
        lab0 = start
        if n:
            prev = colons[n - 1]
            digits = [i for i in range(prev + 1, k) if any(ch.isdigit() for ch in seg[i]["text"])]
            lab0 = digits[-1] + 1 if digits else k
            if lab0 > prev + 1:
                out.append((seg[prev + 1:lab0], "value"))
        out.append((seg[lab0:k + 1], "label"))
        start = k + 1
    if start < len(seg):
        out.append((seg[start:], "value"))
    return out


_SIGN = {"$", "€", "£", "¥", "₹"}


def _signs_to_figures(segs, dropped=None) -> list:
    """A segment that is only a currency sign (printed at a box's left edge,
    its figure at the right) joins the next segment on the line that starts
    with a figure; with no figure after it on the line it is left out with
    a reason - a sign is never a cell of its own."""
    out, pending = [], None
    for seg in segs:
        if len(seg) == 1 and seg[0]["text"] in _SIGN:
            if pending is not None and dropped is not None:
                dropped.append({"words": pending, "reason": "a currency sign with no figure"})
            pending = seg
            continue
        if pending is not None:
            if G.is_numeric(seg[0]["text"]):
                seg = pending + seg
            elif dropped is not None:
                dropped.append({"words": pending, "reason": "a currency sign with no figure"})
            pending = None
        out.append(seg)
    if pending is not None and dropped is not None:
        dropped.append({"words": pending, "reason": "a currency sign with no figure"})
    return out


def _head_align(head_words, rows, ci, cols) -> str:
    """RUN T13 (R6): a table heading aligned as printed against its column -
    LEFT when it starts where the column's entries start (within 2 pt) and
    the column is not a right-aligned one (`Date` over its dates), RIGHT when
    it ends where they end in a right-aligned column, centred otherwise (the
    earlier rule for every heading)."""
    import statistics as _st
    if not head_words:
        return "center"
    hx0 = min(w["x0"] for w in head_words)
    hx1 = max(w["x1"] for w in head_words)
    x0s, x1s = [], []
    for row in rows:
        ws = row.get(ci) if isinstance(row, dict) else None
        if ws:
            x0s.append(min(w["x0"] for w in ws))
            x1s.append(max(w["x1"] for w in ws))
    if len(x0s) < 2:
        return "center"
    if cols[ci].get("align") == "right":
        return "right" if abs(_st.median(x1s) - hx1) <= 2.0 else "center"
    if abs(_st.median(x0s) - hx0) <= 2.0 and _st.pstdev(x0s) <= 2.0:
        return "left"
    return "center"


def _two_line_records(hlines, rows, cols, n, page) -> bool:
    """RUN T6 B6 (R6): a table whose records are printed on two lines under
    a heading printed on two lines (`Principal` over `Interest`): TRIGGER -
    two heading lines, BOTH with a heading in every column, and the body
    rows pair up, the first of every pair holding a value in a column where
    the second has none. A heading merely wrapped over two lines (`Employee`
    over `Current`) over one-line records fails the pairing and stays one
    joined heading. WRONG FIRE: one-line records that happen to alternate
    full and partial rows under such a heading."""
    if len(hlines) != 2 or n < 3:
        return False
    lefts = [dict(c, align="left") for c in cols]
    have = [{G.column_of(w, lefts) % n for w in G._words_of(page, h)} for h in hlines]
    if not (have[0] == have[1] == set(range(n))):
        return False
    body = [r for r in rows if not r.get("_section") and any(isinstance(k, int) for k in r)]
    if len(body) < 2 or len(body) % 2:
        return False
    for a, b in zip(body[0::2], body[1::2]):
        ka = {k for k in a if isinstance(k, int)}
        kb = {k for k in b if isinstance(k, int)}
        if not (ka - kb):
            return False
    return True


def _wrapped_lines(page, lines) -> dict:
    """RUN T6 B6 (R7): {line id: id of the line that continues it} for text
    wrapped onto a second line of a left-aligned block: the second line is
    ONE word with no digit, at the same left edge and size, directly under
    (pitch <= 1.3 x size), and that word would not have fit on the first
    line within the block's widest line. TRIGGER: that shape. WRONG FIRE: a
    one-word address line (a city) under a line that fills the block."""
    out = {}
    lns = sorted(lines, key=lambda x: x["top"])
    for a, b in zip(lns, lns[1:]):
        size = float(a.get("size") or 0) or 10.0
        ws_b = G._words_of(page, b)
        if len(ws_b) != 1 or re.search(r"\d", ws_b[0]["text"])                 or abs(a["x0"] - b["x0"]) > 1.0 or abs(float(b.get("size") or size) - size) > 0.5                 or not 0 < b["baseline"] - a["baseline"] <= 1.3 * size:
            continue
        block = [x for x in lns if abs(x["x0"] - a["x0"]) <= 1.0]
        widest = max(x["x1"] for x in block)
        space = 0.28 * size
        if a["x1"] + space + (ws_b[0]["x1"] - ws_b[0]["x0"]) > widest + 0.5 and a["id"] not in out.values():
            out[a["id"]] = b["id"]
    return out


def _texts_at_marks(pieces) -> list:
    """RUN T21 P3 (I22): a text piece of a label/value region holding a lone
    pair mark (`<phone> | <mail>`, `<address> | <notice>`; the mark neither
    first nor last) is one fact per side: each side is a text of its own, the
    mark counted with the piece after it and never a cell. Where a side would
    stand on an edge no other line shares, `_stack_columns` puts it on a row
    under its line instead of minting a column. A piece cut into labels and
    values is handled by `_split_pairs`; table rows never come here."""
    out = []
    for ws, role in pieces:
        marks = [i for i, w in enumerate(ws)
                 if 0 < i < len(ws) - 1 and w["text"] in _PAIR_SEPARATORS]
        if role != "text" or not marks:
            out.append((ws, role))
            continue
        prev = 0
        for k in marks + [len(ws)]:
            if k > prev:
                if prev:
                    out.append(([ws[prev - 1]], "sep"))
                out.append((ws[prev:k], "text"))
            prev = k + 1
    return out


def _note_at_mark(ws, line_of) -> int | None:
    """RUN T21 P3 (I22): the index of a lone pair mark that cuts a table
    cell into two facts, or None. TRIGGER: the cell's words are on one
    printed line, exactly one is a pair mark (`|`, middle dot, bullet),
    neither first nor last, and the gap on its wider side is more than
    twice the line's typical word gap (the Phase 3 gap rule: a gap wider
    than the line's own is a new piece). WRONG FIRE: one fact whose words
    the page spaces unevenly around a mark; it is then two cells."""
    if len(ws) < 3 or len({line_of.get(w["id"]) for w in ws}) != 1:
        return None
    marks = [i for i, w in enumerate(ws) if w["text"] in _PAIR_SEPARATORS]
    if len(marks) != 1 or not 0 < marks[0] < len(ws) - 1:
        return None
    m = marks[0]
    gaps = [float(b["x0"]) - float(a["x1"]) for a, b in zip(ws, ws[1:])]
    rest = [g for i, g in enumerate(gaps) if i not in (m - 1, m)]
    size = float(ws[0].get("size") or 0) or 10.0
    typical = statistics.median(rest) if rest else 0.25 * size
    wide = max(gaps[m - 1], gaps[m])
    return m if wide > 2 * max(typical, 0.15 * size) else None


_RANGE_DASH = {"-", "–", "—", "to"}


def _split_date_ranges(chunks) -> list:
    """RUN T6 B4 (R3): a value that is a date range (`01/03/2031 - 31/03/2031`,
    `1 Mar 2031 – 31 Mar 2031`) is two cells, start and end; the dash is
    counted with the end, never a cell. TRIGGER: one dash word with a full
    date on each side and nothing else. WRONG FIRE: a single value that
    joins two dates with a dash and means one thing (it is then two cells)."""
    out = []
    for ws, role in chunks:
        if role in ("value", "text") and len(ws) >= 3:
            ks = [k for k, w in enumerate(ws) if w["text"] in _RANGE_DASH]
            if len(ks) == 1 and 0 < ks[0] < len(ws) - 1:
                a, b = ws[:ks[0]], ws[ks[0] + 1:]
                ta, tb = " ".join(w["text"] for w in a), " ".join(w["text"] for w in b)
                if G.has_date(ta) and G.has_date(tb) and _only_date(ta) and _only_date(tb):
                    out.append((a, "value"))
                    out.append(([ws[ks[0]]], "sep"))
                    out.append((b, "range_end"))
                    continue
        out.append((ws, role))
    return out


_MONTH_WORD = re.compile(r"[A-Za-z]{3,9}\.?,?")


def _only_date(t) -> bool:
    """A piece that is a date and nothing more (digits, separators, a month
    name)."""
    return all(re.fullmatch(r"[\d/.\-,]+", x) or _MONTH_WORD.fullmatch(x)
               for x in t.split()) and len(t.split()) <= 3


def _kv_rows(page, lines, by_word, gut, dropped=None):
    """A label/value region: each printed line one row, pairs side by side,
    the label exactly as printed WITH its colon, its value in the next
    cell. A segment that is page furniture on its own (`Page 2 of 5`
    printed beside a field) is left out and put in `dropped`."""
    rows = []
    wraps = _wrapped_lines(page, lines)
    for ln in lines:
        if ln["id"] in wraps.values():
            continue                      # joined to the line above (R7)
        segs = _signs_to_figures(G.segments(page, ln, gut), dropped)
        if ln["id"] in wraps and len(segs) == 1:
            nxt = next(x for x in lines if x["id"] == wraps[ln["id"]])
            segs = [segs[0] + G._words_of(page, nxt)]
        elif ln["id"] in wraps:
            wraps.pop(ln["id"])
        cells = []
        for seg in segs:
            if len(segs) > 1 and G.is_furniture(" ".join(w["text"] for w in seg)) and                     page.get("_counter_furniture", True):
                if dropped is not None:
                    dropped.append({"words": seg, "reason": "page furniture (a page number "
                                    "beside a field)"})
                continue
            got = _texts_at_marks(colon_prefix(split_pairs(seg, in_row=len(segs) >= 4), segs, seg,
                                               line_starts(page)))
            # RUN T21 P3: a side cut at a pair mark that is page furniture on
            # its own (`PAGE 2 OF 3 • <id>`) is left out as the rule above
            # leaves out a counter beside a field, with its mark
            if len(got) > 1 and page.get("_counter_furniture", True):
                keep = []
                for k, (ws_, role) in enumerate(got):
                    if role == "text" and G.is_furniture(" ".join(w["text"] for w in ws_)):
                        if dropped is not None:
                            dropped.append({"words": ws_, "reason": "page furniture (a page "
                                            "number beside a field)"})
                        mark = got[k + 1] if k + 1 < len(got) and got[k + 1][1] == "sep" else \
                            (keep[-1] if keep and keep[-1][1] == "sep" else None)
                        if mark is not None and dropped is not None:
                            dropped.append({"words": mark[0], "reason": "pair mark of a page "
                                            "number"})
                        if mark is not None and mark in keep:
                            keep.remove(mark)
                        elif mark is not None:
                            got[k + 1] = ([], "skip")
                        continue
                    if role != "skip":
                        keep.append((ws_, role))
                got = keep
            cells += got
        cells = _split_date_ranges(cells)
        # a separator mark between two pairs is counted with the label after it
        out, carry = [], []
        for ws_, role in cells:
            if role == "sep":
                carry += ws_
                continue
            if carry:
                ws_ = [dict(w, _sep_ids=[x["id"] for x in carry]) if j == 0 else w
                       for j, w in enumerate(ws_)]
                carry = []
            out.append((ws_, role))
        if out:
            rows.append((ln, out))
    # RUN T22 step 4: one rule for every page; the page-OCR exit is gone
    # (measured neutral on the 26 twins and the OCR-read DEV documents)
    if ONE_HEIGHT_RECORDS:
        rows = _one_height_records(rows, _one_height_edge_pairs(page))
    return _label_over_value_rows(_wrapped_labels(_sentences_whole(rows)))


ONE_HEIGHT_RECORDS = True    # run 82 rule, run 83 body guard; ON run 84 after a full DEV build + golden


def _one_height_pair(a, b):
    """(left x0, right x0) when two spans (top, bottom, x0, x1, size) are
    printed at one height beside each other in two type sizes, else None."""
    t0, b0, l0, r0, s0 = a
    t1, b1, l1, r1, s1 = b
    short = min(b0 - t0, b1 - t1)
    if short <= 0 or min(b0, b1) - max(t0, t1) < 0.6 * short:
        return None
    if not (r0 < l1 or r1 < l0):
        return None
    if abs(s0 - s1) < max(1.0, 0.1 * max(s0, s1)):
        return None
    return (l0, l1) if r0 < l1 else (l1, l0)


def _one_height_edge_pairs(page) -> list:
    """Every one-height pair of the PAGE's built lines (neighbours by top):
    the records of a page are often regions of their own, so whether an
    arrangement repeats is a property of the page, not of one region."""
    by_word = {w["id"]: w for w in page.get("words") or []}
    spans = []
    for ln in page.get("lines") or []:
        ws = [by_word[i] for i in ln.get("word_ids") or [] if i in by_word]
        if ws:
            ss = [w.get("size") or (w["bottom"] - w["top"]) for w in ws]
            spans.append((min(w["top"] for w in ws), max(w["bottom"] for w in ws),
                          min(w["x0"] for w in ws), max(w["x1"] for w in ws),
                          statistics.median(ss)))
    spans.sort()
    out = []
    for a, b in zip(spans, spans[1:]):
        e = _one_height_pair(a, b)
        if e:
            out.append(e)
    return out


def _one_height_records(rows, page_pairs=None) -> list:
    """RUN T21 P7B (I5, one-height rows): pieces a page prints at ONE HEIGHT
    in two type sizes, which the line builder made two lines (a name in large
    type at the left, `<label>: <id> | <label>: <id>` in small type at the
    right), are ONE row when the page REPEATS that arrangement record after
    record. CAUSE: each built line was a row of its own, so the large piece
    stood a row away from its line's other pieces.
    A PAIR is two neighbouring rows whose words overlap vertically by >= 60%
    of the shorter row's height, whose pieces do not overlap across (printed
    beside each other), set in type sizes >= 1 pt and 10% apart, neither
    holding running text. A pair is merged only when at least one OTHER pair
    of the page has the same EDGE PAIR (left row's first edge and right
    row's first edge, each within 4 pt): the arrangement is a record the
    page repeats. And the right row must start on no edge where a row
    outside those pairs starts (that edge would be a column of other
    content, run 58's letterhead `No:` over `Date:`).
    Runs 56-58 merged single pairs and moved a letterhead, a callout beside
    a range and a side panel's heading; none of those repeats."""
    def ws_of(pieces):
        return [w for p, _r in pieces for w in p]

    def size(pieces):
        ss = [w.get("size") or (w["bottom"] - w["top"]) for w in ws_of(pieces)]
        return statistics.median(ss) if ss else 0.0

    def span(pieces):
        ws = ws_of(pieces)
        return (min(w["top"] for w in ws), max(w["bottom"] for w in ws),
                min(w["x0"] for w in ws), max(w["x1"] for w in ws), size(pieces))

    def prose(pieces):
        for p, _r in pieces:
            t = " ".join(w["text"] for w in p)
            if _prose_cell(t) or _SENTENCE.search(t):
                return True
        return len(pieces) == 1 and pieces[0][1] == "text" and pieces[0][0] \
            and pieces[0][0][0]["text"][:1].islower()

    def edges(pieces):
        return [min(w["x0"] for w in p) for p, _r in pieces if p]

    pairs = []                         # (i, left index, right index, edge pair)
    for i in range(len(rows) - 1):
        a, b = rows[i][1], rows[i + 1][1]
        if not a or not b or not ws_of(a) or not ws_of(b) or prose(a) or prose(b):
            continue
        e = _one_height_pair(span(a), span(b))
        if e:
            li, ri = (i, i + 1) if span(a)[3] < span(b)[2] else (i + 1, i)
            pairs.append((i, li, ri, e))
    if not pairs:
        return rows
    known = page_pairs if page_pairs is not None else [p[3] for p in pairs]

    def same(e, f):
        return abs(e[0] - f[0]) <= 4.0 and abs(e[1] - f[1]) <= 4.0

    in_pair = {j for p in pairs for j in (p[1], p[2])}
    body = _record_bodies(rows, [p[2] for p in pairs], ws_of, edges, in_pair)
    outside = [s for j, (_l, ps) in enumerate(rows)
               if j not in in_pair and j not in body for s in edges(ps)]
    take = set()
    for i, li, ri, e in pairs:
        if sum(1 for f in known if same(e, f)) < 2:      # printed once: not a record
            continue
        if any(abs(s - x) <= 4.0 for x in edges(rows[ri][1]) for s in outside):
            continue
        if take & {i - 1, i + 1}:       # a row belongs to one pair only
            continue
        take.add(i)
    if not take:
        return rows
    out, skip = [], False
    for i, (ln, pieces) in enumerate(rows):
        if skip:
            skip = False
            continue
        if i in take:
            nxt = rows[i + 1][1]
            left_first = span(pieces)[3] < span(nxt)[2]
            out.append((ln, pieces + nxt if left_first else nxt + pieces))
            skip = True
            continue
        out.append((ln, pieces))
    return out


def _record_bodies(rows, right_rows, ws_of, edges, in_pair) -> set:
    """RUN T21 P7B (run 83): the rows that are a record's own BODY - lines
    printed straight under a pair's right row, starting on its edge, each at
    most 1.5 of its own height below the line above it (a legend's heading
    with its explanation lines under it). They are the record, not a column
    of other content, so the edge guard of `_one_height_records` ignores
    them. A row further down (a gap) or on another edge still counts."""
    def box(j):
        ws = ws_of(rows[j][1])
        return min(w["top"] for w in ws), max(w["bottom"] for w in ws)

    chains = []                         # (edge, bottom of the chain's last line)
    for j in right_rows:
        es = edges(rows[j][1])
        if es and ws_of(rows[j][1]):
            chains.append([es[0], box(j)[1]])
    body = set()
    for j in range(len(rows)):
        if j in in_pair or not ws_of(rows[j][1]) or not edges(rows[j][1]):
            continue
        top, bot = box(j)
        e = edges(rows[j][1])[0]
        for ch in chains:
            if abs(ch[0] - e) <= 4.0 and ch[1] - 0.5 * (bot - top) <= top <= ch[1] + 0.5 * (bot - top):
                body.add(j)
                ch[1] = bot
                break
    return body


def _sentences_whole(rows) -> list:
    """RUN T21 (P1): a sentence that opens with a word and a colon and wraps
    (`Note: send two copies of this` over `form to the office`) is ONE text.
    CAUSE: its first line was cut at the colon like a label and its value, so
    its next line stood under the label. TRIGGER: a line opens with a label
    ending in a colon and words without a figure an ordinary space after it;
    the next line (at most 1.4 sizes lower, same left edge and size) opens in
    lower case and runs on under those words. Lines that go on in lower case
    from the same edge follow. What else is printed on a line stays there."""
    rows = [(ln, list(pieces)) for ln, pieces in rows]
    for i, (ln, pieces) in enumerate(rows):
        if len(pieces) < 2 or pieces[0][1] != "label" or pieces[1][1] != "value":
            continue
        lab, val = pieces[0][0], pieces[1][0]
        size = float(lab[0].get("size") or 10)
        if len(val) < 2 or G.is_numeric(val[0]["text"]) or not 0 <= val[0]["x0"] - lab[-1]["x1"] <= 0.8 * size:
            continue
        whole, last, j = [], lab, i + 1
        while j < len(rows) and rows[j][1]:
            more = rows[j][1][0][0]
            drop = statistics.median(w["baseline"] for w in more) - statistics.median(w["baseline"] for w in last)
            if (not 0.5 * size < drop <= 1.4 * size or abs(more[0]["x0"] - lab[0]["x0"]) > 0.3 * size
                    or abs(float(more[0].get("size") or 10) - size) > 0.5 or not more[0]["text"][:1].islower()
                    or not whole and more[-1]["x1"] <= val[0]["x0"] + size):
                break
            whole += more
            last = more
            rows[j] = (rows[j][0], rows[j][1][1:])
            j += 1
        if whole:
            rows[i] = (ln, [(lab + val + whole, "text")] + pieces[2:])
    return [(ln, pieces) for ln, pieces in rows if pieces]


def _letters(ws) -> bool:
    return bool(ws) and all(_LABEL_WORD.fullmatch(w["text"].rstrip(":")) for w in ws) \
        and not any(w["text"].endswith(",") for w in ws) and _label_ok(ws)


def _wrapped_label_ok(a, b) -> bool:
    """Both parts of a wrapped label are label words (`_label_ok`: never a
    lone 3-letter code like `XFR`), and the whole label is words with small
    letters (`Previous Closing Balance`), at least two of them."""
    whole = list(a) + list(b)
    return _letters(a) and _letters(b) and len(whole) >= 2 \
        and any(ch.islower() for w in whole for ch in w["text"])


def _wrapped_labels(rows) -> list:
    """RUN T7 (R5): a label wrapped over two printed lines is ONE label, and
    its value goes with it. Two shapes, by geometry:
      a) `Previous Closing   05/30/2031` over `Balance` - the second line is only
         words (1-3, letters) starting at the label's left edge;
      b) `Previous Closing` over `Balance   05/30/2031` - the first line is only
         the label's words, the second line starts at the same left edge
         with words and then the value.
    Both lines at most 1.4 line heights apart, the label part on each line
    letters only, at most 4 words in all, no colon before the last word.
    WRONG FIRE: two one-line labels printed tight under each other with
    one value between them."""
    out, i = [], 0
    while i < len(rows):
        ln, pieces = rows[i]
        if i + 1 < len(rows):
            nln, npieces = rows[i + 1]
            size = float(ln.get("size") or 10)
            close = 0 < nln["baseline"] - ln["baseline"] <= 1.4 * size
            # a) label + value, then the rest of the label alone
            if close and len(pieces) == 2 and pieces[0][1] in ("text", "label") \
                    and pieces[1][1] in ("value", "text") and len(npieces) == 1 \
                    and npieces[0][1] in ("text", "label") \
                    and _wrapped_label_ok(pieces[0][0], npieces[0][0]) \
                    and len(npieces[0][0]) <= 3 \
                    and len(pieces[0][0]) + len(npieces[0][0]) <= 4 \
                    and not pieces[0][0][-1]["text"].endswith(":") \
                    and abs(npieces[0][0][0]["x0"] - pieces[0][0][0]["x0"]) <= 3.0 \
                    and any(ch.isdigit() for w in pieces[1][0] for ch in w["text"]) \
                    and not _fits_before(pieces[0][0], npieces[0][0], pieces[1][0][0]["x0"]):
                out.append((ln, [(pieces[0][0] + npieces[0][0], "label"), (pieces[1][0], "value")]))
                i += 2
                continue
            # b) the label's first words alone, then its last words and the value
            if close and len(pieces) == 1 and pieces[0][1] in ("text", "label") \
                    and len(pieces[0][0]) <= 3 \
                    and not pieces[0][0][-1]["text"].endswith(":") \
                    and len(npieces) == 2 and npieces[0][1] in ("text", "label") \
                    and _wrapped_label_ok(pieces[0][0], npieces[0][0]) \
                    and len(pieces[0][0]) + len(npieces[0][0]) <= 4 \
                    and abs(npieces[0][0][0]["x0"] - pieces[0][0][0]["x0"]) <= 3.0 \
                    and any(ch.isdigit() for w in npieces[1][0] for ch in w["text"]) \
                    and not _fits_before(pieces[0][0], npieces[0][0], npieces[1][0][0]["x0"]):
                out.append((nln, [(pieces[0][0] + npieces[0][0], "label"), (npieces[1][0], "value")]))
                i += 2
                continue
        out.append((ln, pieces))
        i += 1
    return out


def _fits_before(first, rest, value_x0) -> bool:
    """Would `rest` have fitted on the first line, after `first`, before the
    value printed at `value_x0` (a word space either side)? A label WRAPS
    only when it would not (`Rent` over `Other Receipts`, with the
    value far to the right, is two rows, never one wrapped label)."""
    size = float(first[-1].get("size") or 10)
    space = 0.3 * size
    need = sum(w["x1"] - w["x0"] for w in rest) + space * len(rest)
    return first[-1]["x1"] + need + space <= value_x0


def _value_piece(ws, role) -> bool:
    if role in ("value", "range_end"):
        return True
    t = " ".join(w["text"] for w in ws)
    return role == "text" and bool(_VALUE_FIGURE.fullmatch(t.replace("–", "-"))
                                   or (G.has_date(t) and _only_date(t)))


def _label_over_value_rows(rows) -> list:
    """RUN T7 (owner, R4 amended): ONE label printed on a line of its own
    with its value(s) printed directly under it is ONE row - the label, then
    the value cells to its right (`Billing cycle | 03/01/2031 |
    03/31/2031`). TRIGGER, by geometry and count only: the label line holds
    exactly one piece, with no digit; the next line, at most 1.6 line
    heights lower, holds only value pieces (a figure, a date, a date range)
    that lie under the label (overlapping it, or sharing its left or right
    edge). A STRIP - two or more labels on one line over their values
    (`Opening  Paid in  Paid out ...`) - has more than one piece on the
    label line and keeps label row over value row. A label ending in a
    colon (`Agent:`) takes ANY one piece under it (`Elm Street Office`); without
    a colon the piece must be value-shaped. WRONG FIRE: a one-word heading
    over a lone figure that is not its value."""
    out, i = [], 0
    while i < len(rows):
        ln, pieces = rows[i]
        if i + 1 < len(rows) and len(pieces) == 1 and pieces[0][1] in ("text", "label"):
            lab_ws = pieces[0][0]
            nln, npieces = rows[i + 1]
            size = float(ln.get("size") or 10)
            lx0, lx1 = lab_ws[0]["x0"], lab_ws[-1]["x1"]
            vals = [p for p in npieces if p[1] != "sep"]
            vx0 = min(p[0][0]["x0"] for p in npieces) if npieces else 0
            vx1 = max(p[0][-1]["x1"] for p in npieces) if npieces else 0
            colon = lab_ws[-1]["text"].endswith(":")
            if (not any(ch.isdigit() for w in lab_ws for ch in w["text"])
                    and vals and (all(_value_piece(ws, r) for ws, r in vals) or (
                        colon and len(vals) == 1 and vals[0][1] == "text"
                        and not any(w["text"].endswith(":") for w in vals[0][0])))
                    and 0 < nln["baseline"] - ln["baseline"] <= 1.6 * size
                    and (min(lx1, vx1) > max(lx0, vx0) or abs(lx0 - vx0) <= 3.0
                         or abs(lx1 - vx1) <= 3.0)):
                # the pieces under the label are ITS value: a value-role piece
                # follows its label in the next column (_stack_columns)
                vals_ = [(ws, "value" if r == "text" else r) for ws, r in npieces]
                out.append((ln, [(lab_ws, "label")] + vals_))
                i += 2
                continue
        out.append((ln, pieces))
        i += 1
    return out


def place_region(region, page, row0, order, body, gut, prev_tables):
    """[cells] for one region starting at sheet row `row0`, column A, and
    the number of rows it used."""
    by_line = {ln["id"]: ln for ln in page["lines"]}
    by_word = {w["id"]: w for w in page["words"]}
    lines = [by_line[i] for i in region.get("line_ids") or [] if i in by_line]
    cells = []
    kind = region.get("kind")
    if kind == "title":
        # T5 item 1: title lines printed at different font sizes are
        # separate titles (a document name over a report name), one cell
        # each - never one cell gluing them; a title wrapped over lines of
        # ONE size stays one cell
        runs = []
        for ln in sorted(lines, key=lambda x: x.get("top", 0)):
            sz = float(ln.get("size") or body)
            if runs and abs(runs[-1][0] - sz) <= FURNITURE_SIZE_TOL:
                runs[-1][1].append(ln)
            else:
                runs.append([sz, [ln]])
        for k, (_sz, lns) in enumerate(runs):
            ws = [by_word[i] for ln in lns for i in ln["word_ids"] if i in by_word]
            cells.append(_cell(row0 + k, 0, ws, body, order, bold=True))
        return cells, max(1, len(runs))
    if kind == "kv":
        r = row0
        open_vals = []          # [(x0, words list, label)] values the next line may continue
        prev_ln = None
        dropped = region.setdefault("_dropped", [])
        for ln, segcells in _kv_rows(page, lines, by_word, gut, dropped):
            # rule 5: a label-free piece directly under a value, starting at
            # that value's left edge, is the value wrapped onto the next line
            size = ln.get("size") or body
            near = prev_ln is not None and ln["baseline"] - prev_ln["baseline"] <= 1.6 * size                 and not any(role == "label" for _ws, role in segcells)
            rest, cont = [], []
            # T5 item 3: a piece printed apart from its label continues onto
            # this line only when nothing is printed under the label itself
            # (a label with text under it heads a column of its own values)
            starts = [ws[0]["x0"] for ws, _role in segcells]
            open_vals = [ov for ov in open_vals if len(ov) < 4 or not any(
                abs(x - ov[3]) <= 3.0 for x in starts)]
            hits = [next((ov for ov in open_vals if near
                          and abs(ws[0]["x0"] - ov[0]) <= 3.0), None) for ws, _role in segcells]
            if not all(h is not None for h in hits):
                # ... and only when the whole line is wrapped pieces: a line
                # that also starts new pieces is a row of its own
                hits = [h if h is None or len(h) < 4 else None for h in hits]
            for (ws, role), hit in zip(segcells, hits):
                if hit is not None:
                    hit[1].extend(ws)
                    cont.append(hit)
                else:
                    rest.append((ws, role))
            prev_ln = ln
            if not rest:
                open_vals = cont
                continue
            new_open = list(cont)
            for col, (ws, role) in enumerate(rest):
                lab = " ".join(w["text"] for w in rest[col - 1][0]) if col and role == "value" \
                    else None
                vws = list(ws)
                cells.append({"_ws": vws, "_r": r, "_col": col, "_label": lab, "_role": role})
                if role == "value":
                    new_open.append((ws[0]["x0"], vws, lab))
                elif role == "text" and col and rest[col - 1][1] == "label":
                    # T5 item 3: a piece printed apart from the label before it
                    # (a gutter between them) may wrap onto the next line too
                    new_open.append((ws[0]["x0"], vws, None, rest[col - 1][0][0]["x0"]))
            open_vals = new_open
            r += 1
        r += _stack_columns(cells, gut)
        built = []
        for c in cells:
            cell = _cell(c["_r"], c["_col"], c["_ws"], body, order, label=c["_label"],
                         role="value" if c["_role"] == "range_end" else c["_role"])
            extra = [i for w in c["_ws"] for i in w.get("_sep_ids") or []]
            if extra:
                cell["counted_ids"] = cell["word_ids"] + extra
            if c.get("_align"):
                cell["align"] = c["_align"]
            built.append(cell)
        return built, r - row0
    if kind == "table":
        return _place_table(region, page, lines, row0, order, body, prev_tables)
    if kind == "form":
        return _place_form(region, page, row0, order, body)
    return [], 0


# two printed edges this close (pt) are one edge: text placed on one x by a
# layout program lands within a fraction of a point (glyph side bearings)
_EDGE_TOL = 1.5


def _centred_lines(by_row) -> bool:
    """RUN T21 P3 (I22): a block of two or more lines each CENTRED on one
    axis (a letterhead: name, address, `As of ... | Doc No: ...`) has no
    stacks - its left edges fall where each line's length puts them, so
    clustering them makes a column of every line and pushes the pieces of a
    line (`<address> | EIN: <id>`) into columns nothing else uses. Each line
    keeps its order-on-the-line placement. TRIGGER: every line's middle within
    max(3, 0.3 x type size) of the block's median middle. Lines that also
    share both edges (one justified width) are included: their pieces' x is
    set by each line's own words, not by a column (`... (Projected) | Doc No:`
    over `... 10019 | EIN:`). WRONG FIRE: a block of label/value lines of one
    width whose right-hand pieces are not level - each line is then read in
    its own order, as a lone line is.
    NARROWED (run 52): a block of centred lines is a letterhead only when one
    of its lines holds three or more pieces, one of them a `Label:`
    (`<address> | EIN: <id>`, `Prepared by: | <name> | <note>`). Centred lines of one piece each (a receipt's
    closing notes) or of label and figure (a narrow receipt's totals) keep
    their stacks: freed of them, the notes fell into one column and were
    read as a paragraph, and the totals' figures moved column."""
    if len(by_row) < 2:
        return False

    def text(c):
        return " ".join(w["text"] for w in c["_ws"]).strip()
    if not any(len(row) >= 3 and any(text(c).endswith(":") for c in row)
               for row in by_row.values()):
        return False
    mids, sizes = [], []
    for row in by_row.values():
        ws = [w for c in row for w in c["_ws"]]
        mids.append((min(w["x0"] for w in ws) + max(w["x1"] for w in ws)) / 2.0)
        sizes += [float(w.get("size") or 0) for w in ws if w.get("size")]
    tol = max(3.0, 0.3 * (statistics.median(sizes) if sizes else 10.0))
    mid = statistics.median(mids)
    return all(abs(m - mid) <= tol for m in mids)


def _stack_columns(cells, gut) -> int:
    """`_stack_once`, after a LADDER step (RUN T21 P3, I22): a label cut from
    its line at a printed pair mark (`<mail> | EIN: <id>`) whose left edge no
    other line of the region shares is not a column the page supports (N
    counts edges at least two lines share). Rather than mint a column that
    pushes every value of the region one column right, the label and what
    is chained to it (its value) go on a row of their own right under the
    line, under the piece it was cut from (`<mail>` over `EIN: | <id>`; run
    55: not the line's first piece, and the rest of the line stays). Pieces
    cut from one line share the row made under it. Nothing is dropped or joined.
    Returns the number of rows added (the caller's row count grows by it)."""
    added = 0
    while True:
        lift = _stack_once(cells, gut)
        if not lift:
            return added
        made = {}               # line row -> the row this pass put under it
        for c in sorted(lift, key=lambda c: (-c["_r"], -c["_col"])):
            r = c["_r"]
            row = sorted((d for d in cells if d["_r"] == r), key=lambda d: d["_col"])
            i = next(j for j, d in enumerate(row) if d is c)
            # RUN T21 run 55: the piece goes under the piece it was cut from
            # (the one before it on the line), with only what is chained to
            # it (a label's value, a range's end); the rest of the line stays.
            # Under the line's first piece, a cut text of a right-hand panel
            # (`<phone> | <mail>` of a second party) landed in another
            # party's column.
            h = i - 1
            # a value chained to its label (or a range's end) stands in no
            # column of its own: the piece is the chain's head
            while h > 0 and ((row[h]["_role"] == "value" and row[h - 1]["_role"] == "label")
                             or row[h]["_role"] == "range_end"):
                h -= 1
            head = row[h]
            moved = [c]
            for d in row[i + 1:]:
                if (moved[-1]["_role"] == "label" and d["_role"] == "value") \
                        or d["_role"] == "range_end":
                    moved.append(d)
                else:
                    break
            cols = [head["_col"] + j for j in range(len(moved))]
            under = made.get(r)
            if under is None or any(d["_r"] == under and d["_col"] in cols for d in cells):
                for d in cells:
                    if d["_r"] > r:
                        d["_r"] += 1
                for k in list(made):
                    if made[k] > r:
                        made[k] += 1
                under = made[r] = r + 1
                added += 1
            for d, col in zip(moved, cols):
                d["_r"], d["_col"] = under, col
            c["_stacked"] = head


def _stack_once(cells, gut):
    """Side-by-side blocks keep their own columns: a label/value region's
    cells are put in columns by the STACK their left edge belongs to (left
    edges clustered over the whole region), not by their order on the line -
    so a line printing only the right-hand block's text stays in that block's
    columns instead of sliding into column A. A label's value goes in the
    column after it. When two cells of one line would share a column, the
    region keeps the order-on-the-line placement (nothing is overwritten)."""
    if not cells:
        return
    follows = set()
    by_row = {}
    for c in cells:
        by_row.setdefault(c["_r"], []).append(c)
    for row in by_row.values():
        row.sort(key=lambda c: c["_col"])
        for a, b in zip(row, row[1:]):
            if (a["_role"] == "label" and b["_role"] == "value") or b["_role"] == "range_end":
                follows.add(id(b))
    if _centred_lines(by_row):
        return

    # RUN T8 (stage 3b): a figure is anchored by its RIGHT edge (amounts
    # printed right-aligned line up on the right: `$200.00` under
    # `$6,183.00` is one column), any other piece by its left edge
    def default_anchor(c):
        t = " ".join(w["text"] for w in c["_ws"])
        last = c["_ws"][-1]["text"].replace("−", "-")
        if (G.is_amount(last) or re.fullmatch(r"[(+\-]?[$€£¥₹]?\d[\d,.]*\)?-?%?", last))                 and not re.search(r"[A-Za-z]{2}", t):
            return ("R", c["_ws"][-1]["x1"])
        return ("L", c["_ws"][0]["x0"])

    # RUN T14 (V2): the EDGE a cell shares with cells on other lines decides
    # its anchor before its kind does. A value column printed right-aligned
    # (`7730-1182-04` / `$142.37` / `03/20/2026` ending on one x) is one
    # column although its left edges differ; a figure printed in a
    # left-aligned value column (`$142.37` under `7730-1182-04`, both
    # starting on one x) belongs with it. A cell's right edge is that of its
    # whole chain (a date range's end, a label's value). No shared edge, or
    # as many shared one way as the other: the kind decides, as before.
    tail = {}
    for row in by_row.values():
        head = None
        for c in row:
            if id(c) in follows and head is not None:
                tail[id(head)] = c["_ws"][-1]["x1"]
            else:
                head = c
    def free(c):
        # a piece put on a row of its own by the ladder step stands in the
        # column of its line's first piece, not in a stack of its own
        return id(c) not in follows and not c.get("_stacked")
    heads = [c for c in cells if free(c)]
    edges = {id(c): (c["_ws"][0]["x0"], tail.get(id(c), c["_ws"][-1]["x1"])) for c in heads}
    chosen = {}
    for c in heads:
        x0, x1 = edges[id(c)]
        others = [d for d in heads if d["_r"] != c["_r"]]
        n_l = sum(1 for d in others if abs(edges[id(d)][0] - x0) <= _EDGE_TOL)
        n_r = sum(1 for d in others if abs(edges[id(d)][1] - x1) <= _EDGE_TOL)
        if n_r > n_l:
            chosen[id(c)] = ("R", x1)
        elif n_l > n_r:
            chosen[id(c)] = ("L", x0)

    def anchor(c):
        return chosen.get(id(c)) or default_anchor(c)
    clusters = []
    for cls in ("L", "R"):
        xs = sorted({anchor(c)[1] for c in cells if free(c)
                     and anchor(c)[0] == cls})
        mine = []
        for x in xs:
            if mine and x - mine[-1][-1] <= gut:
                mine[-1].append(x)
            else:
                mine.append([x])
        clusters += [(cls, cl) for cl in mine]
    if len(clusters) < 2:
        return

    def left_of(cl):
        return min(c["_ws"][0]["x0"] for c in cells if free(c)
                   and anchor(c)[0] == cl[0] and cl[1][0] <= anchor(c)[1] <= cl[1][-1])
    clusters.sort(key=left_of)

    # RUN T15 (L3): a stack made only of lines printed ALONE (a block's
    # heading over its numbered lines) and starting at the region's left
    # margin is not a column: its cells go in the region's first column
    # and run on to the right, so a heading at x 63 over box numbers
    # right-aligned at 74 does not add a column before them
    def members(cl):
        return [c for c in cells if free(c) and anchor(c)[0] == cl[0]
                and cl[1][0] <= anchor(c)[1] <= cl[1][-1]]
    margin = left_of(clusters[0])
    lone = [cl for cl in clusters
            if all(len(by_row[c["_r"]]) == 1 for c in members(cl))
            and left_of(cl) <= margin + gut]
    if lone and len(lone) < len(clusters):
        lone_ids = {id(c) for cl in lone for c in members(cl)}
        clusters = [cl for cl in clusters if cl not in lone]
    else:
        lone_ids = set()
    # the ladder step of `_stack_columns`: a stack of ONE piece, a label cut
    # from its line at a pair mark, not first on its line
    def pair_line_cut(c):
        # fix/ci-red (T6 R2, the one-row rule): a LABEL cut where the piece
        # before it is a label's value separates two label/value pairs on one
        # printed line (`Cuenta 55019387 · Oficina 0049-1500`) - a line of
        # pairs, one pair per two cells, ONE row. The ladder is for a label
        # cut from a text (`<mail> | EIN: <id>`), not for splitting a line of
        # pairs over two rows.
        row = by_row[c["_r"]]
        i = next(j for j, d in enumerate(row) if d is c)
        return (c["_role"] == "label" and i >= 2 and row[i - 1]["_role"] == "value"
                and row[i - 2]["_role"] == "label")
    lift = []
    for cl in clusters:
        ms = members(cl)
        if len(ms) == 1:
            c = ms[0]
            if (c["_role"] in ("label", "text") and c["_ws"][0].get("_sep_ids")
                    and by_row[c["_r"]][0] is not c and not pair_line_cut(c)):
                lift.append(c)
    if lift:
        return lift

    def k_of(c):
        if c.get("_stacked") is not None:
            return k_of(c["_stacked"])
        if id(c) in lone_ids:
            return 0
        a = anchor(c)
        return next(i for i, cl in enumerate(clusters)
                    if cl[0] == a[0] and cl[1][0] <= a[1] <= cl[1][-1])
    width = [1] * len(clusters)
    for row in by_row.values():
        head, chain = None, 0
        for c in row:
            if id(c) in follows and head is not None:
                chain += 1
                k = k_of(head)
                width[k] = max(width[k], 1 + chain)
            else:
                head, chain = c, 0
    start = [sum(width[:i]) for i in range(len(clusters))]
    new = {}
    for row in by_row.values():
        used = set()
        prev = None
        for c in row:
            if id(c) in follows and prev is not None:
                col = new[id(prev)] + 1
            else:
                col = start[k_of(c)]
            if col in used or (used and col < max(used)):
                # a collision, or (RUN T21) a piece printed right of another
                # going left of it (`10.655 GAL` read `GAL | 10.655`): keep
                # line order
                return
            used.add(col)
            new[id(c)] = col
            prev = c
    for c in cells:
        c["_col"] = new[id(c)]
        # the shared edge is how the value was printed: a figure in a column
        # printed left is written left (Excel right-aligns a number it is not
        # told about, against the next column's text: `$142.37PO Box`), a
        # text in a column printed right is written right
        a = chosen.get(id(c))
        if a and id(c) not in tail and a[0] != default_anchor(c)[0]:
            c["_align"] = "left" if a[0] == "L" else "right"


def _place_form(region, page, row0, order, body):
    """A form's fields, boxes sharing a top side by side: the box's label
    (as printed, pieces joined) then its value (the widget's text, a
    currency sign printed in the box in front of it)."""
    import form_boxes as FB
    by_word = {w["id"]: w for w in page["words"]}
    cells = []
    r = row0
    dropped = region.setdefault("_dropped", [])
    for f in region.get("fields") or []:
        ws = [by_word[i] for i in f.get("dropped_ids") or [] if i in by_word]
        if ws:
            dropped.append({"words": ws, "reason": "a currency sign printed in a box "
                            "with no value"})
    rows = FB.field_rows(page, [g for f in region.get("fields") or []
                                if f.get("label_ids") or f.get("value_ids")
                                for g in _side_by_side_labels(f, by_word)])
    plans = []
    for row in rows:
        prow = []
        for f in row:
            labs = [by_word[i] for i in f["label_ids"] if i in by_word]
            vals = [by_word[i] for i in f["value_ids"] if i in by_word]
            # RUN T11 R3: a box holding only printed text in lines of
            # different print (a form's id stack: `OMB No. 1545-0116`,
            # `Form 1099-NEC` large and bold, `(Rev. April 2025)`) is that
            # many texts, one cell each, never one glued label
            parts = _label_style_parts(labs) if labs and not vals and not f.get("one_label")                 else [labs] if labs else []
            # RUN T11 R2: `E 4107.00`, `1600.00 14H` / `52.00 14X`: each code
            # and each amount its own cell, in printed order
            pieces = _code_amount_pieces(vals) if vals else None
            width = max(1, len(parts)) + (len(pieces) if pieces else 1)
            x0 = (f.get("box") or [min([w["x0"] for w in labs + vals] or [0])])[0]
            prow.append((f, labs, vals, parts, pieces, width, float(x0)))
        plans.append(prow)
    starts = _form_field_columns(plans)
    moves = {}
    if STACK_PART_ROWS and starts is not None:
        plans, starts, moves = _stack_part_rows(page, rows, plans, starts)
    r = row0
    for ri, prow in enumerate(plans):
        col = 0
        for fi, (f, labs, vals, parts, pieces, width, _x0) in enumerate(prow):
            if starts is not None:
                col = starts[(ri, fi)]
            c0 = col
            at = moves.get((ri, fi))
            for k, part in enumerate(parts):
                if at:
                    j, off = at[k]
                    cells.append(_cell(row0 + j, c0 + off, part, body, order,
                                       text=_label_text(f, part), role="label"))
                    continue
                cells.append(_cell(r, c0 + k, part, body, order, text=_label_text(f, part),
                                   role="label"))
            if at:
                col = c0 + width
                continue
            col = c0 + max(1, len(parts))
            lab = _label_text(f, labs) if labs else None
            if pieces:
                for k, piece in enumerate(pieces):
                    cells.append(_cell(r, col + k, piece, body, order, label=lab,
                                       text=piece[0]["text"], role="value"))
            elif vals:
                text = "".join(w["text"] for w in vals if w["text"] in FB._CURRENCY) +                     " ".join(w["text"] for w in vals if w["text"] not in FB._CURRENCY)
                text = _join_wrapped_figure(text)
                cells.append(_cell(r, col, vals, body, order, label=lab, text=text,
                                   role="value"))
            col = c0 + width
        r += 1
    if starts is not None:
        for c in cells:
            c["_fcol"] = True            # its column is its box's: _page_grid leaves it
    return cells, r - row0


#: RUN T21 7B (run 87): a form box holding only printed text in lines of
#: different print (`_label_style_parts`: `OMB No. <id>` / `Form <id>` /
#: `(Rev. <date>)`) and TALLER than its row puts each of its texts on the
#: form row it is printed level with, one under another in the box's column,
#: instead of side by side on the box's first row (where a text printed level
#: with the NEXT row of boxes stood a row above that row's label)
STACK_PART_ROWS = True     # run 88: ON after the full DEV build of this version

#: RUN T21 7B (run 106): in `_stack_part_rows`, a part level (word by word)
#: with words of its span-best row AND of a later row whose box top is above
#: the part's middle goes to that later row (a tall neighbouring box's whole
#: span no longer outbids the row the part is printed in)
STACK_LEVEL_BY_TOP = True  # run 107: ON after the full DEV build (one sheet changes)


def _row_word_level(prow, k, own, pt, pb):
    """True when a word of another field of form row k stands level with the
    band pt..pb: at least 80% of the word's own height inside it"""
    for g, t in enumerate(prow):
        if (k, g) == own:
            continue
        for w in list(t[1]) + list(t[2]):
            wt = float(w.get("top", w["baseline"]))
            wb = float(w.get("bottom", w["baseline"]))
            h = wb - wt
            if h > 0 and min(pb, wb) - max(pt, wt) >= 0.8 * h:
                return True
    return False


def _stack_part_rows(page, rows, plans, starts):
    """(plans, starts, moves): moves[(ri, fi)] = [(row index, column offset)
    per part] for every stacked box whose texts reach later form rows.
    TRIGGER: a field of >= 2 print parts and no value, with a box; a part
    goes to the form row (from the box's own, its top above the box's
    bottom) whose OWN printed words (labels and values of its other fields)
    overlap the part's height the most; a part overlapping no row's words
    stays on the row of the part before it (a form row that writes no cell
    is never chosen).
    Parts landing on one row stay side by side there. Refused (as before)
    when the box's first part does not stay on its own row, when no part
    moves, when the columns cannot be laid out, or when a moved part would
    land on a column another field of that row uses.
    WRONG FIRE: a box whose texts are printed level with rows of boxes it
    does not reach - excluded by the box-bottom test; a box number with a
    small word BESIDE it (`12b` + `Code`, two print parts side by side) -
    excluded: every part must be printed under the one before it; a box
    number over a word printed SIDEWAYS (`12b` over an upright `Code`) -
    excluded: every part must be wider than it is tall."""
    tops = [min(f["box"][1] for f in row) for row in rows]

    def span(ws):
        return (min(float(w.get("top", w["baseline"])) for w in ws),
                max(float(w.get("bottom", w["baseline"])) for w in ws))
    # the printed height of every field's own words, per form row
    ink = [[(g, span(t[1] + t[2])) for g, t in enumerate(prow) if t[1] or t[2]]
           for prow in plans]
    if len(tops) != len(plans):
        return plans, starts, {}
    moves = {}
    for ri, prow in enumerate(plans):
        for fi, (f, labs, vals, parts, pieces, width, _x0) in enumerate(prow):
            if vals or len(parts) < 2 or not f.get("box") or f.get("one_label"):
                continue
            # a STACK: every part printed under the one before it (their x
            # spans overlap); `12b` beside its small `Code` is no stack
            spans = [(min(w["x0"] for w in p), max(w["x1"] for w in p)) for p in parts]
            if any(b[0] >= a[1] or a[0] >= b[1] for a, b in zip(spans, spans[1:])):
                continue
            # and every part a printed LINE: wider than it is tall (a word
            # printed sideways, `Co` over `de` in 3.5 pt, is no line of it)
            if any(s[1] - s[0] < max(float(w.get("bottom", w["baseline"])) for w in p)
                   - min(float(w.get("top", w["baseline"])) for w in p)
                   for s, p in zip(spans, parts)):
                continue
            bottom = f["box"][3]
            at, last = [], ri
            for part in parts:
                pt, pb = span(part)
                best, j = 0.0, last
                level = []
                for k in range(last, len(tops)):
                    if tops[k] >= bottom:
                        break
                    ov = max([min(pb, b) - max(pt, t) for g, (t, b) in ink[k]
                              if (k, g) != (ri, fi)] or [0.0])
                    if ov > best:
                        best, j = ov, k
                    if STACK_LEVEL_BY_TOP and _row_word_level(plans[k], k, (ri, fi), pt, pb):
                        level.append(k)
                if STACK_LEVEL_BY_TOP and j in level:
                    # a tall box of another field (a name over three lines)
                    # covers the part wholly and wins by span; when a later
                    # row also prints a word level with the part and the
                    # part's middle is inside that row's band (below its
                    # box top; a large glyph may rise above the top), the
                    # part is printed on THAT row
                    later = [k for k in level if k > j and tops[k] <= (pt + pb) / 2]
                    if later:
                        j = later[-1]
                at.append(j)
                last = j
            if at[0] != ri or at[-1] == ri:
                continue
            offs, seen = [], {}
            for j in at:
                offs.append((j, seen.get(j, 0)))
                seen[j] = seen.get(j, 0) + 1
            moves[(ri, fi)] = (offs, max(seen.values()))
    while moves:
        new = [[(t[:5] + (moves[(ri, fi)][1] + 1,) + t[6:]) if (ri, fi) in moves else t
                 for fi, t in enumerate(prow)] for ri, prow in enumerate(plans)]
        st = _form_field_columns(new)
        if st is None:
            return plans, starts, {}
        bad = None
        for (ri, fi), (offs, _n) in moves.items():
            c0 = st[(ri, fi)]
            for j, off in offs:
                if j == ri:
                    continue
                for g, t in enumerate(new[j]):
                    if st[(j, g)] <= c0 + off < st[(j, g)] + t[5]:
                        bad = (ri, fi)
        if bad is None:
            return new, st, {k: v[0] for k, v in moves.items()}
        del moves[bad]
    return plans, starts, {}


#: box left edges this close (points) are one column of a form
FORM_EDGE_TOL = 4.0


def _form_field_columns(plans):
    """RUN T11 R2: the first sheet column of every field of a form, from the
    LEFT EDGE of its box: edges clustered over the whole form, each cluster
    as wide as its widest field (a value cut into code and amount cells
    widens its column for every row, not only its own), so a form printed
    several times side by side keeps each copy in the same columns on every
    row. Fields of one row that share a left edge (a box printed inside
    another: an entry's number over its upright `Code`) are one field as wide
    as all of them (RUN T21: before, one such box put the whole form's
    columns out). None (fields placed one after another, as before) when a
    row's fields are not in the order of their edges."""
    xs = sorted({round(x0, 1) for prow in plans for *_r, x0 in prow})
    if not xs:
        return None
    clusters = [[xs[0]]]
    for x in xs[1:]:
        if x - clusters[-1][-1] <= FORM_EDGE_TOL:
            clusters[-1].append(x)
        else:
            clusters.append([x])

    def k_of(x0):
        return next(i for i, cl in enumerate(clusters)
                    if cl[0] - 1e-6 <= round(x0, 1) <= cl[-1] + 1e-6)
    # each cluster starts right after the end of the field printed before it
    # on any row (a longest path over the clusters, left to right): one
    # cluster, one column, and no wider than the rows need
    for prow in plans:
        ks = [k_of(x0) for *_r, _w, x0 in prow]
        if ks != sorted(ks):
            return None
    start = [0] * len(clusters)
    for k in range(len(clusters)):
        after = False
        for prow in plans:
            prev = None
            for *_r, width, x0 in prow:
                kk = k_of(x0)
                if prev is not None and prev[0] == kk:
                    prev = (kk, prev[1] + width)      # one edge, one field
                    continue
                if kk == k and prev is not None:
                    start[k] = max(start[k], start[prev[0]] + prev[1])
                    after = True
                prev = (kk, width)
        # RUN T14 R2: a field printed right of the form's boxes but first on
        # every row it is on (text printed beside the form) starts where the
        # nearest edge left of it starts, never in the first column
        if k and not after:
            start[k] = start[k - 1]
        # and text printed beside the form keeps its printed left-to-right
        # order with the form's columns left of it
        if k and all(_r[0].get("beside") for prow in plans for *_r, _w, x0 in prow
                     if k_of(x0) == k):
            start[k] = max(start[k], start[k - 1])
    out = {}
    for ri, prow in enumerate(plans):
        last, at = -1, None
        for fi, (*_r, width, x0) in enumerate(prow):
            c = last + 1 if at == k_of(x0) else start[k_of(x0)]
            at = k_of(x0)
            if c <= last:
                return None                   # out of printed order: as before
            out[(ri, fi)] = c
            last = c + width - 1
    return out


def _code_amount_pieces(vals):
    """RUN T11 R2: a box's value printed as CODE + AMOUNT pairs - each value
    line exactly one figure and one short box code (`E` + `4107.00`,
    `1600.00` + `14H`) - as one word per cell in printed order; None when any
    value line is something else (an address, a name, a lone figure stays
    one cell)."""
    import as_printed as AP
    import form_boxes as FB
    ws = sorted(vals, key=lambda w: (w["baseline"], w["x0"]))
    lines = []
    for w in ws:
        if lines and abs(w["baseline"] - lines[-1][-1]["baseline"]) <= 0.4 * (w.get("size") or 8):
            lines[-1].append(w)
        else:
            lines.append([w])
    out = []
    for ln in lines:
        ln = sorted(ln, key=lambda w: w["x0"])
        figs = [w for w in ln if AP.is_figure(str(w["text"]))]
        codes = [w for w in ln if w not in figs and FB._short_code(w["text"])]
        if len(ln) != 2 or len(figs) != 1 or len(codes) != 1:
            return None
        out += [[w] for w in ln]
    return out or None


#: two stacked lines of one box are different texts when their print size
#: differs by at least this SHARE of the smaller size, or one is bold and the
#: other not. RUN T14 (AUD): was an absolute 0.8 pt - on a 1099-R a box's
#: `%` (6.53 pt) under its 5.72 pt label stayed apart by 0.01 pt; a share
#: scales with the print (14% there, 0.57 pt at 5.7 pt, 1.0 pt at 10 pt)
LABEL_STYLE_SIZE_RATIO = 0.10


def _label_columns(words):
    """RUN T21 (P1): a form box that prints SEVERAL labels side by side, each
    wrapped over two or more lines (`Statutory / employee`, `Retirement /
    plan`, `Third-party / sick pay`): [[word, ...], ...] left to right, or
    None. Read line by line their words were mixed into one text.
    TRIGGER: a vertical gap at least 1.2 text sizes wide that no word of the
    box crosses, at least two columns of two or more lines each; a column of
    one short piece (the box's number) belongs to the label after it.
    WRONG FIRE: one wrapped text whose spaces happen to line up that wide."""
    ws = [w for w in words if str(w.get("text") or "").strip()]
    if len(ws) < 4:
        return None
    size = statistics.median([float(w.get("size") or 8) for w in ws])
    cols, reach = [], None
    for w in sorted(ws, key=lambda w: w["x0"]):
        if reach is None or w["x0"] - reach >= 1.2 * size:
            cols.append([])
            reach = w["x1"]
        cols[-1].append(w)
        reach = max(reach, w["x1"])

    def n_lines(c):
        ys = sorted(w["baseline"] for w in c)
        return 1 + sum(1 for a, b in zip(ys, ys[1:]) if b - a > 0.4 * size)
    if len(cols) > 2 and len(cols[0]) == 1 and len(cols[0][0]["text"]) <= 3:
        cols[1] = cols[0] + cols[1]
        cols = cols[1:]
    if len(cols) < 2 or any(n_lines(c) < 2 for c in cols):
        return None
    return cols


def _label_text(f, words) -> str:
    """A box label's text; a label cut from a box of several (`one_label`)
    opens with the box's number, which stands level with no line of it."""
    import form_boxes as FB
    if f.get("one_label") and len(words) > 1 and len(words[0]["text"]) <= 3             and all(w["x0"] >= words[0]["x1"] for w in words[1:]):
        return words[0]["text"] + " " + FB.label_text(words[1:])
    return FB.label_text(words)


def _side_by_side_labels(f, by_word) -> list:
    """The fields of one form box: itself, or - `_label_columns` - one per
    label, each with the marks and values printed in its own column."""
    labs = [by_word[i] for i in f.get("label_ids") or [] if i in by_word]
    vals = [by_word[i] for i in f.get("value_ids") or [] if i in by_word]
    cols = _label_columns(labs)
    if not cols or not f.get("box"):
        return [f]
    lefts = [min(w["x0"] for w in c) for c in cols]
    mine = [[] for _ in cols]
    for v in vals:
        x = (v["x0"] + v["x1"]) / 2
        k = max((i for i, l in enumerate(lefts) if l <= x), default=0)
        mine[k].append(v["id"])
    x0, top, x1, bottom = f["box"]
    edges = [x0] + lefts[1:] + [x1]
    return [{**f, "box": [edges[i], top, edges[i + 1], bottom],
             "label_ids": [w["id"] for w in c], "value_ids": mine[i], "one_label": True,
             "dropped_ids": (f.get("dropped_ids") or []) if i == 0 else []}
            for i, c in enumerate(cols)]


def _label_style_parts(words) -> list:
    """RUN T11 R3: a box's label words cut where the PRINT changes between
    stacked lines (size by LABEL_STYLE_SIZE_RATIO or weight); lines in one
    print stay one text (a wrapped box name). [[word, ...], ...]."""
    ws = sorted(words, key=lambda w: (w["baseline"], w["x0"]))
    lines = []
    for w in ws:
        if lines and abs(w["baseline"] - lines[-1][-1]["baseline"]) <= 0.4 * (w.get("size") or 8):
            lines[-1].append(w)
        else:
            lines.append([w])

    def style(ln):
        sizes = sorted(float(w.get("size") or 0) for w in ln)
        return sizes[len(sizes) // 2], all(w.get("bold") for w in ln)
    parts = []
    for ln in lines:
        if parts:
            (s0, b0), (s1, b1) = style(parts[-1][-1]), style(ln)
            if abs(s0 - s1) < LABEL_STYLE_SIZE_RATIO * min(s0, s1) and b0 == b1:
                parts[-1].append(ln)
                continue
        parts.append([ln])
    return [[w for ln in p for w in ln] for p in parts]


_WHOLE_AMOUNT = re.compile(r"[$€£¥₹]?(?:\d{1,3}(?:,\d{3})+|\d+)\.\d{2}")


def _join_wrapped_figure(text) -> str:
    """RUN T7b: a figure wrapped inside a narrow box (`$144,58` over `3.00`,
    `$87,500.` over `00`) is ONE figure: two figure pieces are joined when
    the first alone is not a whole amount and the two together are."""
    out = []
    for t in str(text or "").split(" "):
        if out and re.fullmatch(r"[$€£¥₹]?[\d,.]*\d[\d,.]*", out[-1]) \
                and re.fullmatch(r"[\d,.]+", t) and not _WHOLE_AMOUNT.fullmatch(out[-1]) \
                and _WHOLE_AMOUNT.fullmatch(out[-1] + t):
            out[-1] += t
            continue
        out.append(t)
    return " ".join(out)


def _same_labels(a, b) -> bool:
    import perception as P
    ka = [P.loose_key(x) for x in a or []]
    kb = [P.loose_key(x) for x in b or []]
    return bool(ka) and any(ka) and ka == kb


def _is_tail(ln, prev_line, parts, n, groups_rows, pitch) -> bool:
    """A line with no date and no amount continues the row above it only
    when it sits closer to that row than rows sit to each other (under
    0.85 of the table's row pitch, and under 1.5x its own text size), and
    only in columns where that row already has text: `REF 77` under a
    description is its tail; `Fees` one blank line lower is a section, and
    a footnote under the amount columns is neither."""
    size = ln.get("size") or 10.0
    gap = ln["baseline"] - prev_line["baseline"]
    # RUN T20 P4 (attempt 3; P5 rule 6, never join separate facts): a tail
    # lies UNDER the cell it continues - its words overlap that cell's words
    # horizontally (slack: a third of the text size). A line the column
    # index maps to the same column but printed beside the cell (prose in
    # the margin, a heading further right) is no tail of it. A line on the
    # SAME printed line as the row (vertical overlap, P2 rule 1) is not
    # judged here: it stays on the row's line.
    import printed_rows as PR
    beside = not PR.same_line(ln, prev_line)
    slack = 0.33 * float(size)
    for ci, cws in parts.items():
        g = ci // n
        if not groups_rows[g] or not groups_rows[g][-1].get(ci % n):
            return False
        above = [w for w in groups_rows[g][-1][ci % n] if isinstance(w, dict) and "x0" in w]
        if beside and above and cws and (min(w["x0"] for w in cws) > max(w["x1"] for w in above) + slack
                              or max(w["x1"] for w in cws) < min(w["x0"] for w in above) - slack):
            return False
    limit = 1.5 * size if pitch is None else min(1.5 * size, 0.85 * pitch)
    if gap <= limit:
        return True
    # printed at the row pitch itself (a statement setting every line on one
    # grid): still a tail when it starts RIGHT of the table's first column
    # (it holds no date or amount, or it would be a row) - a section title
    # starts at the left margin
    return pitch is not None and gap <= 1.1 * pitch and 0 not in parts


_RANGE_END = re.compile(r"(?:^|\s)(?:-|\u2013|\u2014|to|through|thru)$", re.I)


def _split_stacked_words(ws, pitch) -> list:
    """T3 S4b: words that span two distinct baselines (a gap > 0.4 * size)
    represent two separate record rows that the PDF printed at nearly the
    same y, which pdfplumber then merged into one line.  Split them into
    sub-groups by baseline cluster so ``_place_table`` can emit two rows.

    Returns a list of word-lists: one element when no split is needed.
    Only splits when there are >= 2 clear baseline clusters with a gap of
    at least min(0.4 * size, 0.6 * pitch) between them, and each cluster
    is itself a row-line (has a date or an amount).  Conservative: a false
    split is worse than a false glue because it manufactures a row."""
    if not ws:
        return [ws]
    sizes = [w.get("size") or 10.0 for w in ws]
    size = statistics.median(sizes)
    # cluster words onto their own baselines (within 2pt = same line)
    tol = 2.0
    bases: list = []           # list of (baseline, [word, ...])
    for w in sorted(ws, key=lambda w: w["baseline"]):
        b = w["baseline"]
        hit = next((bg for bg, _ in bases if abs(b - bg) <= tol), None)
        if hit is not None:
            next(bws for bg, bws in bases if bg == hit).append(w)
        else:
            bases.append((b, [w]))
    if len(bases) < 2:
        return [ws]
    # check for a real gap between consecutive clusters
    gap_min = min(0.4 * size, 0.6 * pitch) if pitch else 0.4 * size
    splits: list = [[]]
    for i, (b, bws) in enumerate(bases):
        splits[-1].extend(bws)
        if i + 1 < len(bases):
            nxt = bases[i + 1][0]
            if nxt - b >= gap_min:
                # each sub-row must look like a table row (date or amount)
                words_before = splits[-1]
                words_after  = [w for _, bws2 in bases[i + 1:] for w in bws2]
                both_rows = (G.is_row_line({"date": G.has_date(" ".join(w["text"] for w in words_before)),
                                            "n_amounts": sum(1 for w in words_before if G.is_amount(w["text"]))})
                             and G.is_row_line({"date": G.has_date(" ".join(w["text"] for w in words_after)),
                                               "n_amounts": sum(1 for w in words_after if G.is_amount(w["text"]))}))
                if both_rows:
                    splits.append([])
    if len(splits) < 2:
        return [ws]
    return splits


def _range_continues(parts, n, groups_rows, ln, prev_line) -> bool:
    """The line's words sit in ONE column, directly under a row whose cell
    in that column ends with a range connector (`-`, `to`): the rest of
    that value, wrapped (a pay period printed over two lines)."""
    if len(parts) != 1:
        return False
    ci = next(iter(parts))
    g = ci // n
    if not groups_rows[g]:
        return False
    prev = groups_rows[g][-1].get(ci % n)
    if not prev:
        return False
    size = ln.get("size") or 10.0
    if ln["baseline"] - prev_line["baseline"] > 1.5 * size:
        return False
    return bool(_RANGE_END.search(" ".join(w["text"] for w in prev)))


#: a sub-line sits closer to the line above than this share of the table's
#: record pitch (thresholds: RUN_T5_REPORT)
SUBLINE_PITCH_SHARE = 0.8

#: a column is a DATE column when at least this share of its values hold a
#: date, over at least DATE_COLUMN_MIN values (thresholds: RUN_T5_REPORT)
DATE_COLUMN_SHARE = 0.9
DATE_COLUMN_MIN = 5


def _label_out_of_date_columns(rows, n, known=frozenset()) -> set:
    """T5 item 2: text with no date and no amount that geometry put in a
    DATE column (a total line's caption printed under the date heading, a
    closing remark) is a row label: it moves to the nearest column to its
    left that is empty on that row and is not a date column. With no such
    column it stays. TRIGGER: a date column (DATE_COLUMN_SHARE of
    DATE_COLUMN_MIN+ values are dates) holding a dateless, amountless cell.
    WRONG FIRE: a column of dates that also prints a real word value (`TBD`)
    - that word moves left to an empty column of its row. A cell holding a
    date or an amount never moves."""
    vals = {}
    for r in rows:
        for ci in range(n):
            if r.get(ci):
                vals.setdefault(ci, []).append(" ".join(w["text"] for w in r[ci]))
    # a column is judged WITHOUT the cell in question: its other cells
    # (DATE_COLUMN_MIN or more) are dates in DATE_COLUMN_SHARE of cases
    date_cols = {ci for ci, vs in vals.items() if len(vs) - 1 >= DATE_COLUMN_MIN
                 and sum(1 for v in vs if G.has_date(v)) >= DATE_COLUMN_SHARE * (len(vs) - 1)}
    date_cols |= set(known)       # a continued table keeps its date columns
    if not date_cols:
        return date_cols
    for r in rows:
        for ci in sorted(date_cols):
            ws = r.get(ci)
            if not ws:
                continue
            t = " ".join(w["text"] for w in ws)
            if G.has_date(t) or any(G.is_amount(w["text"]) for w in ws) \
                    or not any(ch.isalpha() for ch in t):
                continue
            to = next((c for c in range(ci - 1, -1, -1)
                       if not r.get(c) and c not in date_cols), None)
            if to is not None:
                r[to] = r.pop(ci)
    return date_cols


def _figure_label(ws) -> bool:
    """True when a `Label:` chunk of the line holds a date or two or more
    figures - a record, not a label. WRONG FIRE: a label that itself names
    a period with a date (`Balance on 01/02/2030:`) inside a table is then
    placed word by word, each word in its own column."""
    for chunk, role in split_pairs(ws):
        if role != "label":
            continue
        figs = sum(1 for w in chunk if G.is_amount(w["text"]) or G.has_date(w["text"]))
        if any(G.has_date(w["text"]) for w in chunk) and figs >= 2:
            return True
    return False


def _column_positions(cols, n, k, syn_labels, syn_x):
    """RUN T20 P2 (F7): output positions of a table's columns and of its
    records' sub-line fields. A field printed on a record's continuation
    line goes IMMEDIATELY AFTER the nearest column (of the record's main
    line) whose start lies left of the field's start - by position, never
    last because it was found last. Returns (position of column ci, {sub-line
    label: position}), positions counted from the table's first column.
    A table with repeated column groups (k > 1) or a field whose position is
    not known keeps its field after the last column (as before)."""
    after: dict = {}
    for i, lbl in enumerate(syn_labels):
        x = syn_x.get(lbl)
        if k != 1 or x is None or not cols:
            a = n - 1
        else:
            a = max((ci for ci in range(min(n, len(cols)))
                     if float(cols[ci]["x0"]) <= float(x) + 0.5), default=-1)
        after.setdefault(a, []).append(i)

    def by_x(i):
        return (float(syn_x.get(syn_labels[i], 0.0) or 0.0), i)
    reg_out, syn_out, pos = [], {}, 0
    for i in sorted(after.get(-1, []), key=by_x):
        syn_out[syn_labels[i]] = pos
        pos += 1
    for ci in range(n):
        reg_out.append(pos)
        pos += 1
        for i in sorted(after.get(ci, []), key=by_x):
            syn_out[syn_labels[i]] = pos
            pos += 1
    for i, lbl in enumerate(syn_labels):         # n == 0: nothing to follow
        if lbl not in syn_out:
            syn_out[lbl] = pos
            pos += 1
    return reg_out, syn_out


SECTION_SLIDE_LEFT = False       # RUN T21 7B (run 97): a section line's segment that finds
                                 # every column right of its own taken is never joined into
                                 # the last cell; the cells before it slide one column left
SECTION_OVERFLOW = True        # RUN T21 7B (run 100): a section line's segment that finds
                                 # every column right of its own taken stands in the next
                                 # column past the table (ladder N+1), never joined
SLIDE_STACKED_ONLY = True        # RUN T21 7B (run 99): ... but a cell slides into a column
                                 # only when the words printed above/below it in the same
                                 # table stand in that column (run 98: the slide moved
                                 # cells away from their siblings)


def _stack_column(words, others, cols):
    """RUN T21 7B (run 99): the column most of the words of `others` (the
    table's other lines) that overlap `words` horizontally belong to, or None
    when no such word exists. A printed column is a vertical stack; this is
    the column the stack a cell stands in has been given."""
    if not words:
        return None
    x0 = min(w["x0"] for w in words)
    x1 = max(w["x1"] for w in words)
    votes: dict = {}
    for w in others:
        if min(x1, w["x1"]) - max(x0, w["x0"]) > 0:
            c = G.column_of(w, cols)
            votes[c] = votes.get(c, 0) + 1
    if not votes:
        return None
    best = max(votes.values())
    tops = [c for c, v in votes.items() if v == best]
    return tops[0] if len(tops) == 1 else None


def _slide_left(row, ci, fits=None) -> int:
    """RUN T21 7B (run 97): `row` (column -> words) has `ci` taken and no free
    column right of it. The nearest free column LEFT of `ci` is found and the
    cells between it and `ci` move one column left (their order kept), so `ci`
    is free for the next segment: two printed segments never share a cell
    because the table ran out of columns. With no free column at all, `ci` is
    returned unchanged (the old join).

    Run 99: with `fits` (cell words, column -> bool) and SLIDE_STACKED_ONLY,
    the run slides only when EVERY moving cell fits the column it moves into
    (the words printed above or below it stand there); a cell moved away from
    its own stack would stand under another column, so otherwise `ci` is
    returned unchanged (the old join)."""
    free = [c for c in range(ci) if c not in row]
    if not free:
        return ci
    f = max(free)
    if SLIDE_STACKED_ONLY and fits is not None:
        for c in range(f + 1, ci + 1):
            ws = row.get(c) or []
            if not ws or not fits(ws, c - 1):
                return ci
    for c in range(f, ci):
        row[c] = row.pop(c + 1)
    return ci


def _place_table(region, page, lines, row0, order, body, prev_tables):
    line_of = {wid: li for li, ln in enumerate(page["lines"]) for wid in ln["word_ids"]}
    cols = sorted([dict(c) for c in region.get("columns") or []], key=lambda c: c["x0"])
    src = None
    if region.get("continued") and prev_tables:
        want = tuple(region.get("continues") or ())
        src = next((t for t in reversed(prev_tables) if want and
                    tuple(t.get("header_key") or ()) == want), prev_tables[-1])
    region["_header_key"] = (src or {}).get("header_key") if src else None
    if region.get("continued") and prev_tables and not region.get("labels"):
        prev = src
        cols = [dict(c) for c in prev["columns"]]
        region.update({"labels": prev.get("labels"),
                       "column_groups": prev.get("column_groups", 1)})
    for c in cols:
        c.setdefault("align", "left")
    head_ids = set(region.get("header_line_ids") or [])
    if head_ids and not region.get("continued"):
        first_h = next((ln for ln in lines if ln["id"] in head_ids), None)
        if first_h is not None:
            region["_header_key"] = _header_key(first_h)
    group_ids = set(region.get("group_header_line_ids") or [])
    # T5 item 1: a group line is printed at the table's own body size; a
    # line in another size (a title a plan put among the group lines) is
    # never a group
    _sizes = [float(ln["size"]) for ln in lines if ln.get("size")
              and ln["id"] not in head_ids and ln["id"] not in group_ids]
    if _sizes and group_ids:
        _med = statistics.median(_sizes)
        group_ids = {ln["id"] for ln in lines if ln["id"] in group_ids
                     and abs(float(ln.get("size") or _med) - _med) <= FURNITURE_SIZE_TOL}
    k = max(1, int(region.get("column_groups") or 1))
    n = len(cols) // k if len(cols) % k == 0 else len(cols)
    if n == len(cols):
        k = 1
    labels = list(region.get("labels") or [])
    if not labels and head_ids:
        labels = G.header_labels([G._words_of(page, ln) for ln in lines
                                  if ln["id"] in head_ids][:1], cols)
        for h2 in [ln for ln in lines if ln["id"] in head_ids][1:]:
            sub = G.header_labels([G._words_of(page, h2)], cols)
            labels = [f"{a} {b}".strip() if b else a for a, b in zip(labels, sub)]
    labels = (labels + [""] * len(cols))[:len(cols)]
    groups_rows = [[] for _ in range(k)]          # per column group: [row cells]
    group_cur = None
    group_had_rows = False   # True once a row is emitted under the current group_cur
    group_from_prev = False  # group_cur came from the page before (no heading yet here)
    group_closed = False     # T5 item 3: a subtotal row ended the current group
    has_groups = bool(group_ids)
    # Cross-page group continuation: restore the last active group from the
    # previous page when this is a continued region with no group-header lines
    # of its own (the header was already written on the page above).
    if region.get("continued") and prev_tables and not has_groups:
        inherited = (src or prev_tables[-1]).get("last_group")
        if inherited is not None:
            group_cur = inherited
            has_groups = True
            group_had_rows = True  # the group header was shown on the previous page
            group_from_prev = True
            group_closed = bool((src or prev_tables[-1]).get("group_closed"))
    elif has_groups and not group_cur and prev_tables:
        # T4 item 5: a grouped table whose first body line arrives before any group
        # header (the group header fell at the end of the previous page) must inherit
        # the previous page's last active group for those orphaned opening lines.
        _inherited = prev_tables[-1].get("last_group")
        if _inherited is not None:
            _first_body = next((ln for ln in lines if ln["id"] not in head_ids), None)
            if _first_body is not None and _first_body["id"] not in group_ids:
                group_cur = _inherited
                group_had_rows = True  # the group header was shown on the previous page
                group_from_prev = True
                group_closed = bool(prev_tables[-1].get("group_closed"))
    # RUN T6 A1: A GROUP LINE HEADS ITS GROUP ON EVERY PAGE. In a grouped
    # table (group lines of its own, or a group carried from the page
    # before) a body line shaped like a group line - an identifier then a
    # name, no date, no amount, at the table's body size - is a group line
    # whether or not the plan listed it: a plan that leaves it in the body
    # writes it as a junk row under a column heading, and every record below
    # keeps the previous group's key. TRIGGER: the table is grouped and the
    # line has the group-line shape the geometry fallback uses. WRONG FIRE:
    # a record of a grouped table that prints only an identifier and a name
    # (no date, no amount); it then shows as a group heading.
    if has_groups:
        _bsz = [float(ln["size"]) for ln in lines if ln.get("size")
                and ln["id"] not in head_ids and ln["id"] not in group_ids]
        _bmed = statistics.median(_bsz) if _bsz else None
        _more = {ln["id"] for ln in lines
                 if ln["id"] not in head_ids and ln["id"] not in group_ids
                 and (_bmed is None or abs(float(ln.get("size") or _bmed) - _bmed)
                      <= FURNITURE_SIZE_TOL)
                 and G._group_header(G.features(page, ln), G._words_of(page, ln))}
        if _more:
            group_ids = group_ids | _more
            region["group_header_line_ids"] = list(region.get("group_header_line_ids")
                                                   or []) + sorted(_more)
    prev_line = None
    feats = {}
    body_lines = [ln for ln in lines if ln["id"] not in head_ids and ln["id"] not in group_ids]
    row_bases = [ln["baseline"] for ln in body_lines
                 if G.is_row_line(G.features(page, ln)) and not G.features(page, ln).get("pair")]
    pitches = [b - a for a, b in zip(row_bases, row_bases[1:]) if b - a > 0.5]
    pitch = statistics.median(pitches) if pitches else None
    # T5 item 3: SUB-LINES BELONG TO THE RECORD ABOVE.
    # TRIGGER: a `Label: value` line inside a table whose label is no column
    # heading, printed at the font size of the line above it, closer to that
    # line than SUBLINE_PITCH_SHARE of the table's record pitch - or the first
    # body line of a page continuing the table. It becomes a column of the
    # record above, headed by its label; at the top of a page, of the last
    # record of the page before. WRONG FIRE: a table whose own records are
    # `Label: value` lines set closer together than its other records.
    _norm_labels = {" ".join(lbl.split()).lower() for lbl in labels if lbl}
    ann_data: dict = {}        # line_id -> (label_text, value_words, label_words)
    syn_label_order: list = list((src or {}).get("syn_labels") or []) \
            if region.get("continued") else []
    if pitch is not None or region.get("continued"):
        ordered = sorted(body_lines, key=lambda x: x.get("baseline", 0))
        for i_, _ln in enumerate(ordered):
            _ws = G._words_of(page, _ln)
            if not _ws or not G.features(page, _ln).get("pair"):
                continue
            _pairs = list(split_pairs(_ws))
            if len(_pairs) != 2 or _pairs[0][1] != "label" or _pairs[1][1] != "value":
                continue
            _lws, _vws = _pairs[0][0], _pairs[1][0]
            _ltxt = " ".join(w["text"] for w in _lws).rstrip(":").strip()
            if _ltxt.lower() in _norm_labels:
                continue  # a column of the table, not a sub-line
            if i_ > 0:
                above = ordered[i_ - 1]
                if pitch is None or _ln["baseline"] - above["baseline"] >= \
                        SUBLINE_PITCH_SHARE * pitch:
                    continue  # set apart: a row of its own
                if abs(float(_ln.get("size") or body) - float(above.get("size") or body)) > \
                        FURNITURE_SIZE_TOL:
                    continue  # another font size: not the record's sub-line
            elif not region.get("continued"):
                continue      # nothing above it, and no page before to belong to
            ann_data[_ln["id"]] = (_ltxt, _vws, _lws)
            if _ltxt not in syn_label_order:
                syn_label_order.append(_ltxt)
    syn_base = n  # annotation columns start at index n (after all regular columns)
    syn_ci_map = {lbl: syn_base + i for i, lbl in enumerate(syn_label_order)}
    # RUN T20 P2 (F7): the OUTPUT column of a sub-line field follows its
    # horizontal position (`_column_positions`); the internal index stays n+i
    syn_x = dict((src or {}).get("syn_x") or {}) if region.get("continued") else {}
    _sx: dict = {}
    for _lt, _v, _lw in ann_data.values():
        if _lw:
            _sx.setdefault(_lt, []).append(min(float(w["x0"]) for w in _lw))
    for _lt, _l in _sx.items():
        syn_x.setdefault(_lt, statistics.median(_l))
    reg_out, syn_out = _column_positions(cols, n, k, syn_label_order, syn_x)
    region["_syn_x"] = syn_x
    carried_annotation: dict = {}  # label_text -> value_words (cross-page carry)
    import drawn_table as DT
    ruled_no = None
    for ln in lines:
        if ln["id"] in head_ids:
            continue
        ws = G._words_of(page, ln)
        f = G.features(page, ln)
        feats[ln["id"]] = f
        if ln["id"] in group_ids:
            group_cur = (ws[:1], ws[1:])
            group_had_rows = False   # reset: this group has not yet had data rows
            group_from_prev = False
            group_closed = False
            prev_line = None
            continue
        # T5 item 3: a sub-line -> a column of the record above it
        if ln["id"] in ann_data:
            label_txt, vws, lws = ann_data[ln["id"]]
            syn_ci = syn_ci_map[label_txt]
            last = groups_rows[0][-1] if groups_rows[0] else None
            if last is not None and not last.get("_section") and syn_ci not in last:
                last[syn_ci] = vws
                last.setdefault("_sub_label_ids", []).extend(w["id"] for w in lws)
            elif last is None:
                carried_annotation[label_txt] = (vws, lws)
            else:
                # the row above already has this column (or is no record):
                # the sub-line is a row of its own, label then value
                groups_rows[0].append({0: list(lws), 1: list(vws), "_section": True})
            prev_line = ln
            continue
        parts = {}
        row_no = (page.get("ruled_rows") or {}).get(ln["id"])
        if row_no is not None and k == 1:
            # RUN T21 (P2): a drawn text table: the page rules the record, so
            # all its lines are one row, cell by cell (`ruled_rows.py`)
            ov = region.get("column_overrides") or {}
            if row_no != ruled_no:
                groups_rows[0].append({})
                ruled_no = row_no
            for w in ws:
                ci = int(ov[w["id"]]) if w["id"] in ov else G.column_of(w, cols)
                groups_rows[0][-1].setdefault(ci, []).append(w)
            prev_line = ln
            continue
        if f["pair"] and _figure_label(ws):
            # T5 item 2: a record whose last text ends with a colon (a
            # description cut off at a colon) is no `Label: value` line - its
            # "label" would hold the record's dates and amounts; it is placed
            # word by word like any row
            f = dict(f, pair=False)
        # RUN T21 (P1): a row ruled into the table's drawn columns is placed
        # by its cells: a label and value inside one drawn cell stay in it
        ruled = DT.ruled_like(page, cols, ln)
        if f["pair"] and not ruled:
            # a `Label: value` line inside a table is placed by PAIRS: a label
            # stays whole in the column of its first word, its value goes to
            # the column of the value's first word (the next free column when
            # that is the label's own)
            # RUN T6 A2: a value printed in pieces with a column gap between
            # them (`Sum:  42  ...  7.25`) is one cell per piece, each in
            # the column of its first word - never one cell, one number
            seg_of = {w["id"]: si for si, sg in enumerate(G.segments(page, ln)) for w in sg}
            for chunk, _role in split_pairs(ws):
                pieces = [chunk]
                if _role == "value":
                    pieces = []
                    for w in chunk:
                        if pieces and seg_of.get(w["id"]) == seg_of.get(pieces[-1][-1]["id"]):
                            pieces[-1].append(w)
                        else:
                            pieces.append([w])
                for piece in pieces:
                    ci = G.column_of(piece[0], cols)
                    while ci in parts and ci + 1 < len(cols):
                        ci += 1
                    parts.setdefault(ci, []).extend(piece)
        else:
            # RUN T17: the label of a total standing inside the table stays
            # whole in the column it starts in (`Total charges` under a gap)
            whole = G.total_label(ws, cols)
            for w in ws:
                ci = G.column_of(whole[0], cols) if w in whole else \
                    G.anchored_column(w, G.column_of(w, cols), cols, set(parts))
                parts.setdefault(ci, []).append(w)
        ov = region.get("column_overrides") or {}
        if ov:
            # a reviewer put these words in another column of this table
            moved = {}
            for ci in list(parts):
                keep = [w for w in parts[ci] if w["id"] not in ov]
                for w in parts[ci]:
                    if w["id"] in ov:
                        moved.setdefault(int(ov[w["id"]]), []).append(w)
                if keep:
                    parts[ci] = keep
                else:
                    del parts[ci]
            for ci, ws_ in moved.items():
                parts.setdefault(ci, []).extend(ws_)
        row_line = G.is_row_line(f)
        # T3 S4b: detect two record rows glued into one line by pdfplumber.
        # Only attempt a split when both sub-clusters look like row lines;
        # _split_stacked_words is conservative to avoid manufacturing rows.
        stacked = _split_stacked_words(ws, pitch) if row_line else [ws]
        if len(stacked) > 1:
            for sub_ws in stacked:
                sub_parts: dict = {}
                for w in sub_ws:
                    ci = G.anchored_column(w, G.column_of(w, cols), cols, set(sub_parts))
                    sub_parts.setdefault(ci, []).append(w)
                for g in range(k):
                    sub = {ci % n: cws for ci, cws in sub_parts.items() if ci // n == g}
                    if sub:
                        row = dict(sub)
                        if group_cur is not None:
                            row["_group"] = group_cur
                            group_had_rows = True
                        groups_rows[g].append(row)
            group_cur = None          # group consumed by first stacked row
            prev_line = ln
            continue
        if prev_line is not None and _range_continues(parts, n, groups_rows, ln, prev_line):
            # `01/02/30 -` over `01/03/30`: the second half of a range
            for ci, cws in parts.items():
                groups_rows[ci // n][-1].setdefault(ci % n, []).extend(cws)
            prev_line = ln
            continue
        if not row_line and prev_line is not None and _is_tail(ln, prev_line, parts, n,
                                                               groups_rows, pitch):
            # a wrapped line: no date, no amount, directly under a row (closer
            # than rows are to each other) and only in columns that row has
            # text in -> joins that row, cell by cell
            for ci, cws in parts.items():
                g = ci // n
                if groups_rows[g]:
                    groups_rows[g][-1].setdefault(ci % n, []).extend(cws)
            prev_line = ln
            continue
        if not row_line and not f["pair"]:
            # a section line inside the table (`Fees`, `Other Items`): its
            # own row, never glued onto the row above, each printed segment
            # whole in the column of its first word
            row = dict(parts) if ruled else {}
            for sg in [] if ruled else G.segments(page, ln):
                ci = G.column_of(sg[0], cols)
                while ci in row and ci + 1 < len(cols):
                    ci += 1
                if SECTION_SLIDE_LEFT and ci in row:
                    others = [w for o in lines if o is not ln
                              for w in G._words_of(page, o)]
                    ci = _slide_left(row, ci, lambda cws, c: _stack_column(
                        [w for w in cws if isinstance(w, dict)], others, cols) == c)
                if SECTION_OVERFLOW and ci in row and k == 1 \
                        and ci == len(cols) - 1:
                    # RUN T21 7B (run 100): out of columns - the next column
                    # past the table (the ladder's N+1), never joined
                    row.setdefault("_overflow", []).append(list(sg))
                    continue
                row.setdefault(ci, []).extend(sg)
            row["_section"] = True
            groups_rows[0].append(row)
            prev_line = None
            continue
        # T5 item 3: a subtotal (a row of amounts only) ends its group; a line
        # after it that is no record (no date: a grand total, a closing
        # remark) belongs to no group. A record after it keeps the group.
        attach = group_cur is not None and not (group_closed and not f["date"])
        for g in range(k):
            sub = {ci % n: cws for ci, cws in parts.items() if ci // n == g}
            if sub:
                row = dict(sub)
                if attach:
                    row["_group"] = group_cur
                    group_had_rows = True
                    if group_from_prev:
                        region["_inherited_group_used"] = True
                groups_rows[g].append(row)
        if group_cur is not None and ws and all(G.is_amount(w["text"]) for w in ws):
            group_closed = True
        elif f["date"]:
            group_closed = False
        prev_line = ln
    # T3 S4a (amended): a group header with NO data rows following it on
    # this page was silently lost.  Emit a standalone section row so it
    # appears in the sheet.  group_had_rows guards against falsely firing
    # for a group that did have rows (the last row still leaves group_cur
    # set, but the section row would then be a duplicate).
    # Also save the last active group for cross-page continuation (Item 4).
    last_group_to_pass = group_cur      # preserved before S4a may clear it
    if has_groups and group_cur is not None and not group_had_rows:
        # T3 S4a: a group header with no data rows on this page.  Emit a
        # standalone section row so it appears in the sheet.  The cross-page
        # inheritance (_last_group) handles a heading at a page foot:
        # the next page inherits the group for its own rows without needing to
        # suppress this row.
        gid, gname = group_cur
        empty: dict = {}       # a row with no data cells
        empty["_group"] = group_cur
        empty["_section"] = True
        empty["_trailing"] = True   # removed if the next page's records carry it
        groups_rows[0].append(empty)
        group_cur = None
    region["_last_group"] = last_group_to_pass   # for cross-page group continuation
    region["_group_closed"] = group_closed
    if carried_annotation:  # T5 item 3: sub-lines before the first row of the page
        region["_carried_annotation"] = {lbl: (v, lw, syn_out[lbl])
                                         for lbl, (v, lw) in carried_annotation.items()}
    region["_syn_labels"] = list(syn_label_order)
    region["_lead"] = 2 if has_groups else 0
    rows = [r for g in groups_rows for r in g]     # group-major reading order
    region["_date_cols"] = sorted(_label_out_of_date_columns(
        rows, n, set((src or {}).get("date_cols") or ()) if region.get("continued") else set()))
    lead = 2 if has_groups else 0
    cells = []
    r = row0
    prev = prev_tables[-1] if prev_tables else None
    # a heading reprinted over a CONTINUATION: the same headings, this the
    # first table of its page, and the earlier table the last thing placed
    # on the page before (an explainer page showing the same table is not
    # continued by the statement after it)
    reprinted = bool(prev) and _same_labels(labels, prev.get("labels")) and         prev.get("page") == page["page"] - 1 and bool(prev.get("last_on_page"))
    # RUN T21 (P1, E5): only when the rows run on under the page before's. With
    # anything written between the two parts (this page's own title or address
    # block) the figures would stand there with no heading over them
    reprinted = reprinted and row0 == 0
    if reprinted:
        # the same heading printed again over a continuation (every page of
        # a statement reprints it): written once, above the first rows
        region["reprinted_header"] = True
        # RUN T6 C: its words are accounted for - listed once, with the
        # reason - so a reprinted heading is never "printed words not placed"
        _hw = [w for ln in lines if ln["id"] in head_ids for w in G._words_of(page, ln)]
        if _hw:
            region.setdefault("_dropped", []).append({
                "words": _hw, "reason": f"a table heading printed again on a continuation "
                                        f"page (written once, on page {prev.get('page')})"})
    if (not region.get("continued") or not prev_tables) and not reprinted:
        span_ids = set()
        if region.get("spanning_heads"):
            # group headings over two or more columns: their own header row
            for sp in region["spanning_heads"]:
                ws = [w for w in page["words"] if w["id"] in set(sp["word_ids"])]
                _a, _b = (reg_out[sp["cols"][0]], reg_out[sp["cols"][1]]) \
                    if sp["cols"][1] < len(reg_out) else (sp["cols"][0], sp["cols"][1])
                c = _cell(r, lead + _a, ws, body, order, text=sp["text"], bold=True,
                          align="center", role="header", header=True,
                          span=_b - _a + 1)
                cells.append(c)
                span_ids.update(sp["word_ids"])
            r += 1
        hw = {}
        for ln in lines:
            if ln["id"] in head_ids:
                for w in G._words_of(page, ln):
                    if w["id"] in span_ids:
                        continue
                    ci = G.column_of(w, [dict(c, align="left") for c in cols])
                    hw.setdefault(ci % n, []).append(w)
        # T4 item 5 gave the group columns (identifier and name) invented
        # header cells `#` / `Name`; RUN T8 (stage 3, owner rule): a heading
        # appears only where it is printed - the cells above them stay empty
        hlines = [ln for ln in lines if ln["id"] in head_ids]
        two_line = _two_line_records(hlines, rows, cols, n, page) if k == 1 else False
        for ci in range(n):
            ws = sorted(hw.get(ci, []), key=lambda w: (w["top"], w["x0"]))
            if two_line:
                # RUN T6 B6 (R6): a two-line record under a two-line heading -
                # each heading line its own row, so each record line's values
                # sit under the heading printed on that line
                top_ids = {w["id"] for w in G._words_of(page, hlines[0])}
                for dr, part in enumerate(([w for w in ws if w["id"] in top_ids],
                                           [w for w in ws if w["id"] not in top_ids])):
                    cells.append(_cell(r + dr, lead + reg_out[ci], part, body, order, bold=True,
                                       align="center", role="header", header=True))
                continue
            c = _cell(r, lead + reg_out[ci], ws, body, order, text=labels[ci],
                      bold=True, align=_head_align(ws, rows, ci, cols), role="header",
                      header=True)
            if not ws:
                _style_from_print(c, [w for ln in lines for w in G._words_of(page, ln)], body)
            cells.append(c)
        if two_line:
            r += 1
        # T5 item 3: sub-line column headings (the sub-line's own label)
        for _i, _syn_lbl in enumerate(syn_label_order):
            c = _cell(r, lead + syn_out[_syn_lbl], [], body, order, text=_syn_lbl,
                      bold=True, align="center", role="header", header=True)
            # RUN T20 P4 (attempt 2): the heading is the label printed on the
            # sub-lines - its font follows those words
            _style_from_print(c, [w for _lt, _v, lw in ann_data.values() for w in lw]
                              or [w for ln in lines for w in G._words_of(page, ln)], body)
            cells.append(c)
        if k > 1:
            # the heading words of the repeated groups are the same headings:
            # placed once, counted once
            for c in cells:
                c["counted_ids"] = c["word_ids"]
        r += 1
    for row in rows:
        if has_groups and row.get("_group"):
            gid, gname = row["_group"]
            # a group line's identifier is an IDENTIFIER: its printed text,
            # never a number
            if gid:
                cells.append(_cell(r, 0, gid, body, None, bold=True, role="group",
                                   text=None, label="#"))
                cells[-1]["value"] = " ".join(w["text"] for w in gid)
                cells[-1].pop("number_format", None)
            if gname:
                cells.append(_cell(r, 1, gname, body, order, bold=True, role="group"))
            if row.get("_trailing"):
                for c in cells[-2:]:
                    if c["row"] == r and c.get("role") == "group":
                        c["trailing_group"] = True
                region["_trailing_group_row"] = r
        for ci in range(n):
            ws = row.get(ci)
            if not ws:
                continue
            ws = sorted(ws, key=lambda w: (line_of.get(w["id"], 0), w["x0"]))
            cut = _note_at_mark(ws, line_of) if (
                k == 1 and ci == n - 1
                and lead + reg_out[ci] + 1 not in {lead + p for p in syn_out.values()}) \
                else None
            if cut is not None:
                # RUN T21 P3 (I22): the table's last column holds an answer
                # and, set apart by a gap, a marked note (`YES • See ...`):
                # two facts, the note in the next column, the mark counted
                # with it
                c = _cell(r, lead + reg_out[ci], ws[:cut], body, order, label=labels[ci],
                          role="value")
                cells.append(c)
                c = _cell(r, lead + reg_out[ci] + 1, ws[cut + 1:], body, order, role="text")
                c["counted_ids"] = c["word_ids"] + [ws[cut]["id"]]
                cells.append(c)
                continue
            align = "right" if cols[ci].get("align") == "right" else None
            c = _cell(r, lead + reg_out[ci], ws, body, order, label=labels[ci], role="value")
            if align:
                c["align"] = align
            elif isinstance(c.get("value"), (int, float, _dt.date)) and not isinstance(
                    c.get("value"), bool):
                # RUN T13 (R6): a number or date in a column printed LEFT is
                # written left - Excel right-aligns a number or date it is
                # not told about, against the next column's text
                # (`06/28/2019Previous Balance`)
                c["align"] = "left"
            cells.append(c)
        taken_pos = {lead + p for p in syn_out.values()}
        nxt = lead + (reg_out[n - 1] if n else -1) + 1
        for sg in row.get("_overflow") or []:
            # RUN T21 7B (run 100): a section line's segment that found no
            # column of its own stands past the table's last column
            while nxt in taken_pos:
                nxt += 1
            cells.append(_cell(r, nxt, sg, body, order, role="text"))
            nxt += 1
        # T5 item 3: the record's sub-line columns; the label words printed on
        # every sub-line are written once, as the column's heading
        sub_ids = list(row.get("_sub_label_ids") or [])
        for _i, _syn_lbl in enumerate(syn_label_order):
            _vws = row.get(syn_base + _i)
            if _vws is not None:
                c = _cell(r, lead + syn_out[_syn_lbl], _vws, body, order, label=_syn_lbl,
                          role="value")
                if sub_ids:
                    c["counted_ids"] = c["word_ids"] + sub_ids
                    sub_ids = []
                cells.append(c)
        if not row.get("_section") and any(isinstance(k, int) for k in row):
            region["_last_record_row"] = r
        r += 1
    # group lines' words are placed in the group cells of EVERY row they
    # head; for verification they count once, on their first appearance
    seen = set()
    for c in cells:
        if c.get("role") == "group":
            ids = [i for i in c["word_ids"] if i not in seen]
            seen.update(c["word_ids"])
            c["counted_ids"] = ids
    region["_placed_columns"] = cols
    region["_labels"] = labels
    region["_rows"] = rows
    region["_n"] = n
    return cells, r - row0


def place_page(page, plan, order=None, prev_tables=None) -> dict:
    """{"cells", "excluded": [{text, reason}], "regions": [region + anchor]}
    for one page: regions in page order, each its own compact grid starting
    in column A, one blank row between regions."""
    prev_tables = prev_tables if prev_tables is not None else []
    by_line = {ln["id"]: ln for ln in page["lines"]}
    sizes = [ln["size"] for ln in page["lines"] if ln.get("size")]
    body = statistics.median(sizes) if sizes else 10.0
    gut = G.gutter(page)
    regions = sorted([dict(r) for r in plan.get("regions") or []],
                     key=lambda r: min((by_line[i]["top"] for i in r.get("line_ids") or []
                                        if i in by_line), default=1e9))
    regions = _kept_header_after_continued_table(regions, page, by_line, prev_tables)
    cells, excluded, placed = [], [], []
    row = 0
    paragraphs_on = _include_paragraphs()
    for reg in regions:
        if reg.get("kind") == "note" and paragraphs_on:
            # RUN T8 (stage 2): INCLUDE_PARAGRAPHS - a paragraph is ONE
            # wrapped cell across the sheet (the writer merges it)
            text = " ".join(str(by_line[i]["text"]) for i in reg.get("line_ids") or []
                            if i in by_line).strip()
            if text:
                cells.append({"row": row, "col": 0, "text": text, "value": text,
                              "paragraph": True, "wrap": True, "_rk": "note",
                              "_rid": reg.get("id")})
                row += 2
            continue
        if reg.get("kind") in EXCLUDED_KINDS:
            for lid in reg.get("line_ids") or []:
                if lid in by_line:
                    excluded.append({"line_id": lid, "text": by_line[lid]["text"],
                                     "reason": reg.get("reason") or EXCLUDED_KINDS[reg["kind"]]})
            continue
        cs, used = place_region(reg, page, row, order, body, gut, prev_tables)
        for d in reg.pop("_dropped", None) or []:
            seg = d["words"] if isinstance(d, dict) else d
            excluded.append({"word_ids": [w["id"] for w in seg],
                             "text": " ".join(w["text"] for w in seg),
                             "reason": d.get("reason") if isinstance(d, dict) else
                             "page furniture (a page number beside a field)"})
        if not cs:
            continue
        for c in cs:
            c.setdefault("_rk", reg.get("kind"))
            c.setdefault("_rid", reg.get("id"))
            if any(q.get("drawn") for q in reg.get("columns") or []):
                c["_drawn"] = True           # RUN T21: the page draws this table's columns
        reg["anchor"] = _a1(row, 0)
        cells += cs
        placed.append(reg)
        if reg.get("kind") == "table":
            prev_tables.append({"columns": reg.get("_placed_columns") or reg.get("columns"),
                                "labels": reg.get("_labels"),
                                "column_groups": reg.get("column_groups", 1),
                                "page": page["page"],
                                "header_key": reg.get("_header_key"),
                                "date_cols": reg.get("_date_cols"),
                                "syn_labels": reg.get("_syn_labels"),
                                "syn_x": reg.get("_syn_x"),
                                "group_closed": reg.get("_group_closed"),
                                "last_group": reg.get("_last_group")})
        row += used + (0 if _subtitle_follows(reg, regions, by_line) else 1)
    if prev_tables and prev_tables[-1].get("page") == page["page"]:
        # whether this page ENDS with its last table (nothing placed after
        # it): only then can the next page's first table continue it
        prev_tables[-1]["last_on_page"] = bool(placed) and placed[-1].get("kind") == "table"
    for it in plan.get("ignored") or []:
        lid = it.get("line_id")
        if lid in by_line:
            excluded.append({"line_id": lid, "text": by_line[lid]["text"],
                             "reason": it.get("reason")})
    for rm in page.get("removed") or []:
        excluded.append({"word_id": rm["id"], "text": rm["text"],
                         "reason": "background: " + ", ".join(rm["reasons"])})
    import level_rows as LR
    LR.join_level_rows(page, cells, placed, gut)     # RUN T21 (P1): printed level, one row
    _rules_to_cells(page, plan, cells)
    return {"cells": cells, "excluded": excluded, "regions": placed}


# -- RUN T10 (5.1): boxes printed side by side ---------------------------------
#
# TRIGGER: two or more drawn boxes (a horizontal rule and one below it over the
# same x range, >= 30 pt apart) that overlap in height and not across, each
# holding words of at least three printed lines, with no word straddling a box
# edge, and each with a TITLE of its own: words printed just above it, within
# its x range ("Box 3" over "Social Security Wages"). A ruled table's cells have
# no title each, so they are never panels.
# EFFECT: each box is laid out on its own (its own lines, its own plan) and the
# boxes of one band are placed SIDE BY SIDE, left to right as printed, with ONE
# empty spacer column between them; row k of every box is on the same sheet row
# (the n-th record of each table level). The rest of the page is laid out as
# before; the band goes where it is printed among the page's regions.
# WRONG FIRE: one table cut by drawn rules into boxes - each box then becomes
# its own block, still in printed order.

PANEL_MIN_HEIGHT = 30.0
PANEL_EDGE_TOL = 6.0
PANEL_SIDE_MIN_HEIGHT = 20.0     # a box from one rule and its two sides
PANEL_MIN_ROWS = 2               # printed lines a box must hold (T10: 3)


def _frames(page) -> list:
    """Drawn boxes (x0, x1, top, bottom) from the page's horizontal rules."""
    hs = []
    for e in (page.get("edges") or {}).get("h") or []:
        try:
            a, b, y = float(e[0]), float(e[1]), float(e[2])
        except (TypeError, ValueError, IndexError):
            continue
        if b - a >= 60:
            hs.append((a, b, y))
    hs.sort(key=lambda t: t[2])
    out = []
    for a0, a1, ay in hs:
        below = [(b0, b1, by) for b0, b1, by in hs if by - ay >= PANEL_MIN_HEIGHT
                 and abs(b0 - a0) <= PANEL_EDGE_TOL and abs(b1 - a1) <= PANEL_EDGE_TOL]
        if not below:
            continue
        b0, b1, by = min(below, key=lambda t: t[2])
        f = (min(a0, b0), max(a1, b1), ay, by)
        if any(abs(f[0] - g[0]) <= PANEL_EDGE_TOL and abs(f[1] - g[1]) <= PANEL_EDGE_TOL
               and g[2] - 1 <= f[2] <= g[3] for g in out):
            continue                     # a second rule inside the same box
        out.append(f)
    # RUN T11 R1: a box with ROUNDED corners may draw only ONE straight rule
    # (its top or its bottom); its sides are short vertical strokes standing
    # on that rule's two ends, stopping short of the curved corners. The rule
    # and both sides make the box: from the rule to the far end of its sides.
    vs = []
    for e in (page.get("edges") or {}).get("v") or []:
        try:
            vs.append((float(e[0]), float(e[1]), float(e[2])))
        except (TypeError, ValueError, IndexError):
            continue
    t = PANEL_EDGE_TOL
    for a0, a1, ay in hs:
        if any(abs(g[0] - a0) <= t and abs(g[1] - a1) <= t and g[2] - 1 <= ay <= g[3] + 1
               for g in out):
            continue                     # already a side of a found box
        for side in ("above", "below"):
            def near(x, y0, y1):
                if abs(x - a0) > t and abs(x - a1) > t:
                    return False
                if side == "above":
                    return 0 <= ay - y1 <= 2 * t and ay - y0 >= PANEL_SIDE_MIN_HEIGHT - 2 * t
                return 0 <= y0 - ay <= 2 * t and y1 - ay >= PANEL_SIDE_MIN_HEIGHT - 2 * t
            left = [v for v in vs if abs(v[2] - a0) <= t and near(v[2], v[0], v[1])]
            right = [v for v in vs if abs(v[2] - a1) <= t and near(v[2], v[0], v[1])]
            if not left or not right:
                continue
            if side == "above":
                top, bot = min(v[0] for v in left + right) - t / 2, ay
            else:
                top, bot = ay, max(v[1] for v in left + right) + t / 2
            if bot - top < PANEL_SIDE_MIN_HEIGHT:
                continue
            out.append((min(a0, min(v[2] for v in left)), max(a1, max(v[2] for v in right)),
                        top, bot))
            break
    # a box drawn inside another (a rule under a title, one over a total) is
    # part of the outer box, never a box of its own
    return [f for f in out if not any(
        g is not f and g[0] <= f[0] + t and g[1] >= f[1] - t and g[2] <= f[2] + 1
        and g[3] >= f[3] - 1 and (g[1] - g[0]) * (g[3] - g[2]) > (f[1] - f[0]) * (f[3] - f[2])
        for g in out)]


def _whole_runs(some, words) -> list:
    """RUN T21: the words of `some` whose printed text lies in `some` whole. A
    text one word of which stands outside a box's width is no title of that
    box: taken word by word, a page title printed over two boxes was torn into
    their titles and a rest on another row."""
    ids = {id(w) for w in some}

    def beside(w):
        h = w["bottom"] - w["top"]
        return [o for o in words if o is not w
                and min(w["bottom"], o["bottom"]) - max(w["top"], o["top"]) >= 0.7 * max(h, o["bottom"] - o["top"])
                and max(w["x0"], o["x0"]) - min(w["x1"], o["x1"]) <= 0.6 * h]
    torn = [w for w in some if any(id(o) not in ids for o in beside(w))]
    while torn:
        for w in torn:
            ids.discard(id(w))
        torn = [w for w in some if id(w) in ids and any(id(o) not in ids for o in beside(w))]
    return [w for w in some if id(w) in ids]


def _panel_bands(page) -> list:
    """[[panel, ...] per band] - see the TRIGGER above. A panel is
    {"x0", "x1", "top", "bottom", "word_ids"} (title words included)."""
    frames = _frames(page)
    if len(frames) < 2:
        return []
    import answer_lines as AL
    if AL.regions(page):
        return []                        # RUN T17: the rules are answer lines, not boxes
    words = [w for w in page.get("words") or [] if str(w.get("text", "")).strip()]
    sizes = [ln.get("size") for ln in page.get("lines") or [] if ln.get("size")]
    body = statistics.median(sizes) if sizes else 10.0
    panels = []
    for x0, x1, top, bot in frames:
        # a rounded box's straight rules stop short of its corners: the box
        # reaches PANEL_EDGE_TOL beyond the ends of its rules
        t = PANEL_EDGE_TOL
        inside = [w for w in words if w["x0"] >= x0 - t and w["x1"] <= x1 + t
                  and w["top"] >= top - 2 and w["bottom"] <= bot + 2]
        ins = {w["id"] for w in inside}
        cross = [w for w in words if w["id"] not in ins and w["x1"] > x0 + 2
                 and w["x0"] < x1 - 2 and w["bottom"] > top + 2 and w["top"] < bot - 2]
        rows = {round(w["top"] / max(body * 0.6, 1.0)) for w in inside}
        if cross or len(rows) < PANEL_MIN_ROWS:
            continue
        # RUN T16: the rules above and below a subtotal close a "box" round a
        # column of figures; a box holds words, or it is not a box of its own
        if sum(ch.isalpha() for w in inside for ch in str(w["text"])) < 6:
            continue
        panels.append({"x0": x0, "x1": x1, "top": top, "bottom": bot, "_box": (x0, x1, top, bot),
                       "word_ids": [w["id"] for w in inside]})
    taken = {i for p in panels for i in p["word_ids"]}

    def boxed(w):
        # RUN T11 R1: a word inside ANOTHER drawn box (the value of the box
        # above, in a grid of form boxes) is that box's text, never a title
        t = PANEL_EDGE_TOL
        return any(x0 - t <= w["x0"] and w["x1"] <= x1 + t and top - 2 <= w["top"]
                   and w["bottom"] <= bot + 2 for x0, x1, top, bot in frames)
    for p in panels:
        above = [w for w in words if w["id"] not in taken and w["x0"] >= p["x0"] - PANEL_EDGE_TOL
                 and w["x1"] <= p["x1"] + PANEL_EDGE_TOL
                 and p["top"] - 3.5 * body <= w["bottom"] <= p["top"] + 1 and not boxed(w)]
        above = _whole_runs(above, words)
        if above:
            lowest = max(w["bottom"] for w in above)
            title = [w for w in above if w["bottom"] >= lowest - body]
            p["word_ids"] += [w["id"] for w in title]
            p["top"] = min([p["top"]] + [w["top"] for w in title])
            taken.update(w["id"] for w in title)
            p["titled"] = True
    # a box without a title of its own is a ruled table cell, not a panel
    panels = [p for p in panels if p.get("titled")]

    def tiled(p):
        # RUN T17: boxes standing edge to edge over one height
        # are cells of a ruled or shaded row (a list, a pay table), never
        # boxes of their own: taking two of them out tore their columns off
        level = sorted(g[:2] for g in frames if min(g[3], p["_box"][3]) - max(g[2], p["_box"][2])
                       >= 0.8 * max(g[3] - g[2], p["_box"][3] - p["_box"][2]))
        run = grew = [p["_box"][:2]]
        while grew:
            grew = [g for g in level if g not in run and any(
                abs(g[0] - r[1]) <= 2 or abs(g[1] - r[0]) <= 2 for r in run)]
            run = run + grew
        if len(run) >= 2:
            return True
        # a neighbour too narrow to be a box (a column of figures): the rules
        # above and below run on into it
        x0, x1, top, bot = p["_box"]
        hs = [tuple(map(float, e[:3])) for e in (page.get("edges") or {}).get("h") or []]

        def on(y):
            level = [(a, b) for a, b, ey in hs if abs(ey - y) <= 2 and b - a >= 15]
            return {"right" for a, b in level if abs(a - x1) <= 2} | {
                "left" for a, b in level if abs(b - x0) <= 2}
        return bool(on(top) & on(bot))
    panels = [p for p in panels if not tiled(p)]
    bands = []
    for p in sorted(panels, key=lambda q: (q["top"], q["x0"])):
        for band in bands:
            # RUN T11 R1: boxes of a band stand APART (a gap between them);
            # boxes that touch are cells of one ruled grid (two
            # balance cells), never boxes printed side by side
            if all(min(p["bottom"], q["bottom"]) - max(p["top"], q["top"])
                   >= 0.5 * min(p["bottom"] - p["top"], q["bottom"] - q["top"])
                   and (p["x0"] >= q["x1"] + PANEL_EDGE_TOL or p["x1"] <= q["x0"] - PANEL_EDGE_TOL)
                   for q in band):
                band.append(p)
                break
        else:
            bands.append([p])
    in_panel = {i for p in panels for i in p["word_ids"]}

    def apart(b):
        # RUN T21: the gap between two boxes printed side by side is EMPTY. A
        # word standing in it, level with both, is a column of one ruled table
        # whose rules were read as two boxes (labels | values | answers): cut
        # there, the labels were written in one block and their values in
        # another, rows below
        for p, q in zip(b, b[1:]):
            top, bot = max(p["_box"][2], q["_box"][2]), min(p["_box"][3], q["_box"][3])
            if any(w["id"] not in in_panel and p["x1"] < (w["x0"] + w["x1"]) / 2 < q["x0"]
                   and top < (w["top"] + w["bottom"]) / 2 < bot for w in words):
                return False
        return True
    return [b for b in (sorted(b, key=lambda q: q["x0"]) for b in bands if len(b) >= 2) if apart(b)]


def _grid_bands(page) -> list:
    """RUN T18: blocks printed side by side whose lines are NOT level - a box of
    labels beside one or two ruled tables (a pay slip). Read across, their lines
    run into each other: a label took a table's figure, two cells became one.

    A block is drawn boxes that touch (a ruled table) or one box alone. TRIGGER:
    two or more blocks of two or more lines, level with each other and apart,
    no word crossing an edge, at least one a ruled table of two columns and
    three rows, and half of some block's lines level with no line of another.
    Lines of `Label: value` beside a ruled table are a block too (a scan whose
    thin box was not found). Same form as `_panel_bands`."""
    import answer_lines as AL
    import boxed_form as BF
    import form_boxes as FB
    boxes = []
    for b in page.get("boxes") or []:
        r = tuple(float(b[k]) for k in ("x0", "x1", "top", "bottom"))
        if r[1] - r[0] >= 15 and r[3] - r[2] >= 8 and not any(
                max(abs(p - q) for p, q in zip(r, o)) <= 2 for o in boxes):
            boxes.append(r)
    if not 4 <= len(boxes) <= 200:
        return []

    def holds(a, b):
        return a is not b and a[0] <= b[0] + 2 and a[1] >= b[1] - 2 and a[2] <= b[2] + 2 and a[3] >= b[3] - 2
    boxes = [a for a in boxes if not any(holds(a, b) for b in boxes)]     # a frame round cells

    def touch(a, b):
        over_x, over_y = min(a[1], b[1]) - max(a[0], b[0]), min(a[3], b[3]) - max(a[2], b[2])
        return (over_x >= -2 and over_y > 4) or (over_y >= -2 and over_x > 8)
    blocks, left = [], list(boxes)
    while left:
        run = [left.pop()]
        for a in run:
            near = [b for b in left if touch(a, b)]
            run += near
            left = [b for b in left if b not in near]
        blocks.append(run)
    words = [w for w in page.get("words") or [] if str(w.get("text", "")).strip()]
    hs = [tuple(map(float, e[:3])) for e in (page.get("edges") or {}).get("h") or []]

    def lines_of(ws):
        out = []
        for y in sorted(w["bottom"] for w in ws):
            if not out or y - out[-1] > 3:
                out.append(y)
        return out
    panels = []
    for run in blocks:
        x0, x1 = min(b[0] for b in run), max(b[1] for b in run)
        top, bot = min(b[2] for b in run), max(b[3] for b in run)
        # rules running on past the last cell: its outer edge was not found
        on = [(a, b) for a, b, y in hs if top - 3 <= y <= bot + 3 and a < x1 and b > x0]
        wide = [b for a, b in on if b > x1 + 15 and a >= x0 - 4] if len(run) >= 3 else []
        if len(wide) >= 3 and max(wide) - min(wide) <= 6:
            run, x1 = run + [(x1, max(wide), top, bot)], max(wide)
        hit = [w for w in words if min(w["x1"], x1) - max(w["x0"], x0) > 1 and top < (w["top"] + w["bottom"]) / 2 < bot]
        if not hit or any(w["x0"] < x0 - 2 or w["x1"] > x1 + 2 for w in hit):
            continue
        lines = lines_of(hit)
        if len(lines) < 2 or sum(ch.isalpha() for w in hit for ch in str(w["text"])) < 6:
            continue
        cols, rows = {round(b[0] / 4) for b in run}, {round(b[2] / 4) for b in run}
        panels.append({"x0": x0, "x1": x1, "top": top, "bottom": bot, "word_ids": [w["id"] for w in hit],
                       "_lines": lines, "_table": len(cols) >= 2 and len(rows) >= 3 and len(run) >= 6})
    bands = []
    for p in sorted(panels, key=lambda q: (q["top"], q["x0"])):
        for band in bands:
            if all(min(p["bottom"], q["bottom"]) - max(p["top"], q["top"])
                   >= 0.5 * min(p["bottom"] - p["top"], q["bottom"] - q["top"])
                   and (p["x0"] >= q["x1"] + 4 or p["x1"] <= q["x0"] - 4) for q in band):
                band.append(p)
                break
        else:
            bands.append([p])

    def uneven(p, q):
        off = [y for y in p["_lines"] if min(abs(y - z) for z in q["_lines"]) > 1.5]
        return 2 * len(off) >= len(p["_lines"])
    taken, got = {i for p in panels for i in p["word_ids"]}, []
    for b in bands:
        if not any(q["_table"] for q in b):
            continue
        ok = any(uneven(p, q) and uneven(q, p) for p in b for q in b if p is not q)
        top, bot = min(q["top"] for q in b if q["_table"]), max(q["bottom"] for q in b if q["_table"])
        x0, x1 = min(q["x0"] for q in b), max(q["x1"] for q in b)
        level = [w for w in words if w["id"] not in taken and top - 2 < (w["top"] + w["bottom"]) / 2 < bot + 2]
        sides = [[w for w in level if w["x1"] <= x0 - 4], [w for w in level if w["x0"] >= x1 + 4]]
        for ws in sides:
            n = lines_of(ws)
            if len(n) >= 3 and 2 * sum(str(w["text"]).endswith(":") for w in ws) > len(n):
                b.append({"x0": min(w["x0"] for w in ws), "x1": max(w["x1"] for w in ws), "top": top, "bottom": bot,
                          "word_ids": [w["id"] for w in ws], "_lines": n, "_table": False})
                ok = True
                level = [w for w in level if w not in ws]
        if len(b) >= 2 and ok and not level:
            got.append(sorted(b, key=lambda q: q["x0"]))
    bands = got
    if bands and (FB.has_widget_values(page) or BF.regions(page) or AL.regions(page)):
        return []                        # a form: its boxes are its fields
    return bands


GAP_PANEL_LINES = 12             # printed lines each side of a white gap must hold: over a few
                                 # lines wrapped labels alone look like another pitch
GAP_FIGURE_OWN_LINE = True       # RUN T21 7B (run 96; ON run 106): a figure is "alone" for `named_across`
                                 # only when no letter word of its OWN side shares its printed
                                 # line (a marker set between two words of a heading was split
                                 # off by the 3 pt bottom grouping and refused a real gutter)
PANEL_COUNTED_IDS = True         # RUN T21 7B (run 96; ON run 106): a panel's word counted with a cell by
                                 # design (`counted_ids`: a date range's dash) is placed; it
                                 # was missed, and the whole band fell back to the page layout
PANEL_PROSE_TAIL = True          # RUN T21 7B (run 96; ON run 106): `_prose_tails` - the last line of a
                                 # paragraph the page leaves out does not veto a panel layout
OUTER_REACH = True               # RUN T21 7B (run 97; ON run 106): `_outer_figures` moves a panel's edge
                                 # figures to the last column that reaches their printed edge,
                                 # not to a column only a cell left of them holds
NESTED_GAP_PANELS = True         # RUN T21 7B (run 101; ON run 106): a panel beside a white gap that itself
                                 # holds a white gap by the same test (`_gap_bands` on its own
                                 # words) is laid out as panels too, one level deep: a table and
                                 # a chart legend set side by side inside one panel no longer
                                 # share one table region
NESTED_GAP_DEPTH = 1
OUTER_DIGIT_EDGE = True          # RUN T21 7B (run 103): `_outer_figures` measures a figure's
                                 # right edge at its last DIGIT - a trailing percent sign hangs
                                 # past the digits of the plain figures printed in its column,
                                 # and moved `41%` off `13` into the next table's column
# relative advance widths of a proportional face (per 1 em), for the share of a
# word's printed width its trailing sign takes; other characters count as a digit
_CHAR_EM = {"%": 0.889, ",": 0.278, ".": 0.278, " ": 0.278, "-": 0.333, "(": 0.333, ")": 0.333}


def _digit_edge(text, x0, x1) -> float:
    """RUN T21 7B (run 103): the right edge of a figure's DIGITS - its printed
    right edge less the share of its width its trailing percent signs take
    (estimated by relative advance widths). Any other figure: its right edge."""
    t = str(text or "").rstrip()
    k = len(t) - len(t.rstrip("%"))
    if not k or not t.rstrip("%") or not any(ch.isdigit() for ch in t):
        return x1
    total = sum(_CHAR_EM.get(ch, 0.556) for ch in t)
    return x1 - (x1 - x0) * (k * _CHAR_EM["%"]) / total


def _gap_bands(page, furniture=(), one_way=False) -> list:
    """RUN T21 (P1 item 2): two panels set side by side with nothing drawn
    round them - a WHITE GAP no word crosses from the first line to the last.

    TRIGGER: over one run of the page's height a vertical strip, wider than
    the page's column gap, holds no word and no drawn rule crosses it (a
    ruled form or table is one block); each side of it holds
    GAP_PANEL_LINES printed lines or more and words with letters; and the two
    sides are set at DIFFERENT line pitches - half of each side's lines, or
    more, are level with no line of the other once the tilt of a scan (the
    median offset) is taken off. A table's columns and a form's
    label/value pairs print their lines level, so they are never cut; nor is
    a block where a line of figures alone on one side stands beside text of the
    other, or has no text above it on its own side: the other side names it. The
    page's repeated header and footer lines (`furniture`, line ids) belong to
    the page, never to a panel.
    Same form as `_panel_bands` (one band at most; the tallest).
    `one_way` (RUN T21 7B run 101, nested panels only): inside a panel the
    page already set apart, one side at its own pitch is enough (a chart
    legend printed at the table's pitch beside it).
    Text-layer pages only for now: on two tilted scans the sides' level lines
    were paired wrongly (docs/T21_PROGRESS.md, run 14)."""
    import answer_lines as AL
    import boxed_form as BF
    import form_boxes as FB
    off_page = set()
    for ln in page.get("lines") or []:
        if ln["id"] in furniture:
            off_page.update(ln["word_ids"])
    words = [w for w in page.get("words") or [] if str(w.get("text", "")).strip()
             and w["id"] not in off_page]
    if len(words) < 40 or page.get("ocr"):
        return []
    gap = max(G.gutter(page), 8.0)
    x_lo, x_hi = min(w["x0"] for w in words), max(w["x1"] for w in words)

    def lines_of(ws):
        out = []
        for y in sorted(w["bottom"] for w in ws):
            if not out or y - out[-1] > 3:
                out.append(y)
        return out

    rules = [tuple(map(float, e[:3])) for e in (page.get("edges") or {}).get("h") or []]
    for b in page.get("boxes") or []:
        rules += [(float(b["x0"]), float(b["x1"]), float(b[k])) for k in ("top", "bottom")]
    tol = max(1.5, 0.2 * statistics.median(
        [float(w.get("size") or (w["bottom"] - w["top"])) for w in words]))

    def uneven(p, q):
        # a tilted scan shifts every line of one side by ONE offset: that is
        # taken off first, so a tilted table stays a table
        q = [y for y in q if p[0] - 20 <= y <= p[-1] + 20] or q
        near = [min((z - y for z in q), key=abs) for y in p if q[0] - 20 <= y <= q[-1] + 20]
        if len(near) < GAP_PANEL_LINES:
            return False
        tilt = statistics.median(near)
        return 2 * sum(1 for d in near if abs(d - tilt) > tol) >= len(near)

    def named_across(p, q):
        """A line of p holding figures alone, on one printed line with text of
        q or with no text above it in p: a value whose label stands across
        the gap (or an axis beside its chart)."""
        import printed_rows as PR
        said = [w for w in q if any(ch.isalpha() for ch in str(w["text"]))]
        own = [w for w in p if any(ch.isalpha() for ch in str(w["text"]))]
        for y in lines_of(p):
            ln = [w for w in p if abs(w["bottom"] - y) <= 3]
            if any(ch.isdigit() for w in ln for ch in str(w["text"])) and not any(
                    ch.isalpha() for w in ln for ch in str(w["text"])):
                if GAP_FIGURE_OWN_LINE and any(PR.same_line(w, x) for w in own for x in ln):
                    continue             # its own side prints text on its line: not alone
                if any(PR.same_line(w, ln[0]) for w in said) or not any(
                        w["bottom"] <= ln[0]["top"] + tol for w in own):
                    return True
        return False
    best = None
    starts = sorted({round(w["x0"], 1) for w in words})
    for x in starts:                       # the right panel's left edge
        if not x_lo + 0.2 * (x_hi - x_lo) <= x <= x_hi - 0.2 * (x_hi - x_lo):
            continue
        cross = sorted([(w["top"], w["bottom"]) for w in words if w["x0"] < x - 0.5 and w["x1"] > x - gap]
                       + [(y, y) for x0, x1, y in rules if x0 < x - gap and x1 > x])
        edges = [0.0] + [v for t in cross for v in t] + [1e9]
        for top, bot in zip(edges[::2], edges[1::2]):
            inside = [w for w in words if w["top"] >= top - 1 and w["bottom"] <= bot + 1]
            left = [w for w in inside if w["x1"] <= x - gap]
            right = [w for w in inside if w["x0"] >= x - 0.5]
            if not left or not right:
                continue
            # the block starts where both sides have begun: a title printed
            # over one side only is the page's, not the panel's
            start = max(min(w["top"] for w in left), min(w["top"] for w in right)) - 2
            left = [w for w in left if w["top"] >= start]
            right = [w for w in right if w["top"] >= start]
            a, b = lines_of(left), lines_of(right)
            if min(len(a), len(b)) < GAP_PANEL_LINES or not (uneven(a, b) and uneven(b, a) or one_way and (
                    uneven(a, b) or uneven(b, a))):
                continue
            if min(sum(any(ch.isalpha() for ch in str(w["text"])) for w in ws) for ws in (left, right)) < 8:
                continue
            if named_across(left, right) or named_across(right, left):
                continue
            score = (min(len(a), len(b)), x - max(w["x1"] for w in left))
            if best is None or score > best[0]:
                best = (score, left, right)
    if best is None or FB.has_widget_values(page) or BF.regions(page) or AL.regions(page):
        return []
    return [[{"x0": min(w["x0"] for w in ws), "x1": max(w["x1"] for w in ws),
              "top": min(w["top"] for w in ws), "bottom": max(w["bottom"] for w in ws),
              "word_ids": [w["id"] for w in ws], "_gap": True} for ws in best[1:]]]


def _bands_within(bands, panels) -> bool:
    """RUN T21 (P2): every drawn panel lies whole inside one side of the white
    gap. The boxes are then the first lines of two longer panels (a fee list
    ruled only under its headings): cut out alone, they left the rest of both
    panels to be read across."""
    sides = [set(p["word_ids"]) for p in panels]
    return all(any(set(q["word_ids"]) <= s for s in sides) for band in bands for q in band)


def _sub_page(page, words, tag, keep_lines=None, keep_removed=True):
    """A page holding only `words`: untouched lines keep their ids; the rest
    are formed again from their words (ids tagged). RUN T11 R1: a box cut
    out of the page (`keep_removed=False`) does not carry the page's removed
    words - they are reported once, by the rest of the page, never as words
    the box failed to place."""
    import perception as P
    ids = {w["id"] for w in words}
    keep = [ln for ln in (keep_lines or []) if
            ln["word_ids"] and all(i in ids for i in ln["word_ids"])]
    used = {i for ln in keep for i in ln["word_ids"]}
    rest = [w for w in words if w["id"] not in used]
    new = P._lines_for(rest, page["page"]) if rest else []
    for k, ln in enumerate(new):
        ln["id"] = f"p{page['page']}{tag}l{k}"
    lines = sorted(keep + new, key=lambda ln: (ln.get("top", 0), ln.get("x0", 0)))
    sub = {k: v for k, v in page.items() if k not in ("lines", "words", "_by_id",
                                                      "side_split", "_body_size")}
    if not keep_removed:
        sub["removed"] = []
    sub["side_split"] = None
    sub["words"] = list(words)
    sub["lines"] = lines
    return sub


def _level_rows(panels, by_word) -> dict:
    """RUN T21: sheet rows for two panels set beside a white gap: lines printed
    LEVEL share a sheet row; between two such rows each panel's other lines
    follow one another with no empty row, so a panel reads top to bottom and
    text printed side by side stays side by side.
    (id(panel's cells) -> (its own row -> row of the band))"""
    seqs = []
    for cells in panels:
        ys = dict()
        for c in cells:
            for i in (c.get("word_ids") or [])[:1]:
                if i in by_word:
                    ys.setdefault(c["row"], []).append(by_word[i]["bottom"])
        rows = sorted(set(c["row"] for c in cells))
        seqs.append([(r, min(ys[r]) if r in ys else None) for r in rows])
    out = [dict() for _ in seqs]
    at, a, b = 0, 0, 0
    if len(seqs) == 2:
        left, right = seqs
        # the tilt of a scan (the median offset between the sides) and a fifth
        # of the text size are allowed for, as `_gap_bands` does
        ry = [y for _r, y in right if y is not None]
        near = [min((z - y for z in ry), key=abs) for _r, y in left if y is not None] if ry else []
        used = [by_word[i] for cs in panels for c in cs for i in c.get("word_ids") or [] if i in by_word]
        tol = max(1.5, 0.2 * statistics.median([w["bottom"] - w["top"] for w in used])) if used else 1.5
        tilt = statistics.median(near) if near else 0.0
        tilt = tilt if abs(tilt) > 1.5 else 0.0
        while True:
            hit = None                   # the next pair of lines printed level
            for i in range(a, len(left)):
                j = next((j for j in range(b, len(right)) if left[i][1] is not None
                          and right[j][1] is not None and abs(right[j][1] - left[i][1] - tilt) <= tol), None)
                if j is not None:
                    hit = (i, j)
                    break
            i, j = hit or (len(left), len(right))
            for k, (r, _y) in enumerate(left[a:i]):
                out[0][r] = at + k
            for k, (r, _y) in enumerate(right[b:j]):
                out[1][r] = at + k
            at += max(i - a, j - b)
            if hit is None:
                break
            out[0][left[i][0]] = out[1][right[j][0]] = at
            at, a, b = at + 1, i + 1, j + 1
    else:
        for seq, o in zip(seqs, out):
            o.update((r, k) for k, (r, _y) in enumerate(seq))
    return dict((id(cells), o) for cells, o in zip(panels, out))


def _outer_figures(cells, by_word) -> int:
    """RUN T21 (P2): the figures printed on a panel's OUTER right edge stand
    in its last column. No text of the panel starts right of them, so the
    column is theirs whatever the lines between hold; a line of three pieces
    had pushed some of them one column further than the rest. Three figures or
    more on the edge, each the last cell of its row."""
    def span(c):
        ws = [by_word[i] for i in c.get("word_ids") or [] if i in by_word]
        return (min(w["x0"] for w in ws), max(w["x1"] for w in ws)) if ws else None
    at = [(span(c), c) for c in cells]
    at = [(x, c) for x, c in at if x is not None]
    # run 103: a figure's edge is its last digit (`41%` stands with `13`)
    figs = [(_digit_edge(c.get("text"), x[0], x[1]) if OUTER_DIGIT_EDGE else x[1], c) for x, c in at
            if isinstance(c.get("value"), (int, float)) and not isinstance(c.get("value"), bool)
            and not any(o is not c and o["row"] == c["row"] and o["col"] > c["col"] for o in cells)]
    if len(figs) < 3:
        return 0
    edge = max(x for x, _c in figs)
    outer = [c for x, c in figs if edge - x <= 1.5 and (c.get("colspan") or 1) == 1]
    if len(outer) < 3 or any(x[0] > edge for x, _c in at):
        return 0
    if OUTER_REACH:
        # run 98: the furthest column the outer figures THEMSELVES hold. A
        # cell that is no outer figure (a marker set between two headings,
        # placed in a column of its own) gives the figures no column to move
        # to; and a heading printed over the figures it heads (inside their
        # printed band, in a column a figure leaves, no cell of its row in the
        # columns it crosses) moves with them, so a heading never stands
        # apart from its figures
        lo = min(span(c)[0] for c in outer)
        last = max(c["col"] for c in outer)
        left_from = {c["col"] for c in outer if c["col"] != last}
        heads = [c for x, c in at
                 if c.get("kind") == "header" and c["col"] in left_from
                 and (c.get("colspan") or 1) == 1
                 and x[0] >= lo - 1.5 and x[1] <= edge + 1.5
                 and not any(o is not c and o["row"] == c["row"] and c["col"] < o["col"] <= last
                             for o in cells)]
    else:
        last = max(c["col"] + (c.get("colspan") or 1) - 1 for c in cells)
        heads = []
    moved = sum(c["col"] != last for c in outer)
    for c in outer + heads:
        c["col"] = last
    return moved


def _prose_tails(placed, lines, whole_out) -> set:
    """RUN T21 7B (run 96): the words of a line `placed` leaves out as a
    PARAGRAPH that goes on from a line the page's own layout also leaves out:
    the printed line directly above it (its top within 1.5 line heights of
    that line's top, starting within one line height of the same left edge),
    every word of which `whole_out` holds. The page's own layout kept such a
    last line of a left-out paragraph as a stray cell; it does not veto a
    layout that leaves the paragraph out whole."""
    out = set()
    for e in placed["excluded"]:
        if not str(e.get("reason", "")).startswith("paragraph") or not e.get("line_id"):
            continue
        ln = next((x for x in lines if x["id"] == e["line_id"]), None)
        if not ln:
            continue
        h = max(1.0, float(ln["bottom"]) - float(ln["top"]))
        above = [x for x in lines if x is not ln and 0 < float(ln["top"]) - float(x["top"]) <= 1.5 * h
                 and abs(float(x["x0"]) - float(ln["x0"])) <= h]
        if above and all(set(x["word_ids"]) <= whole_out for x in above):
            out.update(ln["word_ids"])
    return out


def _place_panel(sub, p, order, depth):
    """One panel's own layout. With NESTED_GAP_PANELS, a gap panel that
    holds a white gap of its own (the same `_gap_bands` test on its words
    alone) is laid out as panels in turn, at most NESTED_GAP_DEPTH levels
    below the page; otherwise, or when that nested layout refuses, the
    panel's plain layout."""
    plan = G.fallback_plan(sub, None, known_furniture=set())
    if NESTED_GAP_PANELS and p.get("_gap") and depth < NESTED_GAP_DEPTH:
        inner = _gap_bands(sub, one_way=True)
        if inner:
            return _place_with_panels(sub, inner, order, [], None, set(), None, (), plan,
                                      depth=depth + 1)
    return place_page(sub, plan, order, [])


def _place_with_panels(page, bands, order, prev_tables, prev_fb, known, strip, header_keys,
                       plan, depth=0):
    """place_page for a page with boxes printed side by side (see above).
    A band is laid out side by side only when every box places ALL its
    words (nothing left out as a paragraph, a side panel or furniture);
    otherwise that band stays in the page's own layout. With no band left,
    the page is placed exactly as before."""
    by_word = {w["id"]: w for w in page["words"]}
    laid = []
    for bi, band in enumerate(sorted(bands, key=lambda b: min(p["top"] for p in b))):
        got_band = []
        for pi, p in enumerate(band):
            sub = _sub_page(page, [by_word[i] for i in p["word_ids"] if i in by_word],
                            (f"{page.get('_panel_tag', '')}n{depth}" if depth else "")
                            + f"b{bi}x{pi}", keep_removed=False)
            if NESTED_GAP_PANELS:
                sub["_panel_tag"] = f"b{bi}x{pi}"   # nested ids never repeat the outer ones
            got = _place_panel(sub, p, order, depth)
            placed_ids = {i for c in got["cells"] for i in (
                (c.get("counted_ids") if PANEL_COUNTED_IDS else None) or c.get("word_ids") or [])}
            if p.get("_gap"):
                # a panel beside a white gap may hold paragraphs: left out and
                # listed like any page's; any other word must be placed
                by_l = {ln["id"]: ln for ln in sub["lines"]}
                for e in got["excluded"]:
                    ids = e.get("word_ids") or (by_l.get(e.get("line_id")) or {}).get("word_ids") or []
                    placed_ids.update(ids)
                    e["word_ids"] = list(ids)
                    e.pop("line_id", None)
            if got["excluded"] and not p.get("_gap") or not set(p["word_ids"]) <= placed_ids | {
                    i for i in p["word_ids"] if not str(by_word.get(i, {}).get("text", "")).strip()}:
                got_band = None
                break
            got_band.append(got)
        if got_band:
            laid.append((band, got_band))
    if not laid:
        return place_page(page, plan, order, prev_tables)
    bands = [b for b, _g in laid]
    in_panel = {i for band in bands for p in band for i in p["word_ids"]}
    main = _sub_page(page, [w for w in page["words"] if w["id"] not in in_panel], "m",
                     keep_lines=page["lines"])
    # RUN T11 R1: a table can continue the previous page's last table only
    # when it is the first thing printed on its page; a box printed above the
    # rest of the page means it is not (its own heading is simply elsewhere)
    m_top = min((ln.get("top", 0) for ln in main["lines"]), default=None)
    boxed_above = m_top is not None and any(
        min(p["top"] for p in band) < m_top for band in bands)
    mplan = G.fallback_plan(main, None if boxed_above else prev_fb, known_furniture=known)
    if strip:
        mplan = _strip_furniture_from_plan(mplan, main, strip, header_keys)
    import copy as _copy
    trial_prev = _copy.deepcopy(prev_tables)
    placed = place_page(main, mplan, order, trial_prev)

    def _left_out(pl):
        ids = set()
        for e in pl["excluded"]:
            ids.update(e.get("word_ids") or [])
            if e.get("word_id"):
                ids.add(e["word_id"])
            if e.get("line_id"):
                ln = next((x for x in pl.get("_lines", []) if x["id"] == e["line_id"]), None)
                ids.update(ln["word_ids"] if ln else [])
        return ids
    placed["_lines"] = main["lines"]
    whole = place_page(page, plan, order, _copy.deepcopy(prev_tables))
    whole["_lines"] = page["lines"]
    def _prose_sets(cs):
        return {frozenset(c.get("word_ids") or []) for c in cs
                if _prose_cell(c.get("text") or c.get("value"))}
    was = _prose_sets(whole["cells"])
    prose_new = bool((_prose_sets(placed["cells"]) | _prose_sets(
        [c for _b, gs in laid for g in gs for c in g["cells"]])) - was)
    if any(p.get("_gap") for band in bands for p in band):
        prose_new = False                # each panel's lines are read as printed
    more = _left_out(placed) - _left_out(whole)
    if more and PANEL_PROSE_TAIL:
        more -= _prose_tails(placed, main["lines"], _left_out(whole))
    if more or prose_new:
        # the rest of the page, with the boxes cut out, leaves out words the
        # page's own layout keeps, or a cell now reads as a sentence (a row of
        # checkbox captions joined into one cell - the paragraph rule would
        # take it out): the page is laid out as before
        return place_page(page, plan, order, prev_tables)
    prev_tables[:] = trial_prev
    placed.pop("_lines", None)
    # RUN T11 R1: what the NEXT page may continue is what was placed here,
    # i.e. the rest of the page's last table - never a table of the whole-
    # page plan that was laid out in boxes instead
    _mt = [r for r in mplan.get("regions") or [] if r.get("kind") == "table"]
    placed["_next_fb"] = _mt[-1] if _mt else None
    cells = placed["cells"]
    excluded = list(placed["excluded"])
    m_by_line = {ln["id"]: ln for ln in main["lines"]}
    region_top = []
    for r in placed["regions"]:
        tops = [m_by_line[i]["top"] for i in r.get("line_ids") or [] if i in m_by_line]
        row = min((c["row"] for c in cells if c.get("_rid") == r.get("id")), default=None)
        if tops and row is not None:
            region_top.append((min(tops), row))
    excluded += [e for _b, gs in laid for g in gs for e in g["excluded"]]
    for band in bands:
        btop = min(p["top"] for p in band)
        after = [row for top, row in region_top if top > btop]
        at = min(after) if after else (max([c["row"] for c in cells] + [-2]) + 2)
        col, height, pcells = 0, 0, []
        level = _level_rows([g["cells"] for g in dict((id(b), g) for b, g in laid)[id(band)]],
                            by_word) if all(p.get("_gap") for p in band) else None
        for pi, got in enumerate(dict((id(b), g) for b, g in laid)[id(band)]):
            if not got["cells"]:
                continue
            for c in got["cells"]:
                # run 102: which panel a cell was laid out in (outer first)
                c["_panel_key"] = f"{bands.index(band)}x{pi}/" + str(c.get("_panel_key") or "")
            if level:
                _outer_figures(got["cells"], by_word)
            width = max(c["col"] for c in got["cells"]) + 1
            # RUN T11 R1: a box's rows are its printed lines in order, with no
            # empty row of its own (one box's layout puts a blank row under
            # its title, its neighbour's does not), so the n-th line of every
            # box of the band is on the same sheet row
            used_rows = sorted({c["row"] for c in got["cells"]})
            rank = level[id(got["cells"])] if level else dict(
                (r, k) for k, r in enumerate(used_rows))
            for c in got["cells"]:
                c["row"] = rank[c["row"]]
                c["col"] += col
                c["_panel"] = True
                pcells.append(c)
            height = max(height, max(c["row"] for c in got["cells"]) + 1)
            col += width + 1                  # one spacer column between boxes
        if not pcells:
            continue
        for c in cells:
            if c["row"] >= at:
                c["row"] += height + 1
        region_top = [(t, r + height + 1 if r >= at else r) for t, r in region_top]
        for c in pcells:
            c["row"] += at
        cells += pcells
    placed["cells"] = cells
    placed["excluded"] = excluded
    return placed


def _kept_header_after_continued_table(regions, page, by_line, prev_tables) -> list:
    """RUN T10 (5.2): a running header is kept ONCE, at its first place - but
    never inside a table. When that first place is the top of a page whose
    first table CONTINUES the table the page before ended with (marked
    continued, or its heading line repeats that table's heading), the header
    would sit between the table's rows and their continuation; it is placed
    right after that table instead (still on its first page, same words).
    Only regions made entirely of kept running-header lines move."""
    ids = page.get("_kept_header_ids") or set()
    if not ids or not prev_tables:
        return regions
    prev = prev_tables[-1]
    if prev.get("page") != page["page"] - 1 or not prev.get("last_on_page"):
        return regions
    ti = next((k for k, r in enumerate(regions) if r.get("kind") == "table"), None)
    if not ti:
        return regions
    head = [k for k in range(ti) if regions[k].get("line_ids")
            and all(i in ids for i in regions[k]["line_ids"])]
    if len(head) != ti:
        return regions                      # something else is printed before the table
    t = regions[ti]
    hid = [i for i in t.get("header_line_ids") or [] if i in by_line]
    cont = bool(t.get("continued")) or (
        bool(hid) and prev.get("header_key") is not None
        and _header_key(by_line[hid[0]]) == tuple(prev.get("header_key")))
    if not cont:
        return regions
    moved = [regions[k] for k in head]
    for r in moved:
        r["_moved_after_continued_table"] = True
    return [regions[ti]] + moved + regions[ti + 1:]


def _hidden_tags(page):
    """RUN T8 (stage 3b): (page, [(line id, words)]) - the words drawn in
    white that OPEN a line and are followed on it by printed words (a short
    tag in the margin, beside or under a label: `Tag  Current assets:`)
    are taken off a copy of the line; the page is returned unchanged when
    there are none. A line that is only white words keeps them."""
    by = {w["id"]: w for w in page.get("words") or []}
    tags, new_lines = [], []
    for ln in page.get("lines") or []:
        ws = [by[i] for i in ln["word_ids"] if i in by]
        ws.sort(key=lambda w: w["x0"])
        k = 0
        while k < len(ws) and G.hidden_tag(ws[k], page):
            k += 1
        # RUN T21 (P1, E2): a tag stands beside PRINTED words. White words
        # that run on in white (`Loan` + `Costs` on a bar whose fill is not a
        # drawn box, a callout's sentence) are one heading or sentence: taking
        # the first short words off it made one cell per word and moved every
        # heading of that row off its figures.
        if 0 < k < len(ws) and G.tag_beside(ws[k - 1], ws[k], page):
            rest = ws[k:]
            tags.append((ln["id"], ws[:k]))
            new_lines.append(dict(ln, word_ids=[w["id"] for w in rest],
                                  text=" ".join(w["text"] for w in rest),
                                  x0=min(w["x0"] for w in rest)))
        else:
            new_lines.append(ln)
    if not tags:
        return page, []
    return dict(page, lines=new_lines), tags


def _place_margin_tags(page, cells, tags, order) -> None:
    """Each tag in column A of the row its line's words were placed on;
    every other cell of the page one column to the right. A tag whose line
    placed nothing goes on the row after the page's last row."""
    sizes = [ln["size"] for ln in page["lines"] if ln.get("size")]
    body = statistics.median(sizes) if sizes else 10.0
    by_line = {ln["id"]: ln for ln in page["lines"]}
    row_of = {}
    for c in cells:
        for wid in c.get("word_ids") or []:
            row_of.setdefault(wid, c["row"])
    for c in cells:
        c["col"] += 1
    last = max((c["row"] for c in cells), default=-1)
    for lid, ws in tags:
        ln = by_line.get(lid)
        r = next((row_of[w] for w in (ln or {}).get("word_ids") or [] if w in row_of), None)
        if r is None:
            last += 1
            r = last
        cell = _cell(r, 0, ws, body, order)
        cell["reason"] = "a tag drawn in white in the margin (kept in its own column)"
        cells.append(cell)


def _include_paragraphs() -> bool:
    """INCLUDE_PARAGRAPHS (RUN T8, default off): copy paragraph text."""
    try:
        import llm_contract as C
        return bool(C.setting("INCLUDE_PARAGRAPHS", False))
    except Exception:
        return False


def _subtitle_follows(reg, regions, by_line) -> bool:
    """RUN T7: no blank row between a TITLE and the line printed directly
    under it as its subtitle - the next region's first line starts at the
    title's left edge (within 4 pt), in a smaller size, less than half the
    title's size below it (the first line printed below the title, whatever
    region it belongs to). The page prints them as one heading block.
    TRIGGER: that geometry after a `title` region. WRONG FIRE: a first
    field line set tight under a title at its left edge (it then follows
    the title without the blank row)."""
    if reg.get("kind") != "title":
        return False
    lines = [by_line[i] for i in reg.get("line_ids") or [] if i in by_line]
    if not lines:
        return False
    last = max(lines, key=lambda ln: ln["bottom"])
    later = [r for r in regions if r is not reg and r.get("kind") not in EXCLUDED_KINDS
             and any(i in by_line for i in r.get("line_ids") or [])]
    nxt = [by_line[i] for r in later for i in r["line_ids"]
           if i in by_line and by_line[i]["top"] >= last["bottom"] - 1.0]
    if not nxt:
        return False
    sub = min(nxt, key=lambda ln: ln["top"])
    size = float(last.get("size") or 10)
    return (abs(sub["x0"] - last["x0"]) <= 4.0 and float(sub.get("size") or size) < 0.9 * size
            and sub["top"] - last["bottom"] < 0.5 * size)


def _rules_to_cells(page, plan, cells):
    """Underline (a short stroke just under a cell's words), a subtotal's
    rule (a bottom border, double where two are drawn) and thick rules
    (1.5 pt+, 30% of the page) on the row printed above. RUN T16: a rule of
    a grid - meeting a vertical one, or one of many ruled alike down the
    page - and a rule much wider than the words is no underline."""
    rules = page.get("rules") or []
    if not rules:
        return
    by_word = {w["id"]: w for w in page["words"]}
    width = float(page.get("width") or 612)
    rows_bottom = {}
    verticals = (page.get("edges") or {}).get("v") or []

    def grid_rule(x0, x1, y):
        if any(min(y0, y1) - 2 <= y <= max(y0, y1) + 2 and (abs(x - x0) <= 2 or abs(x - x1) <= 2 or x0 < x < x1)
               for y0, y1, x in verticals):
            return True
        alike = sorted({round(r[2]) for r in rules if abs(r[0] - x0) <= 2 and abs(r[1] - x1) <= 2})
        steps = [b - a for a, b in zip(alike, alike[1:])]
        return len(alike) >= 5 and statistics.pstdev(steps) <= 2
    for c in cells:
        ws = [by_word[i] for i in c.get("word_ids") or [] if i in by_word]
        if not ws:
            continue
        x0, x1 = min(w["x0"] for w in ws), max(w["x1"] for w in ws)
        bot = max(w["bottom"] for w in ws)
        rows_bottom.setdefault(c["row"], []).append(bot)
        size = float(ws[0].get("size") or 10)
        figure = isinstance(c.get("value"), (int, float)) and not isinstance(c.get("value"), bool) \
            and c.get("role") != "header"
        near = [r for r in rules if r[3] < 1.5 and -0.5 <= r[2] - bot <= (0.6 * size if figure else 3)
                and min(r[1], x1) - max(r[0], x0) >= 0.8 * (x1 - x0) and not grid_rule(*r[:3])]
        if not near:
            continue
        if figure:
            if any(r[1] - r[0] <= 3 * (x1 - x0) + 20 for r in near):
                two = any(1 <= abs(a[2] - b[2]) <= 4 for a in near for b in rules if b[3] < 1.5
                          and abs(a[0] - b[0]) <= 2 and abs(a[1] - b[1]) <= 2)
                c["border_bottom"] = "double" if two else "thin"
        elif any(r[1] - r[0] <= 1.15 * (x1 - x0) + 4 for r in near):
            c["underline"] = True
    for rx0, rx1, y, th in rules:
        if th >= 1.5 and rx1 - rx0 >= 0.3 * width:
            above = [(r, max(b)) for r, b in rows_bottom.items() if max(b) <= y]
            if above:
                r = max(above, key=lambda t: t[1])[0]
                for c in cells:
                    if c["row"] == r:
                        c["border_bottom"] = "thick"


# ══════════════════════════════════════════════════════════════════════════
# 3f — verification, independent of the plan
# ══════════════════════════════════════════════════════════════════════════

def verify(page, plan, placed, fallback=None) -> list:
    """Flags (sentences) about a placed page. Never changes a value and
    never marks one Low: what it finds is said, for a person to look at."""
    flags = []
    kept = set()
    excl_lines = {e["line_id"] for e in placed["excluded"] if e.get("line_id")}
    excl_words = {i for e in placed["excluded"] for i in e.get("word_ids") or []}
    for ln in page["lines"]:
        if ln["id"] not in excl_lines:
            kept.update(i for i in ln["word_ids"] if i not in excl_words)
    count = {}
    for c in placed["cells"]:
        for i in c.get("counted_ids", c.get("word_ids") or []):
            count[i] = count.get(i, 0) + 1
    by_word = {w["id"]: w for w in page["words"]}
    moved = set(placed.get("moved_ids") or ())      # placed on the page before
    lost = [i for i in kept if count.get(i, 0) == 0 and i not in moved]
    placed["unplaced"] = [by_word[i]["text"] for i in sorted(lost) if i in by_word]
    twice = [i for i, n in count.items() if n > 1]
    if lost:
        flags.append(f"page {page['page']}: {len(lost)} printed word(s) not placed: "
                     + " ".join(by_word[i]["text"] for i in sorted(lost)[:12] if i in by_word))
    if twice:
        flags.append(f"page {page['page']}: {len(twice)} word(s) placed more than once: "
                     + " ".join(by_word[i]["text"] for i in sorted(twice)[:12] if i in by_word))
    for c in placed["cells"]:
        if any(by_word.get(i, {}).get("lost_glyph") for i in c.get("word_ids") or []):
            # RUN T6 C: never a shortened value passed silently
            c["unreadable_glyph"] = True
            flags.append(f"page {page['page']} {_a1(c['row'], c['col'])}: a character printed "
                         f"before '{c.get('text')}' cannot be read from the text layer (it may "
                         f"be covered by something drawn over it); the value may be incomplete")
        if c.get("glued"):
            flags.append(f"page {page['page']} {_a1(c['row'], c['col'])}: two figures in one "
                         f"cell ({c['text']}) - kept as text, not read as one number")
        elif isinstance(c.get("value"), str) and sum(
                1 for t in c["value"].split() if G.is_amount(t)) >= 2:
            flags.append(f"page {page['page']} {_a1(c['row'], c['col'])}: two figures in one "
                         f"cell ({c['value']})")
        if c.get("truncated"):
            flags.append(f"page {page['page']} {_a1(c['row'], c['col'])}: text longer than "
                         f"a spreadsheet cell holds; cut at {EXCEL_CELL_MAX} characters")
    if fallback is not None and plan.get("source") == "model":
        flags += disagreement(page, plan, fallback)
    for reg in placed["regions"]:
        if reg.get("kind") == "table":
            flags += arithmetic(page, reg)
    return flags


def _assign(page, plan):
    """word id -> (table id, column index, row line id) for every table."""
    out = {}
    by_line = {ln["id"]: ln for ln in page["lines"]}
    for r in plan.get("regions") or []:
        if r.get("kind") != "table":
            continue
        cols = sorted([c for c in r.get("columns") or [] if "x0" in c], key=lambda c: c["x0"])
        heads = set(r.get("header_line_ids") or []) | set(r.get("group_header_line_ids") or [])
        for lid in r.get("line_ids") or []:
            if lid in heads or lid not in by_line:
                continue
            for w in G._words_of(page, by_line[lid]):
                out[w["id"]] = (r.get("id"), G.column_of(w, cols) if cols else 0, lid)
    return out


def disagreement(page, plan, fallback) -> list:
    """The model's plan and the geometry's own plan, compared on what a
    reader would notice: a word in a different COLUMN (by position among
    the table's columns), or a word in a table under one plan and not the
    other. Each disagreement names both readings."""
    a, b = _assign(page, plan), _assign(page, fallback)
    by_word = {w["id"]: w for w in page["words"]}
    col_diff = [i for i in set(a) & set(b) if a[i][1] != b[i][1]]
    only_a = [i for i in set(a) - set(b)]
    only_b = [i for i in set(b) - set(a)]
    flags = []
    if col_diff:
        ex = col_diff[0]
        flags.append(f"page {page['page']}: the plan and the geometry put {len(col_diff)} "
                     f"word(s) in different columns (e.g. '{by_word[ex]['text']}': plan "
                     f"column {a[ex][1] + 1}, geometry column {b[ex][1] + 1})")
    if only_a or only_b:
        flags.append(f"page {page['page']}: table membership differs - {len(only_a)} word(s) "
                     f"in a table only under the plan, {len(only_b)} only under the geometry")
    return flags


def _num(v):
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


_TOTAL_WORDS = frozenset(
    "total totals subtotal sum grand balance".split()
)


def _row_label(row) -> str:
    """The label of a row: words from the leftmost non-empty int column."""
    for ci in sorted(k for k in row if isinstance(k, int)):
        ws = row.get(ci)
        if ws:
            return " ".join(w["text"] for w in ws).lower()
    return ""


def arithmetic(page, region) -> list:
    """Table arithmetic, found by structure not by name: a column B that is
    a RUNNING balance of another column A (B[i] = B[i-1] +/- A[i] on most
    rows) is checked on every row, and a row that breaks it is named.

    T4 item 7: also checks column sums against labeled total rows.  When a
    row's leftmost-column label contains a total-indicator word and its
    numeric value in some column does not match the sum of the rows above,
    a flag is raised."""
    rows = region.get("_rows") or []
    n = region.get("_n") or 0
    labels = region.get("_labels") or []
    if len(rows) < 3 or n < 2:
        return []
    import organized_layout as OL

    def val(row, ci):
        ws = row.get(ci)
        if not ws:
            return None
        v, _f = OL.typed(" ".join(w["text"] for w in ws))
        return _num(v)
    table = [[val(r, ci) for ci in range(n)] for r in rows]
    flags = []
    for bi in range(n):
        for ai in range(n):
            if ai == bi:
                continue
            ok = bad = 0
            bad_rows = []
            for i in range(1, len(table)):
                p, cur, d = table[i - 1][bi], table[i][bi], table[i][ai]
                if p is None or cur is None or d is None:
                    continue
                if abs(p + d - cur) < 0.005 or abs(p - d - cur) < 0.005:
                    ok += 1
                else:
                    bad += 1
                    bad_rows.append(i + 1)
            if ok >= 3 and ok > bad and bad:
                flags.append(f"page {page['page']}: running total in column "
                             f"'{labels[bi] or bi + 1}' does not follow on row(s) "
                             f"{bad_rows[:5]} of the table")

    # T4 item 7: column-sum check on labeled total rows.
    # A row whose leftmost-column label contains a total word AND whose numeric
    # value in some column is at least 10% off from the sum of the data rows
    # above is flagged.  The sum starts from the most recent "section separator"
    # row (a row with a label but no numeric data, like "Deductions") so that
    # a table with multiple sections only compares each total against its own
    # section, not the entire table.  Only fires when the computed sum is
    # non-zero and the printed value is positive.
    for ri, row in enumerate(rows):
        label = _row_label(row)
        toks = set(label.rstrip(":").split())
        if not (toks & _TOTAL_WORDS):
            continue
        # Find the most recent section separator before this total row:
        # a row that has a label (non-empty) but all numeric columns are None.
        section_start = 0
        for j in range(ri - 1, -1, -1):
            row_j = rows[j]
            has_label = bool(_row_label(row_j))
            has_nums = any(table[j][ci] is not None for ci in range(n))
            if has_label and not has_nums:
                section_start = j + 1
                break
        for ci in range(n):
            printed = table[ri][ci]
            if printed is None or printed <= 0:
                continue
            if ci >= len(labels) or not str(labels[ci] or "").strip():
                # RUN T6 C: a column sum is checked only down a real table
                # column - one with a printed heading - never across a
                # summary block of unrelated fields
                continue
            col_sum = sum(v for v in (table[j][ci] for j in range(section_start, ri))
                         if v is not None and v > 0)
            if col_sum <= 0:
                continue
            # Flag only when the printed total is a small fraction of the
            # computed sum — a rounding difference or a row the engine missed
            # is NOT flagged.  The threshold is 10 %: a printed total that is
            # less than 10 % of the sum is almost certainly a document error
            # (e.g. "12" printed where "712" was intended).
            if printed < col_sum * 0.10:
                col_lbl = labels[ci] if ci < len(labels) else str(ci + 1)
                flags.append(
                    f"page {page['page']}: '{label}' column '{col_lbl or ci + 1}': "
                    f"printed {printed:g} does not match computed sum {col_sum:g}"
                )
    return flags


# ══════════════════════════════════════════════════════════════════════════
# T5 item 1: page furniture - lines repeated at the same place on many pages
# ══════════════════════════════════════════════════════════════════════════
#
# TRIGGER: a line belongs to the run of lines at the very top (or very
# bottom) of its page, and a line of the same text and font size sits at the
# same height on at least FURNITURE_MIN_PAGES pages of the document.
# The text may differ in ONE token only when that token is a bare page
# counter (1-4 digits): `Page 3` against `Page 4`. A differing amount or date
# never matches, so a carried-forward balance printed at the top of each
# page is content, not furniture.
# WRONG FIRE: a document whose pages each open with the same content line
# at the same height (the same field label printed atop every page of a
# form); it is kept on its first page and listed in the Layout check.
# Top-of-page furniture (title, running header, the table's column header)
# is KEPT on the first page that prints it; a report footer is kept once, on
# the LAST page that prints it; a page number is left out on every page. Every line left
# out is in `excluded` with its reason.

#: a line must repeat on at least this many pages (thresholds: RUN_T5_REPORT)
FURNITURE_MIN_PAGES = 3   # RUN T9: 2 was tried (4.3) and removed real headings and records of 2-page documents
#: same place = tops (or distances from the page foot) within this many points
FURNITURE_POS_TOL = 2.0
#: ... and on a page the reader says may lie elsewhere, within the distance
#: it states (`perception.page_jitter`; RUN T22 step 6 moved the scan's 1.5%
#: of the page height there, so layout has no scan branch)
#: same font = sizes within this many points
FURNITURE_SIZE_TOL = 0.5
_PAGE_COUNTER = re.compile(r"^\d{1,4}$")

REASON_RUNNING_HEADER = "repeated page header (printed at the same place on {n} pages; kept once, on page {first})"
REASON_RUNNING_HEADER_SEEN = ("repeated page header (printed at the same place on {n} pages; "
                              "its words are already printed on an earlier page)")
REASON_PAGE_FOOTER = "page footer (printed at the same place on {n} pages)"
REASON_PAGE_NUMBER = "page number (printed at the same place on {n} pages)"


def _furniture_tokens(ln):
    return " ".join((ln.get("text") or "").split()).casefold().split()


def _jitter(p) -> tuple:
    """(points, size share) the READER states for a page's positions (a
    text-layer page states none: exact). RUN T22 step 6: layout reads this
    for every page and never asks where the page came from."""
    j = p.get("jitter") or {}
    return float(j.get("pos") or 0.0), float(j.get("size") or 0.0)


def _squash(tokens) -> str:
    return re.sub(r"[\W_]+", "", "".join(tokens))


def _same_furniture_text(a, b) -> bool:
    # RUN T22 step 6: the same letters and digits are the same print, however
    # the gaps and stops between them were read (`EST. 1886` / `EST.1886`,
    # a spaced-out logo `C A R S O N`); a page counter still differs in its
    # digits only, token by token
    if a and _squash(a) and _squash(a) == _squash(b):
        return True
    if len(a) != len(b) or not a:
        return False
    diff = [(x, y) for x, y in zip(a, b) if x != y]
    if not diff:
        return True
    return len(diff) == 1 and bool(_PAGE_COUNTER.match(diff[0][0])) \
        and bool(_PAGE_COUNTER.match(diff[0][1]))


def _printed_before(info, first, tokens) -> bool:
    """RUN T9 (4.3): every word of a running header is already printed on a
    page BEFORE its first repeat (page 1 prints the name and the account
    number apart): the repeat is never kept, not even once, so it cannot sit
    in the middle of a table carried over the page break."""
    want = {t for t in tokens if t}
    if not want or first == 0:
        return False
    seen = set()
    for lns in info[:first]:
        for e in lns:
            seen.update(t for t in e[1] if t)
    return want <= seen


# RUN T15 (L5): a page number on ONE page. The repeat rule above needs the
# counter on FURNITURE_MIN_PAGES pages, so a 1-page form (`Page 1 of 2`, a
# booklet's `100` at the foot) kept it as content.
# TRIGGER: a line in the top or bottom EDGE_BAND of its page that is
#   (a) a page count on its own (`Page 2 of 5`, `2 of 5`, `2/5`, `Page 3`), or
#   (b) a bare 1-4 digit number (or `- 7 -`) that is the page's topmost or
#       bottommost line, alone on its row (no other line overlaps it
#       vertically), and placed like a page number: centred on the page or
#       against a side margin.
# WRONG FIRE: a lone figure printed as the last line of a page at its
# centre or margin (a total with no label on its row) - it is listed on the
# Layout check with this reason, never dropped silently.
#: the band at the top and at the foot of a page, as a share of its height
EDGE_BAND = 0.10
#: "centred" = the line's centre within this share of the page width of the
#: page's centre; "at a margin" = within this share of the width of an edge
EDGE_CENTRE_TOL = 0.08
EDGE_MARGIN = 0.15
_LONE_COUNTER = re.compile(r"^\s*[-–—]?\s*\d{1,4}\s*[-–—]?\s*$")
REASON_EDGE_PAGE_NUMBER = "page number (printed alone at the {where} of page {page})"


def _edge_page_numbers(pages) -> dict:
    """{line_id: reason} for the page numbers of the TRIGGER above."""
    out = {}
    for p in pages:
        h = float(p.get("height") or 792)
        w = float(p.get("width") or 612)
        lns = sorted(p["lines"], key=lambda ln: float(ln.get("top", 0)))
        for ln in lns:
            text = ln.get("text") or ""
            top = float(ln.get("top", 0))
            bot = float(ln.get("bottom", top))
            where = "top" if bot <= h * EDGE_BAND else (
                "foot" if top >= h * (1 - EDGE_BAND) else None)
            if where is None:
                continue
            reason = REASON_EDGE_PAGE_NUMBER.format(where=where, page=p.get("page"))
            if G._PAGE_NO.match(text):
                out[ln["id"]] = reason
                continue
            if not _LONE_COUNTER.match(text) or ln is not (lns[0] if where == "top" else lns[-1]):
                continue
            if any(o is not ln and float(o.get("top", 0)) < bot and float(o.get("bottom", 0)) > top
                   for o in lns):
                continue
            x0, x1 = float(ln.get("x0", 0)), float(ln.get("x1", 0))
            centred = abs((x0 + x1) / 2 - w / 2) <= w * EDGE_CENTRE_TOL
            margin = x0 <= w * EDGE_MARGIN or x1 >= w * (1 - EDGE_MARGIN)
            if centred or margin:
                out[ln["id"]] = reason
    return out


def page_furniture(perc, min_pages=None, pos_tol=None, kept=None) -> dict:
    """{line_id: reason} for every line to leave out as page furniture (see
    the TRIGGER above); a top-of-page line on the first page that prints it
    is not in the result (it is kept). RUN T10 (5.2): `kept`, when given, is
    filled with {line_id: pages} for those kept running-header lines.
    RUN T15 (L5): and the page numbers at a page's edge, on any page count."""
    # RUN T21 P4: a picture on a page has no header, footer or page number
    pages = [p for p in perc.get("pages") or [] if p.get("lines") and not p.get("picture")]
    out = _repeated_furniture(pages, min_pages, pos_tol, kept)
    for lid, why in _edge_page_numbers(pages).items():
        out.setdefault(lid, why)
    return out


def _repeated_furniture(pages, min_pages=None, pos_tol=None, kept=None) -> dict:
    min_pages = FURNITURE_MIN_PAGES if min_pages is None else min_pages
    pos_tol = FURNITURE_POS_TOL if pos_tol is None else pos_tol
    if len(pages) < max(2, min_pages):
        return {}
    # RUN T21 P4: a scanned page lies a little higher or lower each time, and
    # its letter heights are measured, not stated. RUN T22 step 6: the reader
    # states that per page (`jitter`; none = exact, a text-layer page)
    drift = [_jitter(p)[0] for p in pages]
    size_tol = [_jitter(p)[1] for p in pages]
    info = []           # per page: [(line, tokens, top, from_foot, size)] by top
    for p in pages:
        h = float(p.get("height") or 792)
        lns = sorted(p["lines"], key=lambda ln: ln.get("top", 0))
        info.append([(ln, _furniture_tokens(ln), float(ln.get("top", 0)),
                      h - float(ln.get("bottom", ln.get("top", 0))),
                      float(ln.get("size") or 0)) for ln in lns])

    def pages_matching(pi, e, at):        # at: 2 = top, 3 = distance from foot
        hit = {pi}
        for pj, other in enumerate(info):
            if pj == pi:
                continue
            for o in other:
                d = max(drift[pi], drift[pj])
                st = max(size_tol[pi], size_tol[pj])
                if abs(o[at] - e[at]) <= max(pos_tol, d) \
                        and abs(o[4] - e[4]) <= (st * e[4] if st else FURNITURE_SIZE_TOL) \
                        and _same_furniture_text(e[1], o[1]):
                    hit.add(pj)
                    break
        return hit

    out = {}
    for pi, lns in enumerate(info):
        # the run of repeated lines from the top of the page down
        for e in lns:
            hit = pages_matching(pi, e, 2)
            if len(hit) < min_pages:
                break
            # RUN T9 (4.3): a line printed more than once on its OWN page is
            # a record of its content (`CHECK DATE: 06/24/2026` under every
            # invoice), never a running header
            if sum(1 for o in lns if _same_furniture_text(e[1], o[1])) >= 2:
                break
            first = min(hit)
            if G._PAGE_NO.match(e[0].get("text") or ""):
                # RUN T7: a page counter (`Page 1 of 9`) is no content on ANY
                # page - the first page that prints it included
                out[e[0]["id"]] = REASON_PAGE_NUMBER.format(n=len(hit))
            elif pi == first:
                if kept is not None:
                    kept[e[0]["id"]] = len(hit)
            else:
                # RUN T9 (4.3): a running header is kept ONCE, at its first
                # place - also one that carries a field (`JOHN TEST Account
                # Number: 6547`), which T7 kept on every page and which then
                # sat in the middle of a table carried over the page break
                out[e[0]["id"]] = REASON_RUNNING_HEADER.format(
                    n=len(hit), first=pages[first]["page"])
        # and from the foot of the page up
        for e in reversed(lns):
            if e[0]["id"] in out:
                break
            hit = pages_matching(pi, e, 3)
            if len(hit) < min_pages:
                break
            if sum(1 for o in lns if _same_furniture_text(e[1], o[1])) >= 2:
                break                    # RUN T9 (4.3): content repeated on its page
            # the page kept is the LAST for a footer in the lower half of the
            # page, the FIRST for a line higher up (pages of one template
            # match from the foot all the way up to their table headings)
            low = e[3] < float(pages[pi].get("height") or 792) / 2
            keep_on = max(hit) if low else min(hit)
            if pi == keep_on and not G._PAGE_NO.match(e[0].get("text") or ""):
                # RUN T9 (4.3): a footer is kept ONCE, on the LAST page that
                # prints it - at the foot of the document. Kept on its first
                # page it sat in the middle of a table carried over the page
                # break (vendor list: `Report generated ... User ...` after
                # page 1's rows)
                continue
            out[e[0]["id"]] = REASON_PAGE_FOOTER.format(n=len(hit))
    # RUN T7: a page counter left out on other pages is left out wherever a
    # page prints the same counter line (page 1 often prints it elsewhere)
    counters = {re.sub(r"\d+", "#", " ".join(e[1])) for lns in info for e in lns
                if e[0]["id"] in out and G._PAGE_NO.match(e[0].get("text") or "")}
    if counters:
        for lns in info:
            for e in lns:
                if e[0]["id"] not in out and G._PAGE_NO.match(e[0].get("text") or "") \
                        and re.sub(r"\d+", "#", " ".join(e[1])) in counters:
                    out[e[0]["id"]] = REASON_PAGE_NUMBER.format(n=len(pages))
    return out


def _field_line(ln) -> bool:
    """A line carrying a field: a `Label:` word followed by a value with a
    digit (`Policy No: 7788`, `Issued: 01/31/2031`)."""
    return bool(re.search(r"[A-Za-z][^:]{0,40}:\s*\S*\d", ln.get("text") or ""))


def _absorb_groups(table, page, lids, by_line) -> None:
    """T5 item 3: lines a continued table takes in keep their roles: a group
    line among them (identifier then name, no date, no amount) is one of
    the table's group lines, when the table has group lines at all or the
    page before had."""
    gl = [lid for lid in lids if lid in by_line and G._group_header(
        G.features(page, by_line[lid]), G._words_of(page, by_line[lid]))]
    if gl:
        table["group_header_line_ids"] = list(table.get("group_header_line_ids") or []) + gl


def _trailing_group_lines(plan, page) -> dict:
    """T5 item 3: a group heading printed at the foot of a page, set off from
    the grouped table above it by white space, is still the table's group
    line - its records are on the next page. TRIGGER: the page's last
    region(s) after a table that has group lines are kv/note regions made
    only of group-shaped lines (an identifier then a name, no date, no
    amount). WRONG FIRE: a closing line shaped like `2024 SUMMARY` printed
    under a grouped table; it then shows as a group with no records."""
    by_line = {ln["id"]: ln for ln in page.get("lines") or []}
    regs = sorted([r for r in plan.get("regions") or [] if r.get("line_ids")],
                  key=lambda r: min((by_line[i]["top"] for i in r["line_ids"] if i in by_line),
                                    default=1e9))
    tail = []
    for r in reversed(regs):
        if r.get("kind") in ("kv", "note") and all(
                lid in by_line and G._group_header(G.features(page, by_line[lid]),
                                                   G._words_of(page, by_line[lid]))
                for lid in r["line_ids"]):
            tail.append(r)
            continue
        break
    k = len(regs) - len(tail) - 1
    if not tail or k < 0 or regs[k].get("kind") != "table" \
            or not regs[k].get("group_header_line_ids"):
        return plan
    plan = dict(plan)
    table = dict(regs[k])
    lids = [i for r in reversed(tail) for i in r["line_ids"]]
    table["line_ids"] = list(table.get("line_ids") or []) + lids
    table["group_header_line_ids"] = list(table["group_header_line_ids"]) + lids
    drop = {id(r) for r in tail}
    plan["regions"] = [table if r is regs[k] else r for r in plan.get("regions") or []
                       if id(r) not in drop]
    return plan


#: a line shares the row of the line beside it when their heights overlap
#: by at least this share of the smaller one
SAME_ROW_OVERLAP = 0.5


def _no_two_cells_in_one_place(cells) -> list:
    """A sheet cell holds one value: a cell placed where another already is
    moves to the next free column of its row, and that is said - never one
    value silently written over another."""
    taken, msgs = set(), []
    for c in sorted(cells, key=lambda c: (c["row"], not c.get("edited"), c["col"])):
        if (c["row"], c["col"]) in taken:
            was = _a1(c["row"], c["col"])
            while (c["row"], c["col"]) in taken:
                c["col"] += 1
            msgs.append(f"two cells at {was}; '{str(c.get('text'))[:30]}' moved to "
                        f"{_a1(c['row'], c['col'])}")
        taken.add((c["row"], c["col"]))
    return msgs


def _page_grid(cells, page) -> list:
    """RUN T6 B4 (R1, R4): one grid per page.
    - The page is as wide as its widest table (or widest row of fields).
    - A row of fields printed wholly on the right half of the page ENDS on
      the grid's last column; rows on the left start at column A (they do).
    - A right-hand row printed level with a left-hand row (their heights
      overlap by >= SAME_ROW_OVERLAP of the smaller, each paired once, the
      best overlap first) shares that row, when the columns are free.
    Tables keep their own columns, and so does a form whose boxes were given
    columns by their printed edges (`_fcol`, RUN T21: the boxes of a form's
    right half stood under its left half's values on every row that has no box
    on the left). TRIGGER: a non-table row whose every cell
    starts right of the page's middle. WRONG FIRE: a right-hand column of
    values that belongs to a left-hand label block printed far apart; it is
    moved to the grid's right edge, still on its own row."""
    if not cells:
        return cells
    by_word = {w["id"]: w for w in page.get("words") or []}
    mid = float(page.get("width") or 612) / 2.0

    def ws(c):
        return [by_word[i] for i in c.get("word_ids") or [] if i in by_word]

    table = [c for c in cells if c.get("_rk") == "table" or c.get("_panel")]
    formed = {c["row"] for c in cells if c.get("_fcol")}
    rows = {}
    for c in cells:
        if c.get("_rk") != "table" and not c.get("edited") and not c.get("_panel"):
            # a reviewer's edit is final: an edited cell stays where it was put
            rows.setdefault(c["row"], []).append(c)
    width = max([c["col"] + 1 for c in table] + [len(v) for v in rows.values()] + [1])
    side, ext = {}, {}
    for r, cs in rows.items():
        words = [w for c in cs for w in ws(c)]
        if not words or len(words) != sum(len(c.get("word_ids") or []) for c in cs):
            continue
        right = all(min(w["x0"] for w in ws(c)) >= mid for c in cs)
        left = all(max(w["x1"] for w in ws(c)) < mid for c in cs)
        side[r] = "right" if right else ("left" if left else None)
        ext[r] = (min(w["top"] for w in words), max(w["bottom"] for w in words))
    # the rest of a region moves AS ONE BLOCK, so what prints one under the
    # other stays in one column: it starts in column A, and a region wider
    # than the grid closes up its columns from the right to end on the last
    regs = {}
    for r, cs in rows.items():
        if side.get(r) == "right":
            continue
        for c in cs:
            if not c.get("_fcol"):
                regs.setdefault(c.get("_rid"), []).append(c)
    for cs in regs.values():
        d = min(c["col"] for c in cs)
        if d > 0:
            for c in cs:
                c["col"] -= d
        used = sorted({c["col"] for c in cs})
        if used and used[-1] > width - 1 and len(used) <= width:
            new, nxt = {}, width
            for col in reversed(used):
                new[col] = min(col, nxt - 1)
                nxt = new[col]
            for c in cs:
                c["col"] = new[c["col"]]
    # a row printed wholly on the right half that runs past the grid ends on
    # its last column (a row already inside the grid keeps the column of the
    # stack it is printed in - a form's boxes stay over their values)
    # RUN T21: the grid's last column is the last column of its WIDEST rows
    # once the regions are placed (they may stand in columns 1, 4, 7, 9 of a
    # block that could not close up): an amount printed alone under the last
    # of four headings was written under the second. Only for a printed
    # COLUMN: three or more such rows ending on one right edge (a title or an
    # address alone on the right closes up as before, and widens nothing)
    last = width - 1
    ends = [max(w["x1"] for c in cs for w in ws(c)) for r, cs in rows.items()
            if side.get(r) == "right" and max(c["col"] for c in cs) > last]
    if any(sum(abs(a - b) <= 1.5 for b in ends) >= 3 for a in ends):
        last = max([last] + [max(c["col"] for c in cs) for r, cs in rows.items()
                             if side.get(r) != "right" and len(cs) == width >= 2])
    for r, cs in rows.items():
        cs = sorted(cs, key=lambda c: c["col"])
        if side.get(r) == "right" and r not in formed and len(cs) <= width and cs[-1]["col"] > last                 and all(c.get("word_ids") for c in cs):
            nxt = last + 1
            for c in reversed(cs):           # a cell already inside the grid keeps its column
                c["col"] = nxt = min(c["col"], nxt - 1)
    # level rows share one row
    pairs = []
    for r in [r for r in rows if side.get(r) == "right"]:
        for l_ in [l_ for l_ in rows if side.get(l_) == "left"]:
            (a0, a1), (b0, b1) = ext[r], ext[l_]
            ov = min(a1, b1) - max(a0, b0)
            h = min(a1 - a0, b1 - b0)
            if h > 0 and ov >= SAME_ROW_OVERLAP * h:
                pairs.append((ov / h, r, l_))
    used, moved = set(), set()
    for _ov, r, l_ in sorted(pairs, reverse=True):
        if r in used or l_ in used:
            continue
        if min(c["col"] for c in rows[r]) <= max(c["col"] for c in rows[l_]):
            continue
        # RUN T21 (P1): free of EVERY cell of that row, a table's included (a
        # tag's row holds its table's headings): a taken column would push
        # that row's headings off their figures one by one
        if {c["col"] for c in rows[r]} & {c["col"] for c in cells if c["row"] == l_}:
            continue
        for c in rows[r]:
            c["row"] = l_
        rows[l_] = rows[l_] + rows[r]
        used.update((r, l_))
        moved.add(r)
    if moved:
        taken = {c["row"] for c in cells}
        gone = sorted(r for r in moved if r not in taken)
        for c in cells:
            c["row"] -= sum(1 for g in gone if g < c["row"])
    return cells


def _header_units(cs) -> list:
    """The label/value pairs of one sheet row, in column order: a label and
    the values that follow it are one unit (they stay side by side); any
    other cell is a unit of its own."""
    units = []
    for c in sorted(cs, key=lambda c: c["col"]):
        if c.get("role") == "value" and units and units[-1][0].get("role") == "label":
            units[-1].append(c)
        else:
            units.append([c])
    return units


def _with_edges(cells, page) -> dict:
    """{row: [(cell, x0, x1, top, bottom)] left to right}"""
    by = {w["id"]: w for w in page.get("words") or []}
    rows = {}
    for c in cells:
        ws = [by[i] for i in c.get("word_ids") or [] if i in by]
        if ws:
            rows.setdefault(c["row"], []).append((c, min(w["x0"] for w in ws), max(w["x1"] for w in ws),
                                                  min(w["top"] for w in ws), max(w["bottom"] for w in ws)))
    for r in rows.values():
        r.sort(key=lambda o: o[1])
    return rows


def _two_sides(cells, page) -> int:
    """RUN T16: two statements printed side by side (assets | liabilities)
    are two blocks of columns, all the way down. TRIGGER: three or more rows
    of label, figure, label, figure, whose second labels start in one column
    of the sheet and at one place on the page. Every row of the page's
    stretch around them then has its left words and figures in the left
    block's columns and its right ones in the right block's; a row crossing
    the middle ends the stretch. A row one of whose cells has no free place
    stays as it was. Returns the number of cells moved."""
    rows = _with_edges(cells, page)
    if any(c.get("_panel") or c.get("edited") or c.get("_rk") == "form" for c in cells):
        return 0
    num = lambda o: _num(o[0].get("value")) is not None   # noqa: E731
    pairs = [r for r, got in rows.items() if [num(o) for o in got] == [False, True, False, True]]
    if len(pairs) < 3:
        return 0
    start = statistics.median(rows[r][2][1] for r in pairs)
    pairs = [r for r in pairs if abs(rows[r][2][1] - start) <= 4]
    if len(pairs) < 3:
        return 0
    lc, rl, rc = (statistics.multimode(rows[r][k][0]["col"] for r in pairs)[0] for k in (1, 2, 3))
    if len(pairs) < 3 or not lc < rl < rc or any(rows[r][1][2] >= start for r in pairs):
        return 0
    split = max(rows[r][1][2] for r in pairs) + 2         # the gap the two sides leave
    crosses = lambda got: any(o[1] < split - 3 and o[2] > split + 12 for o in got)   # noqa: E731
    order = sorted(rows)
    i, j = order.index(min(pairs)), order.index(max(pairs))
    while i > 0 and not crosses(rows[order[i - 1]]):
        i -= 1
    while j + 1 < len(order) and not crosses(rows[order[j + 1]]):
        j += 1
    stretch = [r for r in order[i:j + 1] if r >= min(pairs)]
    if any(crosses(rows[r]) for r in stretch) or any(c.get("role") == "header" and c.get("_rk") == "table"
                                                     for r in stretch for c, *_ in rows[r]):
        return 0
    moved = 0
    for r in stretch:
        want = {}
        for o in rows[r]:
            c, right = o[0], o[1] >= split - 3
            col = (rc if right else lc) if num(o) else (rl if right else min(c["col"], lc - 1))
            if col in want:
                want = None
                break
            want[col] = c
        if want is None or any(c["row"] == r and all(c is not x for x in want.values()) for c in cells):
            continue
        for col, c in want.items():
            if c["col"] != col:
                c["col"] = col
                c.pop("colspan", None)
                moved += 1
    # a figure printed level with its label, and given a row of its own
    at = {(c["row"], c["col"]): c for c in cells}
    for a, b in zip(stretch, stretch[1:]):
        if b == a + 1 and len(rows[b]) == 1 and num(rows[b][0]) and rows[b][0][0]["col"] in (lc, rc):
            o = rows[b][0]
            lab = next((x for x in rows[a] if not num(x) and (x[1] >= split) == (o[1] >= split)), None)
            if lab and (a, o[0]["col"]) not in at and min(lab[4], o[4]) - max(lab[3], o[3]) > -0.5 * (o[4] - o[3]):
                o[0]["row"] = a
                moved += 1
    return moved


def _amount_levels(cells, page) -> int:
    """RUN T20 (P1, F10): a statement prints its figures in steps - item
    amounts, subtotals, totals - each step ending on its own right edge. The
    sheet gives every step its OWN column, in page order, the outermost
    step rightmost, as As Printed does (I17: same number of amount levels).
    TRIGGER (geometry only): a stretch of rows, none a table's, a form's, a
    panel's, a heading or an edit, each with at most one figure and that
    figure its last cell, holding five or more figures; their right edges
    cluster (tolerance from the page's character width) into one to three
    levels. One level: the figures share the rightmost of their columns.
    Returns the number of figures moved."""
    import column_fold as CF
    rows = _with_edges(cells, page)
    by_row = {}
    for c in cells:
        by_row.setdefault(c["row"], []).append(c)
    moved, run = 0, []

    def edge(o):
        # the alignment edge of a figure: a closing bracket or a percent
        # sign hangs past the digits' edge by one character
        t = str(o[0].get("text") or "").strip()
        return o[2] - (o[2] - o[1]) / len(t) if t[-1:] in (")", "%") and len(t) > 1 else o[2]

    def settle():
        figs = [(r, o) for r in run for o in rows[r] if _num(o[0].get("value")) is not None]
        # one block per stretch of figures no more than LEVEL_ROWS apart: two
        # statements one under the other are two blocks, not three levels
        block = []
        for r, o in figs:
            if block and r - block[-1][0] > CF.LEVEL_ROWS:
                place(block)
                block = []
            block.append((r, o))
        place(block)

    def place(block):
        nonlocal moved
        figs = [o for _r, o in block]
        if len(figs) < 5:
            return
        rws = range(block[0][0], block[-1][0] + 1)
        tol = CF.edge_tolerance([(o[1], o[2], str(o[0].get("text") or "").strip()) for o in figs])
        levels = CF.amount_levels([edge(o) for o in figs], tol)
        if len(levels) > 3 or len({o[0]["col"] for o in figs}) < 2 and len(levels) < 2:
            return
        level_of = {e: i for i, lv in enumerate(levels) for e in lv}
        base = max([c["col"] + c.get("colspan", 1) for r in rws for c in by_row.get(r, ())
                    if _num(c.get("value")) is None] + [0])
        to = max(max(o[0]["col"] for o in figs), base + len(levels) - 1)
        # two or more levels start right after the labels, so every page of
        # the document puts its levels in the same columns - unless a cell
        # printed just above the block stands over the figures (a heading)
        above = [c for rr in (rws[0] - 1, rws[0] - 2) for c in by_row.get(rr, ())]
        if len(levels) >= 2 and not any(c["col"] >= base for c in above):
            to = base + len(levels) - 1
        for o in figs:
            col = to - (len(levels) - 1) + level_of[edge(o)]
            moved += o[0]["col"] != col
            o[0]["col"] = col

    for r in sorted(by_row):
        got = rows.get(r) or []
        n = sum(_num(o[0].get("value")) is not None for o in got)
        fits = len(got) == len(by_row[r]) and len(got) <= 3 and not any(
            c.get("edited") or c.get("_panel") or c.get("_rk") in ("form", "table")
            or c.get("role") == "header" for c in by_row[r]) and (
            n == 0 or (n == 1 and _num(got[-1][0].get("value")) is not None))
        if fits and (not run or r - run[-1] <= 3):
            run.append(r)
            continue
        settle()
        run = [r] if fits else []
    settle()
    return moved


_PERIOD = re.compile(r"(?:(?:FY|CY|YE)\s?)?(?:19|20)\d\d|Q[1-4](?:\s?(?:19|20)?\d\d)?", re.I)


def _snap_periods(cells, page) -> int:
    """RUN T16: a line of periods and nothing else (`2031   2030`) heads the
    figures printed under it. A row of two or more periods whose right edges
    (or centres) are those of figures in the rows below takes those figures'
    columns. Returns the number of cells moved.

    RUN T18: the line may hold worded headings beside a period (`2031   % of
    sales`); each must then stand over three figures or more."""
    by = {w["id"]: w for w in page.get("words") or []}
    rows = {}
    for c in cells:
        ws = [by[i] for i in c.get("word_ids") or [] if i in by]
        if ws:
            rows.setdefault(c["row"], []).append((c, min(w["x0"] for w in ws), max(w["x1"] for w in ws)))
    at = {(c["row"], c["col"]) for c in cells}
    moved = 0
    for r, got in rows.items():
        said = [str(c.get("text") or c.get("value")) for c, _a, _b in got]
        periods = [bool(_PERIOD.fullmatch(t)) for t in said]
        if len(got) < 2 or not any(periods) or any(c.get("edited") or c.get("_panel") for c, _a, _b in got) or any(
                not p and (re.search("[0-9:]", t) or len(t) > 24) for p, t in zip(periods, said)):
            continue
        below = [o for rr in range(r + 1, r + 13) for o in rows.get(rr, []) if _num(o[0].get("value")) is not None]
        want = []
        for c, x0, x1 in got:
            hits = [o for o in below if abs(o[2] - x1) <= 4 or abs(o[1] + o[2] - x0 - x1) <= 8]
            if not all(periods):
                hits = [o for o in hits if o[0]["col"] == hits[0][0]["col"]]
                hits = hits if len(hits) >= 3 else []
            want.append(hits[0][0]["col"] if hits else None)
        if None in want or len(set(want)) != len(want) or want == [c["col"] for c, _a, _b in got]:
            continue
        own = {c["col"] for c, _a, _b in got}
        if any((r, w) in at and w not in own for w in want):
            continue
        for (c, _a, _b), w in zip(got, want):
            c["col"], c["role"], c["kind"] = w, "header", "header"
            c["align"] = "right"
        moved += len(got)
    return moved


def _snap_totals(cells) -> int:
    """RUN T15 L7: a total sits in the column it totals. A figure whose
    value equals the sum of the run of 2+ figures printed directly above it
    (consecutive rows) in ANOTHER column of the page, while its own column
    is empty over that run, its own column has no header, and the cell
    beside the run on its row is free, moves into that column - an
    accounting statement prints a subtotal offset right of the amounts it
    adds up, and the Organized sheet keeps one column per quantity. A
    figure in a headed column, or beside a column that also carries figures
    over the run (a running balance, a second period), stays. Arithmetic
    and geometry only. Returns the number of figures moved."""
    at = {(c["row"], c["col"]): c for c in cells}
    rows_used = {c["row"] for c in cells}
    headed = {c["col"] for c in cells if c.get("role") == "header"}
    cols = sorted({c["col"] for c in cells})
    moved = 0
    for c in sorted(cells, key=lambda c: (c["row"], c["col"])):
        v = _num(c.get("value"))
        if v is None or c.get("edited") or c.get("role") == "header" or c["col"] in headed:
            continue
        for d in sorted((d for d in cols if d != c["col"]), key=lambda d: abs(d - c["col"])):
            if (c["row"], d) in at:
                continue
            run, r = [], c["row"] - 1
            if r >= 0 and r not in rows_used:
                r -= 1                      # one blank row under the run
            while r >= 0:
                o = at.get((r, d))
                ov = _num(o.get("value")) if o is not None else None
                if ov is None:
                    break
                if (r, c["col"]) in at:
                    run = []
                    break
                run.append(ov)
                r -= 1
            if len(run) >= 2 and abs(sum(run) - v) <= 0.005:
                del at[(c["row"], c["col"])]
                c["col"] = d
                at[(c["row"], d)] = c
                moved += 1
                break
    return moved


#: RUN T15 L9: a record printed over this many lines at most is folded
CARD_MAX_LINES = 4
#: ... and only when at least this many records repeat the same lines
CARD_MIN_RECORDS = 3
#: the header a derived column gets, by the kind of value it holds
CARD_HEADS = dict(d="Date", t="Description", n="Amount")


def _cell_type(c) -> str:
    v = c.get("value")
    if isinstance(v, (_dt.date, _dt.datetime)):
        return "d"
    if _num(v) is not None:
        return "n"
    return "t"


def _running_balance(amounts, balances) -> bool:
    """True when each balance is the one before plus the record's amount
    (to a cent) on every record that has both: a running balance column."""
    hits = tries = 0
    for i in range(1, len(balances)):
        a, b0, b1 = amounts[i], balances[i - 1], balances[i]
        if a is None or b0 is None or b1 is None:
            continue
        tries += 1
        hits += abs(b0 + a - b1) <= 0.005
    return tries >= 2 and hits == tries


def _card_run(order, sig):
    """The longest run of records repeating one unit of 2..CARD_MAX_LINES
    consecutive rows: (start, p, n) or None."""
    best = None
    for p in range(2, CARD_MAX_LINES + 1):
        for s0 in range(len(order) - p + 1):
            unit = sig[s0:s0 + p]
            if len(set(unit)) < 2 or not any(t in ("d", "n") for u in unit for _k, t in u):
                continue
            if order[s0 + p - 1] - order[s0] != p - 1:
                continue                 # a record's lines are consecutive rows
            n = 1
            while s0 + (n + 1) * p <= len(order) \
                    and sig[s0 + n * p:s0 + (n + 1) * p] == unit \
                    and order[s0 + (n + 1) * p - 1] - order[s0 + n * p] == p - 1:
                n += 1
            if n >= CARD_MIN_RECORDS and (best is None or (n * p, -p) > best[0]):
                best = ((n * p, -p), s0, p, n)
    return best[1:] if best else None


def _fold_card_records(cells, regions=()) -> list:
    """RUN T15 L9: a list whose records are each printed over 2..4 lines
    (a card: description and amount on one line, date and balance on the
    next) gets ONE row per record, under a header row. TRIGGER (repeated
    vertical structure only): in one region that is not a table, the rows
    repeat a unit of p consecutive lines (2 <= p <= CARD_MAX_LINES) at
    least CARD_MIN_RECORDS times - line k of every record has the same
    columns holding the same kind of value (date / number / text) - the
    lines of the unit are not all alike (one-line records are a table
    already), the unit holds a date or a number, and no cell of the region
    is a label, a header, an edited, merged or panel cell (a label/value
    form is not a card list). The record's cells go side by side, date
    columns first, then text, then numbers, each in its line's order.
    Headers are added, since the page prints none (CARD_HEADS); a number
    column that is the previous record's value plus another column's
    amount on every record is `Balance`. Rows below move up. Returns a
    message per list folded (the Layout check says the rows were joined
    and the header added). WRONG FIRE: a block of unlabelled values printed
    in a repeating shape - it becomes a table with derived headers."""
    msgs = []
    by_rid = dict()
    for c in cells:
        if c.get("_rk") != "table" and c.get("_rid") is not None:
            by_rid.setdefault(c["_rid"], []).append(c)
    for rid in sorted(by_rid, key=lambda k: min(c["row"] for c in by_rid[k])):
        cs = by_rid[rid]
        if any(c.get("role") in ("label", "header") or c.get("edited") or c.get("_panel")
               or c.get("colspan", 1) > 1 or c.get("rowspan", 1) > 1 for c in cs):
            continue
        rows = dict()
        for c in cs:
            rows.setdefault(c["row"], []).append(c)
        order = sorted(rows)
        sig = [tuple(sorted((c["col"], _cell_type(c)) for c in rows[r])) for r in order]
        run = _card_run(order, sig)
        if run is None:
            continue
        s0, p, n = run
        unit = sig[s0:s0 + p]
        # RUN T16: two lines of the record holding the same columns of figures
        # (`Sales 2,544 1,858`, `Costs (1,142) (1,028)`) are rows of a
        # statement in groups: folded, its periods would be lost
        shapes = [u for u in unit if any(t == "n" for _c, t in u) and any(t == "t" for _c, t in u)]
        if len(shapes) > len(set(shapes)):
            continue
        rank = dict(d=0, t=1, n=2)
        slots = sorted(((k, col, t) for k, u in enumerate(unit) for col, t in u),
                       key=lambda x: (rank[x[2]], x[0], x[1]))
        recs = [order[s0 + i * p:s0 + (i + 1) * p] for i in range(n)]
        first, last = recs[0][0], recs[-1][-1]
        c0 = min(c["col"] for c in cs)

        def values(slot):
            k, col, _t = slot
            got = []
            for rec in recs:
                hit = [c for c in rows[rec[k]] if c["col"] == col]
                got.append(_num(hit[0].get("value")) if hit else None)
            return got

        nums = [s for s in slots if s[2] == "n"]
        base = dict((s, CARD_HEADS[s[2]]) for s in slots)
        for s in nums:
            if any(_running_balance(values(o), values(s)) for o in nums if o != s):
                base[s] = "Balance"
        count, seen, heads = dict(), dict(), []
        for s in slots:
            count[base[s]] = count.get(base[s], 0) + 1
        for s in slots:
            seen[base[s]] = seen.get(base[s], 0) + 1
            heads.append(base[s] if count[base[s]] == 1 else "%s %d" % (base[s], seen[base[s]]))
        new_rid = "%s_records" % rid
        size = statistics.median([c.get("size") or 11 for c in cs])
        at = dict(((c["row"], c["col"]), c) for c in cs)      # before anything moves
        for i, rec in enumerate(recs):
            for j, (k, col, _t) in enumerate(slots):
                c = at.get((rec[k], col))
                if c is None:
                    continue
                c["row"], c["col"] = first + 1 + i, c0 + j
                c["_rk"], c["_rid"] = "table", new_rid
                if c.get("role") == "text":
                    c["role"] = "value"
                if c.get("kind") == "text":
                    c["kind"] = "value"
        # RUN T20 P4 (attempt 2): a derived heading has no print of its own -
        # it takes the printed size of the records it heads, never the old 11
        import organized_layout as OL
        pts = [c["pt"] for c in cs if c.get("pt")]
        for j, h in enumerate(heads):
            cells.append(dict(row=first, col=c0 + j, text=h, value=h, role="header",
                              kind="header", bold=True, italic=False, size=size,
                              word_ids=[], _rk="table", _rid=new_rid, _derived_header=True,
                              **({"pt": OL.printed_pt(statistics.median(pts))} if pts else {})))
        up = (last - first + 1) - (n + 1)
        if up > 0:
            for c in cells:
                if c.get("_rid") != new_rid and c["row"] > last:
                    c["row"] -= up
            for reg in regions or ():
                for key in ("_last_record_row", "_trailing_group_row"):
                    if reg.get(key) is not None and reg[key] > last:
                        reg[key] -= up
        msgs.append("%d records printed over %d lines each joined, one row per record; "
                    "header row added, not printed: %s" % (n, p, ", ".join(heads)))
    return msgs


#: RUN T21 P5 (owner decision, derived headings OFF by default): a heading is
#: derived only for a table of >= 2 rows and >= 2 columns that prints no
#: header at all and whose columns the page labels nowhere else
#: (`_fold_card_records`). A body column of a table that DOES print a header
#: row is left without a heading (False); True restores the T15 L10 naming.
DERIVE_INTO_PRINTED_HEADER = False

#: RUN T15 L10: the header a column with none printed gets, by what it holds
DERIVED_HEADS =dict(d="Date", a="Amount", n="Number", i="ID", t="Description",
                     gi="ID", gt="Name")
_ID_TEXT = re.compile(r"^(?=[^ ]*\d)[A-Za-z0-9][A-Za-z0-9#/._-]*$")


def _content_kind(cs) -> str:
    """The kind of value a column holds (majority of its cells): d date,
    a amount (a number printed with decimals or a currency format), n other
    number, i identifier (one token with a digit, kept as text), t text."""
    votes = Counter()
    for c in cs:
        v = c.get("value")
        if isinstance(v, (_dt.date, _dt.datetime)):
            votes["d"] += 1
        elif isinstance(v, (int, float)) and not isinstance(v, bool):
            fmt = str(c.get("number_format") or "")
            votes["a" if ("0.00" in fmt or "$" in fmt or isinstance(v, float)) else "n"] += 1
        elif _ID_TEXT.match(str(v or "").strip()):
            votes["i"] += 1
        else:
            votes["t"] += 1
    return votes.most_common(1)[0][0] if votes else "t"


def _panel_title(c) -> bool:
    """A printed heading that can title a label/value pair: printed (not
    derived), over one column so far, at most PANEL_TITLE_WORDS words and
    not a sentence (no quote marks, no full stop or colon inside)."""
    t = str(c.get("text") or "").strip()
    if not t or c.get("_derived_header") or int(c.get("colspan") or 1) > 1:
        return False
    return len(t.split()) <= PANEL_TITLE_WORDS and not re.search(r"[“”\"]|[.:;]\s", t)


#: a panel title has at most this many words
PANEL_TITLE_WORDS = 5


def _derive_headers(cells) -> list:
    """RUN T15 L10: every data column of a table gets a header. On a page
    where a table prints its header row, a body column of that table with
    no header text over it (the group columns an identifier/name line is
    filled down into; a column the printed heading does not reach) gets a
    short header derived from what it holds (DERIVED_HEADS), marked
    `_derived_header`; the Layout check lists each one. When the column
    holds figures/dates and the column left of it holds labels under a
    printed title (a panel title over a label/value pair: `Account Summary`
    over its labels and amounts), the title is widened over it instead
    (`colspan`, one merged cell) - no name is made up. A column whose header
    cell is taken by another cell is left alone; a table part with no
    header row on its page (continued from the page before) is not touched,
    nor one whose printed header covers fewer body columns than it leaves
    bare (a title over a form is not a header row to complete).
    WRONG FIRE: a printed title over a label column whose value column is
    a different thing; the title then reads as heading both. Returns
    messages."""
    msgs = []
    by_rid = {}
    for c in cells:
        if c.get("_rk") == "table" and c.get("_rid"):
            by_rid.setdefault(c["_rid"], []).append(c)
    taken = dict(((c["row"], c["col"]), c) for c in cells)
    for rid, cs in by_rid.items():
        heads = [c for c in cs if c.get("role") == "header"]
        if not heads:
            continue
        h = min(c["row"] for c in heads)
        headed, used = set(), set()
        for c in heads:
            # RUN T15 L11 fix: a heading printed on ANY header row heads its
            # column (a two-level heading: `Kind` under the group row)
            if str(c.get("text") or "").strip():
                used.add(str(c.get("text")).strip().lower())
                for k in range(c["col"], c["col"] + int(c.get("span") or 1)):
                    headed.add(k)
        if not headed:
            continue                    # no printed header row: nothing to complete
        drawn = any(c.get("_drawn") for c in heads)
        body = {}
        for c in cs:
            if (c["row"] > h and c.get("role") in ("value", "group")
                    and c.get("value") not in (None, "")):
                body.setdefault(c["col"], []).append(c)
        if drawn and not (headed and all(
                k + 1 in body and k + 1 not in headed and k in body for k in headed)):
            # RUN T21: the page draws the empty heading cell itself. Only a
            # row of panel titles, EVERY one over a label column with a bare
            # figure column beside it, still has its titles widened
            continue
        added, widened = [], []
        if len([k for k in body if k not in headed]) > len([k for k in body if k in headed]):
            continue                    # a header row is completed, never invented
        for col in sorted(body):
            if col in headed:
                continue
            spot = taken.get((h, col))
            if spot is not None and (spot.get("role") != "header"
                                     or str(spot.get("text") or "").strip()):
                continue
            vals = body[col]
            kind = _content_kind(vals)
            left = next((c for c in heads if c["row"] == h and _panel_title(c)
                         and c["col"] + 1 == col), None)
            if (left is not None and kind != "t"
                    and _content_kind(body.get(left["col"], [])) == "t"):
                # a panel title printed over a label/value pair (`Account
                # Summary` over its labels and their amounts) heads both
                # columns: its span is widened over the values, no name made up
                left["span"] = int(left.get("span") or 1) + 1
                left["colspan"] = left["span"]
                headed.add(col)
                if spot is not None:            # the empty heading cell it now covers
                    cells.remove(spot)
                    taken.pop((h, col), None)
                widened.append("%s '%s' over column %s" % (_a1(h, left["col"]),
                                                         str(left.get("text"))[:30],
                                                         _a1(h, col).rstrip("0123456789")))
                continue
            if drawn or not DERIVE_INTO_PRINTED_HEADER:
                # RUN T21 P5 (owner decision): a table that prints a header row
                # never gets a made-up heading; the column stays unheaded
                continue
            if all(c.get("role") == "group" for c in vals):
                kind = "gi" if kind in ("i", "n") else "gt"
            name = DERIVED_HEADS[kind]
            base, k = name, 2
            while name.lower() in used:
                name, k = "%s %d" % (base, k), k + 1
            used.add(name.lower())
            ref = next((c for c in heads if c["row"] == h), heads[0])
            if spot is None:
                spot = dict(row=h, col=col, role="header", kind="header", bold=True,
                            italic=False, size=ref.get("size"), word_ids=[],
                            _rk="table", _rid=rid, align="center", header=True)
                cells.append(spot)
                taken[(h, col)] = spot
            spot.update(text=name, value=name, _derived_header=True)
            if not spot.get("pt"):
                # RUN T20 P4 (attempt 2): a derived heading looks like the
                # printed headings of its table (their printed size and bold),
                # else it takes the printed size of the values it heads
                for _k in ("pt", "page_bold", "font_color"):
                    if ref.get(_k) is not None:
                        spot[_k] = ref[_k]
                _vp = [v["pt"] for v in vals if v.get("pt")]
                if not spot.get("pt") and _vp:
                    import organized_layout as _OL
                    spot["pt"] = _OL.printed_pt(statistics.median(_vp))
            spot.pop("number_format", None)
            added.append("%s %s" % (_a1(h, col), name))
        if added:
            msgs.append("header added, not printed (derived from the column's values): "
                        + ", ".join(added))
        if widened:
            msgs.append("panel title widened over the values beneath it (no header "
                        "printed over them): " + ", ".join(widened))
    return msgs


def _pack_header_block(cells, regions=()) -> list:
    """RUN T15 L4: a header block never widens the sheet. On a page with a
    table, the MAIN table is the table region with the most rows; the rows
    printed above it (below any earlier table) that are not table rows form
    its header block. A header row reaching right of the main table's last
    column is packed into the table's own columns: each label/value pair
    keeps its column when the pair (and every pair after it) still fits,
    otherwise it moves next to the pair before it; pairs that do not fit on
    the row go on a new row inserted under it (a pair wider than the table
    is cut into rows of the table's width). Rows below move down, and the
    record rows the regions remember move with them. Returns a message per
    row packed. Geometry only: what is a table, a label and a value is
    decided by placement before this runs."""
    tables = {}
    for c in cells:
        if c.get("_rk") == "table" and not c.get("_panel"):
            tables.setdefault(c.get("_rid"), []).append(c)
    if not tables:
        return []
    main = max(tables.values(), key=lambda cs: (len({c["row"] for c in cs}), len(cs)))
    width = max(c["col"] for c in main) + 1
    top = min(c["row"] for c in main)
    above = [max(c["row"] for c in cs) for cs in tables.values()
             if cs is not main and max(c["row"] for c in cs) < top]
    start = max(above) + 1 if above else 0
    rows = {}
    for c in cells:
        if start <= c["row"] < top:
            rows.setdefault(c["row"], []).append(c)
    return _pack_rows_into(cells, rows, width, regions, "the table below")


def _pack_rows_into(cells, rows, width, regions, into) -> list:
    """Pack each of `rows` ({row: cells}) that reaches past `width` columns
    into that width (RUN T15 L4, shared by L11); see `_pack_header_block`."""
    msgs, shift = [], 0
    for r in sorted(rows):
        cs = rows[r]
        if any(c.get("_rk") == "table" or c.get("edited") or c.get("_panel")
               or c.get("colspan", 1) > 1 for c in cs):
            continue
        if max(c["col"] for c in cs) < width:
            continue
        units = []
        for u in _header_units(cs):
            units += [u[k:k + width] for k in range(0, len(u), width)]
        line, cur, placed = 0, 0, []
        for i, u in enumerate(units):
            if cur + len(u) > width:
                line, cur = line + 1, 0
            rest = sum(len(v) for v in units[i:])
            own = u[0]["col"]
            at = own if (own >= cur and line == 0 and own + rest <= width) else cur
            placed.append((u, line, at))
            cur = at + len(u)
        added = line
        for u, ln, at in placed:
            for k, c in enumerate(u):
                c["col"] = at + k
                c["row"] = r + shift + ln
        if added:
            for c in cells:
                if c not in cs and c["row"] > r + shift:
                    c["row"] += added
            for reg in regions or ():
                for key in ("_last_record_row", "_trailing_group_row"):
                    if reg.get(key) is not None and reg[key] > r + shift:
                        reg[key] += added
        msgs.append(f"row {r + shift + 1} packed into the {width} column(s) of {into}"
                    + (f" on {added + 1} rows" if added else ""))
        shift += added
    return msgs


#: RUN T15 L11: a form page's body width is the last column at least this
#: many of its rows reach; a row reaching further is packed into it
FORM_WIDTH_ROWS = 2
#: ... on a page whose label/value form regions span at least this many rows
FORM_MIN_ROWS = 6


def _pack_form_page(cells, regions=()) -> list:
    """RUN T15 L11: a form page (no table: label/value groups side by side,
    two on the left and two on the right) uses the minimum columns that hold
    its groups. The page's body width is the last column reached by at least
    FORM_WIDTH_ROWS rows; a row reaching past it (three boxes printed in one
    strip, `5 State tax | 6 State no. | 7 State income`) is packed into that
    width exactly as a header block is packed into its table (L4): a label
    and its values stay one unit, units move left next to the one before,
    units that still do not fit go on a new row under it. Then a column no
    cell of the page occupies, left of the page's last used column, is
    removed (the cells right of it move left): no empty column between two
    groups. Only rows of label/value FORM regions are measured and packed,
    on a page whose form rows number at least FORM_MIN_ROWS (a 3-line report
    footer is not a form). Pages with a table are left to L4. Geometry only."""
    if not cells or any(c.get("_rk") == "table" and not c.get("_panel") for c in cells):
        return []
    form = [c for c in cells if c.get("_rk") == "form"]
    if len({c["row"] for c in form}) < FORM_MIN_ROWS:
        return []
    reach = {}
    for c in form:
        last = c["col"] + max(1, c.get("colspan", 1)) - 1
        for k in range(last + 1):
            reach.setdefault(k, set()).add(c["row"])
    width = max((k for k, rs in reach.items() if len(rs) >= FORM_WIDTH_ROWS), default=-1) + 1
    msgs = []
    if width >= 2:
        rows = {}
        for c in cells:
            rows.setdefault(c["row"], []).append(c)
        rows = {r: cs for r, cs in rows.items() if all(c.get("_rk") == "form" for c in cs)}
        msgs = _pack_rows_into(cells, rows, width, regions, "the form")
    used = set()
    for c in cells:
        used.update(range(c["col"], c["col"] + max(1, c.get("colspan", 1))))
    top = max(used) if used else 0
    for k in sorted((k for k in range(top) if k not in used), reverse=True):
        for c in cells:
            if c["col"] > k:
                c["col"] -= 1
        msgs.append(f"empty column {k + 1} between two groups removed")
    return msgs


#: a watermark word is at least this many times the page's body size
WATERMARK_SIZE = 3.0


REASON_FOOTNOTE = "a footnote explaining a mark printed in the page's values (not copied)"


def _footnote_lines(page) -> dict:
    """RUN T7 (R10): a line that OPENS with a footnote mark (`* Paid by
    transfer`) explains a mark printed after values elsewhere on
    the page (`1004*`); it is a note, never a row of the table it sits
    under, and is left out with that reason. TRIGGER: the line starts with
    the mark, as its own word, followed by words with no figure, and the
    same mark is printed right after another token on the page. WRONG
    FIRE: a list item bulleted with `*` on a page that also prints `*` after
    a token."""
    by_word = {w["id"]: w for w in page.get("words") or []}
    marked = set()
    for ln in page.get("lines") or []:
        ws = [by_word[i] for i in ln["word_ids"] if i in by_word]
        for a, b in zip(ws, ws[1:]):
            if b["text"] in FOOTNOTE_MARKS and any(ch.isdigit() for ch in a["text"]):
                marked.add(b["text"])
        for w in ws:
            t = w["text"]
            if len(t) > 1 and t[-1] in "*†‡§" and t[0].isdigit():
                marked.add(t[-1])
    out = {}
    for ln in page.get("lines") or []:
        ws = [by_word[i] for i in ln["word_ids"] if i in by_word]
        if len(ws) >= 3 and ws[0]["text"] in marked and ws[-1]["text"] not in FOOTNOTE_MARKS \
                and not any(ch.isdigit() for w in ws[1:] for ch in w["text"]):
            out[ln["id"]] = REASON_FOOTNOTE
    return out


def _watermark_lines(page) -> dict:
    """RUN T6 (R9): a line that is ONE word, printed at an angle (not a
    quarter turn) and at >= WATERMARK_SIZE times the body size, with no
    digit, is the page's own watermark. TRIGGER: that shape. WRONG FIRE: a
    large rotated stamp word that is content (`PAID` across an invoice); it
    is left out and listed on the Layout check with this reason."""
    by_word = {w["id"]: w for w in page.get("words") or []}
    out = {}
    for ln in page.get("lines") or []:
        if len(ln.get("word_ids") or []) != 1:
            continue
        sizes = [float(x["size"]) for x in page.get("lines") or []
                 if x.get("size") and x["id"] != ln["id"]]
        if not sizes:
            continue
        body = statistics.median(sizes)        # the OTHER lines' size
        w = by_word.get(ln["word_ids"][0]) or {}
        rot = abs(float(w.get("rotation") or 0)) % 90
        if rot > 1.0 and float(w.get("size") or 0) >= WATERMARK_SIZE * body                 and not re.search(r"\d", w.get("text") or ""):
            out[ln["id"]] = "background: a large word printed at an angle (watermark)"
    return out


def _line_shape(page, ln):
    segs = G.segments(page, ln)
    if not segs:
        return None
    return (len(segs), float(segs[0][0]["x0"]), float(segs[-1][-1]["x1"]),
            float(ln.get("size") or 0))


def _same_shape(a, b) -> bool:
    """Two lines printed alike: as many pieces, the same left and right
    edges (± 3 pt) and font size (± 0.6 pt)."""
    return a[0] == b[0] and abs(a[1] - b[1]) <= 3.0 and abs(a[2] - b[2]) <= 3.0         and abs(a[3] - b[3]) <= 0.6


def _same_shapes(a, b) -> bool:
    return a is not None and b is not None and len(a) == len(b) and all(
        _same_shape(x, y) for x, y in zip(a, b))


def _join_record_blocks(plan, page) -> dict:
    """RUN T6 B6 (R6): records each printed on the same few lines, set apart
    by white space, are one block - not one block per record with an empty
    row between them. TRIGGER: consecutive label/value regions whose lines
    have the same shape line for line (number of pieces, first left edge,
    last right edge, font size), >= 3 of them. WRONG FIRE: separate field
    blocks that happen to be printed alike (they then share one block, each
    line still its own row)."""
    by_line = {ln["id"]: ln for ln in page.get("lines") or []}
    regs = plan.get("regions") or []

    def top(r):
        return min((by_line[i]["top"] for i in r.get("line_ids") or [] if i in by_line),
                   default=1e9)

    order = sorted(range(len(regs)), key=lambda k: top(regs[k]))

    def shape(r):
        if r.get("kind") != "kv" or not r.get("line_ids"):
            return None
        lns = sorted((by_line[i] for i in r["line_ids"] if i in by_line), key=lambda x: x["top"])
        sh = tuple(_line_shape(page, ln) for ln in lns)
        if not all(sh):
            return None
        # the repeating unit: a block holding two records is the same shape
        for p_ in range(1, len(sh) + 1):
            if len(sh) % p_ == 0 and _same_shapes(sh, sh[:p_] * (len(sh) // p_)):
                return sh[:p_]
        return sh

    runs, cur = [], []
    for k in order:
        sh = shape(regs[k])
        if sh is not None and cur and _same_shapes(shape(regs[cur[-1]]), sh):
            cur.append(k)
            continue
        if len(cur) >= 3:
            runs.append(cur)
        cur = [k] if sh is not None else []
    if len(cur) >= 3:
        runs.append(cur)
    if not runs:
        return plan
    drop, plan = set(), dict(plan)
    new = list(regs)
    for run in runs:
        first = dict(regs[run[0]])
        first["line_ids"] = [i for k in run for i in regs[k]["line_ids"]]
        first["record_block"] = True
        new[run[0]] = first
        drop.update(run[1:])
    plan["regions"] = [r for k, r in enumerate(new) if k not in drop]
    return plan


def _counter_repeats(perc, page) -> bool:
    """RUN T6 (R9): a page number printed beside a field is furniture only
    when the document prints a page number at the same height (± 2 pt) on
    >= 3 pages; otherwise it is kept as printed."""
    def ys(pg):
        out = []
        for ln in pg.get("lines") or []:
            for seg in G.segments(pg, ln):
                # RUN T21 P3: each side of a lone pair mark is a segment too
                # (`PAGE 2 OF 3 • <id>`), as `_kv_rows` cuts it
                for side, _role in _texts_at_marks([(seg, "text")]):
                    if G.is_furniture(" ".join(w["text"] for w in side)):
                        out.append(min(w["top"] for w in side))
        return out
    mine = ys(page)
    if not mine:
        return False
    hits = 0
    for pg in (perc or {}).get("pages") or []:
        # RUN T22 step 6: within the placement freedom the reader states
        tol = max(FURNITURE_POS_TOL, _jitter(page)[0], _jitter(pg)[0])
        if any(abs(y - m) <= tol for y in ys(pg) for m in mine):
            hits += 1
    return hits >= FURNITURE_MIN_PAGES


def _plan_not_usable(plan, page, fb, furniture) -> str:
    """RUN T6 B (R9, R4): why a stored model plan is not used for `page`,
    or "" when it is. The plan is not used when it LEAVES OUT printed lines
    the geometry keeps as content (a heading, an identity line, a section
    title called "page header" or "title") - only lines repeated at the same
    place on >= 3 pages are furniture, and only the page's own watermarks,
    annotations and paragraphs are left out - or when it puts words in other
    table columns, or in or out of a table, than the geometry does without
    naming a single contradiction (a plan that names where and why it
    departs is checked, not overruled - T1 3c). WRONG
    FIRE: a page the geometry reads worse than the plan; it is then laid out
    from the geometry, and the Layout check says so."""
    kept_kinds = {"title", "kv", "table", "form"}
    fb_kept = {lid for r in (fb or {}).get("regions") or [] if r.get("kind") in kept_kinds
               for lid in r.get("line_ids") or []}
    dropped = [e.get("line_id") for e in plan.get("ignored") or [] if isinstance(e, dict)]
    dropped += [lid for r in plan.get("regions") or [] if r.get("kind") not in kept_kinds
                for lid in r.get("line_ids") or []]
    lost = [lid for lid in dropped if lid in fb_kept and lid not in (furniture or {})]
    if lost:
        by_line = {ln["id"]: ln for ln in page.get("lines") or []}
        ex = by_line.get(lost[0], {}).get("text", "")[:40]
        return f"it leaves out {len(lost)} printed line(s) the page keeps, e.g. '{ex}'"
    if geometry_contradictions(plan, page)["named"]:
        return ""                # the plan says where and why it departs
    dis = disagreement(page, plan, fb)
    return dis[0].split(": ", 1)[-1] if dis else ""


def _groups_from_geometry(plan, fb) -> dict:
    """RUN T6 A1: a model plan's table takes the group lines the geometry
    fallback found among ITS OWN body lines when the plan listed none or
    only some: a group line the plan left in the body becomes a junk row and
    every record under it keeps the previous group's key. TRIGGER: a line
    the fallback marks as a group line of a table sits in a model table's
    lines (not its header). WRONG FIRE: the fallback reads a record of
    identifier and name only as a group line; the plan then shows it as a
    group heading too."""
    fb_groups = {lid for r in (fb or {}).get("regions") or [] if r.get("kind") == "table"
                 for lid in r.get("group_header_line_ids") or []}
    if not fb_groups:
        return plan
    out, changed = dict(plan), False
    regions = []
    for r in plan.get("regions") or []:
        if r.get("kind") == "table":
            have = set(r.get("group_header_line_ids") or []) | set(r.get("header_line_ids") or [])
            add = [lid for lid in r.get("line_ids") or [] if lid in fb_groups and lid not in have]
            if add:
                r = dict(r, group_header_line_ids=list(r.get("group_header_line_ids") or []) + add)
                changed = True
        regions.append(r)
    if changed:
        out["regions"] = regions
    return out if changed else plan


def _header_key(ln) -> tuple:
    return tuple(_furniture_tokens(ln))


def _strip_furniture_from_plan(plan, page, furniture, header_keys=()) -> dict:
    """Strip page-furniture lines ({line_id: reason}) from every region of a
    plan - its lines, header lines, group header lines and carried lines -
    and list each in `ignored` with its reason, so furniture never becomes
    content, a group header or a heading. A table that loses all its header
    lines is marked continued, so it keeps the columns and headings of the
    page where its header was first printed."""
    page_lids = {ln["id"] for ln in page.get("lines") or []}
    to_drop = set(furniture) & page_lids
    if not to_drop:
        return plan
    plan = dict(plan)
    new_regions, new_ignored = [], list(plan.get("ignored") or [])
    listed = set()
    for r in plan.get("regions") or []:
        r = dict(r)
        old_hids = list(r.get("header_line_ids") or [])
        for key in ("line_ids", "header_line_ids", "group_header_line_ids",
                    "carried_line_ids"):
            if r.get(key):
                for lid in r[key]:
                    if lid in to_drop and lid not in listed:
                        listed.add(lid)
                        new_ignored.append({"line_id": lid, "reason": furniture[lid]})
                r[key] = [lid for lid in r[key] if lid not in to_drop]
        new_lids, new_hids = r.get("line_ids") or [], r.get("header_line_ids") or []
        # table lost all header lines -> continued (inherits the columns)
        if r.get("kind") == "table" and old_hids and not new_hids:
            r["continued"] = True
            r.pop("labels", None)
        if new_lids or new_hids:
            new_regions.append(r)
    # T5 item 2: ONE TABLE ACROSS PAGES. When the furniture left out on this
    # page includes the column-header line of a table already placed, the
    # page's first table is that table continued: it takes the columns and
    # headings of the page where the header was printed, whatever columns
    # the plan gave it. TRIGGER: a repeated top-of-page line equal to an
    # earlier table's header line. WRONG FIRE: two different tables that
    # print identical headings, the second at the top of later pages.
    by_line_ = {ln["id"]: ln for ln in page.get("lines") or []}
    reprinted = [_header_key(by_line_[lid]) for lid in to_drop
                 if lid in by_line_ and _header_key(by_line_[lid]) in set(header_keys)]
    if reprinted:
        tables = sorted([r for r in new_regions if r.get("kind") == "table"],
                        key=lambda r: min((by_line_[i]["top"] for i in r.get("line_ids") or []
                                           if i in by_line_), default=1e9))
        if tables:
            t = tables[0]
            t["continued"] = True
            t["continues"] = list(reprinted[0])
            t.pop("labels", None)
            t["header_line_ids"] = []
    # T4 item 3: when a table becomes continued, absorb following kv regions
    # that contain table-data lines (non-pair row lines: records).
    # These get misclassified as kv by the geometry on continued pages with
    # dense `Label: value` sub-lines under each record.
    by_line = {ln["id"]: ln for ln in page.get("lines") or []}
    merged_regions: list = []
    absorb_into = None
    for r in new_regions:
        if r.get("kind") == "table" and r.get("continued"):
            absorb_into = r
            merged_regions.append(r)
        elif absorb_into is not None and r.get("kind") in ("kv", "note"):
            kv_lids = r.get("line_ids") or []
            # Note regions (group-name lines) always absorb; kv regions
            # only when they contain at least one non-pair row line (a record).
            if r.get("kind") == "note":
                absorb_into["line_ids"] = (absorb_into.get("line_ids") or []) + kv_lids
                _absorb_groups(absorb_into, page, kv_lids, by_line)
            else:
                has_data_row = any(
                    not G.features(page, by_line[lid]).get("pair")
                    and G.is_row_line(G.features(page, by_line[lid]))
                    for lid in kv_lids if lid in by_line
                )
                if has_data_row:
                    absorb_into["line_ids"] = (absorb_into.get("line_ids") or []) + kv_lids
                    _absorb_groups(absorb_into, page, kv_lids, by_line)
                else:
                    absorb_into = None
                    merged_regions.append(r)
        else:
            absorb_into = None
            merged_regions.append(r)
    plan["regions"] = merged_regions
    plan["ignored"] = new_ignored
    return plan


# ══════════════════════════════════════════════════════════════════════════
# T4 item 4 — two-line records
# ══════════════════════════════════════════════════════════════════════════

def _merge_two_line_records(cells: list) -> list:
    """T4 item 4: fuse two-line transaction records into a single-row table.

    Detects runs of ≥3 (line1, line2) pairs where:
      - line1: all cells bold, ≥2 cells, at least one has an amount number format
      - line2: all cells non-bold, ≥2 cells, has a date nf and an amount nf
      - line2 row == line1 row + 1
      - consecutive pairs separated by ≤3 rows (decoration between pairs is ok)

    Replaces the matched rows with a 4-column table (header + data rows).
    Single-cell decoration rows within the table range are excluded.
    """
    if not cells:
        return cells

    def _has_amt_nf(c):
        nf = c.get("number_format") or ""
        return bool(nf) and "£" in nf

    def _has_date_nf(c):
        nf = c.get("number_format") or ""
        return bool(nf) and "yyyy" in nf.lower()

    rows: dict = {}
    for c in cells:
        rows.setdefault(c["row"], []).append(c)

    def is_line1(rc):
        return (len(rc) >= 2
                and all(c.get("bold", False) for c in rc)
                and any(_has_amt_nf(c) for c in rc))

    def is_line2(rc):
        return (len(rc) >= 2
                and all(not c.get("bold", False) for c in rc)
                and any(_has_date_nf(c) for c in rc)
                and any(_has_amt_nf(c) for c in rc))

    pairs = []
    for r in sorted(rows):
        r2 = r + 1
        if r2 in rows and is_line1(rows[r]) and is_line2(rows[r2]):
            pairs.append((r, r2))

    if not pairs:
        return cells

    runs: list = []
    current = [pairs[0]]
    for i in range(1, len(pairs)):
        if pairs[i][0] - pairs[i - 1][1] <= 3:
            current.append(pairs[i])
        else:
            runs.append(current)
            current = [pairs[i]]
    runs.append(current)

    merge_runs = [r for r in runs if len(r) >= 3]
    if not merge_runs:
        return cells

    remove_rows: set = set()
    for run in merge_runs:
        for r1, r2 in run:
            remove_rows.add(r1)
            remove_rows.add(r2)
        for r in range(run[0][0], run[-1][1] + 1):
            remove_rows.add(r)  # decoration rows between pairs

    new_cells = [c for c in cells if c["row"] not in remove_rows]

    _base = {"header": None, "align": None, "italic": False, "size": 11,
             "word_ids": [], "edited": False}

    for run in merge_runs:
        header_row = run[0][0]
        for ci, label in enumerate(["Description", "Amount", "Date", "Balance"]):
            new_cells.append({**_base,
                              "row": header_row, "col": ci,
                              "text": label, "value": label,
                              "role": "header", "kind": "header", "bold": True})
        for data_idx, (r1, r2) in enumerate(run):
            line1 = rows[r1]
            line2 = rows[r2]
            desc_c = next((c for c in line1 if not _has_amt_nf(c)), line1[0])
            amt_c = next((c for c in line1 if _has_amt_nf(c)), None)
            date_c = next((c for c in line2 if _has_date_nf(c)), None)
            bal_c = next((c for c in line2 if _has_amt_nf(c)), None)
            new_row = header_row + 1 + data_idx
            if desc_c:
                new_cells.append({**desc_c, "row": new_row, "col": 0,
                                  "role": "value", "kind": "value"})
            if amt_c:
                new_cells.append({**amt_c, "row": new_row, "col": 1,
                                  "role": "value", "kind": "value"})
            if date_c:
                new_cells.append({**date_c, "row": new_row, "col": 2,
                                  "role": "value", "kind": "value"})
            if bal_c:
                new_cells.append({**bal_c, "row": new_row, "col": 3,
                                  "role": "value", "kind": "value"})

    return new_cells


# ══════════════════════════════════════════════════════════════════════════
# 3g/3h — the document
# ══════════════════════════════════════════════════════════════════════════

def layout_document(perc, plans=None, order=None, edits=None) -> dict:
    """The structure layout of a perception (`perception.read_document` or a
    stored one): {"pages": [cells], "skipped", "flags", "excluded",
    "plans": {page: plan}, "plan_source": {page: source}, "anchors"} - the
    `pages` list is what `excel_organized.write_layout` writes.

    `plans` maps page number -> a stored model plan; a page without one is
    laid out from the deterministic fallback and says so."""
    # RUN T21 P7: the document's decimal point, for figures of three decimals
    import organized_layout as OL
    token = OL.DECIMAL_POINT.set(OL.decimal_point_of(perc))
    try:
        return _layout_document(perc, plans, order, edits)
    finally:
        OL.DECIMAL_POINT.reset(token)


def _layout_document(perc, plans=None, order=None, edits=None) -> dict:
    out = {"pages": [], "skipped": [], "flags": [], "excluded": [], "plans": {},
           "plan_source": {}, "anchors": {}, "version": PLAN_VERSION}
    import page_types as PT
    import leaders
    perc = leaders.split_leaders(perc)  # RUN T15 L3: dot leaders dropped, label | value
    import write_on_lines
    perc = write_on_lines.drop(perc)    # RUN T21 P4: a line to write on is no value
    import overset
    perc = overset.split_overset(perc)  # RUN T21 P2: a text set over the end of another
    import box_starts
    perc = box_starts.split_boxes(perc)  # RUN T21 P2: two form boxes' headings are two texts
    PT.mark(perc)                      # RUN T14 R4: identifiers read from the page
    if not perc or not perc.get("pages"):
        out["skipped"].append(REASON_NO_PERCEPTION)
        return out
    import as_printed as _AP
    out["flags"] += _AP.header_ocr_flags(perc)
    if order is None:
        order = _order(perc)
    # T5 item 1: lines repeated at the same place across pages
    kept_heads = {}
    furniture = page_furniture(perc, kept=kept_heads)
    header_keys = set()        # column-header lines of the tables placed so far
    last_record = None         # (page index, sheet row, lead) of the last record placed
    trailing_group = None      # (page index, sheet row) of a group row left empty
    prev_fb = None
    prev_tables = []
    around = None              # RUN T21 P4: what runs on past a picture on the page
    for page in perc["pages"]:
        if page.get("picture"):
            around = around or (prev_fb, prev_tables, last_record, trailing_group)
            prev_fb, prev_tables, last_record, trailing_group = None, [], None, None
        elif around:
            (prev_fb, prev_tables, last_record, trailing_group), around = around, None
        if not page.get("lines") and not page.get("needs_ocr"):
            out["skipped"].append(f"page {page['page']}: {REASON_NO_TEXT}")
            continue
        if page.get("needs_ocr"):
            why = (page.get("ocr") or {}).get("error")
            out["skipped"].append(f"page {page['page']}: {REASON_NO_TEXT} (the text layer "
                                  f"is unreadable and the page was not read by OCR"
                                  + (f": {why}" if why else "") + ")")
            continue
        if page.get("ocr"):
            rec = page["ocr"]
            out.setdefault("ocr", {})[page["page"]] = rec
            if rec.get("trust", 1.0) < OCR_TRUST_REVIEW:
                out["flags"].append(f"page {page['page']}: read by OCR with trust "
                                    f"{rec['trust']:.2f} ({rec.get('low_confidence_words', 0)} "
                                    f"word(s) under 60% confidence) - check every value")
            if rec.get("matches_pin") is False:
                out["flags"].append(f"page {page['page']}: OCR by {rec.get('reader')} "
                                    f"{rec.get('reader_version')}, not the pinned "
                                    f"{rec.get('pinned')} - words may differ from production")
        # T4 item 6: a fill-in worksheet (≥3 lines consisting mostly of
        # underscores, e.g. "$ ____________________" or "_______ $ _______")
        # is reader-facing boilerplate; placing it produces many spurious
        # columns that overwhelm the useful data, so it is skipped entirely.
        # RUN T8 (stage 2): the worksheet BLOCK is left out by the plan
        # (`structure_geometry.FILL_IN_REASON`, listed line by line), no
        # longer the whole page - the rest of the page is laid out
        # RUN T8 (stage 3b): a tag drawn in white at the start of a line
        # (`structure_geometry.hidden`) is taken off the line before the
        # plan reads it, and placed in its own margin column after
        page, margin_tags = _hidden_tags(page)
        fb = G.fallback_plan(page, prev_fb, known_furniture=set(furniture or ()))
        page["_counter_furniture"] = _counter_repeats(perc, page)
        stored = (plans or {}).get(page["page"]) or (plans or {}).get(str(page["page"]))
        plan, source = fb, "fallback"
        if stored and page.get("blank_lines"):
            stored = write_on_lines.plan_without(stored, page["blank_lines"])
        if stored:
            errs = validate(stored, page)
            if errs:
                out["flags"].append(f"page {page['page']}: stored plan invalid "
                                    f"({errs[0]}); {REASON_PLAN_INVALID}")
                stored = None
            else:
                why = _plan_not_usable(stored, page, fb, furniture)
                if why:
                    # RUN T6 B: the geometry wins where the model plan departs
                    # from it without naming why - a plan only CONFIRMS
                    out["flags"].append(f"page {page['page']}: the model plan was not used "
                                        f"({why}); laid out from the page's geometry")
                    source = REASON_PLAN_DISAGREES
                    stored = None
            if stored:
                plan, source = _groups_from_geometry(stored, fb), "model"
                for msg in geometry_contradictions(stored, page)["named"]:
                    out["flags"].append(f"page {page['page']}: the plan departs from the "
                                        f"geometry and says why - {msg}")
        # T5 item 1: strip page furniture from the plan (model or fallback);
        # RUN T6 (R9): and the page's own watermark words
        _strip = dict(furniture or {})
        _strip.update(_watermark_lines(page))
        _strip.update(_footnote_lines(page))
        if _strip:
            plan = _strip_furniture_from_plan(plan, page, _strip, header_keys)
        plan = _trailing_group_lines(plan, page)
        plan = _join_record_blocks(plan, page)
        # reviewer edits (structure_edits): plan edits before placement, cell
        # edits after it; in order; reported, never guessed
        import structure_edits as SE
        pedits = SE.for_page(edits if edits is not None else (perc or {}).get(
            "structure_edits"), page["page"])
        if pedits:
            plan, res = SE.apply_plan_edits(plan, page, pedits)
            out.setdefault("edit_results", []).extend(res)
        page["_kept_header_ids"] = {ln["id"] for ln in page["lines"] if ln["id"] in kept_heads}
        bands = []
        if source == "fallback" and not pedits:
            bands = _panel_bands(page) or _grid_bands(page)
            gap = _gap_bands(page, set(furniture or ()) | set(_strip))
            if gap and _bands_within(bands, gap[0]):
                bands = gap
        if bands:
            placed = _place_with_panels(page, bands, order, prev_tables, prev_fb,
                                        set(furniture or ()), _strip, header_keys, plan)
        else:
            placed = place_page(page, plan, order, prev_tables)
        page.pop("_kept_header_ids", None)    # a set: never stored with the page
        if margin_tags:
            _place_margin_tags(page, placed["cells"], margin_tags, order)
        import broken_figures as BR
        _sizes = [ln["size"] for ln in page["lines"] if ln.get("size")]
        BR.join(placed["cells"], page, statistics.median(_sizes) if _sizes else 10.0, order)
        import title_lines as TL
        TL.join(placed["cells"], page, TL.form_extents(placed.get("regions")))  # RUN T21: titles
        _by_line = {ln["id"]: ln for ln in page["lines"]}
        for _r in placed.get("regions") or []:
            if _r.get("kind") == "table":
                header_keys.update(_header_key(_by_line[i]) for i in
                                   (_r.get("header_line_ids") or [])[:1] if i in _by_line)
        if pedits:
            sizes = [ln["size"] for ln in page["lines"] if ln.get("size")]
            body_ = statistics.median(sizes) if sizes else 10.0

            def rebuild(r, c, ws, like):
                cell = _cell(r, c, ws, body_, order, role=like.get("role"))
                for k in ("header", "align", "bold"):
                    if like.get(k) is not None:
                        cell[k] = like[k]
                cell["kind"] = like.get("kind", cell["kind"])
                cell["edited"] = True
                return cell
            out.setdefault("edit_results", []).extend(
                SE.apply_cell_edits(placed["cells"], page, pedits, rebuild))
            for r in out["edit_results"]:
                if not r["applied"] and r.get("page_flagged") is None:
                    r["page_flagged"] = True
                    out["flags"].append(f"page {page['page']}: reviewer edit {r['id']} "
                                        f"({r['op']}) not applied - {r['why']}")
        placed["moved_ids"] = {w["id"] for _reg in placed.get("regions") or []
                               for (_v, _l, _c) in (_reg.get("_carried_annotation") or {}).values()
                               for w in list(_v) + list(_l)} if last_record is not None else set()
        out["flags"] += verify(page, plan, placed, fb if source == "model" else None)
        out["excluded"] += [{**e, "page": page["page"]} for e in placed["excluded"]]
        out.setdefault("unplaced", []).extend(placed.get("unplaced") or [])
        out["plans"][page["page"]] = plan
        out["plan_source"][page["page"]] = source
        out["anchors"][page["page"]] = {r["id"]: r.get("anchor") for r in placed["regions"]}
        # T5 item 3: a sub-line printed at the top of a page belongs to the
        # last record of the page before: its value goes in that record's
        # sub-line column (typed like any value), and its words count as placed
        for _reg in placed.get("regions") or []:
            _carried = _reg.pop("_carried_annotation", None)
            if not _carried:
                continue
            if last_record is None:
                for _lbl, (_vws, _lws, _ci) in _carried.items():
                    out["flags"].append(f"page {page['page']}: a `{_lbl}` sub-line at the top "
                                        f"of the page has no record before it; not placed")
                continue
            _pi, _row, _lead = last_record
            _sizes = [ln["size"] for ln in page["lines"] if ln.get("size")]
            _body = statistics.median(_sizes) if _sizes else 10.0
            for _lbl, (_vws, _lws, _ci) in _carried.items():
                c = _cell(_row, _lead + _ci, _vws, _body, order, label=_lbl, role="value")
                out["pages"][_pi].append(c)
        # RUN T7 (owner): a group heading printed at the foot of a page is
        # placed WHERE IT IS PRINTED (T5 removed it there); its records on
        # this page carry its key on every row, and no heading row is added
        # here unless this page prints one
        for _reg in placed.get("regions") or []:
            if _reg.get("_inherited_group_used") and trailing_group is not None:
                trailing_group = None
        # RUN T6 B6 (R6) kept a record printed on two lines as two rows;
        # RUN T15 L9 (owner) folds a repeated multi-line record into ONE row
        # under a derived header (_fold_card_records, listed on the Layout
        # check). The T4 fusion (_merge_two_line_records, bold + currency
        # specific) stays unused.
        page_cells = _page_grid(placed["cells"], page)
        for _m in _fold_card_records(page_cells, placed.get("regions") or ()):  # RUN T15 L9
            out["flags"].append("page %s: %s" % (page["page"], _m))
        _pack_header_block(page_cells, placed.get("regions") or ())  # RUN T15 L4
        _pack_form_page(page_cells, placed.get("regions") or ())  # RUN T15 L11
        _snap_totals(page_cells)  # RUN T15 L7
        _snap_periods(page_cells, page)  # RUN T16
        _two_sides(page_cells, page)
        # RUN T20 (P1, F10): RUN T16's _one_amount_column moved a statement's
        # item amounts and its totals into ONE column (chosen partly by label
        # words). Replaced: one column per printed amount level.
        _amount_levels(page_cells, page)
        for _m in _derive_headers(page_cells):  # RUN T15 L10
            out["flags"].append("page %s: %s" % (page["page"], _m))
        for msg in _no_two_cells_in_one_place(page_cells):
            out["flags"].append(f"page {page['page']}: {msg}")
        if page_cells:
            out["pages"].append(page_cells)
            for _reg in placed.get("regions") or []:
                if _reg.get("kind") == "table" and _reg.get("_last_record_row") is not None \
                        and page_cells is placed["cells"]:
                    last_record = (len(out["pages"]) - 1, _reg["_last_record_row"],
                                   _reg.get("_lead", 0))
                if _reg.get("kind") == "table" and _reg.get("_trailing_group_row") is not None:
                    trailing_group = (len(out["pages"]) - 1, _reg["_trailing_group_row"])
        last = [r for r in fb["regions"] if r["kind"] == "table"]
        if "_next_fb" in placed:          # laid out in boxes (RUN T11 R1)
            prev_fb = placed.pop("_next_fb")
        else:
            prev_fb = last[-1] if last else prev_fb
    if not out["pages"] and not out["skipped"]:
        out["skipped"].append(REASON_NO_TEXT)
    import as_printed as _AP2
    if not _AP2.include_paragraphs():
        import ruled_rows as RR
        _prose_out(out, {i for p in (perc or {}).get("pages") or []
                         for i in G.choice_words(p)} | RR.row_words(perc), perc=perc)
    # RUN T20 (P1): a document a reviewer has edited keeps the columns the
    # edits were made against (structure_edits finds cells by row, column)
    if not (edits if edits is not None else (perc or {}).get("structure_edits")):
        import empty_ticks as ET
        ET.take_out(out["pages"])                  # RUN T21 (P2)
        _ladder(out, perc, _fold_columns)
        _mark_printed_lines(out, perc)
        ET.write_back(out["pages"])
    else:
        _mark_printed_lines(out, perc)
    _date_formats(out, date_format(perc, order))   # RUN T15 L8
    return out


def _ladder(out, perc, fold) -> None:
    """RUN T21 (P2): the sheet's columns once every page is laid out: figures
    two pages print on one edge share a column, the fold of As Printed, then
    the column ladder (`column_ladder.py`). The printed edges are lent to the
    cells for these passes only."""
    import column_ladder as CL
    by_id = {w["id"]: w for p in (perc or {}).get("pages") or [] for w in p.get("words") or []
             if "id" in w}
    cells = [c for page in out["pages"] for c in page]
    for pi, page in enumerate(out["pages"]):
        for c in page:
            ws = [by_id[i] for i in c.get("word_ids") or [] if i in by_id]
            if ws:
                c.update(x0=min(w["x0"] for w in ws), x1=max(w["x1"] for w in ws))
            c["page"] = pi
    placed = [c for c in cells if "x1" in c]
    CL.totals_run_on(placed)
    CL.one_edge_one_column(placed)
    CL.years_over_figures(placed)
    CL.headings_over_years(placed)
    fold(out, perc)
    if ORGANIZED_INDENT_FOLD:
        _indent_fold(out, perc)
    CL.drop_unprinted(cells)
    import ruled_heading as RH
    home = {w["id"]: p for p in (perc or {}).get("pages") or [] for w in p.get("words") or [] if "id" in w}
    read = {}                    # a page without text has no cells here
    for c in cells:
        for i in (c.get("word_ids") or [])[:1]:
            if i in home:
                read.setdefault(c["page"], home[i])
    RH.stand(cells, read,
             lambda c: isinstance(c.get("value"), (int, float)) and not isinstance(c.get("value"), bool), span=False)
    for c in cells:
        for k in ("x0", "x1", "page"):
            c.pop(k, None)


#: RUN T23 R4 (D1 Organized half): a label printed one step deeper than the
#: labels around it stays in their column with an indent (`_indent_fold`).
#: OFF until its DEV gate is judged.
ORGANIZED_INDENT_FOLD = False


def _indent_fold(out, perc=None) -> int:
    """RUN T23 R4 (D1, Organized half; property of T22 run 16): in one block
    (one page, one region `_rid`), a column K whose cells are all left-aligned
    text, each on a row where column K-1 holds nothing, each BETWEEN two rows
    of the block that column K-1 fills, is a deeper level of K-1's labels, not
    a column: its cells move into K-1 with `indent` = their printed step from
    the block's K-1 edge, in characters (the page's median word width per
    character). Decided per block, never for a whole column:
    the column's cells in other blocks stay. A step less than one character
    is the same edge (indent 0); a step over `as_printed.INDENT_MAX_CHARS`
    characters, or a column printed LEFT of K-1's edge, is no indent - no
    move. Needs the printed edges `_ladder` lends (`x0`). Returns cells moved."""
    import as_printed as _AP
    home = {w["id"]: p for p in (perc or {}).get("pages") or [] for w in p.get("words") or []
            if "id" in w}
    moved = 0
    for page in out["pages"]:
        # the character unit is measured ALONG the line - the median width
        # per character of the page's words - which a text layer and a scan
        # reader measure alike; a line's height (`size`) on a scan is ink
        # height and runs smaller than the print's em (T23 R1)
        per = []
        for c in page:
            p = next((home[i] for i in c.get("word_ids") or () if i in home), None)
            if p is not None:
                per = [(w["x1"] - w["x0"]) / len(w["text"]) for w in p.get("words") or []
                       if len(str(w.get("text") or "")) >= 3 and w["x1"] > w["x0"]]
                break
        ch = statistics.median(per) if per else 5.0
        blocks = {}
        for c in page:
            if c.get("_rid") is not None:
                blocks.setdefault(c["_rid"], []).append(c)
        for cs in blocks.values():
            moved += _indent_fold_block(cs, ch, _AP.INDENT_MAX_CHARS, page)
    return moved


def _left_text(c) -> bool:
    v = c.get("value")
    return (isinstance(v, str) and bool(v.strip()) and "x0" in c and c.get("colspan", 1) == 1
            and c.get("rowspan", 1) == 1 and c.get("align") in (None, "left")
            and not c.get("edited"))


def _text_left_of(c, cells) -> bool:
    """Another cell on `c`'s row holds text in a column left of `c`'s."""
    return any(o is not c and o["row"] == c["row"] and o["col"] < c["col"]
               and str(o.get("value") if o.get("value") is not None else "").strip()
               for o in cells)


def _indent_fold_block(cs, ch, max_chars, page=None) -> int:
    import as_printed as _AP
    moved = 0
    again = True
    while again:
        again = False
        cols = sorted({c["col"] for c in cs})
        for k in cols:
            if k == 0:
                continue
            a = [c for c in cs if c["col"] == k - 1]
            b = [c for c in cs if c["col"] == k]
            if not a or not b or not all(_left_text(c) for c in a + b):
                continue
            # a deeper LEVEL is labels: a value-shaped text (an identifier,
            # an amount, a date) beside a label column is that label's value
            if any(_AP._value_shaped(c.get("text") or c.get("value")) for c in b):
                continue
            a_rows = {c["row"] for c in a}
            ids = {id(c) for c in b}
            busy = {(c["row"], j) for c in (page or cs) if id(c) not in ids
                    for j in range(c["col"], c["col"] + c.get("colspan", 1))}
            if any((c["row"], k - 1) in busy for c in b):
                continue
            # a deeper level STARTS its row (T23 run 10): a text with other
            # text printed left of it on its row is a heading or a record
            # cell of a matrix (`Rate | Hours | Earnings`), not an indent
            if any(_text_left_of(c, page or cs) for c in b):
                continue
            if not all(min(a_rows) < c["row"] < max(a_rows) for c in b):
                continue
            base = min(c["x0"] for c in a)
            steps = [(c["x0"] - base) / ch for c in b]
            if min(steps) < 0 or max(steps) > max_chars:
                continue
            for c, s in zip(b, steps):
                c["col"] = k - 1
                c["indent"] = int(s) if s >= 1.0 else 0     # whole characters
                moved += 1
            again = True
            break
    # the same level printed in ONE column already (a reading whose columns
    # the solver never split at the step - a scan of the same print): a
    # column's labels count from its shallowest label in the block; a label
    # one or more characters deeper, between two rows of that edge, shows
    # its step. Labels only (a value-shaped text keeps the edge).
    import as_printed as _AP
    # The edge is where the labels are PRINTED (x0); an alignment flag the
    # reading gave a label at the edge does not move the edge.
    def label(c):
        v = c.get("value")
        return (isinstance(v, str) and v.strip() and "x0" in c and c.get("colspan", 1) == 1
                and c.get("align") != "center" and not _AP._value_shaped(c.get("text") or v))
    for k in sorted({c["col"] for c in cs}):
        col = [c for c in cs if c["col"] == k and label(c)]
        if len(col) < 3 or any(c.get("indent") for c in cs if c["col"] == k):
            continue
        base = min(c["x0"] for c in col)
        edge_rows = [c["row"] for c in col if (c["x0"] - base) / ch < 1.0]
        for c in col:
            s = (c["x0"] - base) / ch
            if (1.0 <= s <= max_chars and _left_text(c)
                    and min(edge_rows) < c["row"] < max(edge_rows)
                    and not _text_left_of(c, page or cs)):
                # whole characters (floor), as As Printed's in-column steps:
                # two labels of one printed level jitter across a half
                c["indent"] = int(s)
                moved += 1
    return moved


def _fold_columns(out, perc=None) -> int:
    """RUN T20 (P1 step 6, F1/F11/F24): the column-earns-its-place rule of
    As Printed (column_fold.py, ONE implementation) over the document's
    sheet: all its pages share the sheet's columns, so the rule sees every
    page's rows. A figure is a cell holding a number; its printed edges come
    from its words; a reviewer's edit is pinned where it was put."""
    import column_fold as CF
    cells = [c for page in out["pages"] for c in page]
    pi = {id(c): i for i, page in enumerate(out["pages"]) for c in page}
    if not cells:
        return 0
    by_id = {w["id"]: w for p in (perc or {}).get("pages") or [] for w in p.get("words") or []
             if "id" in w}

    def edges(c):
        ws = [by_id[i] for i in c.get("word_ids") or [] if i in by_id]
        return (min(w["x0"] for w in ws), max(w["x1"] for w in ws)) if ws else None

    def ncols():
        return max(c["col"] + c.get("colspan", 1) for c in cells)
    return CF.fold_columns(
        cells, ncols, row_key=lambda c: (pi[id(c)], c["row"]),
        is_figure=lambda c: isinstance(c.get("value"), (int, float)) and not isinstance(c.get("value"), bool),
        pinned=lambda c: bool(c.get("edited")), edges=edges,
        align=lambda c: "right" if isinstance(c.get("value"), (int, float)) else c.get("align"))


def _mark_printed_lines(out, perc) -> None:
    """RUN T14 (D1): a text cell whose words the page prints on two or more
    lines (a label wrapped inside its box: `9 Number of properties securing
    the / mortgage`) carries `printed_chars` - the character count of its
    longest printed line - so the Regular writer can wrap it as printed
    instead of widening its column to the whole joined text. A cell read
    from one printed line carries nothing.

    RUN T20 (P3 resumed, I14; P2 rule 3 "a two-line label is ONE cell with a
    line break"): lines are told apart by VERTICAL OVERLAP (`printed_rows`,
    never by baseline or font size), and when the cell's text is exactly its
    words line after line, the page's line breaks are written into it - the
    cell then shows the page's lines, not a wrap Excel places by width.
    Words of the cell that its text does not hold are left out of the
    reading. RUN T21 (carry-in 2): the data cell of a table RECORD is one
    value, not a label: the lines its column wrapped it over are joined by a
    space, so the value can be searched, sorted and matched; it still carries
    `printed_chars`, so it is shown wrapped as printed. A continuation line
    holds letters and has no value of its own - no other cell is printed on
    it; a line that fails this is a separate item stacked in the cell
    (`12.50` over `410`) and keeps its break. Text stacked one character per line (vertical or rotated text,
    `C/o/d/e`) is ONE run: no break, no wrap."""
    import printed_rows as PR
    import ruled_rows as RR
    record = RR.row_words(perc)          # RUN T21 (P2): the page rules the record, all its lines are one
    words = {}
    for page in perc.get("pages") or []:
        for w in page.get("words") or []:
            if w.get("id"):
                words[w["id"]] = w
    for cells in out["pages"]:
        for c in cells:
            if not isinstance(c.get("value"), str) or len(c.get("word_ids") or ()) < 2:
                continue
            toks = Counter(c["value"].split())
            ws = []
            for i in c["word_ids"]:
                w = words.get(i)
                if w is not None and toks[w["text"]] > 0:
                    toks[w["text"]] -= 1
                    ws.append(w)
            if len(ws) < 2:
                continue
            ws.sort(key=lambda w: ((w["top"] + w["bottom"]) / 2, w["x0"]))
            lines, cur = [], [ws[0]]
            for w in ws[1:]:
                tall = max(cur, key=lambda v: v["bottom"] - v["top"])
                if PR.same_line(w, tall):
                    cur.append(w)
                else:
                    lines.append(cur)
                    cur = [w]
            lines.append(cur)
            if len(lines) < 2:
                continue
            if all(len(ln) == 1 and len(ln[0]["text"]) == 1 for ln in lines):
                continue                     # stacked characters: one run
            c["printed_chars"] = max(sum(len(w["text"]) for w in ln) + len(ln) - 1
                                     for ln in lines)
            if c.get("role") == "value" and c.get("_rk") == "table" and (ws[0]["id"] in record or all(
                    any(ch.isalpha() for w in ln for ch in w["text"])
                    and not any(PR.same_line(o, max(ln, key=lambda v: v["bottom"] - v["top"]))
                                for oc in cells if oc is not c
                                for o in (words.get(i) for i in oc.get("word_ids") or ()) if o)
                    for ln in lines[1:])):
                continue                     # a record's wrapped value: one text
            texts = [" ".join(w["text"] for w in sorted(ln, key=lambda v: v["x0"])) for ln in lines]
            # only where every line holds a run of two or more letters or
            # digits: a line that is a lone mark (`b.`, a dash `‐`) is a
            # separate item stacked under the others, not a line of one text
            if " ".join(texts) == " ".join(c["value"].split()) and all(
                    re.search(r"[^\W_]{2}", t) for t in texts):
                c["value"] = "\n".join(texts)


_PROSE_WORD = re.compile(r"^[a-z][a-z'’\-]*[,.;:]?$")
_SENTENCE = re.compile(r"(?:\b[a-z]{3,}\)?[.;][\"”)]?\s*$|\b[a-z]{2,}[.;]\s+[A-Z])")
_MONEY_WORD = re.compile(r"[$€£¥]\s?\d|\d,\d{3}|\d\.\d{2}(?!\d)")
_BOX_ID = re.compile(r"^(?:\d{1,2}[a-z]?|[a-z])$")
_LIST_MARK = re.compile(r"^(?:[•·\-–*]|\(?\d{1,2}[.)]|\(?[a-z][.)])$")


def _prose_cell(text) -> bool:
    """Running sentence text by LOOK: at least 5 words, at least 3 of them
    lower-case words, almost no digits."""
    ws = str(text or "").split()
    if len(ws) < 5 or str(text).rstrip().endswith(":"):
        return False                     # a label (`Visit our web site at:`) is not prose
    lower = sum(1 for w in ws if _PROSE_WORD.match(w))
    digits = sum(1 for w in ws if any(ch.isdigit() for ch in w))
    # an AMOUNT in the text is a value, never paragraph text to leave out
    # (`Balance of approx. $5,498 remains outstanding`)
    money = any(_MONEY_WORD.search(w) for w in ws)
    return lower >= 3 and lower >= 0.5 * len(ws) and digits <= 1 and not money


def _data_tokens(c) -> set:
    """RUN T15 (L5): the DATA words of a cell - an amount (currency, thousands
    separator, two decimals), a date, or an ID (4+ digits) - punctuation off.
    A small count in a sentence (`60 days`, `step #3`, `Line 4`) is wording,
    not data: a disclosure's `within 60 days` is not a value of the
    statement."""
    txt = c.get("text") if c.get("text") is not None else c.get("value")
    out = set()
    for w in str(txt or "").split():
        if not any(ch.isdigit() for ch in w):
            continue
        if _MONEY_WORD.search(w) or G.has_date(w) or sum(ch.isdigit() for ch in w) >= 4:
            out.add(w.strip(".,;:()[]$%*\"'"))
    return out


#: RUN T15 (L5): the Layout check reason for the rest of a text-only page
TEXT_ONLY_PAGE_REASON = ("text on a page that prints only paragraphs (no figure, date, "
                         "amount or ID): not copied to Organized")


#: RUN T21 7B (run 85): a paragraph's next printed line leaves with it even
#: when the sheet put other text between them (`_next_line_of`)
PROSE_NEXT_LINE = True
#: RUN T21 7B (run 102): in `_prose_out`, a figure protects the text of its
#: own panel's sheet row only (`_panel_key`), never a paragraph line of the
#: panel beside it that levelling put on the same row
PANEL_OWN_FIGURES = True
#: RUN T21 7B (run 86): ... also when the first line is a RUN inside a removed
#: cell that fused it with a line of another type size (`_next_line_of`)
FUSED_RUNS = True
#: RUN T21 7B (run 104): a paragraph's FIRST line on a row that holds a figure
#: leaves with its next line when every figure of that row answers another
#: label (`_prose_first_lines`)
PROSE_FIRST_LINE = True


#: RUN T22 step 2: a page whose rest holds a filled FIELD - a short label
#: ending in a colon with its value in the next cell of its row (`Prepared
#: by:` | `<firm name>`) - is not a text-only page (`_field_pair`)
TEXT_ONLY_KEEPS_PAIRS = True


_SPOKEN = re.compile(r"(?:[!?…]|\b[a-z][\w'’\-]*[.;])[\"”’)]?$|^[(\[\"“‘']")


def _cell_text(c) -> str:
    return str(c.get("text") if c.get("text") is not None else c.get("value") or "").strip()


def _is_label(t) -> bool:
    return t.endswith(":") and 2 <= len(t) and len(t.split()) <= 5


def _label_counts(pages) -> dict:
    """How often each label text (casefolded) stands as a label cell in the
    whole document - a field is named once, a speaker of a script on every
    line he speaks."""
    n = {}
    for cells in pages:
        for c in cells:
            t = _cell_text(c)
            if _is_label(t):
                n[t.casefold()] = n.get(t.casefold(), 0) + 1
    return n


def _field_pair(rest, label_counts=None) -> bool:
    """RUN T22 step 2: `rest` (what is left of a page once its paragraphs are
    out) holds a FILLED FIELD: a cell of at most five words ending in a
    colon, and right next to it on its row (the next column) its value - a
    cell that is not itself a label, holds a letter or digit and does not
    read as a spoken or written sentence (it ends in `!`, `?`, `…` or a
    lower-case word with a full stop, or opens with a bracket or a quote).
    The label must stand ONCE in the whole document (`label_counts`): a
    form names a field once, a script repeats its speakers' names before
    every line (`<NAME>:` | `Hello.`), and that is dialogue, not data.
    A filled field is data of the document, never paragraph text, so the
    page is not text-only. Geometry and punctuation only: no label word is
    tested."""
    rows = {}
    for c in rest:
        rows.setdefault(c["row"], []).append(c)
    for c in rest:
        t = _cell_text(c)
        if not _is_label(t) or (label_counts or {}).get(t.casefold(), 1) > 1:
            continue
        for o in rows.get(c["row"], []):
            v = _cell_text(o)
            if o is not c and o["col"] == c["col"] + 1 and v and not v.endswith(":") \
                    and re.search(r"[^\W_]", v) and not _SPOKEN.search(v):
                return True
    return False


def _is_figure(c) -> bool:
    v = c.get("value")
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _prose_first_lines(cells, rows, gone, kept, follows, figured, by_word) -> None:
    """RUN T21 7B (run 104): a row's figure protects the text of its row (a
    transaction's description is never prose) - but not a paragraph line
    that only shares the row: the page prints a text cell between the two
    (`* Appreciation or depreciation ...` | `Withdrawals` | -1,082.86), so
    the figure answers that label. Such a line leaves when (1) it reads as
    prose, (2) the page prints its NEXT line (`_next_line_of`, geometry) and
    that line is already left out as paragraph text, and (3) every figure of
    its row has another text cell strictly between it and the line. Its list
    mark (`*`, `1.`) standing right before it on the row leaves too. Without
    this the first half of a footnote stood on the sheet and its second half
    was listed out - one paragraph cut in two."""
    for c in cells:
        if id(c) in gone or id(c) in kept or not figured(c):
            continue
        t = str(c.get("text") or "").strip()
        if not _prose_cell(t) or _BOX_ID.match(t.split()[0]):
            continue
        row = rows.get(c["row"], [])
        figs = [f for f in row if _is_figure(f)]

        def apart(f):
            lo, hi = sorted((f["col"], c["col"]))
            return any(o is not c and not _is_figure(o) and lo < o["col"] < hi
                       and str(o.get("text") or "").strip() for o in row)
        if not figs or not all(apart(f) for f in figs):
            continue
        nxt = next((o for o in cells if id(o) in gone and _next_line_of(c, o, by_word)), None)
        if nxt is None:
            continue
        gone.add(id(c))
        follows.setdefault(id(nxt), id(c))
        left = [o for o in row if o["col"] < c["col"]]
        if left:
            mark = max(left, key=lambda o: o["col"])
            if mark["col"] == c["col"] - 1 and id(mark) not in kept \
                    and _LIST_MARK.match(str(mark.get("text") or "").strip()):
                gone.add(id(mark))


def _next_line_of(o, c, by_word, runs_only=False) -> bool:
    """RUN T21 7B: the page prints cell `c` as the NEXT LINE of cell `o`'s
    text: c's first word starts at the left edge of o's first word (within
    half the type size), in the same type size (10%), and its top lies at
    most 0.6 of that size under the bottom of o's last word. Geometry only,
    so it holds wherever the sheet put the two cells. `runs_only`: only the
    later runs of o count (run 86, a line left out by an earlier stage)."""
    oi, ci = o.get("word_ids") or [], c.get("word_ids") or []
    if not oi or not ci or oi[0] not in by_word or oi[-1] not in by_word or ci[0] not in by_word:
        return False
    first, last, head = by_word[oi[0]], by_word[oi[-1]], by_word[ci[0]]
    if not (first[0] == last[0] == head[0]):          # one page
        return False

    def follows(start, end, bottom) -> bool:
        fs, hs = start.get("size"), head[1].get("size")
        if not fs or not hs or abs(fs - hs) > 0.1 * max(fs, hs):
            return False
        gap = head[1]["top"] - bottom
        return abs(head[1]["x0"] - start["x0"]) <= 0.5 * fs and -0.1 * fs <= gap <= 0.6 * fs \
            and head[1]["top"] > end["top"]
    if not runs_only and follows(first[1], last[1], last[1]["bottom"]):
        return True
    if not FUSED_RUNS:
        return False
    # RUN T21 7B (run 86): or the start of a RUN of words inside o - a line
    # of large type fused, at one baseline, with a line of small type beside
    # it (a callout sentence next to a picture of a statement): the next
    # line continues the run, not the cell's first word. A run breaks where
    # the next word starts left of the last one (a new line), stands more
    # than one type size to its right, or is a size more than 10% apart.
    ws = [by_word[i][1] for i in oi if i in by_word and by_word[i][0] == head[0]]
    runs, cur = [], []
    for w in ws:
        if cur:
            p = cur[-1]
            ps, s = p.get("size") or 10.0, w.get("size") or 10.0
            if w["x0"] < p["x0"] or w["x0"] - p["x1"] > max(ps, s) \
                    or abs(ps - s) > 0.1 * max(ps, s):
                runs.append(cur)
                cur = []
        cur.append(w)
    if cur:
        runs.append(cur)
    return any(follows(r[0], r[-1], max(w["bottom"] for w in r)) for r in runs[1:])


def _prose_out(out, keep=frozenset(), perc=None) -> None:
    """RUN T9 (4.2): paragraph, instruction and disclosure text is OFF by
    default, whatever its layout (two columns of sentences, a side column
    next to a form, bullets): a prose cell on a row that prints no figure is
    left out, with the bullets / list numbers of its row and the sentence
    tails right under it in its column (`delinquent on that amount.`); every
    paragraph is listed ONCE on Layout check (its first words and how many
    printed pieces). Rows holding a figure are never touched (a transaction
    description is never prose), nor a cell holding a word of `keep` (RUN
    T21: the page's choice questions, `G.choice_words`, and the records of a
    drawn text table, `ruled_rows.row_words`: a sentence in a ruled cell is
    that record's value)."""
    import as_printed as _AP3
    # RUN T15 (L5): a date, amount or ID printed in paragraph text and
    # nowhere else on the sheet is data: its cell stays
    elsewhere = {t for cells in out["pages"] for c in cells
                 if not _prose_cell(c.get("text")) for t in _data_tokens(c)}
    by_word = {w["id"]: (p.get("page"), w) for p in (perc or {}).get("pages") or []
               for w in p.get("words") or []} if PROSE_NEXT_LINE else {}
    # RUN T21 7B (run 86): lines an earlier stage already left out as note or
    # paragraph text - a next printed line of one of them leaves too (a
    # callout's first line fused, at one baseline, into a small-type note
    # line beside it went with that note; its second line stayed alone)
    gone_lines = []
    if by_word and FUSED_RUNS:
        line_words = {ln["id"]: ln.get("word_ids") or [] for p in (perc or {}).get("pages") or []
                      for ln in p.get("lines") or [] if ln.get("id") is not None}
        gone_lines = [{"word_ids": line_words[e["line_id"]]} for e in out.get("excluded") or []
                      if e.get("line_id") in line_words and re.search(
                          r"note text|paragraph", str(e.get("reason") or ""))]

    def _has_data(cells):
        return any(not isinstance(c.get("value"), str) or _data_tokens(c) for c in cells)
    # RUN T22 step 2: label texts over the whole document, before any page
    # loses its paragraphs (`_field_pair`)
    labels = _label_counts(out["pages"]) if TEXT_ONLY_KEEPS_PAIRS else {}
    for pi, cells in enumerate(out["pages"]):
        rows = {}
        for c in cells:
            rows.setdefault(c["row"], []).append(c)
        fig_keys = {}
        for r, cs in rows.items():
            for o in cs:
                if isinstance(o.get("value"), (int, float)) and not isinstance(o.get("value"), bool):
                    fig_keys.setdefault(r, set()).add(o.get("_panel_key"))

        def figured(c):
            # RUN T21 7B (run 102, PANEL_OWN_FIGURES): a figure keeps the text
            # of ITS OWN panel's row only - a figure of the panel printed
            # beside it shares the sheet row by levelling, not by record
            ks = fig_keys.get(c["row"])
            return bool(ks) and (not PANEL_OWN_FIGURES or c.get("_panel_key") in ks)
        gone = set()
        # a boxed form's label opens with its box id (`3 Excess golden ...`,
        # `e Employee's first name ...`): never prose
        kept = {id(c) for c in cells if keep & set(c.get("word_ids") or ())}
        cand = [c for c in cells if not figured(c) and _prose_cell(c.get("text"))
                and id(c) not in kept and not _BOX_ID.match(str(c.get("text") or "").split()[0])]
        # RUN T14 (P1): nor a HEADING - one short line printed larger than
        # the page's usual text (its most common sheet size), starting with a
        # capital or a digit, not a sentence, with no large line directly
        # over or under it (`Welcome to your new, enhanced banking statement`
        # over its paragraph). Large type running on over several lines
        # (`help Dana - a new account holder` / `graduate - ...`), or a page
        # set large throughout, is paragraph text and stays so
        sizes = [c.get("size") or 11 for c in cells]
        usual = max(set(sizes), key=sizes.count) if sizes else 11
        big = [c for c in cells if (c.get("size") or 11) > 11 and str(c.get("text") or "").strip()]

        def _heading(c):
            t = str(c.get("text") or "").strip()
            return (t[:1].isupper() or t[:1].isdigit()) \
                and (c.get("size") or 11) > max(11, usual) and len(t.split()) <= 10 \
                and not _SENTENCE.search(t) and not t.endswith((".", ",", ";")) \
                and not any(o is not c and o["col"] == c["col"] and abs(o["row"] - c["row"]) == 1
                            for o in big)
        cand = [c for c in cand if not _heading(c)]
        # seeds: SENTENCES (or three prose cells stacked in a column); then the
        # run grows: a prose cell within three rows of a removed one in its
        # column belongs to the same text. A lone form label is never a seed.
        for c in cand:
            mates = sum(1 for o in cand if o is not c and o["col"] == c["col"]
                        and abs(o["row"] - c["row"]) <= 2)
            if _SENTENCE.search(str(c.get("text") or "")) or mates >= 2:
                gone.add(id(c))
        grow = True
        while grow:
            grow = False
            for c in cand:
                if id(c) not in gone and any(id(o) in gone and o["col"] == c["col"]
                                             and abs(o["row"] - c["row"]) <= 3 for o in cand):
                    gone.add(id(c))
                    grow = True
        changed = True
        follows = {}
        while changed:
            changed = False
            for c in cells:
                if id(c) in gone or figured(c):
                    continue
                t = str(c.get("text") or "").strip()
                mates = [o for o in rows.get(c["row"], []) if id(o) in gone]
                # the line above: the row over it, or (large type leaves a
                # blank row between its lines) two rows over with nothing
                # printed between (RUN T14 P1: `The information you need in
                # a clear,` / `organized format.` at 28 pt)
                above = [o for o in cells if id(o) in gone and o["col"] == c["col"]
                         and (0 < c["row"] - o["row"] <= 1 or (
                             c["row"] - o["row"] == 2 and not rows.get(c["row"] - 1)))]
                # RUN T21 7B: or the PAGE prints it as the next line of a
                # removed one (same left edge, same type size, one line pitch
                # under it) although the sheet put other text between them -
                # a large-type sentence beside a small-type picture
                prev = None if above or not t[:1].islower() or not by_word else next(
                    (o for o in cells if id(o) in gone and _next_line_of(o, c, by_word)), None)
                if prev is None and not above and t[:1].islower() and gone_lines:
                    # only a FUSED line: a whole note line's own next line
                    # is that stage's business (T15: a figure in it is data)
                    prev = next((o for o in gone_lines
                                 if _next_line_of(o, c, by_word, runs_only=True)), None)
                    if prev is not None:
                        gone_lines.remove(prev)          # listed as a text of its own
                        prev = False
                if prev:
                    follows[id(c)] = id(prev)   # listed with its sentence
                if (mates and _LIST_MARK.match(t)) or prev is not None or (
                        above and t[:1].islower() and len(t.split()) <= 6):
                    gone.add(id(c))
                    changed = True
        if PROSE_FIRST_LINE and by_word:
            _prose_first_lines(cells, rows, gone, kept, follows, figured, by_word)
        # RUN T14 (AUD D-d): a LABEL whose value is removed here goes with
        # it - the cell right before it on its row, ending in a colon
        # (`Payment terms:` | `net 30 days. Please quote ...`): kept alone it
        # showed a field as empty when the page fills it. The label is
        # listed with its text on Layout check
        for c in cells:
            if id(c) in gone:
                continue
            t = str(c.get("text") or "").rstrip()
            if t.endswith(":") and not figured(c) and any(
                    id(o) in gone and o["col"] == c["col"] + 1 for o in rows.get(c["row"], [])):
                gone.add(id(c))
        gone -= kept | {id(c) for c in cells if not _data_tokens(c) <= elsewhere}
        # a next printed line stays where its first line stays
        while any(k in gone and v not in gone for k, v in follows.items()):
            gone -= {k for k, v in follows.items() if v not in gone}
        if not gone:
            continue
        # RUN T15 (L5): a TEXT-ONLY page - what is left once its paragraphs
        # are out carries no figure, date, amount or ID (headings and the
        # broken tails of two-column prose: `investigation.`, `information.`)
        # - is left out whole and listed. A figure, date, amount or ID left on
        # the page keeps every cell that is not paragraph text; and only a
        # page of a document whose OTHER pages carry data goes: a document
        # that is all prose keeps its headings (RUN T14 P1), never an empty
        # sheet.
        rest = [c for c in cells if id(c) not in gone and str(c.get("text") or c.get("value") or "").strip()]
        text_only = set()
        # RUN T22 step 2: a filled field (`label:` | value) is data too
        if rest and not kept and not _has_data(rest) \
                and not (TEXT_ONLY_KEEPS_PAIRS and _field_pair(rest, labels)) and any(
                _has_data(o) for pj, o in enumerate(out["pages"]) if pj != pi):
            text_only = {id(c) for c in rest}
            gone |= text_only
        page = _page_number_of(out, pi)
        runs, last_row, run_of = [], None, {}
        for c in sorted((c for c in cells if id(c) in gone and id(c) not in text_only),
                        key=lambda c: (c["row"], c["col"])):
            if follows.get(id(c)) in run_of:
                run_of[follows[id(c)]].append(c)
                run_of[id(c)] = run_of[follows[id(c)]]
                continue
            if runs and last_row is not None and c["row"] - last_row <= 2:
                runs[-1].append(c)
            else:
                runs.append([c])
            run_of[id(c)] = runs[-1]
            last_row = c["row"]
        for run in runs:
            # the WHOLE paragraph: a figure inside it (a date, "60 days") must
            # be readable on Layout check, not cut off after 80 characters
            whole = " ".join(str(c.get("text") or "") for c in run)
            out["excluded"].append({"page": page, "line": None,
                                    "text": f"{whole} ({len(run)} pieces)",
                                    "reason": _AP3.PARAGRAPH_REASON})
        if text_only:
            rest = sorted((c for c in cells if id(c) in text_only), key=lambda c: (c["row"], c["col"]))
            whole = " / ".join(str(c.get("text") or c.get("value") or "") for c in rest)
            out["excluded"].append({"page": page, "line": None,
                                    "text": f"{whole} ({len(rest)} pieces)",
                                    "reason": TEXT_ONLY_PAGE_REASON})
        out["pages"][pi] = [c for c in cells if id(c) not in gone]


def _page_number_of(out, pi):
    pages = sorted(out.get("plan_source") or {})
    return pages[pi] if pi < len(pages) else pi + 1


#: RUN T15 L8: the date format of an Organized sheet, by the way the document
#: prints its own dates. Day first (numeric or `01 Oct 2026`) is shown with
#: the month as a word, so no reader can take it the other way round
DATE_DAY_FIRST, DATE_MONTH_FIRST_NAMED, DATE_ISO = "dd mmm yyyy", "mmm d, yyyy", "yyyy-mm-dd"


def date_format(perc, order=None) -> str:
    """RUN T15 L8: the number format for the dates of an Organized sheet,
    taken from the document: the style most of its printed dates use. A
    document whose numeric dates are day-month-year (`order` "DMY") or that
    prints `01 Oct 2026` gets DATE_DAY_FIRST (never mm/dd/yyyy); one printing
    `September 30, 2021` and no numeric dates gets DATE_MONTH_FIRST_NAMED;
    ISO dates DATE_ISO; month-day-year numeric dates (and a document with no
    dates) keep organized_layout.DATE_FORMAT."""
    import dates as D
    import organized_layout as OL
    votes = {"numeric": 0, "dmy_named": 0, "mdy_named": 0, "iso": 0}
    for p in (perc or {}).get("pages") or []:
        ws = [str(w.get("text") or "") for w in p.get("words") or []]
        for i, t in enumerate(ws):
            t = t.strip().rstrip(",;")
            m = D._NUMERIC.match(t)
            if m and len(t) >= 8 and D.parse_date(t).ok:
                votes["iso" if len(m.group(1)) == 4 else "numeric"] += 1
                continue
            three = " ".join(ws[i:i + 3]).strip().rstrip(",;")
            for key, rx, mon in (("dmy_named", D._NAMED_DMY, 2), ("mdy_named", D._NAMED_MDY, 1)):
                m = rx.match(three)
                if m and m.group(mon).lower().rstrip(".") in D._MONTHS                         and len(m.group(3)) == 4:
                    votes[key] += 1
    if order == "DMY":
        return DATE_DAY_FIRST
    top = max(votes, key=lambda k: (votes[k], k == "numeric"))
    if not votes[top] or top == "numeric":
        return OL.DATE_FORMAT
    return {"dmy_named": DATE_DAY_FIRST, "mdy_named": DATE_MONTH_FIRST_NAMED,
            "iso": DATE_ISO}[top]


def _date_formats(out, fmt) -> None:
    """Every date cell written in the one sheet format gets the document's."""
    import organized_layout as OL
    if fmt == OL.DATE_FORMAT:
        return
    for cells in out.get("pages") or []:
        for c in cells:
            if c.get("number_format") == OL.DATE_FORMAT:
                c["number_format"] = fmt


def _order(perc):
    import dates as D
    texts = [w["text"] for p in perc.get("pages") or [] for w in p.get("words") or []
             if re.match(r"^\d{1,2}[/.-]\d{1,2}[/.-]\d{2,4}$", w["text"])]
    try:
        return D.document_order(texts)[0]
    except Exception:
        return None


def file_hash(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


#: RUN T11 S4: do not ask the model for a page whose geometry plan validates
PLANS_SKIP_VALID_GEOMETRY = True


def make_plans(perc, ask_page: Callable, file_sha: str, model: str,
               cache: Optional[dict] = None, log=lambda s: None) -> dict:
    """Model plans for every page of a perception, one call per page (more
    for a long page, through ask_plan), cached by file hash + model + prompt
    version + page: the same input gives the same plan and is never asked
    twice. `ask_page(page)` returns an `ask(prompt, line_ids)` for that page
    (it carries the page image). Stored on the perception as `plans`, with
    the key and source, so a regenerated export lays out identically."""
    cache = cache if cache is not None else {}
    plans = perc.setdefault("plans", {})
    todo = []
    for page in perc.get("pages") or []:
        if not page.get("lines"):
            continue
        key = plan_key(file_sha, model, page["page"])
        hit = cache.get(key) or (plans.get(str(page["page"])) or {})
        if hit.get("key") == key and hit.get("plan"):
            plans[str(page["page"])] = hit
            continue
        # RUN T11 S4: a page whose GEOMETRY plan validates is not asked. On
        # the recorded real plans (tools/t11_plans_compare.py), every such
        # page laid out from geometry placed at least as many words with no
        # more flags than from the model's plan, which the layout mostly
        # overrode anyway ("model_plan_disagreed_geometry_used"). Stored as
        # a fallback plan (never read as a model plan), so it is not asked
        # again either.
        if PLANS_SKIP_VALID_GEOMETRY:
            try:
                geo = G.fallback_plan(page)
                valid = not validate(geo, page)
            except Exception:
                valid = False
            if valid:
                plans[str(page["page"])] = {
                    "key": key, "plan": geo, "source": "fallback", "errors": [],
                    "skipped": "geometry plan validates", "version": PLAN_VERSION,
                    "prompt_version": PROMPT_VERSION, "model": model}
                log(f"page {page['page']}: geometry plan validates - model not asked")
                continue
        todo.append((page, key))

    def one(page):
        return ask_plan(ask_page(page), page, log=log)
    # RUN T10 (stage 2.3): the pages' plan calls run AT ONCE (each in a copy
    # of the caller's context), capped by the process-wide model-call limit
    # in LLMRouter.extract; stored in page order, so the plans are the same
    # as one after another.
    import contextvars
    from concurrent.futures import ThreadPoolExecutor
    conc = max(1, min(len(todo), int(_setting("PLAN_CALL_CONCURRENCY", 8) or 1))) if todo else 1
    if conc > 1:
        with ThreadPoolExecutor(max_workers=conc, thread_name_prefix="docagent-plan") as pool:
            futs = [pool.submit(contextvars.copy_context().run, one, pg) for pg, _k in todo]
            results = [f.result() for f in futs]
    else:
        results = [one(pg) for pg, _k in todo]
    for (page, key), res in zip(todo, results):
        entry = {"key": key, "plan": res["plan"], "source": res["source"],
                 "errors": res.get("errors") or [], "version": PLAN_VERSION,
                 "prompt_version": PROMPT_VERSION, "model": model}
        plans[str(page["page"])] = entry
        cache[key] = entry
    return plans


def _setting(name, default):
    try:
        import llm_contract as C
        return C.setting(name, default)
    except Exception:
        return default


def stored_plans(perc) -> dict:
    """page number -> MODEL plan, from a perception's stored `plans` (a
    fallback plan stored there is not a model plan and is recomputed)."""
    out = {}
    for k, e in ((perc or {}).get("plans") or {}).items():
        if isinstance(e, dict) and e.get("source") == "model" and e.get("plan"):
            try:
                out[int(k)] = e["plan"]
            except (TypeError, ValueError):
                continue
    return out
