"""Text a PDF page holds but does not show (Run T21 P1).

A page's text layer can hold text a reader never sees: an older version of the
page left under the new one, cut off by a clip path or painted over by an
opaque box. A word reader returns both versions, mixed, so a file made from it
holds values the page does not print, and two versions run together spoil the
words that ARE printed.

Whether a glyph shows is decided from the page's own drawing order, never from
the text: PDFium lists the page's objects in the order they are painted, each
with its clip path. A glyph is hidden when

  - less than SHOWN_MIN of its box lies inside the clip of the text object that
    draws it, or
  - a shape painted LATER, filled with one opaque colour, covers it (a box, or
    any one closed outline: a pictured sheet can end in a wavy edge), or
  - it is painted in the colour of its own ground: white on the bare page, or
    the colour of the last shape painted under it. A statement can carry a
    minus sign after every amount and show only those that count, the others
    white on white: read as printed, they turn the sign of the amounts. This
    is decided glyph by glyph, for a sign and its figure make one word. White
    on white is a choice (no text is white unless somebody made it so) and all
    of it goes; in any other colour only signs and figures go, WORDS stay: a
    heading bar whose headings were left as dark as the bar still says what
    its columns hold, and a word changes no value.

When two text objects could have drawn the glyph and one of them shows, the
glyph shows. Everything uncertain counts as shown: a lost value is worse than a
hidden one that stays. Not judged at all: a turned page, a page whose glyphs do
not stand where PDFium says they do, a page with more objects than MAX_OBJECTS,
pictures as covers (a scan painted over its own text layer is a page whose text
IS the content).
"""
from __future__ import annotations

import ctypes

from pdfium_lock import PDFIUM_LOCK

#: a glyph with less than this share of its box inside its clip is not shown
SHOWN_MIN = 0.1
#: a rectangle hides a glyph when it holds at least this share of its box
COVER_MIN = 0.9
#: how far (points) a glyph's origin may stand off its object's baseline
BASELINE_TOL = 0.06
#: ... and two baselines this close cannot be told apart (both are asked)
SAME_LINE = 0.005
#: the share of a page's glyphs that must be found among PDFium's objects
MATCH_MIN = 0.9
#: glyphs with no space drawn between them and a gap of at most this share of
#: the text size are one word (a word's letters can be set this far apart)
WORD_GAP = 0.5
#: more objects than this and the page is not judged (time)
MAX_OBJECTS = 30000
#: an outline of more pieces than this is not looked at as a cover or a clip
MAX_PIECES = 200
#: a cover that is not a box is at least this large (points), so the outlines
#: of drawn letters and icons are not tried
SHAPE_MIN = (20.0, 8.0)
#: two colours this close in red, green and blue (of 255) are one colour
SAME_COLOUR = 6
WHITE = (255, 255, 255)
#: a glyph's ground is any shape that holds more than this share of its box; a
#: shape over less (a rule under the text) says nothing about its colour
GROUND_MIN = 0.1
#: an outline drawn thinner than this (points) paints no ground
THIN_LINE = 2.0
#: PDF forms inside forms, at most this deep
MAX_DEPTH = 8

#: why a glyph in the colour of its ground does not show
BLENDS = "in the colour of its background"

_FAR = 1e9
_ALL = (-_FAR, -_FAR, _FAR, _FAR)


def _mul(m, n):
    """The matrix that applies `m` first, then `n` (PDF row vectors)."""
    a, b, c, d, e, f = m
    A, B, C, D, E, F = n
    return (a * A + b * C, a * B + b * D, c * A + d * C, c * B + d * D,
            e * A + f * C + E, e * B + f * D + F)


def _at(m, x, y):
    return m[0] * x + m[2] * y + m[4], m[1] * x + m[3] * y + m[5]


def _box_at(m, box):
    pts = [_at(m, x, y) for x in (box[0], box[2]) for y in (box[1], box[3])]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


def _meet(a, b):
    return max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])


def _share(box, area) -> float:
    """How much of `box` lies inside `area` (0 to 1)."""
    size = (box[2] - box[0]) * (box[3] - box[1])
    if size <= 0:
        return 1.0
    m = _meet(box, area)
    return max(0.0, m[2] - m[0]) * max(0.0, m[3] - m[1]) / size


