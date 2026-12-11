"""A block of text printed at a small tilt, read as if it were straight (Run T21 P1).

A form pictured in a leaflet can be drawn turned by a few degrees, all of it by
the same angle. Read as it stands, one printed line crosses the height of its
neighbours from left to right, so labels and figures of different lines are run
together and land on each other's rows. The angle is in the page itself (every
glyph carries its own matrix), so the block is turned back about its centre
BEFORE words are made: its lines, columns and row order are then the printed
ones, and it stays where it stood on the page.

Only a BLOCK is turned: at least MIN_LINES lines and MIN_GLYPHS glyphs of one
angle between MIN_TILT and MAX_TILT degrees. A slanted stamp or watermark is a
line or two, and a sideways caption is a quarter turn: both stay as they are.
"""
from __future__ import annotations

import math
import statistics
from collections import defaultdict

MIN_TILT = 0.3
MAX_TILT = 20.0
MIN_LINES = 5
MIN_GLYPHS = 60
#: glyphs of one block carry the same angle within this many degrees
SAME_TILT = 0.2


def _angle(c):
    m = c.get("matrix")
    return math.degrees(math.atan2(float(m[1]), float(m[0]))) if m else 0.0


def _blocks(chars) -> list:
    """[(angle, [index, ...])] of the blocks to turn back."""
    tilted = sorted((a, i) for i, c in enumerate(chars)
                    for a in (_angle(c),) if MIN_TILT <= abs(a) <= MAX_TILT)
    groups, cur = [], []
    for a, i in tilted:
        if cur and a - cur[0][0] > SAME_TILT:
            groups.append(cur)
            cur = []
        cur.append((a, i))
    if cur:
        groups.append(cur)
    out = []
    for g in groups:
        angle = statistics.median(a for a, _i in g)
        t = math.radians(angle)
        lines = defaultdict(int)
        n = 0
        for _a, i in g:
            c = chars[i]
            if str(c.get("text", "")).strip():
                n += 1
                e, f = float(c["matrix"][4]), float(c["matrix"][5])
                lines[round((f * math.cos(t) - e * math.sin(t)) / 2)] += 1
        if n >= MIN_GLYPHS and len(lines) >= MIN_LINES:
            out.append((angle, [i for _a, i in g]))
    return out


def _turned(c, cos, sin, cx, cy) -> dict:
    """Glyph `c` turned back by the block's angle about (cx, cy), top-left
    points, from its origin on the baseline and its advance."""
    top, bottom, y0 = float(c["top"]), float(c["bottom"]), float(c["y0"])
    m = [float(v) for v in c["matrix"]]
    scale = math.hypot(m[0], m[1])
    wide = float(c["adv"]) * scale
    # the reader's box goes round all four corners of the tilted glyph: one size
    # for wide and narrow letters, or words are cut where the size "changes"
    high = max(0.1, round((bottom - top - wide * abs(sin)) / cos, 2))
    below = (y0 - m[5] - wide * min(sin, 0.0)) / cos    # the box under the baseline (<= 0)
    ox, oy = m[4], bottom + y0 - m[5]       # the origin, y running down
    dx, dy = ox - cx, oy - cy
    # y runs down: a text rising to the right (angle > 0) goes down
    nx, ny = cx + dx * cos - dy * sin, cy + dx * sin + dy * cos
    new = dict(c, x0=nx, x1=nx + wide, top=ny - below - high, bottom=ny - below,
               width=wide, height=high, size=high, upright=True, turned=True,
               matrix=(scale, 0.0, 0.0, math.hypot(m[2], m[3]), nx, m[5] - (ny - oy)))
    new["y0"] = new["matrix"][5] + below
    new["y1"] = new["y0"] + high
    if "doctop" in c:
        new["doctop"] = float(c["doctop"]) + new["top"] - top
    return new


def straighten(page):
    """The page with its tilted blocks turned straight; the SAME page object
    when it has none."""
    chars = list(getattr(page, "chars", None) or [])
    blocks = _blocks(chars)
    if not blocks:
        return page
    new = dict(enumerate(chars))
    for angle, idx in blocks:
        t = math.radians(angle)
        cs = [chars[i] for i in idx]
        cx = (min(float(c["x0"]) for c in cs) + max(float(c["x1"]) for c in cs)) / 2
        cy = (min(float(c["top"]) for c in cs) + max(float(c["bottom"]) for c in cs)) / 2
        for i in idx:
            new[i] = _turned(chars[i], math.cos(t), math.sin(t), cx, cy)
    out = page.filter(lambda o: True)
    out._objects = {**page.objects, "char": [new[i] for i in range(len(chars))]}
    return out
