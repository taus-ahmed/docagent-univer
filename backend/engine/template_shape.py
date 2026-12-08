"""
DocAgent — Template Shape (Phase 2a)

A template carries its own shape instead of having it re-inferred from cell
text on every extraction. The shape says which rows are headers, which columns
hold labels, which hold values, and which bands repeat.

THE ONE RULE
    a cell with text in it is a STATIC label
    an empty cell is a SLOT

This replaces the separate "extract here" marker (`extractTarget`). The marker
was a second, independent way of saying the same thing, and the two could
disagree — a cell could be marked extractable and also contain text, and
nothing decided which won. Under the one rule there is nothing to disagree
about. `extractTarget` is still read for migration reporting only; it never
affects the shape.

Shape is computed once at template save and persisted on
`ColumnTemplate.shape_json`. Templates saved before this existed are inferred
at load and persisted then, so the inference happens once, not per extraction.

    {
      "version": 1,
      "header_rows":    [9],          # rows that title a repeating band
      "label_columns":  [0],          # columns holding row labels
      "value_columns":  [1],          # columns holding field values
      "repeat_bands":   [ {name, header_row, start_row, end_row, columns, section} ],
      "field_slots":    [ {slot_id, ref, row, col, row_label, col_header, section} ],
      "required_columns": 6,          # widest band — what a path must serve (2b)
      "inferred": true,
      "migration": {...}
    }
"""

import re


SHAPE_VERSION = 1

# Rows a bottom-of-grid band starts with; the writer expands it as needed.
_EDGE_BAND_ROWS = 10


# The largest grid we will densify. The editor is 50x26 = 1300 cells; this is
# a guard against a malformed grid with a stray coordinate, not a real limit.
_MAX_DENSE_CELLS = 20000


def _merge_cover(grid, cells):
    """{(row, col)} covered by a merge but not its own anchor.

    A covered cell is not a label and not a slot — it is part of its parent,
    and the only cell that means anything is the anchor. `grid["merges"]` is
    the authority: `{"r,c": {rows, cols}}` keyed by the anchor. Cells saved by
    older editors also carry a `mergeParent` of their own, which is read here
    so grids saved before the editor stopped writing it still resolve.
    """
    cover = set()
    for key, span in (grid.get("merges") or {}).items():
        try:
            r, c = map(int, str(key).split(","))
            rows = int((span or {}).get("rows") or 1)
            cols = int((span or {}).get("cols") or 1)
        except (ValueError, AttributeError, TypeError):
            continue
        if rows < 1 or cols < 1:
            continue
        for rr in range(r, r + rows):
            for cc in range(c, c + cols):
                if (rr, cc) != (r, c):
                    cover.add((rr, cc))
    for key, cell in (cells or {}).items():           # legacy grids
        if not isinstance(cell, dict) or not cell.get("mergeParent"):
            continue
        try:
            r, c = map(int, str(key).split(","))
            pr, pc = (int(x) for x in cell["mergeParent"])
        except (ValueError, AttributeError, TypeError):
            continue
        if (r, c) != (pr, pc):
            cover.add((r, c))
    return cover


def _used_range(raw, grid, cover):
    """(r1, c1, r2, c2) — the rectangle the template actually occupies.

    The box is the bounding box of every cell carrying TEXT, widened to cover
    any declared region and any merge. STYLING DELIBERATELY DOES NOT EXTEND
    IT, and that is the whole point of computing a box at all: presence in
    `grid["cells"]` is an artefact of editor bookkeeping — `applyStyle` writes
    an entry for every cell in the selection, so drawing a border used to be
    what made a template extractable. Inside the box, absent and empty mean
    the same thing, and formatting stops being load-bearing.
    """
    rs, cs = [], []
    for (r, c), text in raw.items():
        if text and (r, c) not in cover:
            rs.append(r)
            cs.append(c)
    for reg in (grid.get("regions") or []):
        if not isinstance(reg, dict):
            continue
        try:
            rs += [int(reg["r1"]), int(reg["r2"])]
            cs += [int(reg["c1"]), int(reg["c2"])]
        except (KeyError, TypeError, ValueError):
            continue
    for key, span in (grid.get("merges") or {}).items():
        try:
            r, c = map(int, str(key).split(","))
            rs += [r, r + int((span or {}).get("rows") or 1) - 1]
            cs += [c, c + int((span or {}).get("cols") or 1) - 1]
        except (ValueError, AttributeError, TypeError):
            continue
    if not rs:
        return None
    r1, r2 = max(0, min(rs)), max(rs)
    c1, c2 = max(0, min(cs)), max(cs)
    # A template one column wide is a column of labels with nowhere to put an
    # answer — the single most ordinary thing a user draws, and it scored zero
    # slots. A label column implies a value column beside it.
    #
    # The widening stops here rather than applying to every grid, because a
    # fully populated row is not a label waiting for a value: under THE ONE
    # RULE "Total | 999" is two labels, and always reaching a column further
    # would turn the second into a label with a slot beside it. A right-edge
    # label column that DOES need a value column — the side-by-side layout
    # "Bank Name | _ | ABA | _" — is handled in R2, where the block's own
    # label/value alternation is known.
    if c2 == c1:
        c2 = c1 + 1
    return r1, c1, r2, c2


#: Run D, D11 — text an auditor types INTO A SLOT to say "the value goes here".
#: The ONE list, used by the shape (such a cell is an empty slot) and by the
#: writer (it is replaced, never copied into the export). Kept small on
#: purpose: every entry is a cell that will be read as empty.
PLACEHOLDER = re.compile(
    r"^(?:"
    r"_{3,}|\.{3,}|-{3,}"                          # ____  ....  ----
    r"|\[[^\[\]]*\]"                               # [ ]  [enter name]
    r"|\{\{[^{}]*\}\}"                             # {{ }}  {{amount}}
    r"|x{3,}"                                      # xxx
    r"|(?:enter|type|insert|fill in)\b.*\bhere"    # enter here, type value here
    r"|tbd"                                        # TBD
    r")$", re.I)


#: a label naming a table's total (Run E, D8): `Total`, `Subtotal`, `Balance
#: Due`, `Grand Total`
_TOTALISH = re.compile(r"\b(?:sub-?total|totals?|balance|due)\b", re.I)

#: Run E review (overnight D1): a heading that names a PERIOD — a four-digit
#: year, a quarter, a fiscal year, a half, a month. "Approver 2" carries a
#: digit and names no period.
_PERIOD_HEAD = re.compile(
    r"\b(?:(?:19|20)\d{2}|Q[1-4]|FY\s*\d{0,4}|H[12]|"
    r"jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|"
    r"aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\b",
    re.I)

#: a field LABEL is short; "Total amounts shown in USD" is a note (D1)
_LABEL_WORDS = 3

#: a heading that names a money column (D1: a side-by-side table has its own)
_MONEY_HEAD = re.compile(
    r"\b(?:amount|amt|total|charge|charges|debit|credit|balance|price|cost|fee"
    r"|value|payment|paid|due|tax)\b", re.I)


def _two_tables(m, static, r, left, right, last_row) -> bool:
    """Run E review (overnight D1): are two heading runs one blank column
    apart on row `r` two TABLES rather than one table with a spacer?

    Two tables when each run names a money column of its own (`Code |
    Amount` beside `Date | Description | Charge`), or when a later row labels
    both runs' first columns (`Left total` under A, `Right total` under D).
    The spacer case (`Date | Description | _ | Debit | Balance`) names its
    money only on one side and closes in one total row, so it stays one."""
    def money(run):
        return any(_MONEY_HEAD.search(str(m.get((r, c), "") or "")) for c in run)

    if money(left) and money(right):
        return True
    for rr in range(r + 1, last_row + 1):
        if (rr, left[0]) in static and (rr, right[0]) in static:
            return True
    return False


def is_placeholder(text) -> bool:
    """Is this cell text a placeholder for a value rather than a label?"""
    return bool(PLACEHOLDER.match(str(text or "").strip()))


def placeholder_at(text_of, r, c) -> bool:
    """Is the text at (r, c) a placeholder IN ITS PLACE? `text_of(r, c)`
    returns a cell's text ('' when empty).

    Run E, E7 (D11): every placeholder shape is one no label takes — except
    the word `TBD`, which is also a real label. An exact `TBD` is a
    placeholder only in a value position: when the nearest text to its left
    on its row is a label. Alone in its row's first text it IS the label.
    """
    text = str(text_of(r, c) or "").strip()
    if not is_placeholder(text):
        return False
    if text.casefold() != "tbd":
        return True
    for cc in range(c - 1, -1, -1):
        left = str(text_of(r, cc) or "").strip()
        if left:
            return not is_placeholder(left)
    return False


def cells_text_of(cells):
    """`text_of` for an editor grid's `cells` dict ("r,c" -> {value})."""
    def text_of(r, c):
        cell = (cells or {}).get(f"{r},{c}")
        return str(cell.get("value") or "") if isinstance(cell, dict) else ""
    return text_of


