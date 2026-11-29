"""Template intelligence (RUN T7, Stage 6): what each cell of a template IS,
in words the editor can show - computed from `template_shape.compute_shape`
(the ONE implementation of the shape rule), never re-derived.

    analyze(grid) -> {
      "cells":   {"r,c": {"role", "region"?, "reason"}},
      "regions": [{"id", "type": "table" | "form", "cells": [...], "range",
                   "confidence": "high" | "medium" | "low", "reason"}],
      "problems": [{"cell"?, "kind", "message"}],
      "summary": str,
    }

Roles: `label` (a static cell that names a slot), `slot` (an empty cell the
engine fills, in a form), `table_header`, `table_body` (an empty cell of a
table's record rows), `section_title`, `static` (text that names nothing).
A multi-sheet grid (`sheets: [...]`, docs/ADR_multisheet_templates.md) is
analysed sheet by sheet: {"sheets": [{"name", ...analysis}]}.
"""
from __future__ import annotations

import template_shape as TS


def _key(r, c) -> str:
    return f"{r},{c}"


def _text(cells, r, c) -> str:
    v = (cells.get(_key(r, c)) or {}).get("value")
    return str(v).strip() if v is not None else ""


def _a1(r, c) -> str:
    s, n = "", c + 1
    while n:
        n, k = divmod(n - 1, 26)
        s = chr(65 + k) + s
    return f"{s}{r + 1}"


