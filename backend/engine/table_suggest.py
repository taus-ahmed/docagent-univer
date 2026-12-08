"""Tables a template LOOKS like it has and the shape rules cannot see
(RUN T16): a suggestion the person drawing the template accepts or changes.

The shape rules (`template_shape`) need adjacent headings with empty rows
beneath. People also type

    Date | _ | Description | _ | Amount          labels in A, C, E
    Earnings | Amount | _ | Deductions | Amount  two tables side by side
    Item | Amount                                two headings, nothing beneath

`suggestions(grid)` names those as regions, `sure` when nothing on the sheet
speaks against it. A grid saved by the T16 editor carries `readTables: 2`:
`applied(grid)` then reads the sure ones as if declared, so the ordinary case
needs no click. An answer of "no" is stored as `notTables` (the rectangle), a
yes as an ordinary region. A grid without `readTables` - every template saved
before - is never touched."""
from __future__ import annotations

import re

#: rows a header-only table reserves (the writer expands it to the document)
ROWS = 10
READ = 2


def _cells(grid) -> dict:
    import template_shape as TS
    try:
        m, _mig = TS._matrix({k: v for k, v in grid.items() if k not in ("readTables", "regions")})
    except Exception:
        return {}
    return {rc: t for rc, t in m.items() if t}


def _runs(cols):
    out = []
    for c in cols:
        if out and c == out[-1][-1] + 1:
            out[-1].append(c)
        else:
            out.append([c])
    return out


def _overlaps(a, b) -> bool:
    return a["r1"] <= b["r2"] and b["r1"] <= a["r2"] and a["c1"] <= b["c2"] and b["c1"] <= a["c2"]


def suggestions(grid) -> list:
    """[{region..., "sure", "columns": [heading], "question"}] for tables the
    shape of `grid` does not already have."""
    if not isinstance(grid, dict) or not isinstance(grid.get("cells"), dict):
        return []
    import template_shape as TS
    m = _cells(grid)
    if not m:
        return []
    base = TS.compute_shape({k: v for k, v in grid.items() if k != "readTables"})
    known = set()
    for b in base.get("repeat_bands") or []:
        known |= set(range(b["header_row"], b["end_row"] + 1))
    rows = sorted({r for r, _c in m})
    last = rows[-1]
    out = []

    def add(r, cols, sure, question=""):
        below = [rr for rr in rows if rr > r and any((rr, c) in m for c in range(cols[0], cols[-1] + 1))]
        r2 = min(below) - 1 if below else r + ROWS
        reg = {"type": "table", "r1": r, "c1": cols[0], "r2": max(r2, r + 1), "c2": cols[-1],
               "orientation": "rows", "skipBlank": True, "name": ""}
        if any(_overlaps(reg, x) for x in (grid.get("regions") or []) + (grid.get("notTables") or [])
               if isinstance(x, dict) and all(k in x for k in ("r1", "r2", "c1", "c2"))):
            return
        heads = [m[(r, c)] for c in cols if (r, c) in m]
        sec = next((m[(r - 1, c)] for c in cols[:1] if (r - 1, c) in m
                    and sum((r - 1, x) in m for x in range(cols[0], cols[-1] + 1)) == 1), "")
        reg["name"] = sec or (heads[0] if len(cols) == 2 or question == "side" else "")
        out.append({**reg, "sure": sure, "columns": heads, "question": question})

    tell = {lab for lab, _h in TS.declared_fill(grid).values()}        # RUN T18: labels of single cells
    for r in rows:
        if r in known or any(x[0] == r for x in tell):
            continue
        cols = sorted(c for rr, c in m if rr == r)
        if len(cols) < 2 or any(str(m[(r, c)]).rstrip().endswith((":", "?", "_")) for c in cols):
            continue
        nxt = min((rr for rr in rows if rr > r), default=None)
        open_below = nxt is None or nxt - r >= 2
        if not open_below or any((r - 1, c) in m for c in cols[1:]):
            continue                                   # a stack of labels: a form
        if sum(bool(re.search(r"\d{2}", m[(r, c)])) for c in cols) * 2 > len(cols) and nxt is None \
                and not all(re.fullmatch(r"(?:fy\s*)?(?:19|20)\d\d", m[(r, c)].lower()) for c in cols[1:]):
            continue                                   # values, not headings
        runs = _runs(cols)
        if all(len(x) == 1 for x in runs):
            # labels with a blank column between: one table from three on
            spaced = any(rr != r and sum((rr, c) in m for c in cols) >= 2 for rr in rows)
            # ...unless other rows are laid out the same way (label _ label _)
            if len(cols) >= 3:
                add(r, cols, not spaced and (nxt is None or nxt - r >= 3), "spacer")
            elif nxt is None and len(rows) == 1:
                add(r, cols, False, "spacer")
        elif nxt is None and all(len(x) >= 2 for x in runs):
            if len(runs) > 1:
                for x in runs:
                    add(r, x, True, "side")
            elif len(runs[0]) == 2:
                add(r, runs[0], last == rows[0] or r - max((x for x in rows if x < r), default=r) >= 2, "pair")
        elif nxt is None and len(cols) >= 3:
            add(r, cols, True, "spacer")
    return out


def written(grid, found) -> list:
    """RUN T18: the suggestions that would really be filled in if accepted."""
    import template_shape as TS
    out = []
    for s in found:
        sh = TS.compute_shape({**grid, "regions": [*(grid.get("regions") or []), s]})
        if any(b.get("declared") and b["header_row"] == s["r1"] and s["c1"] <= min([c["col"] for c in b["columns"]], default=-1) <= s["c2"]
               for b in sh.get("repeat_bands") or []):
            out.append(s)
    return out


def applied(grid) -> dict:
    """`grid` with its sure suggestions declared; the grid itself when it was
    not saved by the T16 editor or nothing is suggested."""
    if not isinstance(grid, dict) or grid.get("readTables") != READ:
        return grid
    sure = [{k: s[k] for k in ("type", "r1", "c1", "r2", "c2", "orientation", "skipBlank", "name")}
            for s in suggestions(grid) if s["sure"]]
    g = {k: v for k, v in grid.items() if k != "readTables"}
    if sure:
        g["regions"] = list(grid.get("regions") or []) + sure
    return g