def not_filled(grid) -> set:
    """RUN T16: cells a template keeps for itself - formulas (`formulas`) and
    the ones its author said not to fill (`noFill`)."""
    out = set()
    for k in list((grid or {}).get("formulas") or {}) + list((grid or {}).get("noFill") or []):
        try:
            r, c = map(int, str(k).split(","))
        except (ValueError, AttributeError):
            continue
        out.add((r, c))
    return out


def declared_fill(grid) -> dict:
    """RUN T18: {cell: (label cell, column heading cell or None)} - the cells an
    imported, filled-in file held its values in. Geometry would have to guess."""
    out = {}
    fill = (grid or {}).get("fill")
    for k, v in (fill.items() if isinstance(fill, dict) else ()):
        try:
            rc, to = tuple(map(int, str(k).split(","))), list(map(int, str(v).split(",")))
        except ValueError:
            continue
        if len(rc) == 2 and len(to) in (2, 4):
            out[rc] = (tuple(to[:2]), tuple(to[2:]) or None)
    return out


def _record_band(reg, name, r1, c1, c2, n):
    """RUN T18: a table whose records take several rows each (`recordRows`),
    its cells named by `heads` ({"row in the record,column": name}). None when
    it names nothing."""
    try:
        per, head = int(reg["recordRows"]), int(reg.get("headRows") or 0)
        at = {tuple(map(int, k.split(","))): str(v).strip() for k, v in reg["heads"].items()}
    except (KeyError, TypeError, ValueError, AttributeError):
        return None
    at = {k: v for k, v in at.items() if len(k) == 2 and 0 <= k[0] < per and c1 <= k[1] <= c2 and v}
    if not 1 <= per <= 10 or head < 0 or not at:
        return None
    start, names = r1 + head, list(at.values())
    cols = [{"col": c, "dr": d, "header": h, "role": "value",
             "key": h if names.count(h) == 1 else f"{h} ({_col_letter(c)}{d + 1})"} for (d, c), h in sorted(at.items())]
    return {"name": name or f"Table {n}", "orientation": "rows", "declared": True, "header_row": r1, "start_row": start,
            "end_row": start + per - 1, "record_rows": per, "columns": cols, "section": name}


def _matrix(grid):
    """{(row, col): text} for every cell in the used range; '' for empty.

    A cell that was never touched in the editor and a cell that was touched
    and left empty are the SAME THING to a template, so both appear here as
    ''. See `_used_range` for why that is not merely a convenience.
    """
    grid = grid or {}
    cells = grid.get("cells") or {}
    raw, marked, marked_with_text = {}, 0, 0
    for key, cell in cells.items():
        try:
            r, c = map(int, str(key).split(","))
        except (ValueError, AttributeError):
            continue
        if not isinstance(cell, dict):
            continue
        text = str(cell.get("value") or "").strip()
        raw[(r, c)] = text
        if cell.get("extractTarget"):
            marked += 1
            if text:
                marked_with_text += 1

    cover = _merge_cover(grid, cells)
    out = {rc: txt for rc, txt in raw.items() if rc not in cover}

    box = _used_range(raw, grid, cover)
    if box:
        r1, c1, r2, c2 = box
        if (r2 - r1 + 1) * (c2 - c1 + 1) <= _MAX_DENSE_CELLS:
            for r in range(r1, r2 + 1):
                for c in range(c1, c2 + 1):
                    if (r, c) not in cover:
                        out.setdefault((r, c), "")

    # A placeholder still widens the used range (it marks a slot the user
    # drew), and is then an EMPTY cell — a slot, not a label (D11).
    def _raw_text(r, c):
        return raw.get((r, c), "")

    for rc, txt in list(out.items()):
        if txt and placeholder_at(_raw_text, *rc):
            out[rc] = ""

    # RUN T16: a formula cell, and one the person said not to fill, is neither
    # a label nor a slot
    for rc in not_filled(grid):
        if not out.get(rc):
            out.pop(rc, None)

    return out, {"extract_target_cells": marked,
                 "extract_target_cells_with_text": marked_with_text,
                 "merged_cells": len(cover),
                 "used_range": list(box) if box else []}


def _col_letter(c):
    letter, n = "", c
    while True:
        letter = chr(65 + (n % 26)) + letter
        n = n // 26 - 1
        if n < 0:
            break
    return letter


def _ref(r, c):
    return f"{_col_letter(c)}{r + 1}"


def _wide_headings(grid):
    """{(row, col)} of merge anchors spanning 2+ COLUMNS.

    A cell merged across columns and carrying text is a heading and nothing
    else — no user merges four cells together to make a label for a value in
    the fifth. That makes it the one section title that needs no adjacency
    test to be believed.
    """
    out = set()
    for key, span in (grid.get("merges") or {}).items():
        try:
            r, c = map(int, str(key).split(","))
            if int((span or {}).get("cols") or 1) >= 2:
                out.add((r, c))
        except (ValueError, AttributeError, TypeError):
            continue
    return out


def _section_for(m, static, row, wide=(), header_parts=()):
    """The section title above `row`, or "".

    Two ways to be a title, because there are two kinds of certainty:

    1. A cell MERGED ACROSS COLUMNS. Unambiguous — it is a heading by its own
       geometry — so blank rows between it and the table it titles do not
       matter. This is the ordinary "merged section heading across A1:E1 with
       the table starting at row 3".

    2. A lone static on the line IMMEDIATELY above. A title sits on the line
       directly above the thing it titles; a blank line in between means the
       label belongs to what came before it, not to what follows.

    That adjacency is doing work the old test did by accident. This used to
    scan upward past blank rows and accept the first lone static that ALSO had
    no other cell present in its row — and "no other cell present" is exactly
    the editor-bookkeeping artefact R1 removes. On the gold payslip it worked:

        row  9  Earnings                    <- one static, column 1 ABSENT
        row 10  Description | Amount        <- the band header it titles

    and on the gold balance sheet it correctly declined:

        row  6  Total Current Assets | ''   <- one static, column 1 EMPTY
        row  7  (blank)
        row  8  NON-CURRENT ASSETS | Amount

    Under a dense used range those two rows are identical — both are a lone
    static with an empty cell beside it — so presence can no longer separate
    them and the balance sheet's bands would have been named after the running
    totals above them ("Total Current Assets" instead of "NON-CURRENT
    ASSETS"). Adjacency separates them for a reason that survives: row 9 is
    against its header, row 6 is a blank line away from one.

    A merged heading reads as one static here because the cells it covers are
    not in `m` at all (see `_merge_cover`).
    """
    # (1) the nearest non-blank row above, if it is a merged heading. A cell
    # merged DOWN into the header row is part of the header, not a title
    # (Run D, D12: `Item` over A1:A2 beside the `Amount` heading over B1:C1).
    for r in range(row - 1, -1, -1):
        cols = [c for (rr, c) in static if rr == r and (rr, c) not in header_parts]
        if not cols:
            continue
        if len(cols) == 1 and (r, cols[0]) in wide:
            return m[(r, cols[0])]
        break                        # a real row, and not a wide heading
    # (2) otherwise only the line directly above counts
    r = row - 1
    if r < 0:
        return ""
    cols = [c for (rr, c) in static if rr == r]
    if len(cols) == 1:
        return m[(r, cols[0])]
    return ""


class At(str):
    """A sentence about one cell (RUN T18): the text, and `at` = (row, column)."""
    at = None

    def __new__(cls, text, r, c):
        s = super().__new__(cls, text)
        s.at = (r, c)
        return s


def _where(r, c):
    return f"the table at {_ref(r, c)}"


