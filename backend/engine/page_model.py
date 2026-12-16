"""PageModel (RUN T7, Stage 1): one canonical view of a page, read by code.

Everything the layout engine decides is decided from this object, and from
nothing else (docs/HOW_LAYOUT_ENGINE_WORKS.md):

    page = {
      "page", "width", "height",
      "words":  [{id, text, x0, x1, top, bottom, baseline, size, font, bold,
                  italic, color, rotation, page, origin, conf?}],
      "lines":  [{id, page, word_ids, text, x0, x1, top, bottom, baseline, size}],
      "boxes":  [{x0, top, x1, bottom, fill, source}],   # NEW in perception v6
      "edges":  {"h": [[x0, x1, y]], "v": [[y0, y1, x]]},  # drawn ruling
      "rules":  [[x0, x1, y, thickness]],                 # horizontal strokes
      "removed": [...], "quality": {...}, "ocr"?: {...}
    }

The words, lines, edges and rules were already read by `perception.py`
(Run T1). This module adds the BOXES - the cells a page draws - and the
helpers to ask about them:

  * a FILLED rectangle at least 2 pt each way is a box (a table cell, a
    header cell, a coloured bar). Its fill colour is kept. A rectangle
    covering most of the page is the page's own background, not a box.
    Rectangles under 2 pt in one direction are strokes; pdfplumber already
    turns their sides into `edges`.
  * where a page draws its cells with LINES only (no fills), the cells are
    rebuilt from the ruling: pdfplumber's table functions (MIT; already a
    dependency) snap and join the edges, intersect them and return every
    closed cell. The same function runs on the edges found in a SCAN by
    `scan_lines.py` (Stage 5), so a ruled scan and a ruled PDF give boxes the
    same way.

A stored perception older than version 6 has no `boxes`; `boxes_of(page)`
rebuilds the ruled cells from its stored `edges` (fills cannot be rebuilt
without the file and are then missing - the caller says so).
"""
from __future__ import annotations

from typing import Optional

#: below this, a rectangle is a stroke (a ruled line), not a box
MIN_BOX = 2.0
#: a rectangle covering this share of the page is the page's background
PAGE_SHARE = 0.85
#: two boxes whose four sides lie within this are one box
SAME_BOX = 1.5


def _colour(v):
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return [round(float(v), 3)]
    try:
        return [round(float(x), 3) for x in v]
    except (TypeError, ValueError):
        return None


def fill_boxes(page) -> list:
    """Boxes from a pdfplumber page's filled rectangles. `z` is the paint
    order (the rectangle's place in the content stream): where two filled
    boxes overlap, the one with the larger `z` is the one the page shows
    (RUN T23 R5)."""
    w, h = float(page.width or 1), float(page.height or 1)
    out = []
    for z, r in enumerate(getattr(page, "rects", None) or []):
        if not r.get("fill"):
            continue
        try:
            x0, x1 = float(r["x0"]), float(r["x1"])
            t, b = float(r["top"]), float(r["bottom"])
        except (KeyError, TypeError, ValueError):
            continue
        if x1 - x0 < MIN_BOX or b - t < MIN_BOX:
            continue
        if (x1 - x0) * (b - t) >= PAGE_SHARE * w * h:
            continue
        out.append({"x0": round(x0, 1), "top": round(t, 1), "x1": round(x1, 1),
                    "bottom": round(b, 1), "fill": _colour(r.get("non_stroking_color")),
                    "source": "fill", "z": z})
    return dedupe(out)


def dedupe(boxes) -> list:
    """One box per drawn cell: a PDF often paints a cell twice (fill, then
    a second fill or a stroke box of the same size)."""
    out = []
    for b in sorted(boxes, key=lambda b: (b["top"], b["x0"], -(b["x1"] - b["x0"]))):
        if any(abs(b["x0"] - o["x0"]) <= SAME_BOX and abs(b["x1"] - o["x1"]) <= SAME_BOX
               and abs(b["top"] - o["top"]) <= SAME_BOX and abs(b["bottom"] - o["bottom"]) <= SAME_BOX
               for o in out):
            continue
        out.append(b)
    return out


