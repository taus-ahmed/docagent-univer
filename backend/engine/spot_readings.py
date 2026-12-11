"""RUN T21 Phase 4: one figure of a scanned page, read again and again until the
readings settle it. Local OCR only, no model.

A figure two readers read differently used to be left empty. It is never left
empty any more: its spot is cut out of the page and read again

  (a) larger (2x and 3x), by each OCR engine installed;
  (b) levelled, and in other contrasts (stretched grey, black and white);

and the readings vote:

  (c) per character: the readings of the commonest length, position by
      position, each weighted by how sure its reader was;
  (d) by shape: a reading that is no figure, date or code a page could print
      (`535%` beside `535.90` in a column of cents, `07/9391/2019`) has a
      small weight.

Arithmetic (the column's sum, the running balance) is asked by the caller
(`two_readers._proved`), which gets every reading from here.

`settle` answers (text, support, readings): `support` is the share of all the
weight that reads exactly that text. The caller writes it when the share is
large enough, and marks the cell when it is not."""
from __future__ import annotations

import collections
import re

#: heights in pixels the readers see a spot at
SCALES = (2, 3)
#: a first reading is replaced only when MORE than this share of the weight
#: says another: a majority. Measured on the scans' digital twins (run 32,
#: 294 spots with a printed original): 0.6 -> right 247, 0.5 -> 249, no
#: spot made wrong at any share from 0.25 to 0.7; below a majority is not taken
CHANGE = 0.5
#: ... and by at least this many separate readings
VOICES = 3
#: a figure is settled, and needs no mark, at this share and these voices
SETTLED = 0.75

#: the confidence (of 100) from which a well-formed first reading stands
#: against one engine
SOUND = 90

_FIGURE = re.compile(r"[-+(]*[$£€]?\s?[-(]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?[%)\-]?")
_BARE_POINT = re.compile(r"[-(]?[$£€]?\.\d{1,4}[%)-]?")
_DATE = re.compile(r"(\d{1,2})[/.\-](\d{1,2})(?:[/.\-](\d{2}|\d{4}))?")
_ISO = re.compile(r"(\d{4})[/.\-](\d{1,2})[/.\-](\d{1,2})")


def shape(t) -> str:
    """"date", "cents", "figure", "code" or "" (nothing a page prints)."""
    t = str(t or "").strip()
    if not re.search(r"\d", t):
        return ""
    m = _DATE.fullmatch(t)
    if m:
        a, b = int(m[1]), int(m[2])
        return "date" if 1 <= min(a, b) and min(a, b) <= 12 and max(a, b) <= 31 else ""
    m = _ISO.fullmatch(t)
    if m:
        return "date" if 1 <= int(m[2]) <= 12 and 1 <= int(m[3]) <= 31 else ""
    if _FIGURE.fullmatch(t) or _BARE_POINT.fullmatch(t):
        if t.count("(") != t.count(")"):
            return ""
        return "cents" if re.search(r"\.\d{2}\D*$", t) else "figure"
    if re.search(r"[/]", t) and not re.search(r"[A-Za-z]", t):
        return ""                                    # strokes and digits that are no date
    return "code" if re.fullmatch(r"[A-Za-z0-9#][A-Za-z0-9\-./:#*]*", t) else ""


def _clean(t) -> str:
    """A crop's reading without what its border adds (a rule read as a bar,
    stray quotes), and with the spaces OCR puts inside one figure closed."""
    t = str(t or "").replace("−", "-").replace("–", "-").strip()
    t = re.sub(r"^[\s|_'\"`~=:;,\[\]{}‘’“”]+|[\s|_'\"`~=:;,.\[\]{}‘’“”]+$", "", t)
    joined = re.sub(r"(?<=[\d$£€.,/\-])\s+(?=[\d.,/])", "", t)
    t = joined if shape(joined) else t
    # `$1.951.72`: no page groups and ends a figure with the same point; the
    # groups' commas were read as points
    if re.fullmatch(r"[-(]?[$£€]?-?\d{1,3}(?:\.\d{3})+\.\d{2}[)%-]?", t):
        whole, cents = t.rsplit(".", 1)
        t = whole.replace(".", ",") + "." + cents
    return t


def vote(readings, first="", kind="") -> tuple:
    """(text, share of the weight that reads it, number of readings that do).
    `readings`: [(text, weight 0..1, ...)]; `kind` the shape the spot's column
    prints ("" when not known). The winner is one of the readings, or the
    reading every position of the commonest length votes for."""
    heard = []
    for t, w, *_engine in readings:
        t = _clean(t)
        s = shape(t)
        if not t or not re.search(r"\d", t):
            continue
        w = max(0.05, min(1.0, float(w)))
        if not s:
            w *= 0.5
        elif kind and s != kind and not (kind == "figure" and s == "cents"):
            w *= 0.4
        heard.append((t, w))
    if not heard:
        return str(first or ""), 0.0, 0
    total = sum(w for _t, w in heard)
    by_len = collections.Counter()
    for t, w in heard:
        by_len[len(t)] += w
    n = by_len.most_common(1)[0][0]
    rows = [(t, w) for t, w in heard if len(t) == n]
    made = ""
    for i in range(n):
        at = collections.Counter()
        for t, w in rows:
            at[t[i]] += w
        made += at.most_common(1)[0][0]
    whole = collections.Counter()
    for t, w in heard:
        whole[t] += w
    best = whole.most_common(1)[0][0]
    # the composed text counts with the readings one character away from it
    # only when nobody reads it whole and it is a better shape than the best
    text = made if made in whole or (shape(made) and not shape(best)) else best
    if text not in whole:
        near = sum(w for t, w in rows if sum(a != b for a, b in zip(t, text)) <= 1)
        return text, 0.5 * near / total, 0
    return text, whole[text] / total, sum(1 for t, _w in heard if t == text)