def _declared_bands(grid, m, say, skip):
    """Read `grid["regions"]` — the template declaring its own tables.

    A declared region is the table AS THE USER SEES IT, heading line included,
    so what is selected on screen is exactly what is declared. `orientation`
    says which way the records run:

        "rows"     headings across the region's FIRST ROW; one record per row.
        "columns"  headings down the region's FIRST COLUMN; one record per
                   column — a transposed table. Detection cannot express this
                   shape at all: it looks for headings with empty rows beneath,
                   finds none, and silently reads the headings as unrelated
                   single fields.

    Detection still runs for everything not declared, so the 19 templates in
    production are unaffected.

    ┌──────────────────────────────────────────────────────────────────────────┐
    │ COORDINATE STALENESS — READ BEFORE ADDING ROW OR COLUMN INSERTION.       │
    │                                                                          │
    │ A region is stored as absolute coordinates (r1,c1,r2,c2). Today the      │
    │ editor can only edit cells in place, so those coordinates cannot move    │
    │ and a declaration cannot go stale.                                       │
    │                                                                          │
    │ Insert/delete row or column ends that, and a stale declaration is worse  │
    │ than none: it points confidently at the wrong cells. Whoever adds        │
    │ insertion MUST shift declarations in the SAME commit:                    │
    │                                                                          │
    │   insert row at R  ->  r1 += 1 if r1 >= R ;  r2 += 1 if r2 >= R          │
    │   delete row at R  ->  r1 -= 1 if r1 >  R ;  r2 -= 1 if r2 >  R          │
    │                        then DROP the region if r2 <= r1                  │
    │   columns: the same against c1/c2                                        │
    │                                                                          │
    │ Note this is unlike `shape`, which is deliberately never stored because  │
    │ it can be recomputed from the grid. A declaration is user INTENT — it    │
    │ CANNOT be recomputed, so it has to be maintained instead.                │
    └──────────────────────────────────────────────────────────────────────────┘
    """
    out = []
    regions = (grid or {}).get("regions")
    if not isinstance(regions, list):
        return out

    for i, reg in enumerate(regions):
        if not isinstance(reg, dict) or reg.get("type") != "table":
            continue
        try:
            r1, r2 = int(reg["r1"]), int(reg["r2"])
            c1, c2 = int(reg["c1"]), int(reg["c2"])
        except (KeyError, TypeError, ValueError):
            skip(f"table {i + 1} could not be read, so it is left out. Mark it as a table again")
            continue
        r1, r2 = min(r1, r2), max(r1, r2)
        c1, c2 = min(c1, c2), max(c1, c2)
        orient = "columns" if str(reg.get("orientation")) == "columns" else "rows"
        name = str(reg.get("name") or "").strip()

        if reg.get("recordRows"):
            band = _record_band(reg, name, r1, c1, c2, len(out) + 1)
            if band:
                out.append(band)
            else:
                skip(f"table {i + 1} could not be read, so it is left out. Mark it as a table again")
            continue
        if orient == "rows":
            # R5 — a table needs a heading row AND data rows beneath it, and a
            # label column AND at least one value column beside it. The column
            # test used to be `c2 < c1`, which is only false for a region with
            # NEGATIVE width: a single-column region passed, built one unnamed
            # value column with no label column to anchor it, and asked the
            # model for one value per row with nothing to say what the value
            # was. It came back filled with cover-page text. The transposed
            # branch below has always checked `c2 <= c1`; the two disagreed
            # about what a degenerate region is.
            if r2 <= r1:
                skip(At(f"{_where(r1, c1)} has no data rows under its headings, so it is left out. "
                     f"Include at least one empty row", r1, c1))
                continue
            if c2 <= c1:
                skip(At(f"{_where(r1, c1)} is one column wide, so it is left out. "
                     f"A table needs two columns or more", r1, c1))
                continue
            heads = [str(m.get((r1, c), "") or "").strip()
                     for c in range(c1, c2 + 1)]
            columns = []
            for c, h in zip(range(c1, c2 + 1), heads):
                if not h and reg.get("skipBlank"):
                    continue                    # RUN T16: a spacer column
                label = h or f"Column {_col_letter(c)}"
                key = label if heads.count(h) == 1 else f"{label} ({_col_letter(c)})"
                columns.append({
                    "col": c, "header": label, "key": key,
                    # A two-column table is a label/value pair by construction.
                    "role": "label" if (c == c1 and len(heads) == 2) else "value",
                })
            out.append({
                "name": name or (heads[0] if len(heads) == 2 and heads[0]
                                 else f"Table {len(out) + 1}"),
                "orientation": "rows", "declared": True,
                "header_row": r1, "start_row": r1 + 1, "end_row": r2,
                "columns": columns, "section": name,
            })
            say(f"declared table: rows {r1 + 2}-{r2 + 1}, "
                f"{len(columns)} columns, one record per row")
        else:
            if c2 <= c1 or r2 < r1:
                skip(At(f"{_where(r1, c1)} has no data columns beside its headings, so it is left out. "
                     f"Include at least one empty column", r1, c1))
                continue
            fields = []
            for r in range(r1, r2 + 1):
                h = str(m.get((r, c1), "") or "").strip()
                if h:
                    fields.append({"row": r, "header": h, "key": h})
            if not fields:
                skip(At(f"{_where(r1, c1)} has no headings down its first column, so it is left out. "
                     f"Type them, or mark the table with its headings across the top", r1, c1))
                continue
            out.append({
                "name": name or f"Table {len(out) + 1}",
                "orientation": "columns", "declared": True,
                "header_col": c1, "start_col": c1 + 1, "end_col": c2,
                "start_row": r1, "end_row": r2,
                "fields": fields,
                "columns": [],          # row-oriented callers see no columns
                "header_row": r1, "section": name,
            })
            say(f"declared TRANSPOSED table: headings down column "
                f"{_col_letter(c1)}, records in columns "
                f"{_col_letter(c1 + 1)}-{_col_letter(c2)}, {len(fields)} fields")
    return out


def _band_width(band):
    """How many columns a band needs from the writer."""
    if band.get("orientation") == "columns":
        # heading column + one column per record
        return band["end_col"] - band["header_col"] + 1
    return len(band.get("columns") or [])


def declared_cells(band):
    """Every grid cell a declared band owns, heading line included."""
    if band.get("orientation") == "columns":
        return {(r, c)
                for r in range(band["start_row"], band["end_row"] + 1)
                for c in range(band["header_col"], band["end_col"] + 1)}
    return {(r, col["col"])
            for r in range(band["header_row"], band["end_row"] + 1)
            for col in band["columns"]}


def _gate_findings(grid, m, bands):
    """(warnings, blocking) — what the save gate should say about this grid.

    `coverage` measures LABELS that should have slots, which is the right
    question for a form and no question at all for a pure table: a template
    that is only a declared band has no such labels, so it reported
    `labels: 0, complete: True` and the gate had nothing to say however wrong
    the table was. Measured across the 23 real templates in the repo, all 23
    report complete — and so did four deliberately broken ones, which is the
    hole these rules fill.

    Each rule was chosen on its FALSE-POSITIVE rate against those 23, because
    a gate that fires on a legitimate template is the same class of bug as the
    silent failures it is meant to replace:

        A  a band column with no heading          0/23   WARN
        D  a band with no headings at all         0/23   BLOCK
        E  two declared regions overlapping       0/23   WARN
        G  duplicate headings inside one band     1/23   REJECTED — it fires
                                                         on bs_luq, a real
                                                         production template
                                                         laying two label/value
                                                         pairs side by side,
                                                         which the engine
                                                         already handles by
                                                         disambiguating the key
                                                         with a column letter

    A is the one that earns its place: it is the only rule that catches a table
    whose top-left cell was left blank, where the engine synthesises a name
    ("Column A") and asks the model to fill a column it cannot describe. A user
    has no way to see that from the editor.

    D is a severity split on A rather than a separate detector — every column
    unnamed cannot be anything but a mistake, so it blocks where A warns.

    23 templates is evidence, not proof, and every one of them was drawn by us.
    That is why A warns instead of blocking: the shapes a real user draws are
    exactly the ones not in this sample.
    """
    warnings, blocking = [], []

    for b in bands:
        if b.get("orientation") == "columns":
            # A transposed band's headings run down its first column, and a
            # region with none is already refused by R5 before it gets here.
            continue
        cols = b.get("columns") or []
        if b.get("record_rows"):
            continue                            # its cells are named by the region
        unnamed = [c for c in cols
                   if not str(m.get((b["header_row"], c["col"]), "") or "").strip()]
        if not cols:
            continue
        if len(unnamed) == len(cols):
            blocking.append(At(
                f'the table at row {b["header_row"] + 1} has no column headings, so '
                f"there is no way to know what goes in it. Type a heading over each column.",
                b["header_row"], cols[0]["col"]))
        elif unnamed:
            where = ", ".join(_col_letter(c["col"]) for c in unnamed)
            warnings.append(At(
                f'the table at row {b["header_row"] + 1} has no heading in '
                f"column {where}, so there is no way to know what goes there. "
                f"Type a heading, or leave that column out of the table.",
                b["header_row"], unnamed[0]["col"]))

    # A, CONTINUED — the half of it that could never fire (I4).
    #
    # The loop above iterates `b["columns"]`, and a DETECTED band is built from
    # a run of ADJACENT non-empty headings: a column whose heading is blank is
    # not in `columns` at all, so there was nothing there for A to find. A
    # declared region keeps the column and calls it "Column A", and warns; the
    # identical hand-drawn table dropped the column before the gate ran and said
    # nothing. Same template, same mistake, a warning in one case and silence in
    # the other — and silence is the case a user is more likely to reach, since
    # it needs one blank cell rather than a model answering off-schema.
    #
    # The signal is the column immediately LEFT of the band, blank on the
    # heading row and INSIDE the used range — `m` is dense within that box, so
    # membership is the test. Left only: a blank column to the right of a table
    # is ordinary empty sheet, while the one to its left is the top-left corner
    # somebody forgot to fill in. Measured against every template committed to
    # this repo: 0 false positives.
    declared_edges = {
        min(int(r["c1"]), int(r["c2"]))
        for r in ((grid or {}).get("regions") or [])
        if isinstance(r, dict) and r.get("type") == "table"
        and all(k in r for k in ("c1", "c2"))
    }
    for b in bands:
        if b.get("orientation") == "columns":
            continue
        cols = b.get("columns") or []
        if not cols:
            continue
        c0 = min(c["col"] for c in cols)
        if c0 <= 0 or c0 in declared_edges or (grid or {}).get("structureOnly"):
            continue
        left = (b["header_row"], c0 - 1)
        if left not in m or str(m.get(left) or "").strip():
            continue
        warnings.append(At(
            f'the table at row {b["header_row"] + 1} starts at column '
            f'{_col_letter(c0)}, and column {_col_letter(c0 - 1)} beside it has '
            f"no heading, so column {_col_letter(c0 - 1)} stays empty. Type a heading "
            f"there if it should be filled in.", *left))

    regions = [r for r in ((grid or {}).get("regions") or [])
               if isinstance(r, dict) and r.get("type") == "table"]
    for i, a in enumerate(regions):
        for b in regions[i + 1:]:
            try:
                ar = (min(a["r1"], a["r2"]), max(a["r1"], a["r2"]),
                      min(a["c1"], a["c2"]), max(a["c1"], a["c2"]))
                br = (min(b["r1"], b["r2"]), max(b["r1"], b["r2"]),
                      min(b["c1"], b["c2"]), max(b["c1"], b["c2"]))
            except (KeyError, TypeError, ValueError):
                continue
            if ar[0] <= br[1] and br[0] <= ar[1] and ar[2] <= br[3] and br[2] <= ar[3]:
                warnings.append(At(
                    f'two tables overlap ("{a.get("name") or "no name"}" and '
                    f'"{b.get("name") or "no name"}"). Make one of them smaller, so that '
                    f"no cell is in both.", max(ar[0], br[0]), max(ar[2], br[2])))
    return warnings, blocking