def _edge_dicts(edges) -> list:
    out = []
    for x0, x1, y in (edges or {}).get("h") or []:
        out.append({"x0": float(x0), "x1": float(x1), "top": float(y), "bottom": float(y),
                    "width": float(x1) - float(x0), "height": 0.0, "orientation": "h",
                    "object_type": "line"})
    for y0, y1, x in (edges or {}).get("v") or []:
        out.append({"x0": float(x), "x1": float(x), "top": float(y0), "bottom": float(y1),
                    "width": 0.0, "height": float(y1) - float(y0), "orientation": "v",
                    "object_type": "line"})
    return out


def ruled_cells(edges, snap: float = 3.0, join: float = 3.0, min_len: float = 3.0) -> list:
    """Every closed cell the ruling draws: pdfplumber's lattice step (snap,
    join, intersect, close) on edges {"h": [[x0, x1, y]], "v": [[y0, y1, x]]}.
    A cell no line divides is one cell, however many columns the table has
    elsewhere - which is exactly the span As Printed needs."""
    import pdfplumber.table as T
    eds = [e for e in _edge_dicts(edges) if max(e["width"], e["height"]) >= min_len]
    if len(eds) < 4:
        return []
    eds = T.merge_edges(eds, snap_x_tolerance=snap, snap_y_tolerance=snap,
                        join_x_tolerance=join, join_y_tolerance=join)
    try:
        cells = T.intersections_to_cells(T.edges_to_intersections(eds, 1, 1))
    except Exception:                      # a malformed ruling is no boxes, never a failure
        return []
    out = [{"x0": round(c[0], 1), "top": round(c[1], 1), "x1": round(c[2], 1),
            "bottom": round(c[3], 1), "fill": None, "source": "ruled"}
           for c in cells if c[2] - c[0] >= MIN_BOX and c[3] - c[1] >= MIN_BOX]
    return dedupe(out)


def page_boxes(page, edges) -> list:
    """The boxes of a pdfplumber page: its filled boxes, then every ruled
    cell no filled box already gives."""
    fills = fill_boxes(page)
    return merge_sources(fills, not_background(ruled_cells(edges),
                                               float(page.width or 0), float(page.height or 0)))


def not_background(boxes, width, height) -> list:
    """Boxes less than PAGE_SHARE of the page (a frame around the whole page
    is the page, not a cell)."""
    if not width or not height:
        return boxes
    return [b for b in boxes
            if (b["x1"] - b["x0"]) * (b["bottom"] - b["top"]) < PAGE_SHARE * width * height]


def merge_sources(fills, ruled) -> list:
    out = list(fills)
    for c in ruled:
        if not any(abs(c["x0"] - o["x0"]) <= SAME_BOX and abs(c["x1"] - o["x1"]) <= SAME_BOX
                   and abs(c["top"] - o["top"]) <= SAME_BOX
                   and abs(c["bottom"] - o["bottom"]) <= SAME_BOX for o in out):
            out.append(c)
    return out


def boxes_of(page: dict) -> list:
    """A perception page's boxes; rebuilt from its ruling when it was stored
    before boxes were read (perception < 6)."""
    if page.get("boxes") is not None:
        return page["boxes"]
    return not_background(ruled_cells(page.get("edges") or {}),
                          float(page.get("width") or 0), float(page.get("height") or 0))


def box_at(boxes, x0, top, x1, bottom, tol: float = 1.0) -> Optional[dict]:
    """The SMALLEST box that holds the whole span (x0..x1, top..bottom)."""
    hits = [b for b in boxes if b["x0"] - tol <= x0 and x1 <= b["x1"] + tol
            and b["top"] - tol <= top and bottom <= b["bottom"] + tol]
    if not hits:
        return None
    return min(hits, key=lambda b: (b["x1"] - b["x0"]) * (b["bottom"] - b["top"]))


def counts(page: dict) -> dict:
    bx = boxes_of(page)
    return {"words": len(page.get("words") or []), "lines": len(page.get("lines") or []),
            "boxes": len(bx),
            "filled": sum(1 for b in bx if b.get("source") == "fill"),
            "ruled": sum(1 for b in bx if b.get("source") == "ruled"),
            "h_edges": len((page.get("edges") or {}).get("h") or []),
            "v_edges": len((page.get("edges") or {}).get("v") or []),
            "origin": "ocr" if page.get("ocr") else "text"}