def _is_box(pts, tol=0.05) -> bool:
    """These path points draw one upright rectangle."""
    if len(pts) == 5 and abs(pts[0][0] - pts[4][0]) <= tol and abs(pts[0][1] - pts[4][1]) <= tol:
        pts = pts[:4]
    if len(pts) != 4:
        return False
    sides = list(zip(pts, pts[1:] + pts[:1]))
    flat = [abs(p[1] - q[1]) <= tol for p, q in sides]
    tall = [abs(p[0] - q[0]) <= tol for p, q in sides]
    return all(f or t for f, t in zip(flat, tall)) and flat[0] != flat[1]


def _inside(shape, x, y) -> bool:
    """(x, y) lies in the closed shape (its points in drawing order)."""
    hit = False
    for (ax, ay), (bx, by) in zip(shape, shape[1:] + shape[:1]):
        if (ay > y) != (by > y) and x < (bx - ax) * (y - ay) / (by - ay) + ax:
            hit = not hit
    return hit


def _spots(box) -> list:
    """The corners of a glyph's box, a tenth in, and its middle."""
    w, h = (box[2] - box[0]) / 10, (box[3] - box[1]) / 10
    return [(x, y) for x in (box[0] + w, box[2] - w) for y in (box[1] + h, box[3] - h)] + [
        ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)]


def _scale(m) -> float:
    return abs(m[0] * m[3] - m[1] * m[2]) ** 0.5


def _same_colour(a, b) -> bool:
    return all(abs(p - q) <= SAME_COLOUR for p, q in zip(a, b))


