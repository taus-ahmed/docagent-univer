"""Perception (Run T1, Stage 2): a page as words with boxes, read by code.

One contract, the same for every reader, and NO model:

    word  {id, text, x0, x1, top, bottom, baseline, size, font, bold, italic,
           color, rotation, page, origin}
    line  {id, page, word_ids, text, x0, x1, top, bottom, baseline, size}

``origin`` is ``text`` (the PDF's text layer), ``widget`` (a fillable form's
value or checkbox state, 2e) or ``ocr``. Rotation is in degrees, counter-
clockwise, from the character matrix. Colour is the fill colour as printed
(grey, RGB or CMYK components).

Per page the layer also says how far its text layer can be trusted
(`quality`, 2a) and which words it took out as background and why
(`removed`, 2d). The extraction path's own reader (`text_layer.read_page`)
is NOT changed by this module: its text is part of every prompt and every
cached answer. This is the reading the structure engine (Stage 3) and the
Organized export use, and that the job stores per document (2f) so an export
can be rebuilt without the uploaded file.
"""
from __future__ import annotations

import base64
import contextlib
import json
import math
import re
try:                                    # RUN T6 D: a dingbat's code is the mark it prints
    import glyphs as _glyphs
    _glyphs.install()
except ImportError:                     # engine imported without its folder on the path
    pass
import statistics
import zlib
from typing import Optional

from pdfium_lock import PDFIUM_LOCK

#: RUN T9 (3.4): marks that only ever separate printed pairs; a word is cut
#: before and after one (`<number>·` is the number, then the mark)
PAIR_MARKS = set("·|•¦‖∙")


def _split_at_marks(pieces) -> list:
    out = []
    for piece in pieces:
        cur = []
        texts = [str(c.get("text")) for c in piece]
        for k, c in enumerate(piece):
            # a RUN of marks is a mask (`••••4242`), never a separator
            lone = (texts[k] in PAIR_MARKS
                    and (k == 0 or texts[k - 1] not in PAIR_MARKS)
                    and (k == len(texts) - 1 or texts[k + 1] not in PAIR_MARKS))
            if lone and len(piece) > 1:
                if cur:
                    out.append(cur)
                out.append([c])
                cur = []
            else:
                cur.append(c)
        if cur:
            out.append(cur)
    return out


PERCEPTION_VERSION = 43  # 43: a picture's last line on its border is the picture's (picture_text._edge_in, Run T21 P4); 42: a picture on a page of text is a page of its own (picture_text, Run T21 P4); 41: a form's push buttons are no tick boxes (Run T21 P2); 40: a word is of the line whose words it stands beside; a superscript stands beside the large word it belongs to; signs and words in the colour of their own ground are not read (hidden_text, Run T21 P1); 39:a font's short names for bold are read (Run T21 P1); 38 (36, 37 were interim): a block printed at a small tilt is read straight (tilted_text); text the page holds but does not show is taken out before words are made (Run T21 P1, hidden_text); 34: bold read from the ink where no font name says it (Run T16); 33: a late coloured glyph in the style of coloured text painted among the page text is the page's own (Run T14 M1); 32: a dark not-drawn candidate is confirmed at 300 dpi before removal (Run T14 M1); 31: coloured text is markup only when painted after all the page's own text, or on an OCR overlay (Run T14 P1); 30: white text on a mostly-paper box with no dark ink is not drawn (Run T13 W3); 29: strokes drawn on a chart are not table rules (Run T13 W2); 28: no touching join across bands where same-size text layers overlap; 27: a header image banner with a title over it is still read for its logo; 26: stroke colours read safely; 25: (cache rebuild) drawn strokes kept; 24: touching same-size glyphs joined across baseline bands; widget text at its appearance size; a side zone behind a drawn vertical line; drawn strokes kept (Run T12 F4b/A6/A9); 23: not-drawn off on a page whose ordinary words also show no ink; 22: not-drawn judged only for 1-2 character tokens and white text; 21: not-drawn box padded by a quarter size (underscore lines); 20: not-drawn only on blank paper, never under a fill (Run T11 R1); 19: the not-drawn check maps word boxes through the CROP box (Run T11 R1); 18: a text word with no ink under it on the rendered page is removed, "not drawn" (Run T11 R1); 17: OCR display words side by side are one run (Run T10 5.7); 16: page-1 header graphic read by OCR (when ocr=True); 15: a run of marks (a mask) is never split; 14: large pale-grey text over content is a watermark; 13: a word is cut at a pair mark (Run T9);  # 12 (8-11 were interim): word gaps from 0.12 of the size; invisible (white) text never glued to printed text (Run T8)
# 7: OCR also reads a page as one block (psm 6), more confident reading kept; scan lines and cells (Run T7)
# 6: drawn boxes (filled cells, ruled cells) per page - page_model (Run T7)
# 5: dingbat mark codes read as marks; colour scans also read in grayscale (Run T6 D)
# 4: words after an unmappable glyph tagged `lost_glyph` (Run T6 C)
# 3: a new colour run after a small letter is a word (Run T6)
# 2: gap splits, touching joins, unglue, markup, overlay (Run T2)

# ── 2b normalisation ─────────────────────────────────────────────────────────

_DASHES = dict.fromkeys(map(ord, "\u2010\u2011\u2012\u2013\u2014\u2015\u2212\ufe58\ufe63\uff0d"), "-")
_SPACES = dict.fromkeys(map(ord, "\u00a0\u2007\u202f\u2009\u200a\u2002\u2003\u2004\u2005\u2006\u3000"), " ")
_ZERO = dict.fromkeys(map(ord, "\u200b\u200c\u200d\u2060\ufeff\u00ad"), None)
_LIGS = {"\ufb00": "ff", "\ufb01": "fi", "\ufb02": "fl", "\ufb03": "ffi",
         "\ufb04": "ffl", "\ufb05": "st", "\ufb06": "st"}


def normalise(s) -> str:
    """The printed characters in one notation: every dash variant a hyphen,
    every fixed-width or non-breaking space a space, ligatures spelled out,
    zero-width characters and soft hyphens gone. Letters, digits and their
    order are never changed."""
    t = str(s or "")
    for k, v in _LIGS.items():
        t = t.replace(k, v)
    return t.translate(_DASHES).translate(_SPACES).translate(_ZERO)


def loose_key(s) -> str:
    """`s` with whitespace AND punctuation removed, case folded: the key two
    renderings of one printed run share ("WIREOUT" / "WIRE OUT" /
    "WIRE-OUT")."""
    return "".join(ch for ch in normalise(s).casefold() if ch.isalnum())


def loose_find(needle, hay, min_chars: int = 4) -> Optional[str]:
    """The run of `hay` that spells `needle` once whitespace and punctuation
    are ignored, starting and ending at token boundaries; None when there is
    none or the needle is shorter than `min_chars` alphanumerics (a short
    fragment must not hit by chance)."""
    key = loose_key(needle)
    if len(key) < min_chars:
        return None
    h = normalise(hay)
    pat = (r"(?<![0-9A-Za-z])" + r"[\W_]*".join(re.escape(ch) for ch in key)
           + r"(?![0-9A-Za-z])")
    m = re.search(pat, h, re.I)
    return m.group(0) if m else None


_SIGNED = re.compile(r"^\(?[$€£¥₹]?\d[\d,.\s]*\)?-$")


def trailing_minus(tok) -> bool:
    """`26.08-`: a figure printed with its sign AFTER it (a negative)."""
    return bool(_SIGNED.match(normalise(tok).strip()))


# ── words ────────────────────────────────────────────────────────────────────

def _rotation(matrix) -> float:
    m = matrix or (1, 0, 0, 1, 0, 0)
    try:
        return round(math.degrees(math.atan2(float(m[1]), float(m[0]))) % 360, 1)
    except (TypeError, ValueError, IndexError):
        return 0.0


def orthogonal(rot: float, tol: float = 3.0) -> bool:
    r = float(rot or 0) % 90
    return r <= tol or r >= 90 - tol


def _color(c):
    v = c.get("non_stroking_color")
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return [round(float(v), 3)]
    try:
        return [round(float(x), 3) for x in v]
    except (TypeError, ValueError):
        return None


def _sig_names(w, body) -> list:
    """The look-only watermark signal of one word (see `background`)."""
    return ["large_grey"] if (w.get("size") or 0) >= 2.5 * body and _pale_grey(
        w.get("color")) else []


def _pale_grey(color) -> bool:
    """RUN T9 (4.1): a light grey - channels within 0.08 of each other,
    between 55% and 97% light (a watermark's ink, not black, not white)."""
    rgb = _rgb(color) if color is not None else None
    if not rgb:
        return False
    return max(rgb) - min(rgb) <= 0.08 and 0.55 <= min(rgb) and max(rgb) < 0.97


def light(color, threshold: float = 0.8) -> bool:
    """A very pale fill: grey/RGB every channel >= threshold, CMYK every ink
    <= 1 - threshold. Unknown: not light."""
    if not color:
        return False
    if len(color) == 4:
        return all(v <= 1 - threshold for v in color)
    return all(v >= threshold for v in color)


#: RUN T21 (P1): the short names type foundries give their bold cuts
#: (`...Std-Bd`, `-BdOu`, `-Blk`, `-BlkCn`, `-Hv`, `-Demi`), written as the
#: font's style part, after its hyphen
_SHORT_BOLD = re.compile(r"-(?:[A-Z][a-z]*)?(?:Bd|Blk|Hvy?|Demi|Dm)(?=[A-Z]|$)")


def _font_flags(font: str):
    name = str(font or "").split("+")[-1]
    f = name.casefold()
    return ("bold" in f or "black" in f or "heavy" in f or bool(_SHORT_BOLD.search(name)),
            "italic" in f or "oblique" in f)


def _word_from_chars(chars, page_no, origin="text"):
    text = "".join(str(c.get("text", "")) for c in chars)
    sizes = [float(c.get("size") or 0) for c in chars]
    font = max((str(c.get("fontname") or "") for c in chars), key=lambda f: sum(
        1 for c in chars if str(c.get("fontname") or "") == f), default="")
    bold, italic = _font_flags(font)
    cols = [tuple(_color(c) or ()) for c in chars]
    color = list(max(set(cols), key=cols.count)) if cols else None
    return {"text": text,
            "x0": round(min(float(c["x0"]) for c in chars), 2),
            "x1": round(max(float(c["x1"]) for c in chars), 2),
            "top": round(min(float(c["top"]) for c in chars), 2),
            "bottom": round(max(float(c["bottom"]) for c in chars), 2),
            "baseline": round(statistics.median(float(c["bottom"]) for c in chars), 2),
            "size": round(statistics.median(sizes), 2) if sizes else 0.0,
            "font": font, "bold": bold, "italic": italic,
            "color": color or None,
            "rotation": _rotation(chars[0].get("matrix")),
            "page": page_no, "origin": origin,
            # its place is not where its ink is (tilted_text)
            **({"turned": True} if chars[0].get("turned") else {})}


def _upright(rot) -> bool:
    r = float(rot or 0) % 360
    return r <= 3 or r >= 357


def _rotated_runs(chars):
    """Characters NOT printed upright (diagonal, or a quarter turn), grouped
    into runs of one direction and split into words at spaces. Horizontal
    grouping cannot read them: it shreds a sideways heading into letters."""
    runs, cur, key = [], [], None
    for c in chars:
        rot = _rotation(c.get("matrix"))
        k = None if _upright(rot) else round(rot)
        if k is not None and k == key:
            cur.append(c)
            continue
        if cur:
            runs.append(cur)
        cur, key = ([c], k) if k is not None else ([], None)
    if cur:
        runs.append(cur)
    words = []
    for r in runs:
        w = []
        for c in r:
            if str(c.get("text", "")).strip():
                w.append(c)
            elif w:
                words.append(w)
                w = []
        if w:
            words.append(w)
    return words


def page_words(page, page_no: int) -> list:
    """Every word on a pdfplumber page with its box, font, size, colour and
    rotation. Upright text is grouped by pdfplumber (size-aware, so texts at
    different sizes never merge into one word, I10); text at a NON-
    orthogonal angle is grouped by run, since horizontal grouping cannot
    read it."""
    # text drawn twice at one position (a simulated bold) is ONE word, not
    # "99999 99999"
    try:
        page = page.dedupe_chars(tolerance=1)
    except Exception:
        pass
    chars = list(getattr(page, "chars", None) or [])
    diag = _rotated_runs(chars)
    diag_ids = {id(c) for r in diag for c in r}
    out = []
    upright_page = page.filter(lambda o: id(o) not in diag_ids) if diag_ids else page
    try:
        ws = upright_page.extract_words(extra_attrs=["size", "fontname"],
                                        return_chars=True, keep_blank_chars=False)
    except TypeError:
        ws = upright_page.extract_words(return_chars=True)
    for w in ws:
        ch = [c for c in (w.get("chars") or []) if str(c.get("text", "")).strip()
              and str(c.get("text")) != "�"]
        if not ch:
            continue                      # an unmapped glyph: nothing printed
        pieces = _split_at_marks(_split_at_gaps(ch))
        for k, piece in enumerate(pieces):
            word = _word_from_chars(piece, page_no)
            if k and _two_runs(pieces[k - 1][-1], piece[0],
                               float(piece[0]["x0"]) - float(pieces[k - 1][-1]["x1"]), 0.0):
                word["_new_run"] = True       # never joined back by join_touching
            if k and (str(piece[0].get("text")) in PAIR_MARKS
                      or str(pieces[k - 1][-1].get("text")) in PAIR_MARKS):
                word["_new_run"] = True       # RUN T9: a pair mark stays its own word
            if len(piece) == len(ch) and "�" not in str(w.get("text") or ""):
                word["text"] = w.get("text") or word["text"]
            out.extend(_unglue(word))
    out = join_touching(out)
    for w in out:
        w.pop("_new_run", None)
    for r in diag:
        out.append(_word_from_chars(r, page_no))
    _mark_markup(chars, out)
    _tag_lost_glyphs(chars, out)
    return out