def _coverage(m, static, wide, bands, field_slots, band_rows,
              header_rows, section_rows, heading_rows, skipped,
              warnings=(), blocking=()):
    """What the engine understood, and what it had to leave behind (R6).

    `is_usable` answers one bit — is there anywhere at all to put anything —
    and a template can be badly wrong while passing it. The reported matrix
    had four slots where eight were drawn: not "0 slots", but "half of this
    is not being read", and the shape had no vocabulary for that. Nothing
    downstream could tell a template it fully understood from one it had
    understood half of.

    The measure is LABELS, not empty cells. Counting unclaimed cells reads
    alarm into ordinary templates — the gold invoice's key/value block spans
    columns A-E because the table below it is five wide, so three of its
    columns are legitimately blank forever. A label the user wrote and the
    engine could not give a slot to is the thing that is actually wrong.

    Band headers, band interiors, section titles and a block's own heading row
    are excluded: they are labels doing a different job — naming a column,
    titling a table — and they are not waiting for a value. Counting a
    matrix's "Years 1-7" as an unfilled label reported three orphans on a
    template the engine had read perfectly.
    """
    owned = {f["row"] for f in field_slots}
    told = {}                                   # label text -> the cells filled for it
    for f in field_slots:
        for x in (f.get("row_label"), f.get("col_header")):
            told.setdefault(str(x or "").strip(), []).append((f["row"], f["col"]))
    skip_rows = (set(band_rows) | set(header_rows) | set(section_rows)
                 | set(heading_rows))

    labels, orphans = 0, []
    for (r, c) in sorted(static):
        if r in skip_rows or (r, c) in wide:
            continue
        labels += 1
        if r not in owned and not any(fc == c and 0 < abs(fr - r) <= 3 for fr, fc in told.get(str(m[(r, c)]).strip(), ())):
            orphans.append({"ref": _ref(r, c), "label": m[(r, c)], "row": r, "col": c})

    band_cells = 0
    for b in bands:
        if b.get("orientation") == "columns":
            band_cells += (len(b.get("fields") or [])
                           * max(0, b["end_col"] - b["start_col"] + 1))
        else:
            band_cells += (len(b.get("columns") or [])
                           * max(0, b["end_row"] - b["start_row"] + 1))

    return {
        "labels": labels,
        "labels_with_slots": labels - len(orphans),
        "orphan_labels": orphans[:20],
        "orphan_count": len(orphans),
        "field_slots": len(field_slots),
        "band_cells": band_cells,
        "skipped": skipped,
        # A: the user should look at it. E: the user should look at it.
        "warnings": list(warnings),
        # D: the engine would ask for something it cannot describe.
        "blocking": list(blocking),
        "complete": not orphans and not skipped and not warnings and not blocking,
    }