class _Page:
    """The page's text objects and covers, in painting order, in PDF points."""

    def __init__(self, raw, page):
        self.R = raw
        self.texts, self.covers, self.order = [], [], 0
        self.grounds = []                   # (order, box, outlines, colour or None = not known)
        self._walk(raw.FPDFPage_CountObjects(page),
                   lambda i: raw.FPDFPage_GetObject(page, i), (1, 0, 0, 1, 0, 0),
                   {"box": _ALL, "shapes": [], "exact": True}, 0)

    def _matrix(self, obj):
        m = self.R.FS_MATRIX()
        if not self.R.FPDFPageObj_GetMatrix(obj, m):
            return None
        return m.a, m.b, m.c, m.d, m.e, m.f

    def _points(self, count, get):
        """The points of ONE closed outline (a curve as short straight
        pieces), or None: several outlines in one path can leave holes."""
        R, pts, curve = self.R, [], []
        if not 3 <= count <= MAX_PIECES:
            return None
        x, y = ctypes.c_float(), ctypes.c_float()
        for i in range(count):
            seg = get(i)
            kind = R.FPDFPathSegment_GetType(seg)
            if i and kind == R.FPDF_SEGMENT_MOVETO:
                return None
            R.FPDFPathSegment_GetPoint(seg, x, y)
            p = (x.value, y.value)
            if kind != R.FPDF_SEGMENT_BEZIERTO:
                pts.append(p)
                continue
            curve.append(p)
            if len(curve) == 3:
                a, (b, c, d) = pts[-1], curve
                for k in range(1, 9):
                    t = k / 8
                    u = 1 - t
                    f = (u ** 3, 3 * u * u * t, 3 * u * t * t, t ** 3)
                    pts.append(tuple(f[0] * a[j] + f[1] * b[j] + f[2] * c[j] + f[3] * d[j]
                                     for j in (0, 1)))
                curve = []
        return pts

    def _clip(self, obj, ctm, outer):
        """The clip on an object: {"box": what its boxes leave, "shapes": its
        other outlines, "exact": every one of them is known}."""
        R = self.R
        cp = R.FPDFPageObj_GetClipPath(obj)
        out = dict(outer, shapes=list(outer["shapes"]))
        for i in range(max(0, R.FPDFClipPath_CountPaths(cp) if cp else 0)):
            pts = self._points(R.FPDFClipPath_CountPathSegments(cp, i),
                               lambda k, i=i: R.FPDFClipPath_GetPathSegment(cp, i, k))
            if pts is None:
                out["exact"] = False
                continue
            pts = [_at(ctm, *p) for p in pts]
            if _is_box(pts):
                xs, ys = [p[0] for p in pts], [p[1] for p in pts]
                out["box"] = _meet(out["box"], (min(xs), min(ys), max(xs), max(ys)))
            else:
                out["shapes"].append(pts)
        return out

    def _walk(self, count, get, ctm, outer, depth):
        R = self.R
        for i in range(count):
            self.order += 1
            if self.order > MAX_OBJECTS:
                raise ValueError("too many objects")
            obj = get(i)
            kind = R.FPDFPageObj_GetType(obj)
            if kind == R.FPDF_PAGEOBJ_FORM:
                m = self._matrix(obj)
                if m is None or depth >= MAX_DEPTH:
                    raise ValueError("a form that cannot be placed")
                self._walk(R.FPDFFormObj_CountObjects(obj),
                           lambda k, o=obj: R.FPDFFormObj_GetObject(o, k),
                           _mul(m, ctm), self._clip(obj, ctm, outer), depth + 1)
            elif kind == R.FPDF_PAGEOBJ_TEXT:
                self._text(obj, ctm, outer)
            elif kind == R.FPDF_PAGEOBJ_PATH:
                before = len(self.covers)
                self._cover(obj, ctm, outer)
                self._ground(obj, ctm, outer, self.covers[before:])
            else:                           # a picture, a shading: any colour
                self._ground(obj, ctm, outer, [])

    def _colour(self, obj):
        rgba = [ctypes.c_uint() for _ in range(4)]
        if self.R.FPDFPageObj_HasTransparency(obj) or not self.R.FPDFPageObj_GetFillColor(obj, *rgba) \
                 or rgba[3].value != 255:
            return None
        return tuple(v.value for v in rgba[:3])

    def _ground(self, obj, ctm, outer, cover):
        """What the object paints where: its colour when it is one known shape
        in one opaque colour, else its place with no colour known."""
        R = self.R
        if cover:
            fill, stroke = ctypes.c_int(), ctypes.c_int()
            R.FPDFPath_GetDrawMode(obj, fill, stroke)
            _order, box, shapes = cover[0]
            self.grounds.append((self.order, box, shapes, None if stroke.value else self._colour(obj)))
            return
        sides = [ctypes.c_float() for _ in range(4)]
        if not R.FPDFPageObj_GetBounds(obj, *sides):
            sides = [ctypes.c_float(v) for v in _ALL]
        elif R.FPDFPageObj_GetType(obj) == R.FPDF_PAGEOBJ_PATH:
            fill, stroke, width = ctypes.c_int(), ctypes.c_int(), ctypes.c_float()
            m = self._matrix(obj)
            if m is not None and R.FPDFPath_GetDrawMode(obj, fill, stroke) \
                     and fill.value == R.FPDF_FILLMODE_NONE \
                     and (not stroke.value or (R.FPDFPageObj_GetStrokeWidth(obj, width)
                                              and width.value * _scale(_mul(m, ctm)) < THIN_LINE)):
                return
        self.grounds.append((self.order, _meet(_box_at(ctm, [v.value for v in sides]), outer["box"]),
                             [], None))

    def _text(self, obj, ctm, outer):
        R = self.R
        m = self._matrix(obj)
        sides = [ctypes.c_float() for _ in range(4)]
        if m is None or not R.FPDFPageObj_GetBounds(obj, *sides):
            return
        m = _mul(m, ctm)
        size = (m[0] ** 2 + m[1] ** 2) ** 0.5
        if size <= 0:
            return
        plain = R.FPDFTextObj_GetTextRenderMode(obj) == R.FPDF_TEXTRENDERMODE_FILL
        self.texts.append({"order": self.order, "at": (m[4], m[5]),
                           "ink": self._colour(obj) if plain else None,
                           "along": (m[0] / size, m[1] / size),
                           "box": _box_at(ctm, [s.value for s in sides]),
                           "clip": self._clip(obj, ctm, outer)})

    def _cover(self, obj, ctm, outer):
        R = self.R
        n = R.FPDFPath_CountSegments(obj)
        if not 3 <= n <= MAX_PIECES or not outer["exact"] or R.FPDFPageObj_HasTransparency(obj):
            return
        fill, stroke = ctypes.c_int(), ctypes.c_int()
        if not R.FPDFPath_GetDrawMode(obj, fill, stroke) or fill.value == R.FPDF_FILLMODE_NONE:
            return
        rgba = [ctypes.c_uint() for _ in range(4)]
        if not R.FPDFPageObj_GetFillColor(obj, *rgba) or rgba[3].value != 255:
            return
        m = self._matrix(obj)
        pts = self._points(n, lambda k: R.FPDFPath_GetPathSegment(obj, k))
        if m is None or pts is None:
            return
        m = _mul(m, ctm)
        pts = [_at(m, *p) for p in pts]
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        whole = _is_box(pts)
        if not whole and (max(xs) - min(xs) < SHAPE_MIN[0] or max(ys) - min(ys) < SHAPE_MIN[1]):
            return
        clip = self._clip(obj, ctm, outer)
        box = _meet((min(xs), min(ys), max(xs), max(ys)), clip["box"])
        if clip["exact"] and box[2] - box[0] > 1 and box[3] - box[1] > 1:
            self.covers.append((self.order, box, clip["shapes"] + ([] if whole else [pts])))

    def hides(self, text, box) -> str:
        """Why this text object's glyph at `box` does not show ("" = it does)."""
        clip = text["clip"]
        if _share(box, clip["box"]) < SHOWN_MIN or any(
                not any(_inside(sh, *p) for p in _spots(box)) for sh in clip["shapes"]):
            return "outside the part of the page that is shown"
        for order, cover, shapes in self.covers:
            if order > text["order"] and _share(box, cover) >= COVER_MIN and all(
                    _inside(sh, *p) for sh in shapes for p in _spots(box)):
                return "painted over"
        return ""


    def blends(self, text, box) -> bool:
        """This text object's glyph at `box` has the colour of its ground."""
        ink = text["ink"]
        if ink is None:
            return False
        if "under" not in text:             # what could be under any glyph of it, last painted first
            t = text["box"]
            text["under"] = [g for g in reversed(self.grounds) if g[0] < text["order"]
                             and g[1][0] < t[2] and g[1][2] > t[0] and g[1][1] < t[3] and g[1][3] > t[1]]
            text["plain"] = not _same_colour(ink, WHITE) and not any(
                g[3] and _same_colour(ink, g[3]) for g in text["under"])
        if text["plain"]:
            return False
        for _order, area, shapes, colour in text["under"]:
            held = _share(box, area)
            if held <= GROUND_MIN:
                continue
            if colour is None or held < COVER_MIN or not all(
                    _inside(sh, *p) for sh in shapes for p in _spots(box)):
                return False                # a ground that is not known: the glyph shows
            return _same_colour(ink, colour)
        return _same_colour(ink, WHITE)


