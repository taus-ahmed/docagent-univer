"""RUN T21 Phase 4, step 3: what a picture ON a page of text prints.

A page with a text layer is read from that layer, so a form, a check stub or
a table placed on it as a picture was read by nobody: 260 words of a check
stub were in no download. `areas` finds the pictures the layer's
own text does not fill (cheap, at reading time); `read` reads the page by OCR once and
makes a page of its own of each picture's words, origin `ocr`, so it is laid
out, read a second time and marked for review as a scan is, and the page it
stands on is laid out as if the picture were not there.

Not every picture is content. A logo holds a few words, an illustration too
small to be read gives words its own reader is not sure of: those are left
out and listed (`removed`), as the owner's rule for logos and pictures asks.
Content is several lines of sure words with figures or labels among them."""
from __future__ import annotations

import re
import statistics

#: the switch of this step; PERCEPTION_VERSION goes up when it changes
READ = True

#: points: smaller pictures are marks, icons and logos
WIDE, HIGH = 100.0, 36.0
#: share of the page: above it the picture is the page (read as a scan) or
#: its ground
LEAST, MOST = 0.015, 0.85
#: share of a picture the layer's own words cover that makes it a ground the
#: page prints on (a few callouts over a copy of a form do not)
GROUND = 0.25
#: what a picture must print to be content
WORDS, LINES, SURE = 12, 3, 80.0
LOGO = "picture: a logo or an illustration, not read into the sheet"


def areas(pg, words) -> list:
    """[[x0, top, x1, bottom]] of the pictures to read. Strips of one picture
    (a scanner's slices) are one."""
    w, h = float(pg.width), float(pg.height)
    got = []
    for o in getattr(pg, "images", None) or []:
        try:
            b = [max(0.0, float(o["x0"])), max(0.0, float(o["top"])), min(w, float(o["x1"])), min(h, float(o["bottom"]))]
        except (KeyError, TypeError, ValueError):
            continue
        if b[2] - b[0] > 1 and b[3] - b[1] > 1:
            got.append(b)
    got.sort(key=lambda b: (b[1], b[0]))
    merged = True
    while merged:
        merged = False
        for i in range(len(got)):
            for k in range(i + 1, len(got)):
                a, b = got[i], got[k]
                if a[0] <= b[2] + 2 and b[0] <= a[2] + 2 and a[1] <= b[3] + 2 and b[1] <= a[3] + 2:
                    got[i] = [min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3])]
                    del got[k]
                    merged = True
                    break
            if merged:
                break
    return [[round(v, 2) for v in b] for b in got
            if b[2] - b[0] >= WIDE and b[3] - b[1] >= HIGH
            and LEAST <= (b[2] - b[0]) * (b[3] - b[1]) / (w * h) <= MOST
            and sum((x["x1"] - x["x0"]) * (x["bottom"] - x["top"]) for x in words if _in(x, b))
            < GROUND * (b[2] - b[0]) * (b[3] - b[1])]


def _in(w, b) -> bool:
    return b[0] <= (w["x0"] + w["x1"]) / 2 <= b[2] and b[1] <= (w["top"] + w["bottom"]) / 2 <= b[3]


def _edge_in(w, b) -> bool:
    """A word OCR reads of a picture: its centre inside the picture, or a line
    cut by the picture's edge (its centre within half its own height or width
    of the edge). A picture's last printed line often sits on its border, and
    OCR's box runs past it by a point or two; the line was lost (RUN T21 P4).
    Words of the page's own text layer are kept out by the caller."""
    hh = (w["bottom"] - w["top"]) / 2
    hw = min((w["x1"] - w["x0"]) / 2, hh)
    cx, cy = (w["x0"] + w["x1"]) / 2, (w["top"] + w["bottom"]) / 2
    return b[0] - hw <= cx <= b[2] + hw and b[1] - hh <= cy <= b[3] + hh


def _over(a, b) -> bool:
    return a["x0"] < b["x1"] and b["x0"] < a["x1"] and a["top"] < b["bottom"] and b["top"] < a["bottom"]


