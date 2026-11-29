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
SHEET_KEYS = ("cells", "colWidths", "merges", "repeatRows", "regions", "rules")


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