def hidden_chars(page) -> dict:
    """{index in `page.chars`: why} for the glyphs of a pdfplumber page that it
    does not show. Never fatal: a page that cannot be judged hides nothing."""
    chars = list(getattr(page, "chars", None) or [])
    if not chars or int(getattr(page, "rotation", 0) or 0) % 360:
        return {}
    try:
        return _judge(page, chars)
    except Exception as e:                  # evidence only: the text stays
        print(f"[HIDDEN TEXT] page {getattr(page, 'page_number', '?')}: not judged "
              f"({type(e).__name__})", flush=True)
        return {}


def _judge(page, chars) -> dict:
    import pypdfium2
    import pypdfium2.raw as raw
    src = page.pdf
    with PDFIUM_LOCK:                       # PDFium is not thread-safe
        if getattr(src, "path", None):
            doc = pypdfium2.PdfDocument(str(src.path), password=getattr(src, "password", None))
        else:
            src.stream.seek(0)
            doc = pypdfium2.PdfDocument(src.stream.read(), password=getattr(src, "password", None))
        try:
            pg = doc[page.page_number - 1]
            objects = _Page(raw, pg.raw)
        finally:
            doc.close()
    # pdfminer's origin is the corner of the media box, PDFium's the PDF's own
    ox, oy = (float(v) for v in page.mediabox[:2])
    rows = {}
    for t in objects.texts:                 # by baseline for upright text, else one heap
        key = round(t["at"][1]) if abs(t["along"][1]) < 1e-4 else None
        rows.setdefault(key, []).append(t)
    out, blank, seen, found = {}, {}, 0, 0
    for i, c in enumerate(chars):
        m = c.get("matrix")
        if not m or not str(c.get("text", "")).strip():
            continue
        seen += 1
        x, y = float(m[4]) + ox, float(m[5]) + oy
        height = float(c["bottom"]) - float(c["top"])
        mine = []
        for t in rows.get(round(y), []) + rows.get(round(y) - 1, []) \
                + rows.get(round(y) + 1, []) + rows.get(None, []):
            dx, dy = x - t["at"][0], y - t["at"][1]
            ux, uy = t["along"]
            off = abs(dx * uy - dy * ux)
            if off > BASELINE_TOL:
                continue
            b = t["box"]
            if not (b[0] - 0.5 * height <= x <= b[2] + 0.5 * height
                    and b[1] - height <= y <= b[3] + height):
                continue
            mine.append((off, t))
        if not mine:
            continue
        found += 1
        # two versions of a line can lie a few hundredths of a point apart: the
        # glyph is of the text whose baseline it stands on most exactly
        best = min(off for off, _t in mine)
        mine = [t for off, t in mine if off <= best + SAME_LINE]
        x0, x1 = float(c["x0"]) + ox, float(c["x1"]) + ox
        whys = []
        for t in mine:
            b = t["box"]                    # the glyph's own width, the text's ink height
            glyph = (x0, b[1], x1, b[3]) if abs(t["along"][1]) < 1e-4 else b
            whys.append(objects.hides(t, glyph))
        if all(whys):
            out[i] = whys[0]
            continue
        # the colour is that of the text whose ink stands where the glyph does:
        # a sign set on its own beside an amount is not the amount's text
        at = (x0 + x1) / 2
        own = [t for t in mine if t["box"][0] <= at <= t["box"][2]]
        if own and all(objects.blends(t, (x0, t["box"][1], x1, t["box"][3])) for t in own):
            blank[i] = all(_same_colour(t["ink"], WHITE) for t in own)
    if not seen or found < MATCH_MIN * seen:
        return {}
    out = _by_word(chars, out) if out else {}
    runs = []
    for i in sorted(blank):
        if runs and not "".join(str(c.get("text", "")) for c in chars[runs[-1][-1] + 1:i]).strip():
            runs[-1].append(i)
        else:
            runs.append([i])
    for run in runs:
        words = any(str(chars[i]["text"]).isalpha() and not blank[i] for i in run)
        out.update({i: BLENDS for i in run if i not in out and (blank[i] or not words)})
    return out