def _tag_lost_glyphs(chars, words) -> None:
    """RUN T6 C: a glyph the text layer cannot map (U+FFFD) printed directly
    before a word, on its line, means the word as read may have lost a
    character (`$712` read as `12`). The word is tagged `lost_glyph` so the
    layout flags its cell instead of passing the shorter value silently."""
    lost = [c for c in chars if str(c.get("text")) == "�"]
    for g in lost:
        gx1, gt, gb = float(g["x1"]), float(g["top"]), float(g["bottom"])
        size = float(g.get("size") or 10.0)
        best = None
        for w in words:
            if w.get("rotation") and abs(float(w["rotation"])) > 1:
                continue
            ov = min(gb, w["bottom"]) - max(gt, w["top"])
            gap = w["x0"] - gx1
            if ov > 0 and -0.5 <= gap <= 0.6 * size and (best is None or gap < best[0]):
                best = (gap, w)
        if best is not None:
            best[1]["lost_glyph"] = True


def _split_at_gaps(chars, ratio: float = 0.12) -> list:
    """A word cut where the PRINTED gap between two of its characters is a
    space though the text layer drew no space character: `ABC` + `DEF`
    printed 2.3 pt apart at 8 pt came back as `ABCDEF`. A space is at least
    0.15 of the text size and 1 pt, and at least three times the word's
    OTHER gaps - so letter-spaced text, whose every gap is wide, and
    ordinary kerning (a few hundredths of the size) never cut a word."""
    gaps = [float(b["x0"]) - float(a["x1"]) for a, b in zip(chars, chars[1:])]
    out, cur = [], [chars[0]]
    for i, (a, b) in enumerate(zip(chars, chars[1:])):
        size = float(a.get("size") or b.get("size") or 0) or 10.0
        others = sorted(max(0.0, g) for k, g in enumerate(gaps) if k != i)
        usual = others[len(others) // 2] if others else 0.0
        g = gaps[i]
        # RUN T8: a figure keeps its unit - never a cut before `%` or after a
        # currency sign (digit groups printed apart, `0000 9999`, ARE cut:
        # the page prints them as separate groups)
        ta_, tb_ = str(a.get('text', ''))[-1:], str(b.get('text', ''))[:1]
        figure = bool(ta_ and tb_) and ((ta_.isdigit() and tb_ == '%')
                                        or (ta_ in '$€£¥₹' and tb_.isdigit()))
        if (g >= max(ratio * size, 1.0) and g >= 3 * usual and not figure) or _two_runs(a, b, g, usual):
            out.append(cur)
            cur = []
        cur.append(b)
    out.append(cur)
    return out


def _two_runs(a, b, gap, usual) -> bool:
    """RUN T6 (R9): two words the text layer drew as one because no space
    character was printed between them, though the page shows a space: the
    second starts a new run - a capital after a small letter, in another
    fill colour - and stands apart (a gap wider than the word's own). A
    word whose letters change colour without a capital and a gap is kept
    whole."""
    ta, tb = str(a.get("text") or ""), str(b.get("text") or "")
    # RUN T8: text drawn in white (invisible on paper) beside printed text
    # is another run whatever the gap - a hidden tag is never glued to the
    # label it sits on (`Tag` + `Assets` read as one word)
    if _invisible(a) != _invisible(b):
        return True
    return (ta[-1:].islower() and tb[:1].isupper() and gap > max(usual, 0.0) + 0.05
            and _color(a) != _color(b))


def _invisible(ch) -> bool:
    """A glyph filled white (every channel >= 0.97): not seen on paper."""
    c = _color(ch)
    try:
        vals = [float(x) for x in (c if isinstance(c, (list, tuple)) else [c])]
    except (TypeError, ValueError):
        return False
    if len(vals) == 4:                         # CMYK: white is no ink at all
        return all(v <= 0.03 for v in vals)
    return bool(vals) and all(v >= 0.97 for v in vals)


_GLUED = re.compile(r"^([A-Za-z][a-z]+\.?)(\$?\d[\d,]*(?:\.\d{1,2})?)$")


def _unglue(w) -> list:
    """A word the text layer printed with no gap between a word and a figure
    (`Checks$1,783.32`, `of6`): two words, the split placed by character
    share. An identifier (`INV2024`, `ID7`) has no lowercase run and is
    left whole."""
    m = _GLUED.match(w["text"])
    if not m:
        return [w]
    a, b = m.group(1), m.group(2)
    x = w["x0"] + (w["x1"] - w["x0"]) * len(a) / len(w["text"])
    return [dict(w, text=a, x1=round(x - 0.5, 2)), dict(w, text=b, x0=round(x + 0.5, 2))]


def join_touching(words, max_gap: float = 0.6) -> list:
    """Words the text layer split only because their glyphs carry different
    fonts or sizes, printed TOUCHING on one baseline (`o`+`f`, `$`+`4`+`7`
    in an OCR layer, `Gran`+`ville,`): one word. Sizes must agree within
    25%, so texts printed at different scales over one band (I10) are
    never joined."""
    # rough lines by baseline GAP (never by rounding: `$` at 400.41 and `7`
    # at 400.65 must land on one line), each read left to right
    ws = sorted(words, key=lambda w: w["baseline"])
    bands, cur = [], []
    for w in ws:
        if cur and w["baseline"] - cur[-1]["baseline"] > 0.2 * (w.get("size") or 10.0):
            bands.append(cur)
            cur = []
        cur.append(w)
    if cur:
        bands.append(cur)
    ws = [w for b in bands for w in sorted(b, key=lambda w: w["x0"])]
    out = []
    for w in ws:
        p = out[-1] if out else None
        if p is not None and _upright(p.get("rotation", 0)) and _upright(w.get("rotation", 0)):
            size = max(p.get("size") or 0, w.get("size") or 0) or 10.0
            small = min(p.get("size") or size, w.get("size") or size)
            if (-0.5 <= w["x0"] - p["x1"] <= max_gap and small >= 0.75 * size
                    and not w.get("_new_run")
                    and p["text"] not in PAIR_MARKS and w["text"] not in PAIR_MARKS
                    and abs(w["baseline"] - p["baseline"]) <= 0.2 * size
                    and p.get("origin") == w.get("origin")
                    and _invisible({"non_stroking_color": p.get("color")})
                    == _invisible({"non_stroking_color": w.get("color")})):
                out[-1] = dict(p, text=p["text"] + w["text"], x1=max(p["x1"], w["x1"]),
                               top=min(p["top"], w["top"]), bottom=max(p["bottom"], w["bottom"]),
                               bold=p.get("bold") and w.get("bold"),
                               italic=p.get("italic") and w.get("italic"))
                continue
        out.append(w)
    return _join_across_bands(out, max_gap)


def _overprinted(words, pair, size) -> bool:
    """RUN T12: text layers printed over each other (an explainer's
    overlaid sample lines): a word of a similar size (at least 0.75 of the
    pair's) overlaps one of the two pieces by a third of its height and
    width - the two touching pieces are then from different layers, not one
    word with a low glyph."""
    for i in pair:
        a = words[i]
        ah, aw = a["bottom"] - a["top"], a["x1"] - a["x0"]
        for k, o in enumerate(words):
            if k in pair or (o.get("size") or 0) < 0.75 * size:
                continue
            ox = min(a["x1"], o["x1"]) - max(a["x0"], o["x0"])
            oy = min(a["bottom"], o["bottom"]) - max(a["top"], o["top"])
            if ox > aw / 3 and oy > ah / 3:
                return True
    return False


def _join_across_bands(words, max_gap) -> list:
    """RUN T12 (F4b): the same touching rule for a pair the band pass could
    not see as neighbours - a large glyph drawn a little low in a substitute
    font (`202` + `6` of a 19 pt `2026`) lands in another baseline band
    when small words sit between the two baselines. Sizes within 25%,
    baselines within a fifth of the size, touching (-0.5 .. max_gap)."""
    import bisect
    order = sorted(range(len(words)), key=lambda i: words[i]["x1"])
    ends = [words[i]["x1"] for i in order]
    gone, out = set(), list(words)
    for j in sorted(range(len(words)), key=lambda i: words[i]["x0"]):
        if j in gone:
            continue
        w = out[j]
        if not _upright(w.get("rotation", 0)) or w.get("_new_run") or w["text"] in PAIR_MARKS:
            continue
        lo = bisect.bisect_left(ends, w["x0"] - max_gap)
        hi = bisect.bisect_right(ends, w["x0"] + 0.5)
        for k in order[lo:hi]:
            if k == j or k in gone:
                continue
            p = out[k]
            size = max(p.get("size") or 0, w.get("size") or 0) or 10.0
            small = min(p.get("size") or size, w.get("size") or size)
            if (_upright(p.get("rotation", 0)) and small >= 0.75 * size
                    and p["text"] not in PAIR_MARKS and p["x0"] < w["x0"]
                    and abs(w["baseline"] - p["baseline"]) <= 0.2 * size
                    and p.get("origin") == w.get("origin")
                    and _invisible({"non_stroking_color": p.get("color")})
                    == _invisible({"non_stroking_color": w.get("color")})
                    and not _overprinted(words, (j, k), size)):
                # the word keeps the first piece's line (top, bottom,
                # baseline): the low glyph is the font's, not the line's
                out[k] = dict(p, text=p["text"] + w["text"], x1=max(p["x1"], w["x1"]),
                              bold=p.get("bold") and w.get("bold"),
                              italic=p.get("italic") and w.get("italic"))
                gone.add(j)
                break
    return [w for i, w in enumerate(out) if i not in gone]


def _rgb(color):
    if not color:
        return None
    vals = [float(v) for v in color]
    if len(vals) == 1:
        return (vals[0],) * 3
    if len(vals) == 3:
        return tuple(vals)
    if len(vals) == 4:
        c, m, y, k = vals
        return ((1 - c) * (1 - k), (1 - m) * (1 - k), (1 - y) * (1 - k))
    return None


def saturated(color) -> bool:
    """A strongly coloured fill (red, blue, green): channels at least 0.5
    apart. Grey and black never are."""
    rgb = _rgb(color)
    return bool(rgb) and max(rgb) - min(rgb) >= 0.5


def _mark_markup(chars, words) -> None:
    """`markup` on every word printed mostly in a saturated colour, on a
    page where saturated text is under 40% of the characters: a reviewer's
    annotation over a form (the Organized v1 rule, which the structure
    layout had lost). Whether a markup LINE is left out is decided by the
    plan, never for a line carrying a date or an amount."""
    if not chars:
        return
    sat = sum(1 for c in chars if saturated(_color(c)))
    if sat == 0 or sat >= 0.4 * len(chars):
        return
    # RUN T14 (P1): an annotation is drawn OVER a finished page. On a page
    # with its own text layer that shows as paint order: a coloured word
    # whose glyphs are painted after the page's last uncoloured glyph.
    # Coloured text painted among the page's own text is the page's own (a
    # navy section heading, `CURRENT ASSETS` in blue): kept. On an OCR layer
    # over a scan the order says nothing (the reader writes ink and notes
    # alike), so there the colour alone decides, as before (`markup_ink`,
    # settled in read_document once the page is known to be an overlay)
    ink = [c for c in chars if str(c.get("text", "")).strip()]
    last_plain = max((i for i, c in enumerate(ink) if not saturated(_color(c))), default=-1)

    # RUN T14 (M1 re-check): a coloured heading may simply be the LAST thing
    # the page paints (BS-2024-INTERIM `SHAREHOLDERS' EQUITY`, its section's
    # rows painted earlier). A late glyph in the same font and size as
    # coloured LETTERS painted among the page's own text is that heading style,
    # the page's own; a note added over the page is set in its own style
    # (an italic and a bold face - no page text uses them)
    def style(c):
        return (str(c.get("fontname", "")).split("+")[-1], round(float(c.get("size") or 0), 1))
    # letters only: a red figure among the rows (a negative amount) is not a
    # heading style and says nothing about how the page's own words look
    own = {style(c) for c in ink[:last_plain + 1]
           if saturated(_color(c)) and str(c.get("text", "")).isalpha()}
    late = [((c["x0"] + c["x1"]) / 2, (c["top"] + c["bottom"]) / 2)
            for c in ink[last_plain + 1:] if "x0" in c and "top" in c and style(c) not in own]
    for w in words:
        if w.get("origin", "text") == "text" and saturated(w.get("color")):
            over = any(w["x0"] <= x <= w["x1"] and w["top"] <= y <= w["bottom"]
                       for x, y in late)
            w["markup" if over else "markup_ink"] = True


# ── 2c lines by baseline ─────────────────────────────────────────────────────

SLOPED_LINES = True    # run 82: ON after a full DEV build of the final code and the golden replay


def _sloped_lines(lines, tol) -> list:
    """RUN T21 (7B): ONE printed line whose words step up or down a little
    across the page (each label/figure pair set a point higher than the
    last) is cut by the median chain into two lines whose words INTERLEAVE.
    Two neighbouring lines are one when all of these hold:

      * text-layer words only (OCR guesses where a word stands);
      * their baselines are within two tolerances and their type sizes
        within 15% of each other;
      * their words interleave: each line has a word whose middle lies
        inside the other line's x span;
      * no word of one overlaps a word of the other left to right;
      * every word of both shares one band of height at least a third of
        the type size (the words are level, not stacked).

    CAUSE: a row of three `figure  label` pairs, baselines 331.2 / 330.0 /
    327.6 at 6 pt, came apart into two sheet rows, a label
    on one row and its figure on the other. Lines of two side-by-side panels
    do not interleave and are left alone; two table rows overlap in x."""
    def mid(w):
        return (w["x0"] + w["x1"]) / 2

    def size(ws):
        return statistics.median((w.get("size") or 10.0) for w in ws)

    def one(a, b) -> bool:
        if any(w.get("origin") == "ocr" for w in a + b):
            return False
        if abs(statistics.median(w["baseline"] for w in a)
               - statistics.median(w["baseline"] for w in b)) > 2 * tol:
            return False
        sa, sb = size(a), size(b)
        if max(sa, sb) > 1.15 * min(sa, sb):
            return False
        ax0, ax1 = min(w["x0"] for w in a), max(w["x1"] for w in a)
        bx0, bx1 = min(w["x0"] for w in b), max(w["x1"] for w in b)
        if not (any(ax0 < mid(w) < ax1 for w in b) and any(bx0 < mid(w) < bx1 for w in a)):
            return False
        if any(min(u["x1"], v["x1"]) - max(u["x0"], v["x0"]) > 0.5 for u in a for v in b):
            return False
        band = min(w["bottom"] for w in a + b) - max(w["top"] for w in a + b)
        if band < min(sa, sb) / 3:
            return False
        return not stacked(a, b) and not stacked(b, a)

    def stacked(ln, other) -> bool:
        # a word of `ln` with a word of a THIRD line right above or below it
        # (closer than half the type size, overlapping it left to right) is
        # one line of a stacked cell - a two-line table heading set beside
        # one-line headings - not a piece of a sloped line
        mine = {id(u) for u in ln} | {id(u) for u in other}
        for w in ln:
            s = w.get("size") or 10.0
            for x in lines:
                for u in x:
                    if id(u) in mine:
                        continue
                    if min(u["x1"], w["x1"]) - max(u["x0"], w["x0"]) > 0.5 and \
                            max(u["top"] - w["bottom"], w["top"] - u["bottom"]) < 0.5 * s:
                        return True
        return False

    out = []
    for ln in lines:
        if out and one(out[-1], ln):
            out[-1] = out[-1] + ln
        else:
            out.append(list(ln))
    return out


BESIDE_LINE_GAP = True    # run 89: ON after the full DEV build dev120 (two documents change)
BESIDE_LEVEL_BOX = True   # run 91: ON after the full DEV build dev121 (run 90: written and probed)


def _level_with(w, ws) -> bool:
    """RUN T21 7B (run 90): word `w` stands level with line `ws` when their
    heights share at least half of the line's own height (by the boxes, not
    the baselines: a larger figure set top-aligned beside smaller type)."""
    top = statistics.median(x["top"] for x in ws)
    bottom = statistics.median(x["bottom"] for x in ws)
    return min(w["bottom"], bottom) - max(w["top"], top) >= 0.5 * max(bottom - top, 0.1)


def _level_share(w, ws) -> float:
    """FIX CI RED 2: how much of line `ws`'s own height (median top to median
    bottom) word `w`'s box shares, 0..1."""
    top = statistics.median(x["top"] for x in ws)
    bottom = statistics.median(x["bottom"] for x in ws)
    return max(0.0, min(w["bottom"], bottom) - max(w["top"], top)) / max(bottom - top, 0.1)


#: FIX CI RED 2: switch for BESIDE_LEVEL_BOX's "height cannot say which"
#: condition (off = run 90's rule as it was)
BESIDE_LEVEL_EVEN = True


def _beside_their_words(lines, tol) -> list:
    """RUN T21 (P1): two lines less than two tolerances apart (panels side by
    side, each with its own pitch): a word within the tolerance of both is of
    the line whose words it stands right beside (half a text size), when its
    own line has nothing within two sizes of it. CAUSE: the `1,` of `May 1,
    2031`, printed half a point high, went to the line of the panel beside
    it, and the date came apart into cells. Not on a scan: OCR guesses where
    a word stands.

    RUN T21 7B (run 89, switch BESIDE_LINE_GAP): "right beside" is also a
    word standing closer to the other line's words than those words stand to
    one another (that line's narrowest word gap), at most one of its type
    sizes. CAUSE: a 3.5 pt date printed
    2.7 pt after a 4.5 pt table row's word (the row's own words 6.4 pt apart
    and more) was chained into a 10 pt sentence 130 pt to its left, half a
    size being only 1.75 pt for so small a word."""
    lines = [list(ln) for ln in lines]

    def spacing(ws):
        xs = sorted(ws, key=lambda x: x["x0"])
        gaps = [b["x0"] - a["x1"] for a, b in zip(xs, xs[1:]) if b["x0"] - a["x1"] > 0]
        return min(gaps) if gaps else 0.0
    for a, b in zip(lines, lines[1:]):
        for src, dst in ((a, b), (b, a)):
            if len(src) < 2 or not dst:
                continue
            to = statistics.median(x["baseline"] for x in dst)
            if abs(to - statistics.median(x["baseline"] for x in src)) > 2 * tol:
                continue
            for w in list(src):
                size = w.get("size") or 10.0

                def gap(ws, w=w):
                    return min((max(x["x0"] - w["x1"], w["x0"] - x["x1"]) for x in ws if x is not w),
                               default=1e9)
                reach = 0.5 * size
                if BESIDE_LINE_GAP:
                    # never wider than one type size of that line
                    reach = max(reach, min(spacing(dst), statistics.median(
                        x.get("size") or 10.0 for x in dst)))
                if len(src) > 1 and w.get("origin") != "ocr" and abs(w["baseline"] - to) <= tol \
                         and 0 <= gap(dst) <= reach and gap(src) > 2 * size:
                    src.remove(w)
                    dst.append(w)
                elif BESIDE_LEVEL_BOX and len(src) > 1 and w.get("origin") != "ocr" \
                        and _level_with(w, dst) and _level_with(w, src) \
                        and 0 <= gap(dst) <= statistics.median(x.get("size") or 10.0 for x in dst) \
                        and size <= 1.5 * statistics.median(x.get("size") or 10.0 for x in dst) \
                        and gap(src) > 2 * size and gap(src) > 8 * gap(dst) \
                        and not (any(x["x1"] <= w["x0"] for x in src if x is not w)
                                 and any(x["x0"] >= w["x1"] for x in src if x is not w)) \
                        and not (any(x["x1"] <= w["x0"] for x in dst)
                                 and any(x["x0"] >= w["x1"] for x in dst))                         and not (BESIDE_LEVEL_EVEN and _level_share(w, dst) < _level_share(
                            w, [x for x in src if x is not w])):
                    # level with BOTH lines by its box, so height cannot say
                    # which; it stands within one type size of one line and
                    # more than two of its own sizes from the other, at an
                    # END of its own line (a word with its own line's words
                    # on both sides is read with them: a box's code between
                    # its box number and its amount) and at an END of the
                    # line it joins (set between that line's words it was
                    # joined into their cells: a figure and the callout
                    # after it, a date and a drawn bar), and in type of that
                    # line's size (a display word three times the size of
                    # the small lines it stands level with is no word of
                    # either: a form's large id beside its small caption).
                    # FIX CI RED 2 (BESIDE_LEVEL_EVEN): and its box shares at
                    # least as much of the other line's height as of its own
                    # line's: a word set exactly in its own line's height and
                    # only partly level with the other is its own line's
                    # (height DOES say which; the scanned-word case of
                    # test_t21_p1_sentences, where it moved and left a stray
                    # word's neighbour behind)
                    src.remove(w)
                    dst.append(w)
    return lines


def _set_against(small, line, size) -> bool:
    """RUN T21 (P1): every word of `small` stands within one text size of a
    LARGER word of `line`, or of another small word that does. CAUSE: a line
    of small type beside a panel in large type (`Ending Balance 17,965.08`
    level with the upper half of a 10 pt sentence 250 pt to its left) was
    taken for that sentence's superscripts and read into the line below it."""
    def apart(a, b):
        return max(a["x0"] - b["x1"], b["x0"] - a["x1"], 0.0)
    if any(w.get("origin") == "ocr" for w in small):
        return True     # a scan: OCR guesses how large a word is and where it stands
    held = [w for w in line if (w.get("size") or size) >= 0.95 * size]
    left = list(small)
    while left:
        near = [w for w in left if any(apart(w, b) <= size for b in held)]
        if not near:
            return False
        held += near
        left = [w for w in left if not any(w is n for n in near)]
    return True


def lines_of(words, tol_ratio: float = 1 / 3) -> list:
    """Words grouped into printed lines by BASELINE, with a tolerance of a
    third of the body size, upright text only, left to right. A line made
    only of words much smaller than the line just below it, sitting within
    that line's height above its baseline and over its x span, is that
    line's superscripts (`sup`), kept as their own tokens on it. Text not
    printed upright is a line per word (a side caption, a sideways
    heading).

    RUN T21 P1: a block turned straight (tilted_text) is a picture of its own
    beside the page's text: its lines are made from its own words and size."""
    turned = [w for w in words if w.get("turned")]
    if turned and len(turned) < len(words):
        out = lines_of([w for w in words if not w.get("turned")], tol_ratio) + lines_of(turned, tol_ratio)
        out.sort(key=lambda ws: (min(w["top"] for w in ws), min(w["x0"] for w in ws)))
        return out
    up = [w for w in words if _upright(w.get("rotation", 0))]
    other = [w for w in words if not _upright(w.get("rotation", 0))]
    sizes = [w["size"] for w in up if w.get("size")]
    body = statistics.median(sizes) if sizes else 10.0
    tol = max(1.0, body * tol_ratio)
    up.sort(key=lambda w: (w["baseline"], w["x0"]))
    lines, cur = [], []
    for w in up:
        if cur and abs(w["baseline"] - statistics.median(x["baseline"] for x in cur)) > tol:
            lines.append(cur)
            cur = []
        cur.append(w)
    if cur:
        lines.append(cur)
    lines = _beside_their_words(lines, tol)
    if SLOPED_LINES:
        # after the words that stand beside another line are moved to it,
        # so a word printed half a point high cannot fake an interleave
        lines = _sloped_lines(lines, tol)
    merged, i = [], 0
    while i < len(lines):
        ln = lines[i]
        nxt = lines[i + 1] if i + 1 < len(lines) else None
        if nxt:
            ref = statistics.median(x["baseline"] for x in nxt)
            ref_size = statistics.median(x.get("size") or body for x in nxt)
            x0, x1 = min(x["x0"] for x in nxt), max(x["x1"] for x in nxt)
            if all((w.get("size") or body) < 0.8 * ref_size
                   and ref - ref_size <= w["baseline"] < ref
                   and x0 <= w["x0"] <= x1 for w in ln) and _set_against(ln, nxt, ref_size):
                for w in ln:
                    w["sup"] = True
                lines[i + 1] = nxt + ln
                i += 1
                continue
        merged.append(ln)
        i += 1
    out = [sorted(ws, key=lambda w: w["x0"]) for ws in merged]
    for w in other:
        out.append([w])
    out.sort(key=lambda ws: (min(w["top"] for w in ws), min(w["x0"] for w in ws)))
    return out


def side_zone(words, width: float, vlines=None) -> Optional[float]:
    """The x of a vertical alley that separates a SIDE PANEL from the main
    content, or None. All of these, because a false side panel would hide
    a real column:

      * no word crosses it, and it is at least 2x the gutter wide;
      * the side beyond it is at the margin and narrow (under 35% of the
        page width), holds 3+ words over at least half the content's height;
      * the side has rows of its OWN: under 30% of its words share a
        baseline with a word of the main content (a table's last column
        shares every row's baseline, and so is never a side panel).

    RUN T12 (A6): a long line the page DRAWS (`vlines`: [[top, bottom, x]],
    `page["edges"]["v"]`) is a candidate too, however narrow the alley: no
    word beside it crosses it, the drawn line covers at least half the
    side's height, and the side tests above (margin, narrow, tall, rows of
    its own) all hold - a form's border with its instruction column beside
    it."""
    ws = [w for w in words if _upright(w.get("rotation", 0))]
    if len(ws) < 10 or not width:
        return None
    sizes = [w["size"] for w in ws if w.get("size")]
    body = statistics.median(sizes) if sizes else 10.0
    min_alley = 2 * max(6.0, 4 * 0.35 * body)
    top = min(w["top"] for w in ws)
    span = max(max(w["bottom"] for w in ws) - top, 1)
    best = None
    for v in sorted(vlines or [], key=lambda v: float(v[0]) - float(v[1]))[:8]:
        # RUN T12 (A6): a long drawn vertical line is an alley candidate on
        # its own: only the words beside it (its height, six body sizes
        # above, three below) must not cross it - a footer printed across
        # the whole page under the form does not cancel it
        try:
            vt, vb, vx = float(v[0]), float(v[1]), float(v[2])
        except (TypeError, ValueError, IndexError):
            continue
        if vb - vt < 0.3 * span:
            continue
        near = [w for w in ws if vt - 6 * body <= (w["top"] + w["bottom"]) / 2 <= vb + 3 * body]
        if any(w["x0"] < vx < w["x1"] for w in near):
            continue
        for side in ("right", "left"):
            narrow = [w for w in ws if (w["x0"] >= vx if side == "right" else w["x1"] <= vx)]
            main = [w for w in ws if w not in narrow]
            zone_w = (width - vx) if side == "right" else vx
            if not main or len(narrow) < 3 or zone_w > 0.35 * width:
                continue
            n_top = min(w["top"] for w in narrow)
            n_bot = max(w["bottom"] for w in narrow)
            if n_bot - n_top < 0.5 * span:
                continue
            cover = sum(max(0.0, min(float(u[1]), n_bot) - max(float(u[0]), n_top))
                        for u in vlines if len(u) >= 3 and abs(float(u[2]) - vx) <= 0.5)
            if cover < 0.5 * (n_bot - n_top):
                continue
            base = [w["baseline"] for w in main]
            shared = sum(1 for w in narrow if any(abs(w["baseline"] - y) <= 1.5 for y in base))
            if shared >= 0.3 * len(narrow):
                continue
            return vx
    for side in ("right", "left"):
        # candidate alleys: gaps in the x coverage
        spans = sorted((w["x0"], w["x1"]) for w in ws)
        cur, gaps = spans[0][1], []
        for a, b in spans[1:]:
            if a - cur >= min_alley:
                gaps.append((cur, a))
            cur = max(cur, b)
        for a, b in gaps:
            x = (a + b) / 2
            narrow = [w for w in ws if (w["x0"] >= x if side == "right" else w["x1"] <= x)]
            main = [w for w in ws if w not in narrow]
            zone_w = (width - b) if side == "right" else a
            if not main or len(narrow) < 3 or zone_w > 0.35 * width:
                continue
            nspan = max(w["bottom"] for w in narrow) - min(w["top"] for w in narrow)
            if nspan < 0.5 * span:
                continue
            base = [w["baseline"] for w in main]
            shared = sum(1 for w in narrow if any(abs(w["baseline"] - y) <= 1.5 for y in base))
            if shared >= 0.3 * len(narrow):
                continue
            best = x
            break
        if best is not None:
            break
    return best


def line_record(ws, lid, page_no) -> dict:
    return {"id": lid, "page": page_no, "word_ids": [w["id"] for w in ws],
            "text": " ".join(w["text"] for w in ws),
            "x0": min(w["x0"] for w in ws), "x1": max(w["x1"] for w in ws),
            "top": min(w["top"] for w in ws), "bottom": max(w["bottom"] for w in ws),
            "baseline": statistics.median(w["baseline"] for w in ws),
            "size": statistics.median(w.get("size") or 0 for w in ws)}


def stacked_cells(lines, max_gap_ratio: float = 0.6) -> list:
    """(upper line id, lower line id) where a run of words sits DIRECTLY
    above another inside the same x span - one cell printed on two lines
    (`Tran` over `Date`, `Total` over `Amount`). The pair must overlap in x
    by at least half the narrower run, and its gap must be under
    `max_gap_ratio` of the text size AND under half the page's usual gap
    between lines, so ordinary single-spaced text is not read as stacked."""
    gaps = [b["top"] - a["bottom"] for a, b in zip(lines, lines[1:])]
    usual = statistics.median(gaps) if gaps else 0.0
    out = []
    for (a, b), gap in zip(zip(lines, lines[1:]), gaps):
        size = max(a.get("size") or 0, b.get("size") or 0) or 10
        if gap < -0.3 * size or gap > max_gap_ratio * size or gap > 0.5 * usual:
            continue
        ov = min(a["x1"], b["x1"]) - max(a["x0"], b["x0"])
        if ov < 0.5 * min(a["x1"] - a["x0"], b["x1"] - b["x0"]):
            continue
        out.append((a["id"], b["id"]))
    return out


# ── 2a quality ───────────────────────────────────────────────────────────────

_GARBLE = re.compile(r"\(cid:\d+\)|[\ufffd\ue000-\uf8ff]")


def quality(page, words) -> dict:
    """How far the text layer can be trusted on this page, 0..1, and the
    reader it chooses. Signals: garbled glyphs (`(cid:n)`, U+FFFD, private
    use), letter runs with no vowel (an encoding without a usable map),
    text drawn as OUTLINES (many curves, few characters), and image regions
    with no word over them (printed as a picture). `source` is `text` when
    the score is at least 0.7 and the page has words, else `ocr`;
    `ocr_regions` are image boxes with no text inside, to be read by OCR
    even on a text page."""
    n = len(words)
    garbled = sum(1 for w in words if _GARBLE.search(w["text"]))
    alpha = [w for w in words if re.fullmatch(r"[A-Za-z]{5,}", w["text"])]
    novowel = sum(1 for w in alpha if not re.search(r"[aeiouyAEIOUY]", w["text"]))
    curves = len(getattr(page, "curves", None) or [])
    area = float(page.width or 1) * float(page.height or 1)
    regions = []
    for im in getattr(page, "images", None) or []:
        box = (float(im["x0"]), float(im["top"]), float(im["x1"]), float(im["bottom"]))
        a = max(0.0, box[2] - box[0]) * max(0.0, box[3] - box[1])
        if a < 0.05 * area:
            continue
        inside = sum(1 for w in words if w["x0"] >= box[0] and w["x1"] <= box[2]
                     and w["top"] >= box[1] and w["bottom"] <= box[3])
        if inside < 3:
            regions.append({"x0": box[0], "top": box[1], "x1": box[2],
                            "bottom": box[3]})
    outlined = curves >= 300 and n < 20
    # the text sits ON page images: an OCR layer laid over a scan (most
    # words inside image boxes) - readable, but its fonts are not the page's
    imgs = [(float(im["x0"]), float(im["top"]), float(im["x1"]), float(im["bottom"]))
            for im in getattr(page, "images", None) or []]
    on_image = sum(1 for w in words if any(
        a <= (w["x0"] + w["x1"]) / 2 <= c and b <= (w["top"] + w["bottom"]) / 2 <= d
        for a, b, c, d in imgs)) if imgs else 0
    overlay = n >= 10 and on_image >= 0.8 * n
    bad = (garbled / n if n else 1.0)
    bad = max(bad, (novowel / len(alpha)) if len(alpha) >= 5 else 0.0)
    image_share = sum((r["x1"] - r["x0"]) * (r["bottom"] - r["top"]) for r in regions) / area
    score = max(0.0, 1.0 - bad - (0.5 if outlined else 0.0) - 0.5 * min(image_share, 1.0))
    if n == 0:
        score = 0.0
    return {"score": round(score, 3), "words": n, "garbled": garbled,
            "no_vowel_runs": novowel, "outlined": outlined, "overlay": overlay,
            "image_share": round(image_share, 3),
            "source": "text" if (n and score >= 0.7) else "ocr",
            "ocr_regions": regions}


# ── 2d background ────────────────────────────────────────────────────────────

def _overlaps(a, b) -> bool:
    return a["x0"] < b["x1"] and b["x0"] < a["x1"] and a["top"] < b["bottom"] and \
        b["top"] < a["bottom"]


def _protected_lines(lines, words_by_id) -> set:
    """Word ids on lines that are a label/value pair or a table row: never
    background, whatever they look like."""
    keep = set()
    amount = re.compile(r"\d[\d,]*\.\d{2}\b|\b\d{1,2}[/.-]\d{1,2}[/.-]\d{2,4}\b")
    for ln in lines:
        t = ln["text"]
        if re.search(r"\S:\s*\S", t) or len(amount.findall(t)) >= 2:
            keep.update(ln["word_ids"])
    return keep


def background(pages: list) -> dict:
    """{page index: [(word id, [signals])]} - words to suppress as watermark
    or background. A word is suppressed only with AT LEAST TWO signals:

      rotated_large   at a non-orthogonal angle AND at least 1.8x the body size
      faint           a very light fill colour
      repeated        the same text at the same position (within 2% of the page)
                      on two or more pages
      behind          its box overlaps other words (drawn under or over content)

    and never when it is on a line that is a label/value pair or a table
    row, nor when another word on its own line does not qualify. A quarter-turn column heading or a vertical side caption is
    orthogonal, so it can never be `rotated_large`, and is kept unless two
    OTHER signals agree."""
    out = {}
    sigs = {}
    pos = {}
    for pi, pg in enumerate(pages):
        for w in pg["words"]:
            k = (loose_key(w["text"]),
                 round(w["x0"] / max(pg["width"], 1) * 50),
                 round(w["top"] / max(pg["height"], 1) * 50))
            if k[0]:
                pos.setdefault(k, set()).add(pi)
    for pi, pg in enumerate(pages):
        words = pg["words"]
        sizes = [w["size"] for w in words if w.get("size") and orthogonal(w["rotation"])]
        body = statistics.median(sizes) if sizes else 10.0
        by_id = {w["id"]: w for w in words}
        protected = _protected_lines(pg.get("lines") or [], by_id)
        for w in words:
            s = []
            if not orthogonal(w["rotation"]) and (w.get("size") or 0) >= 1.8 * body:
                s.append("rotated_large")
            if light(w.get("color")) and not w.get("on_dark_fill"):
                # pale text on a dark filled box (a header bar) is high
                # contrast, not faint
                s.append("faint")
            k = (loose_key(w["text"]),
                 round(w["x0"] / max(pg["width"], 1) * 50),
                 round(w["top"] / max(pg["height"], 1) * 50))
            if len(pages) >= 2 and len(pos.get(k, ())) >= 2 and (
                    not orthogonal(w["rotation"]) or light(w.get("color"))):
                # a repeated footer is furniture, not background: repetition
                # only counts for text that also LOOKS like decoration
                s.append("repeated")
            if any(o is not w and _overlaps(w, o) for o in words):
                s.append("behind")
            # RUN T9 (4.1): a watermark by LOOK - printed at least 2.5x the
            # body size in a light grey (`DRAFT`, `DO NOT FILE` at 60 pt in
            # 75% grey), rotated or not. With `behind` it is removed even on a
            # line it shares with real text: nothing printed at 2.5x the size
            # in pale grey belongs to the run beside it
            if (w.get("size") or 0) >= 2.5 * body and _pale_grey(w.get("color")):
                s.append("large_grey")
            if "large_grey" in s and "behind" in s:
                sigs.setdefault(pi, []).append((w["id"], s))
                continue
            if len(s) >= 2 and w["id"] not in protected:
                sigs.setdefault(pi, []).append((w["id"], s))
        # background is a whole printed run: a word is removed only when
        # every word on its line is (grey explanatory text repeated on each
        # page keeps its sentence; it is never cut into fragments)
        hit = {wid for wid, _s in sigs.get(pi, [])}
        strong = {wid for wid, s_ in sigs.get(pi, []) if "large_grey" in s_}
        for ln in pg.get("lines") or []:
            if any(i in hit for i in ln["word_ids"]) and                     not all(i in hit for i in ln["word_ids"]):
                hit -= set(ln["word_ids"])
        # the rest of the same watermark: large pale-grey words of the same
        # size and ink on its lines or stacked right under/over them
        # (`DO NOT FILE` printed under `DRAFT` over blank paper)
        grow = True
        while strong and grow:
            grow = False
            for w in words:
                if w["id"] in strong or "large_grey" not in _sig_names(w, body):
                    continue
                if any(abs(by_id[k]["size"] - w["size"]) <= 1.0
                       and by_id[k].get("color") == w.get("color")
                       and abs(by_id[k]["top"] - w["top"]) <= 1.6 * w["size"]
                       for k in strong):
                    strong.add(w["id"])
                    sigs.setdefault(pi, []).append((w["id"], ["large_grey", "same_mark"]))
                    grow = True
        hit |= strong
        if pi in sigs:
            sigs[pi] = [(wid, s) for wid, s in sigs[pi] if wid in hit]
            if not sigs[pi]:
                del sigs[pi]
    out.update(sigs)
    return out


# ── words the page does not draw (RUN T11 R1) ────────────────────────────────

#: grey levels (0-255) a word's box must span on the rendered page to hold a
#: glyph: ANY ink keeps the word. An empty box on paper or on a flat fill is
#: one level (span 0: the stray glyphs found span exactly 0); 90% grey text
#: spans about 25, so the bar is set just above flat
NOT_DRAWN_CONTRAST = 4
NOT_DRAWN_DPI = 100
#: the grey level (0-255) a flat box must reach to be blank PAPER
NOT_DRAWN_PAPER = 235


def _white(col) -> bool:
    try:
        c = [float(x) for x in (col if isinstance(col, (list, tuple)) else [col])]
    except (TypeError, ValueError):
        return False
    if len(c) == 4:                                  # CMYK: no ink at all
        return max(c) <= 0.05
    return bool(c) and min(c) >= 0.95


#: RUN T13 (W3): a white word whose box is at least this share paper is unseen
WHITE_ON_PAPER = 0.7
#: ... and at most this share of it dark (under 128 of 255)
WHITE_DARK_MAX = 0.02


#: RUN T14 (M1): the resolution a dark candidate is confirmed at
NOT_DRAWN_CONFIRM_DPI = 300


def _inks_at(page, box) -> bool:
    """Any grey step of NOT_DRAWN_CONTRAST or more inside `box` (top-left
    points) when only that box is rendered at NOT_DRAWN_CONFIRM_DPI. A box
    that cannot be rendered counts as inked (the word is kept)."""
    try:
        x0, top, x1, bottom = box
        bx = page.bbox
        crop = (max(bx[0], x0), max(bx[1], top), min(bx[2], x1), min(bx[3], bottom))
        if crop[2] <= crop[0] or crop[3] <= crop[1]:
            return True
        cropped = page.crop(crop)
        with PDFIUM_LOCK:               # PDFium is not thread-safe
            rendered = cropped.to_image(resolution=NOT_DRAWN_CONFIRM_DPI).original
        img = rendered.convert("L")
        lo, hi = img.getextrema()
        return hi - lo >= NOT_DRAWN_CONTRAST or lo < NOT_DRAWN_PAPER
    except Exception:
        return True


def not_drawn(page, words) -> list:
    """Text-layer words that put NO ink on the page: their box on the page
    as rendered is one flat grey level. A text layer can hold text nobody
    sees - invisible text (render mode 3), text under an opaque box, or a
    glyph the reader places where the page does not draw it (an edited PDF
    whose stray `0` lands 6 pt under its figure, between two table rows).
    Such a word is not part of the page's layout. Contrast, not darkness:
    white text on a dark bar is drawn. Never fatal: a page that cannot be
    rendered removes nothing. Widget and OCR words are not checked."""
    # RUN T11: only the two classes confirmed on real pages - a stray token
    # of one or two characters, and WHITE text. Whole lines of ordinary text
    # are never judged here: on a scaled sample-statement figure the text
    # layer's positions did not match the drawn ones and visible lines were
    # lost (position check dev 99.3% -> 94.2%)
    allw = [w for w in words if w.get("origin") == "text" and str(w.get("text", "")).strip()
            and not w.get("turned")]
    cand = allw
    if not cand:
        return []
    try:
        with PDFIUM_LOCK:               # PDFium is not thread-safe
            pim = page.to_image(resolution=NOT_DRAWN_DPI)
        img = pim.original.convert("L")
        # the image is of the page's CROP box, which may be offset from or
        # smaller than the page box: pdfplumber maps a word's box to pixels
        project = pim._reproject_bbox
    except Exception:
        return []
    out = []
    for w in cand:
        try:
            # a quarter of the size BELOW only (above would reach the line over
            # it): an underscore or a
            # descender inks at or just past the box's bottom edge
            pad = 0.25 * float(w.get("size") or (w["bottom"] - w["top"]) or 8)
            px0, py0, px1, py1 = project((w["x0"], w["top"], w["x1"], w["bottom"] + pad))
        except Exception:
            continue
        x0, x1 = int(px0), int(round(px1 + 0.5))
        y0, y1 = int(py0), int(round(py1 + 0.5))
        if x1 <= 0 or y1 <= 0 or x0 >= img.width or y0 >= img.height:
            continue                    # outside what the page shows: not judged here
        x0, y0 = max(0, x0), max(0, y0)
        x1, y1 = min(img.width, max(x1, x0 + 1)), min(img.height, max(y1, y0 + 1))
        if x1 <= x0 or y1 <= y0:
            continue
        crop = img.crop((x0, y0, x1, y1))
        lo, hi = crop.getextrema()
        # only on PAPER: a word whose box is a flat dark or coloured fill (a
        # heading bar printed over headings in its own colour) is kept, as
        # before - the rule is for text that leaves no mark on a white page
        if hi - lo < NOT_DRAWN_CONTRAST and lo >= NOT_DRAWN_PAPER:
            # RUN T14 (M1): a glyph in a DARK colour thinner than a pixel at
            # NOT_DRAWN_DPI (a 4 pt hyphen: `Union - 800.952.1972 - acu...`)
            # leaves no grey step there yet is printed. Confirm at
            # NOT_DRAWN_CONFIRM_DPI before removing: any ink in the box keeps
            # it. White words are not re-checked (their box may hold a
            # neighbour's ink while they themselves show nothing)
            if not _white(w.get("color")) and _inks_at(
                    page, (w["x0"], w["top"], w["x1"], w["bottom"] + pad)):
                continue
            out.append(w)
        elif _white(w.get("color")):
            # RUN T13 (W3): WHITE letters show only on a dark ground. When
            # most of the box is paper (its edge touching a neighbour's ink or
            # a hatched table beside it), the white word cannot be seen: a
            # hidden piece of a clipped spreadsheet cell (`Ent`, `Ass` in a
            # margin), not printed text
            # Only when the box holds no DARK ink: a glyph the text layer
            # calls white but the page prints dark (a colour space read
            # wrong: an address, a check mark) leaves 18-30% dark pixels
            hist = crop.histogram()
            n = max(1, sum(hist))
            paper = sum(hist[NOT_DRAWN_PAPER:])
            if paper >= WHITE_ON_PAPER * n and sum(hist[:128]) <= WHITE_DARK_MAX * n:
                out.append(w)
    # RUN T11: judged only for the two classes confirmed on real pages - a
    # stray token of one or two characters, and WHITE text - and only on a
    # page whose text layer matches its ink: when ordinary words also show
    # no ink (a scaled sample-statement figure, where the layer's positions
    # miss the drawn glyphs), nothing on that page is removed
    def short_or_white(w):
        return len(str(w["text"]).strip()) <= 2 or _white(w.get("color"))
    ordinary = [w for w in out if not short_or_white(w)]
    if len(ordinary) > max(3, 0.02 * len(allw)):
        return []
    return [w for w in out if short_or_white(w)]


# ── 2e form fields ───────────────────────────────────────────────────────────

def widget_words(path, page_no: int, height: float = 0.0) -> list:
    """Fillable-form values and checkbox states as words at the widget's
    position: a text field's value as typed, a checked box `[X]`, an
    unchecked one `[ ]`. Top-left points, like the text layer."""
    try:
        from text_layer import acroform_field_values, acroform_widgets
        # RUN T21 (P2): a push button (a round note mark that opens a help
        # text) holds no answer. Read as an empty tick box it took a cell of
        # its own and moved the figures of its row one column on
        boxes = [b for b in (acroform_widgets(path) or {}).get(page_no - 1, []) if not b.get("push")]
        fields = (acroform_field_values(path) or {}).get(page_no - 1, [])
    except Exception:
        return []
    out = []
    for w, text in [(b, "[X]" if b.get("on") else "[ ]") for b in boxes] +             [(f, " ".join(str(f.get("value") or "").split())) for f in fields]:
        if not text:
            continue
        top, bottom = float(w["top"]), float(w["bottom"])
        size = max(6.0, min(14.0, (bottom - top) * 0.7))
        # RUN T12 (A6): the size the field PRINTS at - its appearance's own
        # size when it names one; auto-size (0 or none) fits the value in
        # the widget, never above 12 pt (a viewer's auto size)
        da = w.get("da_size")
        lines = max(1, str(w.get("value") or "").count(chr(10)) + 1)
        if da and da > 0:
            size = max(4.0, min(float(da), 24.0))
        elif text not in ("[X]", "[ ]"):
            fit = (float(w["x1"]) - float(w["x0"])) / max(1.0, 0.55 * len(text))
            size = max(6.0, min(12.0, (bottom - top) / lines * 0.7, fit))
        out.append({"text": text, "x0": round(float(w["x0"]), 2),
                    "x1": round(float(w["x1"]), 2),
                    "top": round(top, 2), "bottom": round(bottom, 2),
                    "baseline": round(bottom - 0.2 * size, 2), "size": round(size, 2),
                    "font": "", "bold": False, "italic": False, "color": None,
                    "rotation": 0.0, "page": page_no, "origin": "widget",
                    "field": w.get("name") or None,
                    "checkbox": text in ("[X]", "[ ]")})
    return out


# ── the document ─────────────────────────────────────────────────────────────

def read_document(path, pages: Optional[list] = None, ocr: bool = False) -> dict:
    """The perception of a PDF: per page its words, lines, quality and the
    words removed as background (with reasons). `pages` are 1-based file
    page numbers to read (default all).

    A page whose text layer cannot be trusted (`quality.source == "ocr"`: no
    text, or garbled) is read by OCR when `ocr` is true - its words come back
    in the SAME format, origin `ocr`, with a per-page `ocr` record (reader,
    version, pin, trust) - and is marked `needs_ocr` when it is not, so a
    later reader can OCR it from the file (`ocr_pages`)."""
    import pdfplumber

    import tilted_text
    doc = {"version": PERCEPTION_VERSION, "pages": []}
    with pdfplumber.open(str(path)) as pdf:
        nums = pages or list(range(1, len(pdf.pages) + 1))
        for n in nums:
            if not 1 <= n <= len(pdf.pages):
                continue
            pg = pdf.pages[n - 1]
            shown, unshown = _shown_part(pg, n)
            # RUN T21 P1: a block printed at a small tilt is read straight
            words = page_words(tilted_text.straighten(shown), n) + widget_words(path, n, float(pg.height))
            _mark_fills(pg, words)
            for i, w in enumerate(words):
                w["id"] = f"p{n}w{i}"
            if not any(w.get("checkbox") for w in words):
                try:                # RUN T16: drawn checkboxes, as a form's own are read
                    import checkboxes
                    marks, gone = checkboxes.drawn(pg, words)
                    words = [w for w in words if w["id"] not in gone]
                    for w in words:
                        if w["id"] in marks:
                            w["text"] = f"{marks[w['id']]} {w['text']}"
                except Exception as e:
                    print(f"[PERCEPTION] page {n}: checkboxes not read ({type(e).__name__})", flush=True)
            q = quality(pg, [w for w in words if w["origin"] == "text"])
            for w in words:         # RUN T14 (P1): see _mark_markup
                if w.pop("markup_ink", False) and q.get("overlay"):
                    w["markup"] = True
            if q.get("overlay"):
                # an invisible OCR layer over a page image: its font names
                # ("*Arial-Bold-4259") say nothing about how the page looks
                for w in words:
                    if w["origin"] == "text":
                        w["bold"] = w["italic"] = False
                        w["style_unknown"] = True
            unseen = [] if q.get("overlay") else not_drawn(pg, words)
            if unseen:
                gone_ids = {w["id"] for w in unseen}
                words = [w for w in words if w["id"] not in gone_ids]
            entry = {"page": n, "width": float(pg.width),
                     "height": float(pg.height), "words": words,
                     "quality": q, "removed": [
                         {"id": w["id"], "text": w["text"], "reasons": ["not drawn"],
                          "box": [w["x0"], w["top"], w["x1"], w["bottom"]]}
                         for w in unseen] + _hidden_note(unshown, n),
                     **({"hidden": unshown} if unshown else {}),
                     "rules": _rules(pg), "edges": _edges(pg)}
            try:                    # RUN T12 (A9): the drawn strokes, for borders
                entry["strokes"] = strokes(pg)
            except Exception:       # evidence only, never a reason to lose the page
                entry["strokes"] = None
            try:                    # RUN T7: the cells the page draws (page_model)
                import page_model as _PM
                entry["boxes"] = _PM.page_boxes(pg, entry["edges"])
            except Exception as e:  # boxes are evidence, never a reason to lose the page
                entry["boxes"] = []
                entry["boxes_error"] = f"{type(e).__name__}"[:80]
            figs = figures(pg, [w for w in words if w["origin"] == "text"])
            if figs:
                gone = set()
                for fg in figs:
                    gone.update(chart_labels(fg, [w for w in words if w["origin"] == "text"]))
                entry["figures"] = figs
                # RUN T13 (W2): a line drawn on a chart (its legend marks,
                # leader lines, axis ticks) is part of the graphic, never a
                # table rule: out of the strokes the borders are drawn from
                st = entry.get("strokes")
                if st:
                    def _on_chart(x0, x1, y0, y1):
                        return any(x0 <= f[2] + 3 and x1 >= f[0] - 3 and y0 <= f[3] + 3
                                   and y1 >= f[1] - 3 for f in figs)
                    st["h"] = [e for e in st.get("h") or []
                               if not _on_chart(e[0], e[1], e[2], e[2])]
                    st["v"] = [e for e in st.get("v") or []
                               if not _on_chart(e[2], e[2], e[0], e[1])]
                    st["outlines"] = [o for o in st.get("outlines") or []
                                      if not _on_chart(o["x0"], o["x1"], o["top"], o["bottom"])]
                entry["removed"] = entry["removed"] + [{"id": w["id"], "text": w["text"],
                                     "reasons": ["chart: a figure's label"],
                                     "box": [w["x0"], w["top"], w["x1"], w["bottom"]]}
                                    for w in words if w["id"] in gone]
                entry["words"] = words = [w for w in words if w["id"] not in gone]
            if q["source"] == "text" and q.get("overlay") and _wrong_layer(path, n, pg, words):
                q["source"], q["distrusted"] = "ocr", True        # RUN T16
            if q["source"] == "ocr" and not any(w["origin"] == "widget" for w in words):
                if ocr:
                    _read_by_ocr(entry, path)
                else:
                    entry["needs_ocr"] = True
            elif ocr and n == 1:
                _read_header_graphic(entry, pg, path)
            if q["source"] == "text" and not q.get("overlay"):
                import picture_text         # RUN T21 P4: read later, by `ocr_pages`
                at = picture_text.areas(pg, words) if picture_text.READ else []
                if at:
                    entry["pictures"] = at
            if q["source"] == "text":
                _bold_from_ink(pg, words, len(doc["pages"]))
            doc["pages"].append(entry)
    for p in doc["pages"]:
        p["side_split"] = side_zone(p["words"], p["width"], (p.get("edges") or {}).get("v"))
        p["lines"] = _lines_for(p["words"], p["page"], p["side_split"])
    bg = background(doc["pages"])
    for pi, hits in bg.items():
        p = doc["pages"][pi]
        gone = {wid for wid, _s in hits}
        by_id = {w["id"]: w for w in p["words"]}
        p["removed"] = (p.get("removed") or []) + [{"id": wid, "text": by_id[wid]["text"], "reasons": s,
                         "box": [by_id[wid]["x0"], by_id[wid]["top"],
                                 by_id[wid]["x1"], by_id[wid]["bottom"]]}
                        for wid, s in hits]
        p["words"] = [w for w in p["words"] if w["id"] not in gone]
        p["side_split"] = side_zone(p["words"], p["width"], (p.get("edges") or {}).get("v"))
        p["lines"] = _lines_for(p["words"], p["page"], p["side_split"])
    return doc


def _shown_part(pg, n):
    """(the page without the text it holds but does not show, the words of
    that text with the reason of each). RUN T21 P1: an older version of a page
    left under the new one is not printed (hidden_text), and is taken out
    BEFORE words are made: run together, the two versions spoil the words that
    are printed."""
    import hidden_text
    why = hidden_text.hidden_chars(pg)
    if not why:
        return pg, []
    by_id = {id(pg.chars[i]): w for i, w in why.items()}
    shown = pg.filter(lambda o: id(o) not in by_id)
    gone = []
    for said in sorted(set(by_id.values())):
        for w in page_words(pg.filter(lambda o, s=said: by_id.get(id(o)) == s), n):
            gone.append({"text": w["text"], "why": said,
                         "box": [w["x0"], w["top"], w["x1"], w["bottom"]]})
    return shown, gone


def _hidden_note(unshown, n) -> list:
    """What the Layout check says about a page's hidden text: how many words
    and why, as one `removed` entry per reason. NOT the words: text somebody
    covered (an account number under the sample number printed over it) is
    not handed to the reader of the file. They stay on the page as `hidden`."""
    out = []
    for why in sorted({w["why"] for w in unshown}):
        ws = [w for w in unshown if w["why"] == why]
        k = len(ws)
        out.append({"id": f"p{n}h{len(out)}", "count": k,
                    "text": f"({k} word{'s' if k != 1 else ''}, not shown on the page)",
                    "reasons": [f"not printed: {why}"],
                    "box": [min(w["box"][0] for w in ws), min(w["box"][1] for w in ws),
                            max(w["box"][2] for w in ws), max(w["box"][3] for w in ws)]})
    return out


def _wrong_layer(path, n, pg, words) -> bool:
    """RUN T16: the text layer sits on a picture of the page and is hidden
    (a scanner's own reading), or does not say what the picture shows: the
    page is read from the picture. Only with the engine good enough to be the
    better reader (ocr_rapid)."""
    import ocr_rapid
    if not ocr_rapid.active():
        return False
    try:
        from core.preprocessor import SELECTIVE_OCR_COVER, largest_image_cover, page_origin
        if largest_image_cover(pg) < SELECTIVE_OCR_COVER:
            return False
        from pypdf import PdfReader
        if page_origin(pg, PdfReader(str(path)).pages[n - 1], False) == "pre_ocr":
            return True
        import two_readers
        seen, _rec = ocr_words(path, n, float(pg.width), float(pg.height))
        return two_readers.layer_disagrees([w["text"] for w in words], [w["text"] for w in seen])
    except Exception as e:               # evidence only: the layer stays
        print(f"[PERCEPTION] page {n}: text layer not compared ({type(e).__name__})", flush=True)
        return False


#: pages of a file whose ink is measured when its fonts name no bold
BOLD_PAGES = 20


def _bold_from_ink(pg, words, done) -> None:
    """RUN T16: a page whose fonts name no bold may still print it (two fonts
    of one name, a text layer under a picture): the page is drawn and the ink
    measured (ink_weight). Evidence only - it never fails a page."""
    text = [w for w in words if w["origin"] == "text" and not w.get("rotation")
            and not w.get("turned")]
    if done >= BOLD_PAGES or len(text) < 20 or any(w.get("bold") for w in text)             or tuple(pg.bbox[:2]) != (0, 0) or pg.bbox != pg.mediabox:
        return
    try:
        import ink_weight
        with PDFIUM_LOCK:
            img = pg.to_image(resolution=150).original
        ink_weight.mark(img, text, float(pg.width), float(pg.height))
    except Exception as e:
        print(f"[PERCEPTION] bold not measured ({type(e).__name__})", flush=True)


def ocr_words(path, page_no: int, width: float, height: float):
    """(words, record) for one page read by OCR (`ocr_source`): Tesseract's
    word boxes, rendered at the reader's own dpi, converted to page POINTS,
    top-left origin - the text layer's own coordinates - so the page goes
    through the same lines, plan, placement and verification. Raises when
    the page cannot be rendered or read; the caller records why."""
    import scan_worker as SW
    if SW.on():                  # RUN T18: in the reading process
        return SW.call("ocr_words", str(path), page_no, width, height, path=path, page=page_no)
    import ocr_source as O
    image = O.render_pdf_page(path, page_no)
    if image is None:
        raise RuntimeError("the page could not be rendered")
    src = O.OcrPageSource(image, page_number=page_no)
    raw = src.words()
    # the reading is in the STRAIGHTENED image's pixels; the page box is the
    # same paper, so points per pixel = page size / image size on each axis
    img = getattr(src, "_image", None) or image
    img_w, img_h = img.size
    sx, sy = width / float(img_w), height / float(img_h)
    words, confs = [], []
    for k, w in enumerate(raw):
        text = normalise(w["text"]).strip()
        if not text:
            continue
        x0, x1 = w["x0"] * sx, w["x1"] * sx
        top, bottom = w["top"] * sy, w["bottom"] * sy
        h = max(1.0, bottom - top)
        conf = float(w.get("conf", -1))
        # an OCR box ends at the baseline, or below it by the descender when
        # the word has a descending glyph (g j p q y , ;): about a fifth of
        # such a box. A fixed fraction of every box put `Item` and `40.50`
        # on two lines and split a table into a "side panel".
        desc = 0.22 * h if any(ch in "gjpqy,;" for ch in text) else 0.0
        words.append({"text": text, "x0": round(x0, 2), "x1": round(x1, 2),
                      "top": round(top, 2), "bottom": round(bottom, 2),
                      "baseline": round(bottom - desc, 2),
                      "size": round(h - desc, 2),
                      "font": "", "bold": False, "italic": False, "color": None,
                      "rotation": 0.0, "page": page_no, "origin": "ocr",
                      "style_unknown": True, "conf": round(conf, 1)})
        if conf >= 0:
            confs.append((conf, len(text)))
    if getattr(src, "engine", "") == "rapidocr":
        # RUN T16: its words come in printed rows already; a row's words stand
        # on ONE baseline (box edges wobble by the ink of each word)
        rows: dict = {}
        for w, r in zip(words, [x for x in raw if normalise(x["text"]).strip()]):
            rows.setdefault(r["line_id"], []).append(w)
        for ws in rows.values():
            mid = statistics.median(w["size"] for w in ws)
            like = [w for w in ws if 0.7 * mid <= w["size"] <= 1.5 * mid]
            if len(like) > 1:
                b = round(statistics.median(w["baseline"] for w in like), 2)
                for w in like:
                    if abs(w["baseline"] - b) <= 0.6 * mid:
                        w["baseline"] = b
    try:            # RUN T16: bold from the ink (ink_weight)
        import ink_weight
        ink_weight.mark(img, words, width, height)
    except Exception as e:
        print(f"[PERCEPTION] page {page_no}: bold not measured ({type(e).__name__})", flush=True)
    chars = sum(n for _c, n in confs)
    trust = round(sum(c * n for c, n in confs) / chars / 100.0, 3) if chars else 0.0
    rec = dict(O.reader_identity(), **O.pin_status(),
               trust=trust, words=len(words),
               low_confidence_words=sum(1 for c, _n in confs if c < 60),
               applied=dict(getattr(src, "applied", {}) or {}))
    try:            # RUN T7: the scan's ruled lines, in page points (scan_lines)
        import scan_lines as _SL
        rec["_edges"] = _SL.find(img, width, height)
    except Exception as e:                       # lines are evidence, never fatal
        rec["edges_error"] = type(e).__name__
    return words, rec


#: RUN T9 (4.10): the top share of page 1 where a letterhead graphic is read
HEADER_SHARE = 0.2


def _graphic_areas(pg, text_words, top_limit):
    """Rectangles at the top of a page drawn as an IMAGE or as vector
    curves, with no text-layer word inside them: where a logo prints words
    the text layer does not have."""
    out = []
    objs = list(getattr(pg, "images", None) or []) + list(getattr(pg, "curves", None) or [])
    for o in objs:
        try:
            x0, x1, t, b = float(o["x0"]), float(o["x1"]), float(o["top"]), float(o["bottom"])
        except (KeyError, TypeError, ValueError):
            continue
        if b > top_limit or x1 - x0 < 2 or b - t < 4:
            continue
        if any(w["x0"] < x1 and x0 < w["x1"] and w["top"] < b and t < w["bottom"]
               for w in text_words) and getattr(o, "get", lambda k: None)("object_type") != "image":
            continue
        # RUN T12 (A7): an IMAGE banner may carry text-layer words (a title
        # printed over it) and a logo beside them: the area stays; the
        # OCR words that touch a text-layer word are dropped below
        out.append((x0, t, x1, b))
    if not out:
        return []
    # one area per cluster of shapes (the letters of a vector logo)
    out.sort()
    merged = [list(out[0])]
    for x0, t, x1, b in out[1:]:
        m = merged[-1]
        if x0 <= m[2] + 12 and t <= m[3] + 6 and b >= m[1] - 6:
            m[0], m[1], m[2], m[3] = min(m[0], x0), min(m[1], t), max(m[2], x1), max(m[3], b)
        else:
            merged.append([x0, t, x1, b])
    return [tuple(m) for m in merged if m[2] - m[0] >= 40]


def _read_header_graphic(entry, pg, path) -> None:
    """RUN T9 (4.10): a page-1 letterhead printed as a graphic (no text
    layer): the page is read by OCR and ONLY the words inside
    the graphic areas at the top are kept, origin `ocr` and flagged
    `unverified_header` - header text, never a table cell, never a verified
    value. Any failure leaves the page as it was (recorded)."""
    text_words = [w for w in entry["words"] if w["origin"] == "text"]
    if not text_words:
        return
    areas = _graphic_areas(pg, text_words, HEADER_SHARE * entry["height"])
    if not areas:
        return
    try:
        words, _rec = ocr_words(path, entry["page"], entry["width"], entry["height"])
    except Exception as e:                          # recorded, never fatal
        entry["header_ocr"] = {"error": f"{type(e).__name__}"[:80]}
        return
    keep = []
    for w in words:
        cx, cy = (w["x0"] + w["x1"]) / 2, (w["top"] + w["bottom"]) / 2
        if float(w.get("conf", 0)) < 60 or not re.search(r"[A-Za-z0-9]{2,}", w["text"]):
            continue
        if any(t["x0"] - 2 < w["x1"] and w["x0"] < t["x1"] + 2 and t["top"] - 2 < w["bottom"]
               and w["top"] < t["bottom"] + 2 for t in text_words):
            continue                     # the text layer already has these words
        if any(a[0] - 2 <= cx <= a[2] + 2 and a[1] - 2 <= cy <= a[3] + 2 for a in areas):
            w["unverified_header"] = True
            keep.append(w)
    for i, w in enumerate(keep):
        w["id"] = f"p{entry['page']}h{i}"
    if keep:
        entry["words"] = entry["words"] + keep
        entry["header_ocr"] = {"words": len(keep), "areas": len(areas)}


def _read_by_ocr(entry, path) -> None:
    n = entry["page"]
    try:
        words, rec = ocr_words(path, n, entry["width"], entry["height"])
    except Exception as e:                          # recorded, never fatal
        entry["needs_ocr"] = True
        entry["ocr"] = {"error": f"{type(e).__name__}: {e}"[:200]}
        return
    for i, w in enumerate(words):
        w["id"] = f"p{n}o{i}"
    entry["words"] = [w for w in entry["words"] if w["origin"] != "text"] + words
    edges = rec.pop("_edges", None)
    if edges:
        # RUN T7: a scan's drawn cells, rebuilt from its ruled lines exactly as
        # a ruled PDF's are (page_model.ruled_cells)
        import page_model as _PM
        entry["edges"] = {"h": edges.get("h") or [], "v": edges.get("v") or []}
        entry["boxes"] = _PM.not_background(_PM.ruled_cells(entry["edges"]),
                                            entry["width"], entry["height"])
        rec["lines_found"] = {"h": len(entry["edges"]["h"]), "v": len(entry["edges"]["v"]),
                              "cells": len(entry["boxes"])}
        if SCAN_STROKES and not _file_draws_lines(entry):
            entry["rules"], entry["strokes"] = scan_strokes(edges)
    entry["ocr"] = rec
    entry["jitter"] = page_jitter(entry)
    entry.pop("needs_ocr", None)


#: RUN T22 step 6: how far a page read from an IMAGE may lie from where the
#: same print lies on the document's other pages. Paper is placed on the glass
#: (or photographed) by hand, so the same running header sits a little higher
#: or lower on each page; the reader states that freedom once, and layout uses
#: it for every page (a text-layer page states nothing: 0, exact).
#: Reason for the size: T21 P4 measured repeated lines on the scan twins at up
#: to 1.5% of the page height apart (the value moved here unchanged from
#: structure_engine's SCAN_DRIFT; its 20% sensitivity check is owed, run 25).
PLACEMENT_JITTER = 0.015
#: ... and its letter heights are measured from ink, not stated: a quarter
SIZE_JITTER = 0.25


def page_jitter(entry) -> dict:
    """{"pos": points, "size": share} - the reader's own uncertainty about
    where a line of this page lies and how tall it is. Layout reads it for
    every page; it never asks where the page came from."""
    return {"pos": PLACEMENT_JITTER * float(entry.get("height") or 792), "size": SIZE_JITTER}


#: RUN T22 step 5: a scan's ruled lines reach layout in the digital schema
#: (`rules`, `strokes`), so the border and rule code is one for both.
#: OFF until its DEV rebuild + checker pass (T22 run 10: twins measured only)
SCAN_STROKES = False
#: the width of a line the reader did not measure (a reading stored before
#: thickness was measured): the thinnest printed rule, "thin" for every
#: consumer (As Printed `_weight` < 1 pt, `rule` style < 1.2 pt)
SCAN_RULE_PT = 0.5


def _file_draws_lines(entry) -> bool:
    """The page's FILE already carries drawn lines (a PDF page with a text
    layer the engine read by OCR still has its vector strokes, with their
    colour and exact width). Those are the better evidence; the reader's
    pixel lines only stand in for a page whose file draws none (T22 run 11:
    a rejected-text-layer page lost its coloured rules to plain pixel ones)."""
    st = entry.get("strokes") or {}
    return bool(entry.get("rules") or st.get("h") or st.get("v") or st.get("outlines"))


#: RUN T23 R2: weight on a scan = measured width minus the page's floor (its
#: thinnest line) minus this many pixels of binarisation. OFF: the median
#: anchor of T22 run 11 (both are reached only with SCAN_STROKES on)
SCAN_WEIGHT_FLOOR = False
SCAN_WEIGHT_QUANTUM = 1.0


def _scan_pixel_pt(edges) -> float:
    """One pixel of the page image, in points: stated by the reader, or (a
    reading stored before it was) the smallest step between two measured
    widths (widths are whole pixels), or the thinnest width itself."""
    px = edges.get("px")
    if isinstance(px, (int, float)) and px > 0:
        return float(px)
    ws = sorted({round(float(t), 2) for t in list(edges.get("hw") or []) + list(edges.get("vw") or [])
                 if isinstance(t, (int, float)) and t > 0})
    # (h widths are in rows, v widths in columns: a step smaller than a
    # share of the thinnest width is the two axes' scales, not a pixel)
    steps = [b - a for a, b in zip(ws, ws[1:]) if ws and b - a > 0.15 * ws[0]]
    return min(steps) if steps else (ws[0] if ws else 0.0)


def scan_strokes(edges) -> tuple:
    """The ruled lines `scan_lines.find` measured on a page image, as a text
    page carries them: `rules` [[x0, x1, top, thickness]] (horizontal only,
    as `_rules`) and `strokes` {"h": [[x0, x1, y, width, colour]], "v": [[y0,
    y1, x, width, colour]], "outlines": []} (as `strokes`). Colour is not
    measured on a scan: None, a plain line. Reading only: the edges and
    boxes the page already had are not touched."""
    hs, vs = edges.get("h") or [], edges.get("v") or []
    hw, vw = edges.get("hw") or [], edges.get("vw") or []
    measured = sorted(float(t) for t in list(hw) + list(vw)
                      if isinstance(t, (int, float)) and t > 0)
    if SCAN_WEIGHT_FLOOR:
        # RUN T23 R2: a pixel width is the printed width PLUS what the page
        # adds to every line (ink spread, blur: the floor, measured as the
        # page's thinnest line) PLUS up to one pixel of binarisation (an edge
        # falls on a pixel boundary by chance). Only what is left after both
        # is printed weight; a line that keeps none is the thinnest rule.
        # (T23 run 5: one printed 0.72 pt rule measured 1-5 px on a photo; the
        # median anchor made it 1.5-2 pt, medium/thick, its twin draws thin.)
        floor = measured[0] if measured else 0.0
        px = _scan_pixel_pt(edges)

        def width(ws, i):
            try:
                t = max(float(ws[i]), 0.0)
            except (IndexError, TypeError, ValueError):
                return SCAN_RULE_PT
            if not t:
                return SCAN_RULE_PT
            return round(max(SCAN_RULE_PT, t - floor - SCAN_WEIGHT_QUANTUM * px), 2)
    else:
        # Ink spread (blur, toner, camera) widens every line on a page by the
        # same amount, so a pixel width is only RELATIVE: the commonest (median)
        # line of the page stands for the thinnest printed rule, and a line twice
        # as wide as it is drawn twice as heavy (T22 run 11: absolute pixel widths
        # turned the hairlines of a scanned statement into medium/thick rules while
        # its digital twin draws them all thin).
        base = measured[len(measured) // 2] if measured else 0.0

        def width(ws, i):
            try:
                t = max(float(ws[i]), 0.0)
            except (IndexError, TypeError, ValueError):
                return SCAN_RULE_PT
            if not t or not base:
                return SCAN_RULE_PT
            return round(SCAN_RULE_PT * t / base, 2)
    st = {"h": [], "v": [], "outlines": []}
    rules = []
    for i, e in enumerate(hs):
        x0, x1, y = float(e[0]), float(e[1]), float(e[2])
        w = width(hw, i)
        st["h"].append([x0, x1, y, w, None])
        rules.append([x0, x1, round(y - w / 2, 1), w])
    for i, e in enumerate(vs):
        st["v"].append([float(e[0]), float(e[1]), float(e[2]), width(vw, i), None])
    return rules, st


def ocr_pages(doc, path) -> int:
    """OCR, from the file, every page of a stored perception still marked
    `needs_ocr`, and the `pictures` of a page of text, each then a page entry
    of its own after it; returns how many pages were read."""
    import picture_text
    done = 0
    for p in list(doc.get("pages") or []):
        if p.get("needs_ocr"):
            _read_by_ocr(p, path)
            if p.get("needs_ocr"):
                continue
        else:
            got = picture_text.read(p, path, ocr_words)
            for q in got:
                q["side_split"] = side_zone(q["words"], q["width"], q["edges"]["v"])
                q["lines"] = _lines_for(q["words"], q["page"], q["side_split"])
            at = next(i for i, o in enumerate(doc["pages"]) if o is p) + 1
            doc["pages"][at:at] = got
            done += bool(got)
            continue
        if LEVEL_ODD_BOXES:
            level_odd_boxes(p["words"])
        p["side_split"] = side_zone(p["words"], p["width"], (p.get("edges") or {}).get("v"))
        p["lines"] = _lines_for(p["words"], p["page"], p["side_split"])
        p.pop("_by_id", None)
        done += 1
    return done


#: RUN T22 step 3: an OCR box twice (or half) its neighbour's height on one
#: printed line is levelled to the neighbour's box at the reader boundary.
#: OFF: T22 run 4 classified the twin regressions, but the DEV checker with it
#: ON shows new breaches on OCR-read documents not yet classified TRUE vs
#: CHECKER (I2 +3, I18 +5, I19 +1; docs/T22_PROGRESS.md run 4). Run 6: the
#: I18 on one DEV pay-stub scan's As Printed is TRUE (a right 4.6 pt box levelled
#: onto a swollen 7.2 pt neighbour joins a heading line to its first record
#: row; the page median, raised by larger fine print, calls 7.2 pt normal).
#: Run 7: fixed (page AND band must agree; passes to a fixed point); twin
#: totals fall with it ON, but the DEV rebuild + checker owed before ON was
#: not run in the step's last run, so it stays OFF (step 3 CAPPED).
LEVEL_ODD_BOXES = False


def level_odd_boxes(words) -> int:
    """RUN T22 step 3 (reading): an OCR word box that is the wrong HEIGHT for
    its line - more than 1.4x or less than 0.7x the height of the word set
    beside it - while its vertical CENTRE stands on that word's centre and
    one box nests inside the other, is a box the reader drew wrong (it took
    in ink from a rule or a neighbouring line, or lost the ascenders): its
    baseline is that wrong height's artefact, and it split one printed line
    in two (`Previous` | `balance`, `122 W` | `Main`, a wrapped `NBR 131`).
    The word takes its neighbour's top, bottom, baseline and size; its x
    and text stay. The neighbour is the nearest word of NORMAL height
    (0.7-1.4x the page's median OCR height) within three median heights to
    the left or right. A large word set on a small word's baseline has a
    centre far from the small word's, so it is never levelled. Decided on
    the original boxes (order-free); returns how many were levelled."""
    ocr = [w for w in words if w.get("origin") == "ocr" and not w.get("turned")]
    sizes = [float(w.get("size") or 0) for w in ocr if w.get("size")]
    if len(sizes) < 3:
        return 0
    m = statistics.median(sizes)

    def nest(a, b):
        return (a["top"] - 1 <= b["top"] and b["bottom"] <= a["bottom"] + 1) or \
            (b["top"] - 1 <= a["top"] and a["bottom"] <= b["bottom"] + 1)

    orig = {id(w): (w["top"], w["bottom"], w["baseline"], w["size"]) for w in ocr}
    # run 7: passes until nothing changes. A word levelled in one pass is a
    # neighbour of ordinary height in the next, so a run of swollen boxes on
    # one printed line (`5 State tax withheld`: the middle word has no
    # ordinary neighbour within reach) is levelled as a whole, never split.
    # Each pass is decided on the boxes as they stand at its start.
    total = 0
    while True:
        todo = _level_pass([w for w in ocr if not w.get("box_levelled")], ocr, m, nest)
        if not todo:
            return total
        for w, box in todo:
            # the box the reader drew stays on the word: a second reading
            # crops the INK, never the levelled line box (ink_boxes)
            w["ink_box"] = orig[id(w)]
            w["top"], w["bottom"], w["baseline"], w["size"] = box
            w["box_levelled"] = True
        total += len(todo)


def _level_pass(cands, ocr, m, nest):
    """One order-free pass of level_odd_boxes: each candidate word and the
    box (top, bottom, baseline, size) it takes."""
    todo = []
    for w in cands:
        s = float(w.get("size") or 0)
        cy = (w["top"] + w["bottom"]) / 2
        # run 7: "normal" and "odder" must hold against BOTH the page median
        # and the words printed in THIS band of the page. The page alone
        # failed where larger print elsewhere raised the median until a
        # swollen box read as normal; the band alone fails where a whole
        # line's boxes swelled together. When the two disagree the reader
        # cannot tell which box is wrong, and both stay as read.
        lm = _local_size(w, ocr, m) if LOCAL_SIZE_REFERENCE else m
        refs = (m, lm)

        def normal(n, refs=refs):
            z = float(n.get("size") or 0)
            return all(0.7 * r <= z <= 1.4 * r for r in refs)

        best = None
        for n in ocr:
            if n is w or not normal(n):
                continue
            gap = max(n["x0"] - w["x1"], w["x0"] - n["x1"])
            if gap < -1.0 or gap > 3 * m:
                continue
            ns = float(n["size"])
            if 0.7 * ns <= s <= 1.4 * ns:
                continue
            # the WRONG box is the odder one: a word of ordinary height is
            # never pulled onto a shrunk or swollen neighbour's box
            if s <= 0 or any(abs(math.log(s / r)) <= abs(math.log(ns / r))
                             for r in refs):
                continue
            if abs((n["top"] + n["bottom"]) / 2 - cy) > 0.35 * m or not nest(w, n):
                continue
            if best is None or gap < best[0]:
                best = (gap, n)
        if best and not _spans_two_lines(w, ocr, normal, m):
            n = best[1]
            todo.append((w, (n["top"], n["bottom"], n["baseline"], n["size"])))
    return todo


#: RUN T22 run 7: level_odd_boxes judges a box against the median height of
#: the words in its own band of the page (_local_size), not the page median.
LOCAL_SIZE_REFERENCE = True


#: the half-height of a word's band, in page-median OCR heights: one height
#: reaches the half-lines above and below its own line (the line unit the
#: levelling already uses), never the next record. Sensitivity 0.8 / 1.2:
#: T22 run 9.
LOCAL_BAND = 1.0


def _local_size(w, ocr, m) -> float:
    """The height a word on this band of the page is printed at: the median
    OCR height of the words whose vertical centre lies within one page-median
    height of this word's centre (its own line and the half-lines above and
    below it), across the page width. Fewer than three such words: the page
    median."""
    cy = (w["top"] + w["bottom"]) / 2
    band = [float(n.get("size") or 0) for n in ocr
            if n.get("size") and abs((n["top"] + n["bottom"]) / 2 - cy) <= LOCAL_BAND * m]
    return statistics.median(band) if len(band) >= 3 else m


@contextlib.contextmanager
def ink_boxes(words):
    """RUN T22 step 3: inside this block every levelled word stands on the box
    the reader drew (`ink_box`), so a stage that crops and READS the page
    again reads the same ink whether or not the line box was levelled; on
    leaving, the levelled box comes back for the line builder."""
    held = [(w, (w["top"], w["bottom"], w["baseline"], w["size"]))
            for w in words or [] if w.get("box_levelled") and w.get("ink_box")]
    for w, _lev in held:
        w["top"], w["bottom"], w["baseline"], w["size"] = w["ink_box"]
    try:
        yield
    finally:
        for w, lev in held:
            w["top"], w["bottom"], w["baseline"], w["size"] = lev


def _spans_two_lines(w, ocr, normal, m) -> bool:
    """A swollen box that reaches over words of normal height on TWO printed
    lines (fine print set closer than the box is tall) cannot say which line
    it belongs to: it is left as read, never levelled onto a guess. The
    lines are the normal words within three median heights left or right
    whose box lies at least half inside this one; two lines = their centres
    more than half a median height apart."""
    cys = []
    for n in ocr:
        if n is w or not normal(n):
            continue
        gap = max(n["x0"] - w["x1"], w["x0"] - n["x1"])
        if gap > 3 * m:
            continue
        inside = min(w["bottom"], n["bottom"]) - max(w["top"], n["top"])
        if inside >= 0.5 * max(n["bottom"] - n["top"], 0.1):
            cys.append((n["top"] + n["bottom"]) / 2)
    return bool(cys) and max(cys) - min(cys) > 0.5 * m


def _lines_for(words, page_no, split=None):
    """Lines, formed separately on each side of a side-panel alley so a
    side note never joins the table row it happens to share a baseline
    with."""
    # OCR boxes jitter by a few points around one printed line (Tesseract
    # boxes the glyphs it saw, not the font's line): half the body size
    ocr = sum(1 for w in words if w.get("origin") == "ocr") > len(words) / 2
    r = 0.5 if ocr else 1 / 3
    if split is None:
        groups = lines_of(words, r)
    else:
        groups = lines_of([w for w in words if w["x1"] <= split], r) +             lines_of([w for w in words if w["x1"] > split], r)
        groups.sort(key=lambda ws: (min(w["top"] for w in ws), min(w["x0"] for w in ws)))
    if ocr:
        groups = [g for ws in groups for g in _unstack(ws)]
        groups.sort(key=lambda ws: (min(w["top"] for w in ws), min(w["x0"] for w in ws)))
    groups = _join_ocr_runs(groups)
    return [line_record(ws, f"p{page_no}l{i}", page_no) for i, ws in enumerate(groups)]


def _join_ocr_runs(groups) -> list:
    """RUN T10 (5.7): two pieces read by OCR printed side by side on one row
    (a logo `ACME` `BANK` whose letters differ in height, so the OCR boxes'
    baselines differ by more than the line tolerance) are ONE run of words:
    both pieces only OCR words, their boxes overlapping by at least 70% of
    the shorter box's height, apart left to right by less than the shorter
    box's height, and no other piece printed between them on that row."""
    def box(ws):
        return (min(w["x0"] for w in ws), max(w["x1"] for w in ws),
                min(w["top"] for w in ws), max(w["bottom"] for w in ws))
    out = [list(g) for g in groups]
    changed = True
    while changed:
        changed = False
        for i, a in enumerate(out):
            if not a or not all(w.get("origin") == "ocr" for w in a):
                continue
            ax0, ax1, at, ab = box(a)
            for j, b in enumerate(out):
                if j == i or not b or not all(w.get("origin") == "ocr" for w in b):
                    continue
                bx0, bx1, bt, bb = box(b)
                if bx0 < ax1:                       # b must start right of a
                    continue
                h = min(ab - at, bb - bt)
                ov = min(ab, bb) - max(at, bt)
                if h <= 0 or ov < 0.7 * h or bx0 - ax1 >= h:
                    continue
                lo, hi = max(at, bt), min(ab, bb)
                between = any(k not in (i, j) and g and any(
                    w["x0"] < bx0 and w["x1"] > ax1 and w["bottom"] > lo and w["top"] < hi
                    for w in g) for k, g in enumerate(out))
                if between:
                    continue
                out[i] = sorted(a + b, key=lambda w: w["x0"])
                out[j] = []
                changed = True
                break
            if changed:
                break
    out = [g for g in out if g]
    out.sort(key=lambda ws: (min(w["top"] for w in ws), min(w["x0"] for w in ws)))
    return out


def _unstack(ws) -> list:
    """RUN T7: an OCR line holding two words that OVERLAP left to right
    (`Item` over `Standard`, both at one left edge) is two printed lines the
    loose OCR tolerance joined: the words are split by their tops into the
    lines they print on. A line with no overlap is returned as it is."""
    ws = sorted(ws, key=lambda w: w["x0"])
    if not any(b["x0"] < a["x1"] - 1.0 for a, b in zip(ws, ws[1:])):
        return [ws]
    rows = []
    for w in sorted(ws, key=lambda w: w["top"]):
        for row in rows:
            apart = all(w["x1"] <= o["x0"] + 1.0 or w["x0"] >= o["x1"] - 1.0 for o in row)
            level = abs(w["baseline"] - statistics.median(o["baseline"] for o in row)) \
                <= 0.5 * max(float(w.get("size") or 8), 4.0)
            if apart and level:
                row.append(w)
                break
        else:
            rows.append([w])
    return [sorted(r, key=lambda w: w["x0"]) for r in rows]


def _mark_fills(page, words) -> None:
    """`on_dark_fill` on every word whose centre lies on a filled shape that
    is not light (white text on a coloured header bar)."""
    fills = []
    for r in getattr(page, "rects", None) or []:
        if not r.get("fill"):
            continue
        col = r.get("non_stroking_color")
        col = [float(col)] if isinstance(col, (int, float)) else             [float(x) for x in col] if isinstance(col, (list, tuple)) else None
        if col and not light(col, 0.6):
            fills.append((float(r["x0"]), float(r["top"]), float(r["x1"]),
                          float(r["bottom"])))
    if not fills:
        return
    for w in words:
        cx, cy = (w["x0"] + w["x1"]) / 2, (w["top"] + w["bottom"]) / 2
        if any(x0 <= cx <= x1 and t <= cy <= b for x0, t, x1, b in fills):
            w["on_dark_fill"] = True


def _edges(page) -> dict:
    """The page's drawn ruling as edges (lines and rectangle sides):
    {"h": [[x0, x1, y]], "v": [[y0, y1, x]]} - the boxes of a form."""
    out = {"h": [], "v": []}
    for e in getattr(page, "edges", None) or []:
        try:
            x0, x1 = float(e["x0"]), float(e["x1"])
            t, b = float(e["top"]), float(e["bottom"])
        except (KeyError, TypeError, ValueError):
            continue
        if abs(b - t) <= 1.0 and x1 - x0 >= 3.0:
            out["h"].append([round(x0, 1), round(x1, 1), round((t + b) / 2, 1)])
        elif abs(x1 - x0) <= 1.0 and b - t >= 3.0:
            out["v"].append([round(t, 1), round(b, 1), round((x0 + x1) / 2, 1)])
    return out


def figures(page, words) -> list:
    """Boxes of CHARTS on a page: [x0, top, x1, bottom]. All of these,
    because a false chart would take real text out of the export:

      * 4+ FILLED curves, touching one another (pie wedges, plotted areas;
        a rounded frame or a highlight is ONE stroked curve, never four
        filled ones), their cluster roughly square (sides within 1:2) and
        0.3%-15% of the page;
      * NO word inside the cluster (a callout bubble holds its text; a chart
        holds none of its labels);
      * at least two short label lines beside it (within the cluster's own
        size) carrying a percent or a figure - a logo drawn in filled curves
        has none."""
    area = float(page.width or 1) * float(page.height or 1)
    cs = [(float(c["x0"]), float(c["top"]), float(c["x1"]), float(c["bottom"]))
          for c in getattr(page, "curves", None) or [] if c.get("fill")]
    cs = [c for c in cs if c[2] - c[0] > 2 and c[3] - c[1] > 2]
    if len(cs) < 4 or len(cs) > 400:
        return []
    parent = list(range(len(cs)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for i in range(len(cs)):
        for j in range(i + 1, len(cs)):
            a, b = cs[i], cs[j]
            if a[0] <= b[2] + 0.5 and b[0] <= a[2] + 0.5 and a[1] <= b[3] + 0.5 and b[1] <= a[3] + 0.5:
                parent[find(i)] = find(j)
    groups = {}
    for i, c in enumerate(cs):
        groups.setdefault(find(i), []).append(c)
    out = []
    for g in groups.values():
        if len(g) < 4:
            continue
        x0, t = min(c[0] for c in g), min(c[1] for c in g)
        x1, b = max(c[2] for c in g), max(c[3] for c in g)
        w, h = x1 - x0, b - t
        if not (0.003 * area <= w * h <= 0.15 * area) or not (0.5 <= w / max(h, 1) <= 2.0):
            continue
        if any(x0 < (wd["x0"] + wd["x1"]) / 2 < x1 and t < (wd["top"] + wd["bottom"]) / 2 < b
               for wd in words):
            continue
        near = [wd for wd in words if x0 - w <= wd["x0"] and wd["x1"] <= x1 + w
                and t - h <= wd["top"] and wd["bottom"] <= b + h]
        labelled = {round(wd["baseline"]) for wd in near if re.search(r"\d%|%|\d", wd["text"])}
        if len(labelled) >= 2:
            out.append([round(x0, 1), round(t, 1), round(x1, 1), round(b, 1)])
    return out


def chart_labels(fig, words) -> list:
    """Word ids of a chart's labels: each run of words on one baseline (gaps
    under twice the text size) lying wholly within the chart's neighbourhood
    (its own size around it), at most six words. A run reaching outside is
    page content sharing the line, and stays."""
    x0, t, x1, b = fig
    w, h = x1 - x0, b - t
    box = (x0 - w, t - h, x1 + w, b + h)
    ws = sorted(words, key=lambda d: (d["baseline"], d["x0"]))
    runs, cur = [], []
    for d in ws:
        if cur and (abs(d["baseline"] - cur[-1]["baseline"]) > 1.5
                    or d["x0"] - cur[-1]["x1"] > 2 * (d.get("size") or 8)):
            runs.append(cur)
            cur = []
        cur.append(d)
    if cur:
        runs.append(cur)
    out = []
    for r in runs:
        if len(r) <= 6 and all(box[0] <= d["x0"] and d["x1"] <= box[2] and box[1] <= d["top"]
                               and d["bottom"] <= box[3] for d in r):
            out += [d["id"] for d in r]
    return out


def _rules(page) -> list:
    """Horizontal strokes (lines, thin rectangles): [x0, x1, y, thickness]."""
    out = []
    for ln in getattr(page, "lines", None) or []:
        if abs(float(ln["top"]) - float(ln["bottom"])) < 1.0:
            out.append([round(float(ln["x0"]), 1), round(float(ln["x1"]), 1),
                        round(float(ln["top"]), 1),
                        round(float(ln.get("linewidth") or 1), 2)])
    for r in getattr(page, "rects", None) or []:
        h = float(r["bottom"]) - float(r["top"])
        if 0 < h <= 3.0 and float(r["x1"]) - float(r["x0"]) > 3 * h:
            out.append([round(float(r["x0"]), 1), round(float(r["x1"]), 1),
                        round(float(r["top"]), 1), round(h, 2)])
    return out


def _safe_rgb(color):
    """`_rgb` for any colour pdfplumber hands over (a bare grey number, a
    pattern name): None when it cannot be read."""
    if isinstance(color, (int, float)):
        color = (float(color),)
    try:
        return _rgb(color)
    except (TypeError, ValueError):
        return None


def _hex(color):
    """A drawn colour as RRGGBB, or None when it is missing."""
    rgb = _safe_rgb(color)
    if not rgb:
        return None
    return "".join(f"{max(0, min(255, round(v * 255))):02X}" for v in rgb)


#: RUN T12 (A9): a stroke whose colour is this close to white is not seen
INVISIBLE_STROKE = 0.97
#: a closed outline smaller than this both ways is a checkbox, not a box
MIN_OUTLINE = 10.0


def strokes(page) -> dict:
    """RUN T12 (A9): what the page DRAWS as lines, for borders as printed:
    {"h": [[x0, x1, y, width, colour]], "v": [[y0, y1, x, width, colour]],
     "outlines": [{x0, top, x1, bottom, source: "outline"}]}.
      * a stroked line;
      * the four sides of a stroked rectangle (a box);
      * a thin FILLED bar (at most 3 pt thick, 3x as long) - a rule;
      * a stroked curve (a rounded box, a card) as the four sides of its
        bounding box - drawn as a plain box - and kept as an outline box.
    The sides of a filled area are NOT strokes (a fill is copied as a fill),
    nor is anything drawn in white, nor a checkbox-sized outline. A width of
    0 is the thinnest line a device draws (0.25 pt here)."""
    out = {"h": [], "v": [], "outlines": []}
    W, H = float(page.width or 0), float(page.height or 0)

    def seen(col):
        rgb = _safe_rgb(col)
        return not (rgb and min(rgb) >= INVISIBLE_STROKE)

    def add_box(x0, t, x1, b, w, col, outline=False):
        if x1 - x0 < MIN_OUTLINE and b - t < MIN_OUTLINE:
            return
        if W and H and (x1 - x0) * (b - t) >= 0.9 * W * H:
            return                                   # the page's own frame
        out["h"] += [[x0, x1, t, w, col], [x0, x1, b, w, col]]
        out["v"] += [[t, b, x0, w, col], [t, b, x1, w, col]]
        if outline:
            out["outlines"].append({"x0": x0, "top": t, "x1": x1, "bottom": b,
                                    "source": "outline"})
    for ln in getattr(page, "lines", None) or []:
        try:
            x0, x1, t, b = (float(ln[k]) for k in ("x0", "x1", "top", "bottom"))
        except (KeyError, TypeError, ValueError):
            continue
        col = ln.get("stroking_color")
        if not seen(col):
            continue
        w = max(0.25, float(ln.get("linewidth") or 0))
        if b - t < 1.0 and x1 - x0 >= 3.0:
            out["h"].append([x0, x1, (t + b) / 2, w, _hex(col)])
        elif x1 - x0 < 1.0 and b - t >= 3.0:
            out["v"].append([t, b, (x0 + x1) / 2, w, _hex(col)])
    for r in getattr(page, "rects", None) or []:
        try:
            x0, x1, t, b = (float(r[k]) for k in ("x0", "x1", "top", "bottom"))
        except (KeyError, TypeError, ValueError):
            continue
        if r.get("stroke") and seen(r.get("stroking_color")):
            add_box(x0, t, x1, b, max(0.25, float(r.get("linewidth") or 0)),
                    _hex(r.get("stroking_color")))
        elif r.get("fill") and seen(r.get("non_stroking_color")):
            h, wd = b - t, x1 - x0
            if 0 < h <= 3.0 and wd >= 3 * h:
                out["h"].append([x0, x1, (t + b) / 2, h, _hex(r.get("non_stroking_color"))])
            elif 0 < wd <= 3.0 and h >= 3 * wd:
                out["v"].append([t, b, (x0 + x1) / 2, wd, _hex(r.get("non_stroking_color"))])
    for c in getattr(page, "curves", None) or []:
        try:
            x0, x1, t, b = (float(c[k]) for k in ("x0", "x1", "top", "bottom"))
        except (KeyError, TypeError, ValueError):
            continue
        if not c.get("stroke") or not seen(c.get("stroking_color")):
            continue
        w = max(0.25, float(c.get("linewidth") or 0))
        if b - t < 1.0 and x1 - x0 >= 3.0:
            out["h"].append([x0, x1, (t + b) / 2, w, _hex(c.get("stroking_color"))])
        elif x1 - x0 < 1.0 and b - t >= 3.0:
            out["v"].append([t, b, (x0 + x1) / 2, w, _hex(c.get("stroking_color"))])
        else:
            add_box(x0, t, x1, b, w, _hex(c.get("stroking_color")), outline=True)
    for k in ("h", "v"):
        # one line drawn in pieces (a rule per table cell) is one stroke:
        # same position, width and colour, the pieces touching
        keep = []
        for e in sorted(out[k], key=lambda e: (round(e[2], 1), e[4] or "", e[0])):
            p_ = keep[-1] if keep else None
            if (p_ is not None and abs(p_[2] - e[2]) <= 0.5 and p_[4] == e[4]
                    and abs(p_[3] - e[3]) <= 0.3 and e[0] <= p_[1] + 1.0):
                p_[1] = max(p_[1], e[1])
                continue
            keep.append(list(e))
        out[k] = [[round(e[0], 1), round(e[1], 1), round(e[2], 1), round(e[3], 2), e[4]]
                  for e in keep]
    return out


# ── 2f storage ───────────────────────────────────────────────────────────────

def pack(doc: dict) -> str:
    """A perception as compact text for the database: `pz1:` + base64 of
    zlib-compressed JSON."""
    raw = json.dumps(doc, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return "pz1:" + base64.b64encode(zlib.compress(raw, 9)).decode("ascii")


def unpack(s) -> Optional[dict]:
    if not s:
        return None
    s = str(s)
    try:
        if s.startswith("pz1:"):
            return json.loads(zlib.decompress(base64.b64decode(s[4:])).decode("utf-8"))
        return json.loads(s)
    except (ValueError, zlib.error):
        return None