def analyze(grid) -> dict:
    if isinstance(grid, dict) and isinstance(grid.get("sheets"), list):
        import template_sheets as TSH
        return {"sheets": [dict(analyze(sh), name=name)
                           for name, sh in TSH.sheets_of(grid)]}
    cells = (grid or {}).get("cells") or {}
    shape = TS.compute_shape(grid)
    out_cells, regions, problems = {}, [], []

    # tables first: their header and body cells
    for i, b in enumerate(shape.get("repeat_bands") or []):
        rid = f"t{i + 1}"
        cols = b.get("columns") or []
        if b.get("orientation") == "columns":
            fields = b.get("fields") or []
            body = [(f["row"], c) for f in fields for c in range(b["start_col"], b["end_col"] + 1)]
            heads = [(f["row"], b.get("header_col", b["start_col"] - 1)) for f in fields]
            n_heads, n_body = len(fields), len(body)
            what = (f"headings down one column ({n_heads} labels) with {n_body} empty cells "
                    f"to their right: one record per column")
        else:
            body = [(r, c["col"]) for r in range(b["start_row"], b["end_row"] + 1) for c in cols]
            heads = [(b["header_row"], c["col"]) for c in cols]
            n_heads, n_body = len(cols), len(body)
            what = (f"header row of {n_heads} labels with {n_body} empty cells below it "
                    f"({b['end_row'] - b['start_row'] + 1} record rows)")
        for r, c in heads:
            out_cells[_key(r, c)] = {"role": "table_header", "region": rid,
                                     "reason": f"a column heading of table '{b['name']}'"}
        for r, c in body:
            out_cells.setdefault(_key(r, c), {"role": "table_body", "region": rid,
                                              "reason": f"one value of a record of table "
                                                        f"'{b['name']}'"})
        conf = "high" if b.get("declared") else "high" if n_heads >= 3 else "medium"
        reason = ("declared as a table in the editor: " if b.get("declared") else
                  "found as a table: ") + what
        if not b.get("declared") and n_heads == 2:
            reason += "; two columns could also be a label/value list - declare it to be sure"
        rr = [r for r, _c in heads + body]
        cc = [c for _r, c in heads + body]
        regions.append({"id": rid, "type": "table", "name": b["name"],
                        "cells": [_key(r, c) for r, c in heads + body],
                        "range": f"{_a1(min(rr), min(cc))}:{_a1(max(rr), max(cc))}",
                        "confidence": conf, "reason": reason,
                        "section": b.get("section")})

    # forms: each field slot and the label that names it
    slots = shape.get("field_slots") or []
    blocks = []                                  # groups of slots on touching rows
    for f in sorted(slots, key=lambda f: (f["row"], f["col"])):
        r, c = f["row"], f["col"]
        lab_c = next((k for k in range(c - 1, -1, -1) if _text(cells, r, k)), None)
        matrix = bool(f.get("col_header"))
        out_cells[_key(r, c)] = {
            "role": "slot",
            "reason": (f"filled with the value of '{f.get('row_label')}' under "
                       f"'{f.get('col_header')}'" if matrix else
                       f"filled with the value of '{f.get('row_label')}'")}
        if lab_c is not None:
            out_cells.setdefault(_key(r, lab_c), {"role": "label",
                                                  "reason": "names the empty cell(s) to its right"})
        for blk in blocks:
            if any(abs(r - x["row"]) <= 1 and abs(c - x["col"]) <= 3 for x in blk):
                blk.append(f)
                break
        else:
            blocks.append([f])
    for j, blk in enumerate(blocks):
        rid = f"f{j + 1}"
        matrix = sum(1 for f in blk if f.get("col_header"))
        rows = sorted({f["row"] for f in blk})
        for f in blk:
            out_cells[_key(f["row"], f["col"])]["region"] = rid
        if matrix and matrix == len(blk):
            reason = (f"a grid of {len(blk)} values: row labels down the left, column "
                      f"headings across the top")
            conf = "medium"
        else:
            reason = f"{len(blk)} label/value pair(s) on {len(rows)} row(s)"
            conf = "high" if len(blk) >= 2 else "medium"
        rr = [f["row"] for f in blk]
        cc = [f["col"] for f in blk] + [max(f["col"] - 1, 0) for f in blk]
        regions.append({"id": rid, "type": "form",
                        "cells": [_key(f["row"], f["col"]) for f in blk],
                        "range": f"{_a1(min(rr), min(cc))}:{_a1(max(rr), max(cc))}",
                        "confidence": conf, "reason": reason})

    # section titles and the rest of the static text
    titles = {str(x.get("section")).strip() for x in slots + list(shape.get("repeat_bands") or [])
              if x.get("section")}
    for k, cell in cells.items():
        v = str((cell or {}).get("value") or "").strip()
        if not v or k in out_cells:
            continue
        if v in titles:
            out_cells[k] = {"role": "section_title", "reason": "titles the section below it"}
        else:
            out_cells[k] = {"role": "static", "reason": "text the engine reads as a fixed "
                                                       "label: it names no empty cell"}

    # problems the user can fix
    cov = shape.get("coverage") or {}
    for msg in cov.get("blocking") or []:
        problems.append({"kind": "blocking", "message": str(msg)})
    for msg in cov.get("warnings") or []:
        problems.append({"kind": "warning", "message": str(msg)})
    for s in cov.get("skipped") or []:
        problems.append({"kind": "skipped", "message": str(s.get("why") if isinstance(s, dict)
                                                             else s)})
    for k, info in out_cells.items():
        if info["role"] != "static":
            continue
        r, c = (int(x) for x in k.split(","))
        below = out_cells.get(_key(r + 1, c), {})
        if below.get("role") == "table_header":
            info["role"] = "section_title"
            info["reason"] = "a lone label directly above a table: read as the table's title"
            problems.append({"cell": _a1(r, c), "kind": "lone_label_above_table",
                             "message": f"'{_text(cells, r, c)}' sits alone above a table and "
                                        f"is read as its title. If it is a field, give it an "
                                        f"empty cell to its right."})
        elif not any(_text(cells, r, k2) == "" and _key(r, k2) in out_cells
                     for k2 in range(c + 1, c + 4)):
            problems.append({"cell": _a1(r, c), "kind": "names_nothing",
                             "message": f"'{_text(cells, r, c)}' names no empty cell: nothing "
                                        f"will be extracted for it. Leave the cell to its "
                                        f"right empty if a value belongs there."})
    for w in TS.template_warnings(grid, shape) if hasattr(TS, "template_warnings") else []:
        problems.append({"kind": "warning", "message": str(w.get("message") if isinstance(w, dict)
                                                         else w)})
    n_t = sum(1 for r in regions if r["type"] == "table")
    n_f = sum(1 for r in regions if r["type"] == "form")
    return {"cells": out_cells, "regions": regions, "problems": problems,
            "summary": f"{n_t} table(s), {n_f} form block(s), {len(slots)} field slot(s); "
                       + str(shape.get("summary") or "")}