def _by_word(chars, hidden) -> dict:
    """A word shows or is hidden as a whole, by the larger part of its glyphs:
    a heading whose first letter is cut off at a box edge still reads as that
    heading, and the one digit that sticks out from under a box is no value. A
    space goes with the glyph drawn before it (a hidden space left behind
    would cut the word printed over it)."""
    words, cur = [], []
    for i, c in enumerate(chars):
        if not str(c.get("text", "")).strip():
            if cur:
                words.append(cur)
            cur = []
            continue
        if cur:
            p = chars[cur[-1]]
            size = float(c.get("size") or 0) or float(c["bottom"]) - float(c["top"])
            m, n = p.get("matrix") or (0,) * 6, c.get("matrix") or (0,) * 6
            off = (float(n[4]) - float(m[4])) * float(m[1]) - (float(n[5]) - float(m[5])) * float(m[0])
            scale = (float(m[0]) ** 2 + float(m[1]) ** 2) ** 0.5 or 1.0
            gap = float(c["x0"]) - float(p["x1"])
            upright = abs(float(m[1])) < 1e-4
            if abs(off / scale) > BASELINE_TOL or (upright and not -0.3 * size <= gap <= WORD_GAP * size):
                words.append(cur)
                cur = []
        cur.append(i)
    if cur:
        words.append(cur)
    out = {}
    for w in words:
        gone = [i for i in w if i in hidden]
        if 2 * len(gone) > len(w):
            out.update({i: hidden[gone[0]] for i in w})
    for i, c in enumerate(chars):
        if i and i - 1 in out and not str(c.get("text", "")).strip():
            out[i] = out[i - 1]
    return out