def column_kind(word, words) -> str:
    """The shape most figures standing over and under this one print (its
    right or its left edge shared), "" when fewer than three or no majority."""
    got = collections.Counter(s for s in (shape(_clean(t)) for t in _column(word, words)) if s)
    if not got:
        return ""
    s, k = got.most_common(1)[0]
    return s if k >= 3 and k >= 0.7 * sum(got.values()) else ""


def column_sign(word, words) -> str:
    """The currency sign at least four of five figures over and under this
    one print (three or more of them), else ""."""
    col = [t for t in _column(word, words) if shape(_clean(t)) in ("cents", "figure")]
    for sign in "$£€":
        if sum(sign in t for t in col) >= max(3, 0.8 * len(col)):
            return sign
    return ""


def _column(word, words) -> list:
    h = max(1.0, word["bottom"] - word["top"])
    out = []
    for w in words:
        if w["id"] == word["id"] or not re.search(r"\d", str(w["text"])) \
                or abs(w["top"] - word["top"]) < 0.5 * h:
            continue
        if abs(w["x1"] - word["x1"]) < 0.6 * h or abs(w["x0"] - word["x0"]) < 0.4 * h:
            out.append(str(w["text"]))
    return out


def variants(crop) -> list:
    """The spot as several pictures: larger, levelled, in other contrasts."""
    from PIL import Image, ImageOps
    g = crop.convert("L")
    out = []
    for k in SCALES:
        big = g.resize((max(1, g.width * k), max(1, g.height * k)), Image.LANCZOS)
        out.append(big)
        out.append(ImageOps.autocontrast(big, cutoff=2))
    try:
        import cv2
        import numpy as np
        a = np.array(out[2])                          # the 3x picture
        _t, bw = cv2.threshold(a, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        out.append(Image.fromarray(bw))
        out.append(Image.fromarray(cv2.adaptiveThreshold(
            cv2.GaussianBlur(a, (3, 3), 0), 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY,
            max(15, (a.shape[0] // 2) | 1), 12)))
        deg = _tilt(bw)
        if abs(deg) >= 0.7:
            out.append(out[3].rotate(deg, resample=Image.BICUBIC, fillcolor=255))
    except Exception:                                 # no cv2: the grey pictures alone
        pass
    return out


def _tilt(bw) -> float:
    """Degrees the spot's one line runs off level (0.0 when it cannot be said):
    the turn under which the rows of ink are sharpest."""
    import cv2
    import numpy as np
    ink = (bw < 128).astype("uint8") * 255
    h, w = ink.shape
    if w < 2.5 * h or not ink.any():
        return 0.0
    best = (-1.0, 0.0)
    for deg in np.arange(-5, 5.1, 0.5):
        m = cv2.getRotationMatrix2D((w / 2, h / 2), float(deg), 1.0)
        rows = cv2.warpAffine(ink, m, (w, h)).sum(axis=1, dtype="float64")
        sharp = float(((rows[1:] - rows[:-1]) ** 2).sum())
        if sharp > best[0] * (1.02 if deg else 1.0):
            best = (sharp, float(deg))
    return best[1]


def _box(w, words, sx, sy, size) -> tuple:
    """The spot of a word in pixels, a little margin round it, never over the
    word printed beside it (its edge digit would be read as this one's)."""
    h = w["bottom"] - w["top"]
    mid = (w["top"] + w["bottom"]) / 2
    x0, x1 = w["x0"] - .35 * h, w["x1"] + .35 * h
    for v in words:
        if v["id"] == w["id"] or not v["top"] < mid < v["bottom"]:
            continue
        if v["x1"] <= w["x0"] + .2 * h:
            x0 = max(x0, min(w["x0"], (v["x1"] + w["x0"]) / 2))
        elif v["x0"] >= w["x1"] - .2 * h:
            x1 = min(x1, max(w["x1"], (v["x0"] + w["x1"]) / 2))
    return (max(0, int(x0 / sx)), max(0, int((w["top"] - .18 * h) / sy)),
            min(size[0], int(x1 / sx) + 1), min(size[1], int((w["bottom"] + .18 * h) / sy) + 1))


#: the pictures Tesseract is shown (it reads a sheet at a time; grey 2x,
#: stretched grey 3x, the two black-and-white ones)
SHEETS = (0, 3, 4, 5)


def read_spots(img, words, sx, sy, page_words=(), per_sheet=40) -> dict:
    """{word id: [(text, weight, engine)]}: each word's spot cut from `img` (a page
    picture; a word box divided by sx, sy is in its pixels) and read by each
    engine in every variant. Tesseract reads sheets of spots, RapidOCR a spot
    at a time (its pictures one batch, never with another spot's)."""
    from PIL import Image
    import external_tools
    import ocr_rapid
    import ocr_source as O
    spots = {}
    for w in words:
        box = _box(w, page_words or words, sx, sy, img.size)
        if box[2] - box[0] >= 4 and box[3] - box[1] >= 4:
            spots[w["id"]] = variants(img.crop(box))
    out = {i: [] for i in spots}
    if not spots:
        return out
    if ocr_rapid.active():
        # RUN T21 P4: one batch per spot. The model pads every picture of a
        # batch to the widest, so a spot read among the others of its page
        # read differently as soon as another figure was or was not in doubt
        # (`89.86` became `98.8` when a nought beside it was settled)
        try:
            for i, pics in spots.items():
                for t, s in ocr_rapid.read_lines(pics):
                    if t.strip():
                        out[i].append((t, s, "rapid"))
        except Exception:                             # this engine cannot: the other one alone
            pass
    try:
        pt = O._configure()
        from pytesseract import Output
    except Exception:
        return out
    for v in SHEETS:
        ids = [i for i in spots if len(spots[i]) > v]
        for k in range(0, len(ids), per_sheet):
            part = ids[k:k + per_sheet]
            gap = 40
            sheet = Image.new("L", (max(spots[i][v].width for i in part) + 80,
                                    sum(spots[i][v].height + gap for i in part) + gap), 255)
            y, put = gap, []
            for i in part:
                sheet.paste(spots[i][v], (40, y))
                put.append((i, y, y + spots[i][v].height))
                y += spots[i][v].height + gap
            try:
                r = external_tools.tesseract(pt.image_to_data, sheet, config="--psm 6", output_type=Output.DICT)
            except Exception:
                continue
            got = {}
            for j, t in enumerate(r["text"]):
                if not str(t).strip():
                    continue
                mid = r["top"][j] + r["height"][j] / 2
                i = next((i for i, a, b in put if a - 6 <= mid <= b + 6), None)
                if i is not None:
                    got.setdefault(i, []).append((r["left"][j], str(t), max(0.0, float(r["conf"][j])) / 100))
            for i, ws in got.items():
                ws.sort()
                out[i].append((" ".join(t for _x, t, _c in ws), min(c for _x, _t, c in ws), "tesseract"))
    return out


def settle(word, words, readings) -> tuple:
    """(text, support, voices, engines) for one doubtful figure, its first
    reading (at its own confidence) heard with the others; `engines`: how many
    of the OCR engines read exactly that text."""
    own = float(word.get("conf") or 60) / 100
    heard = [(word["text"], own, "first")] + [tuple(r) for r in readings]
    text, share, voices = vote(heard, word["text"], column_kind(word, words))
    sign = column_sign(word, words)
    m = re.fullmatch(r"([5832S])(\d{1,3}(?:,?\d{3})*\.\d{2})", text)
    if sign and m:
        # every figure over and under it begins with the sign and this one
        # with a digit shaped like it
        as_money = sign + m[2]
        if re.fullmatch(r"\D?(?:\d{1,3}(?:,\d{3})*|\d{1,3})\.\d{2}", as_money):
            _t, with_sign, n = vote([(as_money if _clean(t) == text else t, w) for t, w, *_e in heard], as_money, "cents")
            if _t == as_money:
                text, share, voices = as_money, with_sign, n
                # nobody but the column says so: written, never settled
                if not any(_clean(t) == as_money for t, *_r in heard):
                    share = min(share, SETTLED - 0.01)
    return text, share, voices, len({r[2] for r in heard[1:] if len(r) > 2 and _clean(r[0]) == text})


def overrules(first, conf, text, share, voices, engines) -> bool:
    """May the vote replace the first reading? Never with a text that has
    letters (`12b` read `12h`: these engines are sure of digits, not of single
    letters). The same digits in another notation, or the column's sign for a
    digit shaped like it: yes. A first reading that is a figure or a date and
    was read surely falls only to BOTH engines; one engine shown seven
    pictures makes one mistake seven times (`30` read `39`)."""
    if share <= CHANGE or voices < VOICES or re.search(r"[A-Za-z]", text):
        return False
    a, b = re.sub(r"\D", "", str(first)), re.sub(r"\D", "", text)
    if a == b or (text[:1] in "$£€" and a[1:] == b):
        return True
    return engines >= 2 or not shape(str(first).strip()) or float(conf or 0) < SOUND


def settled(share, voices, engines) -> bool:
    """Nothing left to look at: most of the weight, several readings, and both
    engines (one engine shown seven pictures of one spot repeats itself)."""
    return share >= SETTLED and voices >= VOICES and engines >= 2
