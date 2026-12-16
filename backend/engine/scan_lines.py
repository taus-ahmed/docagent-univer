"""Ruled lines on a SCAN (RUN T7, Stage 1/5): morphological line finding
with Pillow alone - no OpenCV, no numpy, no model.

A ruled line on a page image is a long run of dark pixels along one row
(horizontal) or one column (vertical). Text is not: a row through a line
of text crosses letters and the gaps between them, so its dark runs are a
letter wide. The finder:

  1. grey -> black/white at a threshold (Otsu-like: the midpoint between
     the page's dark and light levels, never above 160);
  2. for every pixel row, the dark runs (bytes regex over the row - C speed),
     joining runs whose gap is at most GAP_PX (a scan breaks a printed line);
  3. a run at least `min_len` long (default 4 % of the page width, at least
     MIN_LEN_PX) is a line piece; pieces on neighbouring rows that overlap
     are ONE line (a 3-pixel-thick rule is one line, at its middle row);
     a band thicker than MAX_THICK_PX is a filled area, not a line;
  4. vertical lines: the same on the image turned a quarter.

The result is in PAGE POINTS (top-left origin) in the PageModel's `edges`
form, {"h": [[x0, x1, y]], "v": [[y0, y1, x]]}, so `page_model.ruled_cells`
builds the scan's cells exactly as it builds a ruled PDF's.
"""
from __future__ import annotations

import re

GAP_PX = 3
MIN_LEN_PX = 40
MAX_THICK_PX = 8
MIN_SHARE = 0.04


def _binary(img):
    g = img.convert("L")
    hist = g.histogram()
    total = sum(hist) or 1
    # the darkest 5 % and the lightest 50 %: the threshold between them
    acc, dark = 0, 0
    for v in range(256):
        acc += hist[v]
        if acc >= 0.05 * total:
            dark = v
            break
    acc, light = 0, 255
    for v in range(255, -1, -1):
        acc += hist[v]
        if acc >= 0.5 * total:
            light = v
            break
    thr = min(160, (dark + light) // 2)
    return g.point(lambda v: 0 if v < thr else 255, mode="L")


def _runs(img, min_len):
    """[(x0, x1, y)] dark runs >= min_len per pixel row, gaps <= GAP_PX joined."""
    w, h = img.size
    data = img.tobytes()
    pat = re.compile(rb"\x00+")
    out = []
    for y in range(h):
        row = data[y * w:(y + 1) * w]
        cur = None
        for m in pat.finditer(row):
            a, b = m.start(), m.end()
            if cur and a - cur[1] <= GAP_PX:
                cur[1] = b
                continue
            if cur and cur[1] - cur[0] >= min_len:
                out.append((cur[0], cur[1], y))
            cur = [a, b]
        if cur and cur[1] - cur[0] >= min_len:
            out.append((cur[0], cur[1], y))
    return out


def _lines(runs):
    """Runs on neighbouring rows that overlap are one line: (x0, x1, y_mid, thickness)."""
    return [m[:4] for m in _lines_measured(runs)]


def _ink_thickness(runs, x0, x1) -> int:
    """RUN T23 R2: a line's thickness as printed - the median count of dark
    rows ACROSS it, column by column - not the rows its whole length spans.
    A line tilted on the image (perspective, a page not flat on the glass)
    steps down a row every so many columns, so the span grows with its
    length and slope while the ink across it does not."""
    n = x1 - x0
    if n <= 0 or not runs:
        return len(runs)
    diff = [0] * (n + 1)
    for a, b in runs:
        diff[max(a, x0) - x0] += 1
        diff[min(b, x1) - x0] -= 1
    cover, acc = [], 0
    for k in range(n):
        acc += diff[k]
        cover.append(acc)
    cover.sort()
    return max(1, cover[n // 2])


def _lines_measured(runs):
    """`_lines` plus each line's ink thickness: (x0, x1, y_mid, span, ink)."""
    runs.sort(key=lambda r: (r[2], r[0]))
    groups, open_ = [], []
    for x0, x1, y in runs:
        hit = None
        for g in open_:
            if y - g["y1"] <= 1 and x0 < g["x1"] and g["x0"] < x1:
                hit = g
                break
        if hit:
            hit["x0"], hit["x1"] = min(hit["x0"], x0), max(hit["x1"], x1)
            hit["y1"] = y
            hit["runs"].append((x0, x1))
        else:
            g = {"x0": x0, "x1": x1, "y0": y, "y1": y, "runs": [(x0, x1)]}
            groups.append(g)
            open_.append(g)
        open_ = [g for g in open_ if y - g["y1"] <= 1]
    return [(g["x0"], g["x1"], (g["y0"] + g["y1"]) / 2.0, g["y1"] - g["y0"] + 1,
             _ink_thickness(g["runs"], g["x0"], g["x1"])) for g in groups]


def find(img, width_pt: float, height_pt: float, min_share: float = MIN_SHARE) -> dict:
    """Edges of the ruled lines on a page image, in page points."""
    from PIL import Image
    b = _binary(img)
    w, h = b.size
    sx, sy = width_pt / float(w), height_pt / float(h)
    # RUN T22 step 5: each line's measured thickness in points, parallel to
    # "h" / "v" (the edges keep their 3-number form for page_model)
    out = {"h": [], "v": [], "hw": [], "vw": [], "filled": [],
           # RUN T23 R2: one pixel in points - a width is measured in whole pixels
           "px": round((sx + sy) / 2.0, 4)}
    # the span decides a filled band (unchanged); the width is the ink across
    hl = _lines_measured(_runs(b, max(MIN_LEN_PX, int(min_share * w))))
    for x0, x1, y, t, ink in hl:
        if t > MAX_THICK_PX:
            out["filled"].append([round(x0 * sx, 1), round((y - t / 2) * sy, 1),
                                  round(x1 * sx, 1), round((y + t / 2) * sy, 1)])
            continue
        out["h"].append([round(x0 * sx, 1), round(x1 * sx, 1), round(y * sy, 1)])
        out["hw"].append(round(ink * sy, 2))
    turned = b.transpose(Image.Transpose.ROTATE_90)       # column x becomes row (w-1-x)
    vl = _lines_measured(_runs(turned, max(MIN_LEN_PX, int(min_share * h))))
    for r0, r1, c, t, ink in vl:
        # turned image: width = h, height = w; turned (col=r, row=c) is
        # original (x = w-1-c, y = r)
        if t > MAX_THICK_PX:
            continue
        x = (w - 1 - c) * sx
        out["v"].append([round(r0 * sy, 1), round(r1 * sy, 1), round(x, 1)])
        out["vw"].append(round(ink * sx, 2))
    return out