def content(words) -> bool:
    """Is what OCR read in one picture something a reader would copy?"""
    real = [w for w in words if re.search(r"[^\W_]{2}", w["text"])]
    if len(real) < WORDS:
        return False
    sure = sorted(float(w.get("conf") or 0) for w in real)
    if statistics.median(sure) < SURE or sum(c < 60 for c in sure) > 0.25 * len(sure):
        return False
    if not any(re.search(r"\d|:$", w["text"]) for w in real):
        return False
    lines = []
    for w in sorted(real, key=lambda w: w["bottom"]):
        if not lines or w["bottom"] - lines[-1] > 0.6 * (w["bottom"] - w["top"]):
            lines.append(w["bottom"])
    return len(lines) >= LINES


def read(entry, path, ocr_words) -> list:
    """The pictures of `entry` that print content, each a page entry OF ITS
    OWN to stand right after the page: the same paper and coordinates, only
    the words and the drawn lines of the picture on it. Its number is the
    page's plus a hundredth per picture, so whatever is kept by page number is
    kept apart and int() is the page of the file. Put among the page's own
    words they moved the boxes of a form printed beside the picture. A page
    that cannot be read stays as it was and says so."""
    boxes = entry.pop("pictures", None) or []
    if not boxes:
        return []
    try:
        seen, rec = ocr_words(path, entry["page"], entry["width"], entry["height"])
    except Exception as e:                          # recorded, never fatal
        entry["picture_ocr"] = {"error": type(e).__name__[:80]}
        return []
    layer = list(entry["words"])
    edges = rec.pop("_edges", None) or {}
    rec = {k: v for k, v in rec.items() if k != "edges_error"}
    out, n = [], 0
    for b in boxes:
        ws = [w for w in seen if _edge_in(w, b) and not any(_over(w, v) for v in layer)]
        if not content(ws):
            if ws:
                entry["removed"] = (entry.get("removed") or []) + [
                    {"id": f"p{entry['page']}g{n + i}", "text": w["text"], "reasons": [LOGO],
                     "box": [w["x0"], w["top"], w["x1"], w["bottom"]]} for i, w in enumerate(ws)]
                n += len(ws)
            continue
        out.append(_page(entry, b, ws, rec, edges, n, len(out) + 1))
        n += len(ws)
    entry["picture_ocr"] = {"areas": len(boxes), "words": sum(len(p["words"]) for p in out)}
    return out


def _page(entry, b, ws, rec, edges, n, k) -> dict:
    no = round(entry["page"] + k / 100, 2)
    for i, w in enumerate(ws):
        w["id"], w["page"] = f"p{entry['page']}g{n + i}", no
    got = {"h": [e for e in edges.get("h") or [] if b[1] <= e[2] <= b[3] and e[0] < b[2] and e[1] > b[0]],
           "v": [e for e in edges.get("v") or [] if b[0] <= e[2] <= b[2] and e[0] < b[3] and e[1] > b[1]]}
    import page_model as PM
    chars = sum(len(w["text"]) for w in ws)
    trust = sum(float(w.get("conf") or 0) * len(w["text"]) for w in ws) / max(chars, 1) / 100
    return {"page": no, "picture": b, "width": entry["width"], "height": entry["height"],
            "words": ws, "removed": [], "rules": [], "strokes": None, "edges": got,
            "boxes": PM.not_background(PM.ruled_cells(got), entry["width"], entry["height"]),
            "quality": {"source": "ocr"},
            "ocr": dict(rec, trust=round(trust, 3), words=len(ws),
                        low_confidence_words=sum(float(w.get("conf") or 0) < 60 for w in ws))}


def is_one(page) -> bool:
    """Is this page entry a picture on a page of the file?"""
    return bool(page.get("picture"))


def said(text) -> str:
    """`page 4.01` as a person reads it: `page 4 (picture 1)`."""
    return re.sub(r"\b([Pp]age) (\d+)\.(\d\d?)\b(?!\.?\d)",
                  lambda m: f"{m[1]} {m[2]} (picture {int(m[3].ljust(2, '0'))})", str(text))
