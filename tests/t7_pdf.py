"""Synthetic PDFs for RUN T7: text (tests/t1_pdf.py) plus drawn boxes, filled
bars and ruled lines, so the layout rules can be tested on pages that do not
come from the corpus. Coordinates are PDF points from the BOTTOM-left."""
from __future__ import annotations

from pathlib import Path

from tests import t1_pdf


def ops(items=(), fills=(), strokes=(), lines=()):
    """items: as t1_pdf.ops. fills: (x, y, w, h, grey or (r, g, b)) filled
    rectangles; strokes: (x, y, w, h) outlined rectangles; lines: (x0, y0,
    x1, y1) straight strokes."""
    out = []
    for x, y, w, h, col in fills:
        c = (f"{col[0]:.3f} {col[1]:.3f} {col[2]:.3f} rg" if isinstance(col, (tuple, list))
             else f"{float(col):.3f} g")
        out.append(f"{c} {x:.2f} {y:.2f} {w:.2f} {h:.2f} re f".encode())
    for x, y, w, h in strokes:
        out.append(f"0 G 0.8 w {x:.2f} {y:.2f} {w:.2f} {h:.2f} re S".encode())
    for x0, y0, x1, y1 in lines:
        out.append(f"0 G 0.8 w {x0:.2f} {y0:.2f} m {x1:.2f} {y1:.2f} l S".encode())
    out.append(t1_pdf.ops(list(items)))
    return b"\n".join(out)


def make(path, pages, w=612.0, h=792.0):
    """pages: [dict(items=..., fills=..., strokes=..., lines=...)]."""
    gen = t1_pdf._gen()
    built = [{"w_pt": w, "h_pt": h, "ops": ops(**p)} for p in pages]
    Path(path).write_bytes(gen.build_pdf(built))
    return Path(path)


def grid_lines(x_edges, y_edges, rows_spans=None):
    """Lines of a ruled grid: every vertical x from the first to the last y,
    every horizontal y across - minus the vertical pieces `rows_spans`
    names as merged: {(row index from the top, x): True} leaves that piece
    of the vertical at x out (a cell spanning across it)."""
    ys = sorted(y_edges, reverse=True)
    out = [(x_edges[0], y, x_edges[-1], y) for y in ys]
    for x in x_edges:
        for i in range(len(ys) - 1):
            if (rows_spans or {}).get((i, x)):
                continue
            out.append((x, ys[i], x, ys[i + 1]))
    return out
