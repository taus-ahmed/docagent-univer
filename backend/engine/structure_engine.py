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

import hashlib
import re
import statistics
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
    return {"bold": any(w.get("bold") for w in words) and all(
                w.get("bold") for w in words if w["text"].strip()),
            "italic": all(w.get("italic") for w in words) if words else False,
            "size": OL.sheet_size(statistics.median(sizes) if sizes else body, body)}


def _cell(row, col, words, body, order, label=None, text=None, **kw):
    import organized_layout as OL
    t = " ".join(w["text"] for w in words) if text is None else text
    # a currency sign printed apart from its figure is one value: `$ 6` is `$6`
    t = re.sub(r"(^|\s)([$€£¥₹]) (?=[\d.,(-]*\d)", r"\1\2", t)
    val, fmt = OL.typed(t, order, label)
    glued = False
    if isinstance(val, (int, float)) and not isinstance(val, bool) and _two_figures(t):
        # RUN T6 A2: a numeric cell equals ONE printed figure. Two figures
        # printed apart (`31` and `14.09`) are never read as one number
        # (3114.09): the cell keeps its text and verification says so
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
#: a small count (`Number of Checks 8`): a value only after a label of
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
    that is a value on its own (`Opening £4,312.88`, `Routing 071000505`,
    `Debited On 08/26/2019`, `Number of Checks 8`) is a label and its value;
    pieces joined by a separator mark (`Account 1 · Sort code 04-00-72`)
    are one pair each, any figure, the mark counted but never a cell.
    TRIGGER: label words (`_label_ok`) then exactly one figure of
    `_VALUE_FIGURE` shape - or a 1-3 digit count after >= 3 label words, of
    which at most one starts lower-case. WRONG FIRE: a name ending in an
    amount or a long number (`Plan 2024.50`, `Ref 12345678`) is split in two.
    Left whole: `Box 18`, `Form 1120`, `June 2021`, `PO Box 17867`, a city
    and ZIP code, a rate (`18.000%`), a piece starting with its figure
    (`12 transactions`). None when the piece is not of that shape."""
    if len(seg) < 2:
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
    toks = [x for x in t.split() if any(ch.isdigit() for ch in x)]
    return len(toks) >= 2 and not all(_THOUSANDS_GROUP.fullmatch(x) for x in toks[1:])


def split_pairs(seg) -> list:
    """[(words, role)] for one segment: EVERY `Label:` in it starts a pair,
    not only the first (`Ref: AB-12 Date: 01/02/2030 - 01/03/2030`
    is two pairs). A later label runs back from its colon word to just after
    the last word of the value before it that carries a digit; with no digit
    to stop at, the label is the colon word alone (`Blue Ltd Phone:`
    keeps `Blue Ltd` as the value)."""
    colons = [i for i, w in enumerate(seg) if w["text"].endswith(":") and len(w["text"]) > 1]
    if not colons:
        return _label_figure_pairs(seg) or [(seg, "text")]
    out = []
    start = 0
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


def _kv_rows(page, lines, by_word, gut, dropped=None):
    """A label/value region: each printed line one row, pairs side by side,
    the label exactly as printed WITH its colon, its value in the next
    cell. A segment that is page furniture on its own (`Page 2 of 5`
    printed beside a field) is left out and put in `dropped`."""
    rows = []
    for ln in lines:
        segs = _signs_to_figures(G.segments(page, ln, gut), dropped)
        cells = []
        for seg in segs:
            if len(segs) > 1 and G.is_furniture(" ".join(w["text"] for w in seg)):
                if dropped is not None:
                    dropped.append({"words": seg, "reason": "page furniture (a page number "
                                    "beside a field)"})
                continue
            cells += split_pairs(seg)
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
    return rows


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
        _stack_columns(cells, gut)
        built = []
        for c in cells:
            cell = _cell(c["_r"], c["_col"], c["_ws"], body, order, label=c["_label"],
                         role=c["_role"])
            extra = [i for w in c["_ws"] for i in w.get("_sep_ids") or []]
            if extra:
                cell["counted_ids"] = cell["word_ids"] + extra
            built.append(cell)
        return built, r - row0
    if kind == "table":
        return _place_table(region, page, lines, row0, order, body, prev_tables)
    if kind == "form":
        return _place_form(region, page, row0, order, body)
    return [], 0


def _stack_columns(cells, gut) -> None:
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
            if a["_role"] == "label" and b["_role"] == "value":
                follows.add(id(b))
    anchors = sorted({c["_ws"][0]["x0"] for c in cells if id(c) not in follows})
    clusters = []
    for x in anchors:
        if clusters and x - clusters[-1][-1] <= gut:
            clusters[-1].append(x)
        else:
            clusters.append([x])
    if len(clusters) < 2:
        return
    def k_of(x):
        return next(i for i, cl in enumerate(clusters) if cl[0] <= x <= cl[-1])
    width = [1] * len(clusters)
    for row in by_row.values():
        for a, b in zip(row, row[1:]):
            if id(b) in follows:
                width[k_of(a["_ws"][0]["x0"])] = 2
    start = [sum(width[:i]) for i in range(len(clusters))]
    new = {}
    for row in by_row.values():
        used = set()
        prev = None
        for c in row:
            if id(c) in follows and prev is not None:
                col = new[id(prev)] + 1
            else:
                col = start[k_of(c["_ws"][0]["x0"])]
            if col in used:
                return                      # a collision: keep line order
            used.add(col)
            new[id(c)] = col
            prev = c
    for c in cells:
        c["_col"] = new[id(c)]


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
    for row in FB.field_rows(page, [f for f in region.get("fields") or []
                                    if f.get("label_ids") or f.get("value_ids")]):
        col = 0
        for f in row:
            labs = [by_word[i] for i in f["label_ids"] if i in by_word]
            vals = [by_word[i] for i in f["value_ids"] if i in by_word]
            if labs:
                cells.append(_cell(r, col, labs, body, order, text=FB.label_text(labs),
                                   role="label"))
            col += 1
            if vals:
                lab = FB.label_text(labs) if labs else None
                text = "".join(w["text"] for w in vals if w["text"] in FB._CURRENCY) + \
                    " ".join(w["text"] for w in vals if w["text"] not in FB._CURRENCY)
                cells.append(_cell(r, col, vals, body, order, label=lab, text=text,
                                   role="value"))
            col += 1
        r += 1
    return cells, r - row0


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
    for ci in parts:
        g = ci // n
        if not groups_rows[g] or not groups_rows[g][-1].get(ci % n):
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
    carried_annotation: dict = {}  # label_text -> value_words (cross-page carry)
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
        if f["pair"] and _figure_label(ws):
            # T5 item 2: a record whose last text ends with a colon (a
            # description cut off at a colon) is no `Label: value` line - its
            # "label" would hold the record's dates and amounts; it is placed
            # word by word like any row
            f = dict(f, pair=False)
        if f["pair"]:
            # a `Label: value` line inside a table is placed by PAIRS: a label
            # stays whole in the column of its first word, its value goes to
            # the column of the value's first word (the next free column when
            # that is the label's own)
            # RUN T6 A2: a value printed in pieces with a column gap between
            # them (`Total:  31  ...  14.09`) is one cell per piece, each in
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
            for w in ws:
                ci = G.anchored_column(w, G.column_of(w, cols), cols, set(parts))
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
            row = {}
            for sg in G.segments(page, ln):
                ci = G.column_of(sg[0], cols)
                while ci in row and ci + 1 < len(cols):
                    ci += 1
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
        region["_carried_annotation"] = {lbl: (v, lw, syn_ci_map[lbl])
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
    if reprinted:
        # the same heading printed again over a continuation (every page of
        # a statement reprints it): written once, above the first rows
        region["reprinted_header"] = True
    if (not region.get("continued") or not prev_tables) and not reprinted:
        span_ids = set()
        if region.get("spanning_heads"):
            # group headings over two or more columns: their own header row
            for sp in region["spanning_heads"]:
                ws = [w for w in page["words"] if w["id"] in set(sp["word_ids"])]
                c = _cell(r, lead + sp["cols"][0], ws, body, order, text=sp["text"], bold=True,
                          align="center", role="header", header=True,
                          span=sp["cols"][1] - sp["cols"][0] + 1)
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
        # T4 item 5: group columns (identifier and name) get synthetic header cells
        if lead > 0:
            cells.append(_cell(r, 0, [], body, None, text="#",
                               bold=True, align="center", role="header", header=True))
            cells.append(_cell(r, 1, [], body, order, text="Name",
                               bold=True, align="center", role="header", header=True))
        for ci in range(n):
            ws = sorted(hw.get(ci, []), key=lambda w: (w["top"], w["x0"]))
            c = _cell(r, lead + ci, ws, body, order, text=labels[ci],
                      bold=True, align="center", role="header", header=True)
            cells.append(c)
        # T5 item 3: sub-line column headings (the sub-line's own label)
        for _i, _syn_lbl in enumerate(syn_label_order):
            c = _cell(r, lead + n + _i, [], body, order, text=_syn_lbl,
                      bold=True, align="center", role="header", header=True)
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
            align = "right" if cols[ci].get("align") == "right" else None
            c = _cell(r, lead + ci, ws, body, order, label=labels[ci], role="value")
            if align:
                c["align"] = align
            cells.append(c)
        # T5 item 3: the record's sub-line columns; the label words printed on
        # every sub-line are written once, as the column's heading
        sub_ids = list(row.get("_sub_label_ids") or [])
        for _i, _syn_lbl in enumerate(syn_label_order):
            _vws = row.get(syn_base + _i)
            if _vws is not None:
                c = _cell(r, lead + n + _i, _vws, body, order, label=_syn_lbl, role="value")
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
    cells, excluded, placed = [], [], []
    row = 0
    for reg in regions:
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
                                "group_closed": reg.get("_group_closed"),
                                "last_group": reg.get("_last_group")})
        row += used + 1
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
    _rules_to_cells(page, plan, cells)
    return {"cells": cells, "excluded": excluded, "regions": placed}


def _rules_to_cells(page, plan, cells):
    """Underline (a stroke just under a cell's words, 80% of their width)
    and thick rules (1.5 pt+, 30% of the page) on the row printed above."""
    rules = page.get("rules") or []
    if not rules:
        return
    by_word = {w["id"]: w for w in page["words"]}
    width = float(page.get("width") or 612)
    rows_bottom = {}
    for c in cells:
        ws = [by_word[i] for i in c.get("word_ids") or [] if i in by_word]
        if not ws:
            continue
        x0, x1 = min(w["x0"] for w in ws), max(w["x1"] for w in ws)
        bot = max(w["bottom"] for w in ws)
        rows_bottom.setdefault(c["row"], []).append(bot)
        for rx0, rx1, y, th in rules:
            if th < 1.5 and 0 <= y - bot <= 3 and \
                    min(rx1, x1) - max(rx0, x0) >= 0.8 * (x1 - x0):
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
# is KEPT on the first page that prints it; bottom-of-page furniture
# (report footer, page numbering) is left out on every page. Every line left
# out is in `excluded` with its reason.

#: a line must repeat on at least this many pages (thresholds: RUN_T5_REPORT)
FURNITURE_MIN_PAGES = 3
#: same place = tops (or distances from the page foot) within this many points
FURNITURE_POS_TOL = 2.0
#: same font = sizes within this many points
FURNITURE_SIZE_TOL = 0.5
_PAGE_COUNTER = re.compile(r"^\d{1,4}$")

REASON_RUNNING_HEADER = "repeated page header (printed at the same place on {n} pages; kept once, on page {first})"
REASON_PAGE_FOOTER = "page footer (printed at the same place on {n} pages)"


def _furniture_tokens(ln):
    return " ".join((ln.get("text") or "").split()).casefold().split()


def _same_furniture_text(a, b) -> bool:
    if len(a) != len(b) or not a:
        return False
    diff = [(x, y) for x, y in zip(a, b) if x != y]
    if not diff:
        return True
    return len(diff) == 1 and bool(_PAGE_COUNTER.match(diff[0][0])) \
        and bool(_PAGE_COUNTER.match(diff[0][1]))


def page_furniture(perc, min_pages=None, pos_tol=None) -> dict:
    """{line_id: reason} for every line to leave out as page furniture (see
    the TRIGGER above); a top-of-page line on the first page that prints it
    is not in the result (it is kept)."""
    min_pages = FURNITURE_MIN_PAGES if min_pages is None else min_pages
    pos_tol = FURNITURE_POS_TOL if pos_tol is None else pos_tol
    pages = [p for p in perc.get("pages") or [] if p.get("lines")]
    if len(pages) < max(2, min_pages):
        return {}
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
                if abs(o[at] - e[at]) <= pos_tol and abs(o[4] - e[4]) <= FURNITURE_SIZE_TOL \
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
            first = min(hit)
            if pi != first:
                out[e[0]["id"]] = REASON_RUNNING_HEADER.format(
                    n=len(hit), first=pages[first]["page"])
        # and from the foot of the page up
        for e in reversed(lns):
            if e[0]["id"] in out:
                break
            hit = pages_matching(pi, e, 3)
            if len(hit) < min_pages:
                break
            out[e[0]["id"]] = REASON_PAGE_FOOTER.format(n=len(hit))
    return out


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
    out = {"pages": [], "skipped": [], "flags": [], "excluded": [], "plans": {},
           "plan_source": {}, "anchors": {}, "version": PLAN_VERSION}
    if not perc or not perc.get("pages"):
        out["skipped"].append(REASON_NO_PERCEPTION)
        return out
    if order is None:
        order = _order(perc)
    # T5 item 1: lines repeated at the same place across pages
    furniture = page_furniture(perc)
    header_keys = set()        # column-header lines of the tables placed so far
    last_record = None         # (page index, sheet row, lead) of the last record placed
    trailing_group = None      # (page index, sheet row) of a group row left empty
    prev_fb = None
    prev_tables = []
    for page in perc["pages"]:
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
        _blank_lines = sum(
            1 for ln in page.get("lines", [])
            if ln.get("text", "").count("_") >= 4
            and ln["text"].count("_") >= len(ln["text"]) * 0.4
        )
        if _blank_lines >= 3:
            out["skipped"].append(
                f"page {page['page']}: fill-in worksheet (≥3 blank lines) skipped")
            continue
        fb = G.fallback_plan(page, prev_fb)
        stored = (plans or {}).get(page["page"]) or (plans or {}).get(str(page["page"]))
        plan, source = fb, "fallback"
        if stored:
            errs = validate(stored, page)
            if errs:
                out["flags"].append(f"page {page['page']}: stored plan invalid "
                                    f"({errs[0]}); {REASON_PLAN_INVALID}")
            else:
                plan, source = _groups_from_geometry(stored, fb), "model"
                for msg in geometry_contradictions(stored, page)["named"]:
                    out["flags"].append(f"page {page['page']}: the plan departs from the "
                                        f"geometry and says why - {msg}")
        # T5 item 1: strip page furniture from the plan (model or fallback)
        if furniture:
            plan = _strip_furniture_from_plan(plan, page, furniture, header_keys)
        plan = _trailing_group_lines(plan, page)
        # reviewer edits (structure_edits): plan edits before placement, cell
        # edits after it; in order; reported, never guessed
        import structure_edits as SE
        pedits = SE.for_page(edits if edits is not None else (perc or {}).get(
            "structure_edits"), page["page"])
        if pedits:
            plan, res = SE.apply_plan_edits(plan, page, pedits)
            out.setdefault("edit_results", []).extend(res)
        placed = place_page(page, plan, order, prev_tables)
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
        # T5 item 3: a group heading printed at the foot of the page before,
        # whose records open this page, is not an empty group row there
        for _reg in placed.get("regions") or []:
            if _reg.get("_inherited_group_used") and trailing_group is not None:
                _pi, _row = trailing_group
                out["pages"][_pi] = [c for c in out["pages"][_pi]
                                     if not (c["row"] == _row and c.get("trailing_group"))]
                trailing_group = None
        # T4 item 4: fuse two-line transaction records into a 4-column table
        page_cells = _merge_two_line_records(placed["cells"])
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
        prev_fb = last[-1] if last else prev_fb
    if not out["pages"] and not out["skipped"]:
        out["skipped"].append(REASON_NO_TEXT)
    return out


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
    for page in perc.get("pages") or []:
        if not page.get("lines"):
            continue
        key = plan_key(file_sha, model, page["page"])
        hit = cache.get(key) or (plans.get(str(page["page"])) or {})
        if hit.get("key") == key and hit.get("plan"):
            plans[str(page["page"])] = hit
            continue
        res = ask_plan(ask_page(page), page, log=log)
        entry = {"key": key, "plan": res["plan"], "source": res["source"],
                 "errors": res.get("errors") or [], "version": PLAN_VERSION,
                 "prompt_version": PROMPT_VERSION, "model": model}
        plans[str(page["page"])] = entry
        cache[key] = entry
    return plans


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
