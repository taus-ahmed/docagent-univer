"""Multi-sheet templates (RUN T7, Stage 6; design: docs/ADR_multisheet_templates.md).

A template's grid is either the single-sheet `SheetSaveData` every template
has today ({"cells", "colWidths", "merges", "repeatRows", "regions"?}) or a
multi-sheet one:

    {"sheets": [{"name": "Summary", "cells": {...}, "colWidths": [...],
                 "merges": {...}, "repeatRows": [...], "regions": [...],
                 "rules": [...]?}, ...]}

An old template is never rewritten: it LOADS as one sheet named "Sheet1".
Every reader that works per sheet asks `sheets_of`; a reader not yet made
per-sheet asks `first_sheet` and says so (`other_sheets_note`).
"""
from __future__ import annotations

DEFAULT_SHEET = "Sheet1"
MAX_SHEETS = 20
SHEET_KEYS = ("cells", "colWidths", "merges", "repeatRows", "regions", "rules", "formulas", "examples", "noFill",
              "notTables", "readTables", "imported", "fill", "structureOnly", "rowHeights", "freeze", "hiddenRows", "hiddenCols", "page",
              "typed")                   # RUN T19: typed cells the person said to keep although they look like data
#: RUN T16: sheet i's rows are addressed from i * STRIDE in the engine and in
#: a stored result, so one document is read once for every sheet and a value's
#: address still names its sheet
STRIDE = 1000


def is_multi(grid) -> bool:
    return isinstance(grid, dict) and isinstance(grid.get("sheets"), list)


def sheets_of(grid) -> list:
    """[(name, single-sheet grid)] - an old grid is one sheet, as stored."""
    if not isinstance(grid, dict):
        return []
    if not is_multi(grid):
        return [(DEFAULT_SHEET, grid)] if isinstance(grid.get("cells"), dict) else []
    out, seen = [], set()
    for i, sh in enumerate(grid["sheets"][:MAX_SHEETS]):
        if not isinstance(sh, dict) or not isinstance(sh.get("cells"), dict):
            continue
        name = str(sh.get("name") or f"Sheet{i + 1}").strip()[:31] or f"Sheet{i + 1}"
        base, k = name, 2
        while name in seen:
            name = f"{base[:28]} {k}"
            k += 1
        seen.add(name)
        out.append((name, {k_: sh[k_] for k_ in SHEET_KEYS if k_ in sh}))
    return out


def first_sheet(grid):
    s = sheets_of(grid)
    return s[0][1] if s else None


def other_sheets_note(grid):
    """A plain-words note when a multi-sheet grid reaches a reader that uses
    only its first sheet (nothing silently dropped)."""
    s = sheets_of(grid)
    if len(s) <= 1:
        return None
    return (f"this template has {len(s)} sheets; only '{s[0][0]}' is used here - "
            f"{', '.join(n for n, _g in s[1:])} not yet")


def shapes(grid) -> list:
    """[(name, compute_shape)] per sheet."""
    import template_shape as TS
    return [(n, TS.compute_shape(g)) for n, g in sheets_of(grid)]


# -- RUN T16: several sheets as one grid, and back -----------------------------
def flatten(grid):
    """A several-sheet grid with its cells ALSO at the top level (sheet i from
    row i * STRIDE), which is what the engine reads. Any other grid is itself."""
    if not is_multi(grid):
        return grid
    cells, merges = {}, {}
    for i, (_n, g) in enumerate(sheets_of(grid)):
        for src, dst in ((g.get("cells") or {}, cells), (g.get("merges") or {}, merges)):
            for k, v in src.items():
                try:
                    r, c = map(int, str(k).split(","))
                except ValueError:
                    continue
                dst[f"{r + i * STRIDE},{c}"] = v
    rules = [x for _n, g in sheets_of(grid) for x in g.get("rules") or []] + list(grid.get("rules") or [])
    return {**grid, "cells": cells, "merges": merges, "colWidths": [], "repeatRows": [],
            **({"rules": rules} if rules else {})}


def _ref(r, c):
    import template_shape as TS
    return TS._ref(r, c)


