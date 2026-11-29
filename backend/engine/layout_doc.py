"""LayoutDoc (RUN T7): the one intermediate form between structure analysis
and the spreadsheet writers.

    LayoutDoc = {
      "kind": "regular" | "as_printed",
      "sheets": [{
          "name": str,
          "blocks": [{"kind", "page", "reason", "cells": [Cell]}],
          "col_widths": [points] | None,      # grid line distances (as_printed)
          "row_heights": {row: points} | None,
          "fills": [{"row", "col", "rowspan", "colspan", "fill"}],   # bars, header fills
      }],
      "excluded": [{"page", "text", "reason"}],   # every printed word not in a cell
      "flags": [str],
    }

    Cell = {"row", "col",                 # 0-based, sheet coordinates
            "rowspan"=1, "colspan"=1,
            "value", "text", "number_format"?, "as_text"?,
            "word_ids": [...],            # the page words it is made of - and only those
            "align"?, "valign"?, "wrap"?, "bold", "italic", "size",
            "fill"?, "font_color"?,
            "role", "reason"?, "page"?}

Nothing is written to Excel except by a renderer
(`app/services/excel_organized.write_layout` for Regular,
`app/services/excel_as_printed.write_as_printed` for As Printed), and a
renderer never looks at the PDF. See docs/HOW_LAYOUT_ENGINE_WORKS.md.
"""
from __future__ import annotations


def from_structure(lay: dict) -> dict:
    """Regular: the structure engine's layout (`structure_engine.
    layout_document`) as a LayoutDoc. Each page's cell list becomes one
    block whose cells are the SAME dicts (so the Regular sheet is written
    cell for cell as before); rows are block-relative, as the Regular
    writer has always stacked pages with one blank row between them."""
    blocks = [{"kind": "page", "page": _page_of(lay, i), "reason": "one page of the document",
               "cells": cells} for i, cells in enumerate(lay.get("pages") or [])]
    return {"kind": "regular",
            "sheets": [{"name": "", "blocks": blocks, "col_widths": None,
                        "row_heights": None, "fills": []}],
            "excluded": list(lay.get("excluded") or []),
            "flags": list(lay.get("flags") or []),
            "source": lay}


def _page_of(lay, i):
    pages = sorted((lay or {}).get("plan_source") or {})
    return pages[i] if i < len(pages) else None


def cells(ldoc: dict):
    """(sheet index, block index, cell) for every cell."""
    for si, sh in enumerate(ldoc.get("sheets") or []):
        for bi, b in enumerate(sh.get("blocks") or []):
            for c in b.get("cells") or []:
                yield si, bi, c


def positions(c) -> list:
    """Every (row, col) a cell covers."""
    return [(r, k) for r in range(c["row"], c["row"] + c.get("rowspan", 1))
            for k in range(c["col"], c["col"] + c.get("colspan", 1))]


def overlaps(cell_list) -> list:
    """Pairs of cells that cover one sheet position (fidelity check c)."""
    seen, out = {}, []
    for i, c in enumerate(cell_list):
        for p in positions(c):
            if p in seen:
                out.append((seen[p], i, p))
            else:
                seen[p] = i
    return out