def compute_shape(grid, log=None):
    """Grid -> shape dict. Never raises; an unusable grid yields an empty shape."""
    skipped = []
    if isinstance(grid, dict) and isinstance(grid.get("sheets"), list):      # RUN T16: several sheets
        try:
            import template_sheets
            return template_sheets.shape_of(grid, log=log)
        except Exception:
            return _empty_shape()
    if isinstance(grid, dict) and grid.get("readTables"):      # RUN T16
        try:
            import table_suggest
            grid = table_suggest.applied(grid)
        except Exception:
            pass                                # the shape of before

    def _say(msg):
        if log:
            log(msg)

    def _skip(msg, logged=None):
        """Something the engine DECLINED to read, kept on the shape (R6).

        `logged` is the same message without template text, for the log: the
        person drawing the template sees `msg` (coverage), the log does not.

        Distinct from `_say`, which also narrates what the engine DID —
        "declared TRANSPOSED table: ..." is a success. Recording every message
        made a correct transposed template report two skipped structures.
        These messages used to reach a server log only, where the person
        drawing the template would never see them.
        """
        skipped.append(msg)
        _say(logged or msg)

    try:
        m, migration = _matrix(grid)
    except Exception:
        m, migration = {}, {}
    if not m:
        return _empty_shape(migration)

    rows = sorted({r for r, _ in m})
    max_col = max(c for _, c in m)
    static = {rc for rc, txt in m.items() if txt}

    # ── what the template DECLARES comes first ────────────────────────────────
    # Detection stays — it is what every template in production relies on — but
    # it is no longer the only answer available for a shape it cannot express.
    wide = _wide_headings(grid)
    bands = _declared_bands(grid, m, _say, _skip)
    claimed = set()
    for b in bands:
        claimed |= declared_cells(b)
    claimed_rows = {r for r, _ in claimed}

    # ── repeating bands: >= 2 adjacent static cells with empty rows beneath ──
    # Run D, D7: a row's static cells are split into CONTIGUOUS RUNS, and each
    # run of two or more is a header candidate of its own. Two tables drawn
    # side by side on the same rows (`Left A..D | _ | Right A..D`) used to be
    # rejected as "not adjacent" — the gap invalidated the whole row and
    # neither table was detected.
    # Run D, D12 (T9): a header cell COVERED by a one-column merge coming down
    # from the row above (`Item` over A1:A2 beside `Amount` over B1:C1 with
    # `Debit | Credit` beneath) is that merge's heading on the lower row too —
    # flattening a two-level header without dropping its row-label column.
    inherited, inherited_from = {}, {}
    for key, span in (grid.get("merges") or {}).items():
        try:
            ar, ac = map(int, str(key).split(","))
            nrows = int((span or {}).get("rows") or 1)
            ncols = int((span or {}).get("cols") or 1)
        except (ValueError, AttributeError, TypeError):
            continue
        # Run E, E7 (D12): only a merge whose TOP row is itself a heading row
        # (a heading beside it) is a two-level header. `Customer` merged A1:A2
        # beside nothing is a scalar label, and inheriting it invented a band.
        if ncols == 1 and nrows > 1 and (ar, ac) in static and (
                (ar, ac - 1) in static or (ar, ac + 1) in static):
            for rr in range(ar + 1, ar + nrows):
                inherited[(rr, ac)] = m[(ar, ac)]
                inherited_from[(rr, ac)] = (ar, ac)
    header_text = dict(m)
    header_text.update(inherited)

    # RUN T16: a rectangle its author said is not a table never becomes one
    refused = [x for x in grid.get("notTables") or [] if isinstance(x, dict)
               and all(isinstance(x.get(k), int) for k in ("r1", "r2", "c1", "c2"))]
    # RUN T18: a cell that names one declared cell is a label, never a heading
    told = {rc: to for rc, to in declared_fill(grid).items() if rc not in static and to[0] in static and rc not in claimed}
    tellers = {lab for lab, _h in told.values()} | {h for _l, h in told.values() if h}
    header_runs = []                                    # [(row, cols)]
    for r in rows:
        if r in claimed_rows:
            continue                                    # inside a declared table
        cols = sorted(c for c in range(max_col + 1)
                      if (r, c) in static or (r, c) in inherited)
        runs, run = [], []
        for c in cols + [None]:
            if c is not None and (not run or c == run[-1] + 1):
                run.append(c)
                continue
            if run:
                runs.append(run)
            run = [c] if c is not None else []
        # Run E, E7 (D7): runs one blank column apart are ONE table with a
        # visual spacer when either side is only two headings wide (`Date |
        # Description | _ | Debit | Balance`). Two wider tables drawn side by
        # side (T6's four and four) stay two.
        joined = []
        for run in runs:
            prev = joined[-1] if joined else None
            if (prev and run[0] == prev[-1] + 2 and len(prev) >= 2
                    and len(run) >= 2 and min(len(prev), len(run)) == 2
                    and not _two_tables(m, static, r, prev, run, rows[-1])):
                joined[-1] = prev + run
            else:
                joined.append(run)
        for run in joined:
            if any((r, x) in tellers for x in run):
                continue
            if any(x["r1"] <= r <= x["r2"] and x["c1"] <= run[-1] and run[0] <= x["c2"] for x in refused):
                continue
            if len(run) >= 2 and not any((r + 1, x) in static for x in run):
                header_runs.append((r, run))            # not a stack of labels
    header_candidates = {}
    for r, cols in header_runs:
        header_candidates.setdefault(r, cols)

    def _static_count(r, cols=None):
        """Statics on row r — up to a band's last column when given (D7/D8):
        a field label to the RIGHT of a table, on its rows, does not end the
        table, and a second table beside it does not either; a closing line
        that starts left of the table's columns still does."""
        span = range(max_col + 1) if cols is None else range(0, cols[-1] + 1)
        return sum(1 for c in span if (r, c) in static)

    for hr, cols in header_runs:
        # ── WHERE THE BAND ENDS (R3) ──────────────────────────────────────
        # This used to be "the first row below the header holding ANY static
        # cell, minus one". One typed cell anywhere inside a table therefore
        # ended it there: a `Subtotal` in A5 turned a ten-row table into a
        # three-row band, kept all five columns, and left `Subtotal` as a
        # stray field competing with the table for the same data.
        #
        # A static row inside a band's span is a ROW LABEL unless it is really
        # the start of what comes after the table. Two things say it is:
        #
        #   FULL     it fills the band's own shape — statics in at least half
        #            its columns. On a two-column label/value band that is a
        #            single label, which is why the balance sheet's "Total
        #            Current Assets" still closes CURRENT ASSETS and stays a
        #            field slot. On a five-column table one label is 1 of 5,
        #            and closes nothing.
        #
        #            HALF, not "all but one", because a band can be several
        #            label/value pairs side by side: the production BS Luq
        #            template heads four columns "Current assets | Amount |
        #            Non current assets | Amount", and its totals row fills
        #            exactly two of them — one per pair. Requiring three left
        #            that band running to row 49 and swallowing all six of its
        #            field slots.
        #
        #   TRAILING no blank row follows it before the span ends — it is part
        #            of the block of summary lines beneath the table. This is
        #            what keeps the gold bank statement's `Total Credits /
        #            Total Debits / Closing Balance` out of its transactions
        #            band, which FULL alone would have swallowed.
        #
        #   AFTER    (Run C, C4.2) every row between the header and it is
        #            blank — the reserved table rows — and the table does not
        #            CONTINUE beneath it: no two consecutive blank rows follow
        #            it before the span ends. `AP_Inv_Full` draws 20 blank
        #            rows, then Subtotal / Discount / Shipping / Tax Total /
        #            Invoice Total, a blank row, then the Remit To block. That
        #            one blank row defeats TRAILING, so the band ran to row 39,
        #            swallowed the whole totals block as row labels, gave it no
        #            slots, and the export wrote neither the labels nor the
        #            three totals. A payslip's `Total Earnings`, one separator
        #            row, then the Deductions table is the same shape. R3's
        #            `Subtotal` typed mid-table has the table continuing blank
        #            beneath it and stays inside the band; typed row labels
        #            directly under the header have no blank row above them and
        #            stay inside too.
        #
        # Anything else — an isolated label with the table continuing blank
        # beneath it — is inside the band.
        nxt = [r for r in sorted(header_candidates) if r > hr]
        span_end = (min(nxt) - 1) if nxt else max(rows)
        span = [r for r in rows if hr < r <= span_end]
        need = max(1, (len(cols) + 1) // 2)
        edge_rows = 0

        def _sc(r, _cols=cols):
            return _static_count(r, _cols)

        end = span_end
        for r in span:
            if not _sc(r):
                continue
            full = _sc(r) >= need
            trailing = not any(rr > r and not _sc(rr) for rr in span)
            below = [rr for rr in span if rr > r]
            # Run E, E1 (C4): the table CONTINUES beneath a row only when a
            # blank run below it is at least as long as the reserved run
            # above it. `Notes`, two blank rows, `Prepared By` under three
            # reserved rows is a separator gap, and the table ends at Notes;
            # R3's `Subtotal` with six blank rows beneath stays inside.
            reserved = r - 1 - hr
            run_len, longest = 0, 0
            for a in below:
                run_len = 0 if _sc(a) else run_len + 1
                longest = max(longest, run_len)
            continues = longest >= 2 and longest >= reserved
            after = (r - 1 > hr and not continues
                     and not any(_sc(rr) for rr in range(hr + 1, r)))
            if full or trailing or after:
                end = r - 1
                break
        if end <= hr:
            # A header row at the very bottom of the grid, with nothing drawn
            # beneath it. Three or more adjacent headings can only be a table —
            # nobody writes a three-cell label/value pair — so it becomes a
            # band and the writer expands it to the document's row count. Two
            # cells stay ambiguous ("Date | Amount" could be a pair) and are
            # skipped out loud rather than guessed at.
            if len(cols) >= 3:
                # Run D, D12 tried ZERO reserved rows here (the T2/T13 audit
                # truth) and REVERTED it: tests/test_prod_templates.py pins
                # the production bank_statement_101 — the same shape, a header
                # on the template's last row — at >= 5 reserved rows. Two
                # tests in the repo contradict each other; the choice is the
                # owner's. Ten rows stay. (Since Run C the writer drops unused
                # reserved rows, so the export is the same either way.)
                end = hr + _EDGE_BAND_ROWS
                _say(f"row {hr} is a band header at the bottom of the grid "
                     f"({len(cols)} columns, no rows beneath) — treated as a "
                     f"band; the writer expands it to the document's rows")
            else:
                tail = "but there is no empty row under them, so they are not filled in as a table"
                _skip(At(f"row {hr + 1} looks like table headings "
                         f"({', '.join(header_text[(hr, c)] for c in cols)}), {tail}", hr, cols[0]),
                      logged=f"row {hr + 1} looks like table headings "
                             f"({len(cols)} headings), {tail}")
                continue
        section = _section_for(m, static, hr, wide,
                               {inherited_from[(hr, c)] for c in cols
                                if (hr, c) in inherited_from})
        headers_raw = [header_text[(hr, c)] for c in cols]

        # A TWO-column band is a label/value pair by construction — there is
        # nothing else two columns can be — so its first column is the label
        # column and its heading is the band's own identity ("CURRENT ASSETS").
        # A band of three or more columns has real column headings and no
        # label column, so its identity has to come from a section title.
        is_label_value = len(cols) == 2

        # Name the band after the section that titles it ("Earnings"), else —
        # for a label/value band — after its label column ("CURRENT ASSETS").
        # A real name is the band's address in the prompt and tells the model
        # which part of the document to read; "table_2" tells it nothing.
        if section:
            name = section
        elif is_label_value and headers_raw[0]:
            name = headers_raw[0]
        elif len(header_runs) == 1:
            name = "table"
        else:
            name = f"table_{len(bands) + 1}"
        # Each column needs a key that is UNIQUE within its band, because the
        # model answers with a dict keyed by it. A side-by-side layout headed
        # "Current Assets | Amount | Current Liabilities | Amount" has the same
        # header twice, and two identical keys collapse into one — silently
        # losing half the sheet. Duplicates are disambiguated by column letter.
        headers = headers_raw
        columns = []
        for i, (c, h) in enumerate(zip(cols, headers)):
            key = h if headers.count(h) == 1 else f"{h} ({_col_letter(c)})"
            # Say which column holds the row's label rather than leaving it to
            # be inferred from position downstream.
            role = "label" if (is_label_value and i == 0) else "value"
            columns.append({"col": c, "header": h, "key": key, "role": role})
        bands.append({
            "name": name,
            "header_row": hr,
            "start_row": hr + 1,
            "end_row": end,
            "columns": columns,
            "section": section,
            **({"prompt_rows": edge_rows} if edge_rows else {}),
        })

    # RUN T17: the model answers with one list per band NAME; two tables of one
    # name ("Items" on two sections of a form) shared a list and lost one's rows
    seen_names = set()
    for b in bands:
        base, n = b["name"], 1
        while b["name"].casefold() in seen_names:
            n += 1
            b["name"] = f"{base} ({n})"
        seen_names.add(b["name"].casefold())

    band_rows = set()
    for b in bands:
        band_rows.update(range(b["start_row"], b["end_row"] + 1))
    header_rows = sorted({b["header_row"] for b in bands})

    # A row that TITLES a band is not also a field in it. "Earnings" names the
    # band beneath it; it is not a label waiting for a value. Under a sparse
    # grid this never came up, because a lone heading had no cell beside it to
    # become a slot — R1 gives it one, so the exclusion has to be said out
    # loud. Only rows an actual band took its name from are excluded, so a
    # lone label that titles nothing is still an ordinary field.
    section_rows = {b["header_row"] - 1 for b in bands if b.get("section")}

    # ══════════════════════════════════════════════════════════════════════
    # FIELD SLOTS — COLUMN ROLES, NOT A LEFT-TO-RIGHT SCAN (R2)
    # ══════════════════════════════════════════════════════════════════════
    #
    # This used to walk each row left to right, make a slot in the cell
    # immediately right of a static one, and then step PAST that slot. So a
    # matrix — one label column and two headed value columns — lost its second
    # value column entirely:
    #
    #        A                     B            C
    #   1    Payment Calculation   Years 1-7    Years 8-30
    #   2    Principal             <slot>       (never considered)
    #
    # At column C the scan asked "is C static?", found a slot rather than a
    # label, and moved on. The rule could express "a label with AN empty cell
    # beside it" and had no way to say "with N empty cells beside it". Four
    # slots came back where eight were drawn, and because `is_usable` was true
    # and nothing held an expectation, the document exported a half-filled
    # sheet that looked like it had worked.
    #
    # Columns now get a ROLE within a block of consecutive rows:
    #
    #   label column   some row in the block's body has text in it
    #   value column   no body row has text in it, AND it is justified — see
    #                  below. It is a slot on every row whose label has text.
    #
    # A VALUE COLUMN HAS TO BE JUSTIFIED, or every blank column inside the
    # used range becomes a slot. The gold invoice's key/value block spans
    # columns A-E, because its line-item table below is five columns wide;
    # without justification each of its nine labels would sprout four slots
    # across C, D and E. Two things justify one:
    #
    #   headed    the block's heading row names it ("Years 8-30") — the user
    #             wrote a column and expects it filled
    #   beside    it sits immediately right of a label column — the ordinary
    #             label/value pair, and what the old scan could see
    #
    # A block's HEADING ROW is its first row when that row has text in strictly
    # more columns than any row beneath it in the block. That is the matrix
    # signature (3 texts, then rows of 1) and it does not fire on a plain
    # key/value list (1 text, then rows of 1), so those blocks have no headings
    # and their slots carry `col_header: ""` exactly as before.
    field_slots, label_cols, value_cols = [], set(), set()
    heading_rows = set()

    # Run D, D8: a row band CLAIMS ONLY ITS OWN COLUMNS, header to last row.
    # It used to take whole rows, so `Owner | _` drawn to the right of a table
    # on the table's own rows was neither a field nor part of the table, and
    # the writer skipped it. Its rows now stay open to fields outside its
    # columns; inside them nothing else may be a label or a slot.
    band_cells = set()
    for b in bands:
        if b.get("orientation") == "columns" or not b.get("columns"):
            continue
        c0 = min(c["col"] for c in b["columns"])
        c1 = max(c["col"] for c in b["columns"])
        band_cells |= {(r, c) for r in range(b["header_row"], b["end_row"] + 1)
                       for c in range(c0, c1 + 1)}
    claimed = set(claimed) | band_cells
    band_owned_rows = {r for r, _c in band_cells}
    merge_cols, empty_merges = {}, set()
    for key, span in (grid.get("merges") or {}).items():
        try:
            mr, mc = map(int, str(key).split(","))
            merge_cols[(mr, mc)] = int((span or {}).get("cols") or 1)
        except (ValueError, AttributeError, TypeError):
            continue
        if (mr, mc) in m and (mr, mc) not in static:
            empty_merges.add((mr, mc))
    # value columns of UNMERGED labels: an open cell directly right of one (D10)
    pair_cols = {c + 1 for (r, c) in static
                 if merge_cols.get((r, c), 1) == 1 and (r, c) not in claimed
                 and (r, c + 1) in m and (r, c + 1) not in static}
    skip_rows = ((band_rows | set(header_rows)) - band_owned_rows) | section_rows
    all_cols = range(max_col + 1)

    def _text_cols(r):
        return [c for c in all_cols if (r, c) in static and (r, c) not in claimed]

    # blocks = maximal runs of CONSECUTIVE candidate rows. Roles are local to a
    # block so a key/value header area and a wide table lower down cannot pool
    # their columns and misclassify each other.
    #
    # Run D, D6: a fully BLANK row ends a block too. Scattered field groups —
    # `Entity | _ | Period | _ … Status | _` on row 1, five pairs on row 4,
    # `Reviewer | _` alone on row 5 — used to pool into one block, so `Status`
    # in H1 made column H a label column for all of them and H4/H5 lost their
    # slots (and `Threshold` in I4 took I1's). A blank spacer row is the
    # user's own boundary between groups.
    blocks, run = [], []
    for r in rows:
        if r in skip_rows or not _text_cols(r):
            if run:
                blocks.append(run)
                run = []
            continue
        if run and r != run[-1] + 1:
            blocks.append(run)
            run = []
        # Run E, E7 (D12): a row whose texts all sit RIGHT of every text on
        # the row above is not the same list — `Customer` in A beside an
        # empty B, then `Invoice Date` in B, would make B a label column for
        # both and lose both slots. (A blank-corner heading `_ | 2024 | 2023`
        # over labels in A is the other way round and stays one block.)
        if run and min(_text_cols(r)) > max(_text_cols(run[-1])):
            blocks.append(run)
            run = []
        run.append(r)
    if run:
        blocks.append(run)

    def _open(r, c):
        """Empty and available: inside the box, or the implied column."""
        if c > max_col:
            return True                         # only max_col + 1 reaches here
        return (r, c) in m and (r, c) not in static

    for block in blocks:
        non_blank = [r for r in block if _text_cols(r)]
        if not non_blank:
            continue

        head, rest = None, non_blank[1:]
        first = _text_cols(non_blank[0])
        # Run D, D6: a heading row's texts are CONTIGUOUS (`Item | 2024 |
        # 2023`). A row of label/value pairs (`Owner | _ | Region | _ …`)
        # alternates text and blanks; on its own above a shorter row it used
        # to read as a matrix heading and lose every one of its own slots.
        contiguous = first == list(range(first[0], first[-1] + 1)) if first else False
        # Run E, E7 (D6): a heading may leave a column UNNAMED (`Line item |
        # _ | 2026`, B being the current amount) when every row beneath names
        # itself in the heading's first column only — that is a matrix, not a
        # row of label/value pairs, whose lower rows carry pairs of their own.
        # Its other headings must carry a digit (a year, a period, a column
        # number): `Name | _ | Date | _` over `Address | _` is a form, and
        # reading it as a matrix would take Name's and Date's slots away.
        if first and not contiguous and rest:
            contiguous = (all(_text_cols(r) == [first[0]] for r in rest)
                          and all(_PERIOD_HEAD.search(m[(non_blank[0], c)])
                                  for c in first[1:]))   # D1: a period, not any digit
        if rest and contiguous and len(first) > max(len(_text_cols(r)) for r in rest):
            head = non_blank[0]
            heading_rows.add(head)
        body = [r for r in non_blank if r != head]
        if not body:
            continue

        block_labels = sorted({c for r in body for c in _text_cols(r)})
        if not block_labels:
            continue
        headed = set(_text_cols(head)) if head is not None else set()
        beside = {c + 1 for c in block_labels}
        # Run D, D10: a label merged across k columns sits beside the cell
        # just past its merge — and when THAT cell anchors an EMPTY merge
        # (`Legal Name` over A1:B1, an empty box over C1:D1), the empty
        # merge's top-left cell is the slot.
        for r in body:
            for c in _text_cols(r):
                k = merge_cols.get((r, c), 1)
                # Run E, E7 (D10): a merged text whose span covers the value
                # column of an UNMERGED label elsewhere (`Invoice Summary` over
                # A1:B1, `Total | _` below) is a heading over that block, and
                # the empty merge beside it is decoration, not its slot.
                if k > 1 and any(cc in pair_cols for cc in range(c + 1, c + k)):
                    continue
                if k > 1 and (r, c + k) in empty_merges:
                    beside.add(c + k)
        block_values = sorted((headed | beside) - set(block_labels))

        # A LABEL COLUMN AT THE RIGHT EDGE still needs its value column, and
        # that column lies outside the bounding box of the text — nothing was
        # ever written in it. "Bank Name | _ | ABA | _" is the case: the value
        # for `ABA` belongs in column D, and D holds nothing anywhere.
        #
        # Only granted when the block ALREADY has a value column inside the
        # box, which is what says these are label/value pairs at all. Without
        # that test a fully populated row would qualify, and "Total | 999" —
        # two labels under THE ONE RULE — would sprout a slot in column C.
        in_box = [c for c in block_values if c <= max_col]
        # Run D, D8: a PURE LABEL LIST on the right edge (one text per row, all
        # in the last column — `Owner` / `Reviewed` drawn beside a table)
        # implies its value column too, for the reason a one-column template
        # is widened by one: nothing else explains labels with no room for
        # values. "Total | 999" has two texts on its row and does not qualify.
        # Run E, E7 (D8): on a TABLE'S OWN ROWS a list means two or more
        # labels (T15's Owner / Reviewed), or one that names the table's
        # total (T10's `Total right`, a totals cell drawn beside its table);
        # any other lone text there (`Amounts in USD`) is a note beside the
        # table, not a field. Off a table's rows nothing changes.
        label_list = all(_text_cols(r) == [max_col] for r in body) and (
            len(body) >= 2 or not any(r in band_owned_rows for r in body)
            or (bool(_TOTALISH.search(m[(body[0], max_col)]))
                and len(str(m[(body[0], max_col)]).split()) <= _LABEL_WORDS))
        block_values = ([c for c in block_values if c <= max_col + 1]
                        if in_box or label_list else in_box)

        for r in body:
            for vc in block_values:
                if (r, vc) in claimed:
                    continue
                # Not in `m` means covered by a merge or outside the box;
                # static means the user typed something there.
                if not _open(r, vc):
                    continue
                # The label that owns this slot is fixed by GEOMETRY — the
                # nearest label column to its left — and then that cell must
                # actually hold text. Searching leftward for the nearest label
                # that happens to be filled is wrong: in the side-by-side
                # layout "Bank Name | _ | ABA | _", a row carrying only
                # `Acct Type` in column A would hand column D to `Acct Type`
                # as well, inventing a second slot for a value the row does
                # not have. The right-hand pair is simply absent on that row.
                owners = [c for c in block_labels if c < vc]
                if not owners:
                    continue
                lc = max(owners)
                if (r, lc) not in static:
                    continue
                if told and ((r, lc) in tellers or (r, vc) in told):
                    continue                          # said by the file itself (below)
                field_slots.append({
                    "slot_id": f"F{len(field_slots) + 1}",
                    "ref": _ref(r, vc), "row": r, "col": vc,
                    "row_label": m[(r, lc)],
                    "col_header": m.get((head, vc), "") if head is not None else "",
                    # A FIELD SLOT HAS NO DETECTABLE SECTION, and saying so is
                    # more honest than guessing. `_section_for` answers "is the
                    # line above a title", which is only meaningful when the
                    # line below is a band header — the case it is called for.
                    # Asked about an ordinary field it returns the PREVIOUS
                    # FIELD'S LABEL ("Statement No" in section "Account
                    # Holder"), because in a dense grid a lone label and a
                    # section title are the same shape. That answer reached the
                    # model in every slot prompt. It was empty for every field
                    # slot in all 11 committed templates before R1, so this
                    # keeps the prompts identical rather than inventing
                    # sections the grid cannot support.
                    "section": "",
                })
                label_cols.add(lc)
                value_cols.add(vc)

    # ── Run D, D9: a label whose value sits BELOW it ─────────────────────────
    # A label with no slot to its right — the right cell is another label,
    # part of a band, covered by a merge, or past the edge — takes the empty
    # cell directly beneath it, when that cell lies inside the template and is
    # nobody else's slot. When the right cell IS usable it keeps the right
    # one: two possible slots are never guessed between (the template check
    # says so instead, `template_warnings`).
    mine = not_filled(grid)
    slotted = {(f["row"], f["col"]) for f in field_slots}
    owners = set()
    for f in field_slots:
        left = [c for c in range(f["col"]) if (f["row"], c) in static]
        if left:
            owners.add((f["row"], max(left)))
    for (r, c) in sorted(static):
        if (r, c) in claimed or r in skip_rows or r in heading_rows:
            continue
        if (r, c) in wide:
            continue                                  # a heading merged across columns
        if (r, c) in owners or (r, c) in tellers:
            continue                                  # it already owns a slot
        right, below = (r, c + 1), (r + 1, c)
        if right in mine:
            continue                                  # its value is the template's own (RUN T16)
        right_usable = (c + 1 <= max_col + 1 and right not in static
                        and right not in claimed and (c + 1 > max_col or right in m))
        if right_usable:
            continue
        if (below not in m or below in static or below in claimed
                or below in slotted or below[0] in skip_rows):
            continue
        field_slots.append({
            "slot_id": f"F{len(field_slots) + 1}", "ref": _ref(*below),
            "row": below[0], "col": c, "row_label": m[(r, c)],
            "col_header": "", "section": "", "below": True})
        slotted.add(below)
        label_cols.add(c)
        value_cols.add(c)

    if told:                                          # RUN T18
        for rc, (lab, head) in told.items():
            field_slots.append({"slot_id": "", "ref": _ref(*rc), "row": rc[0], "col": rc[1], "row_label": m[lab],
                                "col_header": m.get(head, "") if head else "", "section": ""})
            label_cols.add(lab[1])
            value_cols.add(rc[1])
        at = {}
        for f in field_slots:
            at[(f["row"], f["col"])] = f
        field_slots = [f for _k, f in sorted(at.items())]
        for i, f in enumerate(field_slots, 1):
            f["slot_id"] = f"F{i}"

    for b in bands:
        if b.get("orientation") == "columns":
            label_cols.add(b["header_col"])
            value_cols.update(range(b["start_col"], b["end_col"] + 1))
        elif b["columns"]:
            label_cols.add(b["columns"][0]["col"])
            value_cols.update(c["col"] for c in b["columns"][1:])

    if mine:                                # RUN T16: a column the template works out
        for b in bands:
            if b.get("orientation") != "columns":
                own = [c for c in b["columns"] if not any(
                    (r, c["col"]) in mine for r in range(b["start_row"], b["end_row"] + 1))]
                b["columns"] = own or b["columns"]
        field_slots = [f for f in field_slots if (f["row"], f["col"]) not in mine]

    required = max([_band_width(b) for b in bands] + [2 if field_slots else 0])

    shape = {
        "version": SHAPE_VERSION,
        "header_rows": sorted(header_rows),
        "label_columns": sorted(label_cols),
        "value_columns": sorted(value_cols),
        "repeat_bands": bands,
        "field_slots": field_slots,
        "required_columns": required,
        "coverage": _coverage(m, static, wide, bands, field_slots, band_rows,
                              header_rows, section_rows, heading_rows, skipped,
                              *_gate_findings(grid, m, bands)),
        "inferred": True,
        "migration": migration,
    }
    # Declared rules (Part 3.1, engine/rules.py) that name nothing in this
    # grid, or are stated wrongly, BLOCK the save: such a rule would send every
    # document to review as "not checked", which the author can fix now.
    if isinstance(grid, dict) and grid.get("rules"):
        from rules import rule_problems, rules_of
        from slot_extractor import slots_from_shape
        sl = slots_from_shape(shape)
        bad = rule_problems(rules_of(grid), sl["fields"], sl["tables"])
        shape["coverage"]["blocking"] = list(shape["coverage"].get("blocking") or []) + bad
    # Human summary computed HERE, not in the frontend: the rule has exactly one
    # implementation, and the editor displays what the engine actually decided
    # rather than a TypeScript re-derivation that could drift from it.
    shape["summary"] = describe(shape)
    return shape


def _empty_shape(migration=None):
    return {"version": SHAPE_VERSION, "header_rows": [], "label_columns": [],
            "value_columns": [], "repeat_bands": [], "field_slots": [],
            "required_columns": 0, "inferred": True, "migration": migration or {}}


def template_warnings(grid, shape=None) -> list[str]:
    """Run D, D13 — plain-language warnings about regions the engine may
    MISREAD. Information for the person drawing the template; a save is never
    blocked by them. Each names the cell or table it is about.

      formula      a cell starting with `=` is read as a label, not calculated
                   (not inside a table's rows: a subtotal formula drawn there
                   keeps its place in the export, Run D D12)
      no label     an empty merged box that no label points at is never filled
      no rows      a table header whose drawn (styled) rows beneath it are
                   outside the text the engine reads, e.g. an Excel Table
      merge/table  a merge over a table's rows that the export cannot recreate

    Run E, E8 (D13): it used to warn on VALID layouts too — every header-only
    table (the owner-approved ten reserved rows), every implied right-hand
    slot, two tables sharing rows (they grow by the larger, which is the
    design), a one-row merge inside a table (recreated since E4) and a
    subtotal formula inside a table. 33 of 36 warnings over the 96 committed
    grids were such noise; a check that warns on good templates is ignored.
    "Right or below" is not warned at all: the owner's ruling (F2) is that a
    usable right cell wins, and every truth file agrees, so it is not an
    ambiguity. An Excel Table (T14) is invisible here — the editor grid holds
    no Table metadata, and T14's grid is identical to T2's.
    """
    shape = shape or compute_shape(grid, log=lambda _m: None)
    try:
        m, _mig = _matrix(grid)
    except Exception:
        return []
    out = []
    static = {rc: t for rc, t in m.items() if t}
    bands = [b for b in shape.get("repeat_bands") or [] if b.get("orientation") != "columns"]
    band_cells = {(r, c["col"]) for b in bands
                  for r in range(b.get("header_row", b["start_row"]), b["end_row"] + 1)
                  for c in b.get("columns") or []}
    for (r, c), t in sorted(static.items()):
        if str(t).startswith("=") and (r, c) not in band_cells:
            out.append(At(f"Cell {_ref(r, c)} holds {str(t)[:40]!r}, which looks like a "
                       f"formula. It is read as a label and is not calculated.", r, c))
    cells = (grid or {}).get("cells") or {}

    def _styled(rc):
        cell = cells.get(f"{rc[0]},{rc[1]}")
        return isinstance(cell, dict) and bool(cell.get("style"))

    slots = {(f["row"], f["col"]) for f in shape.get("field_slots") or []}
    for key, span in (grid.get("merges") or {}).items():
        try:
            r, c = map(int, str(key).split(","))
            nr = int((span or {}).get("rows") or 1)
            nc = int((span or {}).get("cols") or 1)
        except (ValueError, AttributeError, TypeError):
            continue
        rng = f"{_ref(r, c)}:{_ref(r + nr - 1, c + nc - 1)}"
        if (r, c) in m and (r, c) not in static and (r, c) not in slots and not grid.get("structureOnly") \
                and (r, c) not in band_cells:
            out.append(At(f"The merged cells {rng} are empty and have no label beside or above "
                       f"them, so they stay empty.", r, c))
        for b in bands:
            if nr == 1 and b["start_row"] <= r <= b["end_row"]:
                break                     # one row of the body: recreated (E4)
            if r <= b["end_row"] and r + nr - 1 >= b["start_row"] and \
                    b["start_row"] <= b["end_row"]:
                out.append(At(f"The merged cells {rng} are inside the table {b['name']!r}. "
                           f"The table grows with the document, so in your Excel "
                           f"these cells are not merged.", r, c))
                break
    drawn_rows = {r for (r, _c) in m}
    for b in bands:
        if any(r in drawn_rows for r in range(b["start_row"], b["end_row"] + 1)):
            continue
        # A header-only table is a valid shape (ten reserved rows, the
        # owner's ruling). It is worth a word only when the user DREW rows
        # beneath it — styled, empty, so outside the text the engine reads.
        under = b.get("header_row", b["start_row"] - 1) + 1
        if any(_styled((under, c["col"])) for c in b.get("columns") or []):
            out.append(At(f"Table {b['name']!r} (header on row {b.get('header_row', 0) + 1}) "
                       f"grows with the document: its rows start right under the "
                       f"headings, and what is under the table moves down.",
                          under - 1, b["columns"][0]["col"]))
    return out


def cell_notes(grid, shape=None) -> list:
    """RUN T18: what a person should look at on ONE sheet, one sentence each,
    beside the cell it is about: [{row, col, text, blocks}]. A label that is
    only copied is one, unless the person said so (`noFill`), the file it was
    imported from had nothing beside it, or it is a title."""
    shape = shape or compute_shape(grid, log=lambda _m: None)
    cov = shape.get("coverage") or {}
    out = []
    for text, blocks in [(x, True) for x in cov.get("blocking") or []] + [
            (x, False) for x in [*(cov.get("warnings") or []), *(cov.get("skipped") or []), *template_warnings(grid, shape)]]:
        r, c = getattr(text, "at", None) or (0, 0)
        text = str(text)[:1].upper() + str(text)[1:]
        out.append({"row": r, "col": c, "text": text if text.endswith(".") else text + ".", "blocks": blocks})
    if grid.get("structureOnly"):
        return out
    rows = {}
    for k, v in (grid.get("cells") or {}).items():
        if isinstance(v, dict) and str(v.get("value") or "").strip():
            r, c = map(int, str(k).split(","))
            rows.setdefault(r, set()).add(c)
    off, wide = not_filled(grid), _wide_headings(grid)
    for o in cov.get("orphan_labels") or []:
        r, c = o["row"], o["col"]
        beside = [x for x in rows.get(r, ()) if x > c]
        if any(x < c for x in rows.get(r, ())) or any(x["row"] == r for x in out):
            continue                            # one sentence a row: about its first label
        if (r, c) in wide or (r, c + 1) in off or len(rows.get(r, ())) == 1 and not str(o["label"]).rstrip().endswith((":", "_")):
            continue                            # a title, a note
        end = _col_letter(c + 1)
        out.append({"row": r, "col": c, "blocks": False, "text": f'"{str(o["label"])[:40]}" has no cell to fill in: '
                    + (f"empty cell {end}{r + 1}" if c + 1 in beside else f"leave cell {end}{r + 1} empty")
                    + " if a value should go there."})
    return out


def is_usable(shape):
    """A shape with nowhere to put anything cannot drive extraction."""
    return bool(shape) and bool(shape.get("field_slots") or shape.get("repeat_bands"))


# ══════════════════════════════════════════════════════════════════════════════
# PATH SELECTION (Phase 2b)
# ══════════════════════════════════════════════════════════════════════════════
#
# How many columns can each extraction path actually put on a sheet? This is a
# property of the path's own output format, not a guess:
#
#   layout  2   `_build_section_prompt` emits {label_col, value_col} rows and
#               nothing else, so a section can only ever be two columns wide.
#   field   -   table rows are keyed by column name; no ceiling.
#   slot    -   every cell is addressed by (row, column header); no ceiling.
#
# The router asks one question: how many columns does this template need, and
# can the chosen path serve that many. It replaces matching the user's column
# headers against a list of 16 English words, which silently misrouted any
# template whose value column was headed "2024", "USD", "Q4", a currency
# symbol, a non-English word, or nothing at all.

PATH_CAPACITY = {"layout": 2, "field": None, "slot": None, "cbm": None}


def choose_path(shape, doc_type="", slot_doc_types=()):
    """Return {path, required_columns, template_type, reason, error}.

    `error` is set when NO path can serve the template. The caller must fail
    the document with that message — never silently produce a blank or partial
    sheet, which is what the old router did.
    """
    if not is_usable(shape):
        return {"path": None, "required_columns": 0, "template_type": None,
                "reason": "",
                "error": ("This template has no empty cell to fill in. Leave a "
                          "cell empty next to a label, or type column "
                          "headings in a row and leave the rows under them "
                          "empty.")}

    required = int(shape.get("required_columns") or 0)
    bands = shape.get("repeat_bands") or []
    field_slots = shape.get("field_slots") or []

    # Slot-directed extraction addresses every cell by (row label, column
    # header), so it serves any number of columns. Phase 2c routes every
    # templated document through it, which is what removes the 2-column
    # ceiling the layout path imposed. `slot_doc_types=None` means "all".
    if slot_doc_types is None or doc_type in slot_doc_types:
        return {"path": "slot", "required_columns": required,
                "template_type": "slot",
                "reason": f"slot-directed (serves {required} columns)",
                "error": None}

    # Structure of the template, from the shape alone — no keyword list.
    band_cells = sum(len(b["columns"]) * max(0, b["end_row"] - b["start_row"] + 1)
                     for b in bands)
    if not bands:
        template_type = "labeled"                      # pure key/value form
    elif not field_slots:
        template_type = "structural"                   # pure column layout
    elif len(field_slots) > band_cells * 0.5:
        template_type = "mixed"                        # labelled form + a table
    else:
        template_type = "structural"

    reason = f"{template_type} template needing {required} columns"

    # CAPACITY CHECK — the arithmetic. A path that cannot represent the
    # template's widest band must not be chosen, however the template looks.
    if template_type == "structural" and required > PATH_CAPACITY["layout"]:
        reason = (f"{template_type} by structure, but it needs {required} "
                  f"columns and the layout path serves only "
                  f"{PATH_CAPACITY['layout']} — routed to the field path instead")
        template_type = "mixed"

    path = "layout" if template_type == "structural" else "field"
    return {"path": path, "required_columns": required,
            "template_type": template_type, "reason": reason, "error": None}


def describe(shape):
    """One-line human summary, for logs and the UI."""
    if not shape:
        return "no shape"
    b = shape.get("repeat_bands") or []
    parts = [f"{len(shape.get('field_slots') or [])} field slots"]
    for band in b:
        kind = "declared " if band.get("declared") else ""
        if band.get("orientation") == "columns":
            fields = ", ".join(f["header"] for f in band.get("fields") or [])
            parts.append(f'{kind}transposed band "{band["name"]}" columns '
                         f'{_col_letter(band["start_col"])}-'
                         f'{_col_letter(band["end_col"])} [{fields}]')
        else:
            cols = ", ".join(c["header"] for c in band["columns"])
            parts.append(f'{kind}band "{band["name"]}" rows '
                         f'{band["start_row"] + 1}-{band["end_row"] + 1} [{cols}]')
    parts.append(f"needs {shape.get('required_columns', 0)} columns")
    return "; ".join(parts)


def one_table(grid, shape=None) -> bool:
    """RUN T17: the template is ONE table of rows and nothing else to fill:
    no fixed field, nothing typed under or inside the table, no formula
    outside it. Several documents are then one continuous table."""
    try:
        shape = shape or compute_shape(grid)
        bands = shape.get("repeat_bands") or []
        if shape.get("field_slots") or len(bands) != 1 or bands[0].get("orientation") == "columns" or bands[0].get("record_rows"):
            return False
        b = bands[0]
        for key, c in (grid.get("cells") or {}).items():
            r = int(str(key).split(",")[0])
            if isinstance(c, dict) and str(c.get("value") or "").strip() and r >= b["start_row"]:
                return False
        return all(b["start_row"] <= int(str(k).split(",")[0]) <= b["end_row"] for k in grid.get("formulas") or {})
    except (TypeError, ValueError, KeyError, AttributeError):
        return False
