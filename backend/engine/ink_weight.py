"""RUN T16: bold read from the ink, where no font name says it.

A scan has no fonts, and a PDF may hold two fonts of ONE name (regular and
bold, both called `Arial`). The picture of the page still shows it: the
strokes of a bold word are thicker. For every word the stroke thickness is
measured (twice its ink over its outline), divided by the letter height, and
compared with the page's ordinary words; a whole piece of a line is bold or
not, so one thick `M` does not make a word bold.

`mark(image, words, width, height)` sets `bold` on the words and returns how
many were marked. It never unmarks one. A page with too little text, or with
no clear gap between thin and thick, is left as it was.
"""
from __future__ import annotations

import statistics

#: a piece this much thicker than the page's ordinary text is bold
THICKER = 1.22
#: ... this much, when the rest of its line is bold
ROW_THICKER = 1.06
#: fewer words than this say nothing about what is ordinary
MIN_WORDS = 12
#: more bold than this is not "bold", it is the page's ordinary weight
MAX_SHARE = 0.4


def _thickness(ink):
    """Mean stroke thickness, in pixels, of a word's ink mask."""
    import numpy as np
    area = float(ink.sum())
    if area < 12:
        return None
    p = np.pad(ink, 1)
    edges = sum(float(np.abs(np.diff(p.astype("int8"), axis=a)).sum()) for a in (0, 1))
    return 2.0 * area / edges if edges else None


def _pieces(words):
    """The words of each printed line, cut at wide gaps."""
    out = []
    for w in sorted(words, key=lambda w: (round(w["baseline"] / 3), w["x0"])):
        cur = out[-1] if out else None
        size = float(w.get("size") or 10)
        if cur and abs(cur[-1]["baseline"] - w["baseline"]) <= 0.4 * size \
                and -0.5 * size <= w["x0"] - cur[-1]["x1"] <= 0.8 * size:
            cur.append(w)
        else:
            out.append([w])
    return out


def mark(image, words, width, height) -> int:
    import numpy as np
    g = np.asarray(image.convert("L")).astype("int16")
    sx, sy = g.shape[1] / float(width), g.shape[0] / float(height)
    got = {}
    for w in words:
        t = "".join(ch for ch in str(w["text"]) if ch.isalnum())
        if len(t) < 2 or w.get("bold"):
            continue
        box = g[max(0, int(w["top"] * sy)):int(w["bottom"] * sy) + 1, max(0, int(w["x0"] * sx)):int(w["x1"] * sx) + 1]
        if box.size < 40:
            continue
        paper, dark = float(np.percentile(box, 90)), float(np.percentile(box, 4))
        if paper - dark < 60 or paper < 150:             # reversed or faint: not measured
            continue
        ink = box < (paper + dark) / 2
        rows = np.flatnonzero(ink.any(axis=1))
        th = _thickness(ink)
        if th is None or not len(rows):
            continue
        # letter height: the ink's own, less a descender
        tall = float(rows[-1] - rows[0] + 1) * (0.8 if any(c in "gjpqy" for c in w["text"]) else 1.0)
        if not any(c.isupper() or c.isdigit() or c in "bdfhklt" for c in w["text"]):
            tall *= 1.4
        got[id(w)] = (th / max(tall, 1.0), max(len(t), 1), tall)
    if len(got) < MIN_WORDS:
        return 0
    vals = [v for v, n, _t in got.values() for _ in range(min(n, 8))]
    base = statistics.median(vals)
    body = statistics.median(t for _v, _n, t in got.values())
    picked, heavy = [], []
    for piece in _pieces([w for w in words if id(w) in got]):
        n = sum(got[id(w)][1] for w in piece)
        v = sum(got[id(w)][0] * got[id(w)][1] for w in piece) / n
        # large type is drawn thinner for its height: a heading twice the
        # body is compared with what its own size would show
        tall = statistics.median(got[id(w)][2] for w in piece)
        want = base * (THICKER if tall < 1.35 * body else 1.0)
        (picked if n >= 3 and v >= want else heavy).append((piece, v))
    # a row of headings or a total is bold as a row: a piece nearly thick
    # enough, on a line where most of the others are
    for piece, v in list(heavy):
        line = [p for p, _v in picked if abs(p[0]["baseline"] - piece[0]["baseline"]) <= 3]
        rest = [p for p, _v in heavy if p is not piece and abs(p[0]["baseline"] - piece[0]["baseline"]) <= 3]
        if v >= base * ROW_THICKER and len(line) > len(rest):
            heavy.remove((piece, v))
            picked.append((piece, v))
    chosen = [w for piece, _v in picked for w in piece]
    if not chosen or len(chosen) > MAX_SHARE * len(got):
        return 0
    for w in chosen:
        w["bold"] = w["bold_measured"] = True
    return len(chosen)