def shape_of(grid, log=None):
    """The shape of a several-sheet grid: each sheet's own, moved to its rows."""
    import template_shape as TS
    out, names = None, set()
    parts = sheets_of(grid)
    for i, (name, g) in enumerate(parts):
        s, by = TS.compute_shape(g, log=log), i * STRIDE
        for f in s.get("field_slots") or []:
            f["row"] += by
            f["ref"] = _ref(f["row"], f["col"])
            f["section"] = f.get("section") or name
        for b in s.get("repeat_bands") or []:
            for k in ("header_row", "start_row", "end_row"):
                b[k] += by
            for f in b.get("fields") or []:
                f["row"] += by
            base, k = b["name"], 2
            if base.casefold() in names:
                b["name"] = f"{base} ({name})"
            while b["name"].casefold() in names:
                b["name"], k = f"{base} ({name} {k})", k + 1
            names.add(b["name"].casefold())
        s["header_rows"] = [r + by for r in s.get("header_rows") or []]
        if out is None:
            out = s
            continue
        for k in ("field_slots", "repeat_bands", "header_rows"):
            out[k] = list(out.get(k) or []) + list(s.get(k) or [])
        for k in ("label_columns", "value_columns"):
            out[k] = sorted(set(out.get(k) or []) | set(s.get(k) or []))
        out["required_columns"] = max(out.get("required_columns") or 0, s.get("required_columns") or 0)
        a, b2 = out.get("coverage") or {}, s.get("coverage") or {}
        out["coverage"] = {k: (a.get(k, b2.get(k)) if type(a.get(k, b2.get(k))) is not type(b2.get(k, a.get(k)))
                               else (a[k] and b2[k]) if isinstance(a.get(k), bool) and k in b2
                               else (a[k] + b2[k]) if k in a and k in b2 else a.get(k, b2.get(k)))
                           for k in {**a, **b2}}
    if out is None:
        return TS._empty_shape()
    for n, f in enumerate(out.get("field_slots") or [], 1):
        f["slot_id"] = f"F{n}"
    if not out.get("coverage"):
        out.pop("coverage", None)
    if grid.get("rules") and out.get("coverage"):
        from rules import rule_problems, rules_of
        out["coverage"]["blocking"] = list(out["coverage"].get("blocking") or []) + rule_problems(
            rules_of(grid), out["field_slots"], out["repeat_bands"])
    out["summary"] = TS.describe(out)
    return out


def sheet_view(ed, i):
    """A stored result as sheet `i` sees it: its own addresses, 0-based rows."""
    import re
    if not isinstance(ed, dict):
        return ed
    lo, hi = i * STRIDE, (i + 1) * STRIDE

    def back(ref):
        m = re.fullmatch(r"([A-Za-z]+)(\d+)", str(ref))
        return f"{m[1]}{int(m[2]) - lo}" if m and lo < int(m[2]) <= hi else None

    def pick(d):
        return {back(k): v for k, v in (d or {}).items() if back(k)}
    sm = ed.get("slot_map") or {}
    tables, mine = [], set()
    for t in sm.get("tables") or []:
        if not lo <= t.get("start_row", 0) < hi:
            continue
        t = {**t, **{k: t[k] - lo for k in ("header_row", "start_row", "end_row") if k in t}}
        if t.get("fields"):
            t["fields"] = [{**f, "row": f["row"] - lo} for f in t["fields"]]
        tables.append(t)
        mine.add(f"{t['name']}_rows")
    other = {f"{t['name']}_rows" for t in sm.get("tables") or []} - mine
    v = ed.get("validation") or {}
    out = {k: x for k, x in ed.items() if k not in other}
    out.update({
        "slot_map": {**sm, "tables": tables, "fields": [{**f, "ref": back(f.get("ref"))} for f in sm.get("fields") or []
                                                        if back(f.get("ref"))]},
        "extracted_fields": pick(ed.get("extracted_fields")), "field_provenance": pick(ed.get("field_provenance")),
        "validation": {**v, "confidence_map": {**{k: x for k, x in (v.get("confidence_map") or {}).items()
                                                  if not re.fullmatch(r"[A-Z]+\d+", str(k))},
                                               **pick(v.get("confidence_map"))},
                       "flagged_fields": [{**f, "ref": back(f.get("ref")) or f.get("ref")}
                                          for f in v.get("flagged_fields") or [] if isinstance(f, dict)
                                          and (back(f.get("ref")) or not re.fullmatch(r"[A-Z]+\d+", str(f.get("ref"))))]}})
    if i:
        for k in ("not_captured", "blank_form"):
            out.pop(k, None)
    return out
