"""The second OCR engine behind the reader seam (RUN T16): RapidOCR, the
PP-OCR models run by onnxruntime on the CPU. Installed with pip, models inside
the package, no network.

`read(image)` answers exactly what `pytesseract.image_to_data(..., DICT)`
answers - level, text, conf, left, top, width, height, block/par/line - so
`ocr_source.OcrPageSource` and everything behind it do not know which engine
read the page. It also answers the image the boxes are in: a page scanned a
few degrees crooked is turned upright by the angle its own text lines run at
(the boxes turned with it), because every reader downstream compares heights.

Which engine runs is the setting OCR_ENGINE: `tesseract`, `rapidocr`, or
`auto` (RapidOCR when it is installed, else Tesseract)."""
from __future__ import annotations

import hashlib
import math
import os
import threading
from collections import OrderedDict

#: text lines are found on a copy at most this many pixels on its long side
#: (they are read from the full-size image)
DET_SIDE = 1600
#: below this many degrees a page is not turned
MIN_TURN = 0.15
#: an image narrower than this is enlarged before it is read
MIN_WIDTH = 1600
_LOCK = threading.Lock()
_ENGINE: list = []
_CACHE: "OrderedDict[str, tuple]" = OrderedDict()
CACHE_PAGES = 48
#: the release requirements.txt installs (OCR words differ between releases)
PIN = "3.10.0"


def setting() -> str:
    v = os.environ.get("OCR_ENGINE")
    if not v:
        try:
            from app.config import settings
            v = getattr(settings, "OCR_ENGINE", "auto")
        except Exception:
            v = "auto"
    v = str(v or "auto").strip().lower()
    return v if v in ("tesseract", "rapidocr", "auto") else "auto"


_AVAILABLE: list = []


def installed() -> bool:
    if not _AVAILABLE:
        import scan_worker
        if scan_worker.apart():
            # RUN T18: the pages are read in a process of their own; the
            # server does not load what only that process uses (and is told
            # when it cannot be loaded there)
            from importlib.util import find_spec
            _AVAILABLE.append(all(find_spec(m) for m in ("numpy", "onnxruntime", "rapidocr")))
            return _AVAILABLE[0]
        try:
            import numpy  # noqa: F401
            import onnxruntime  # noqa: F401
            import rapidocr  # noqa: F401
            _AVAILABLE.append(True)
        except Exception:
            _AVAILABLE.append(False)
    return _AVAILABLE[0]


def active() -> bool:
    """RapidOCR reads the pages of this process. `rapidocr` asked for and not
    installed is NOT silently another engine: the page fails by name."""
    s = setting()
    return s == "rapidocr" or (s == "auto" and installed())


def version() -> str:
    from importlib.metadata import version as v
    return v("rapidocr")


class EngineUnavailable(RuntimeError):
    """RapidOCR is installed and cannot be started."""


def threads() -> int:
    """RUN T17: the CPUs this process may really use, at most 4. A container
    sees every CPU of its host: one thread for each made a page take 14 s
    where two took 5 (2 CPUs allowed of 8). `OCR_THREADS` wins when set."""
    raw = (os.environ.get("OCR_THREADS") or "").strip()
    if not raw:
        try:
            from app.config import settings
            raw = str(getattr(settings, "OCR_THREADS", 0) or "")
        except Exception:
            raw = ""
    if raw.isdigit() and int(raw) > 0:
        return int(raw)
    n = os.cpu_count() or 1
    try:
        n = min(n, len(os.sched_getaffinity(0)))
    except AttributeError:
        pass
    try:
        with open("/sys/fs/cgroup/cpu.max", encoding="ascii") as f:
            quota, period = f.read().split()[:2]
        if quota != "max":
            n = min(n, max(1, round(int(quota) / int(period))))
    except (OSError, ValueError):
        pass
    return max(1, min(4, n))


def _engine():
    if not _ENGINE:
        try:
            import logging
            from rapidocr import RapidOCR
            logging.getLogger("RapidOCR").setLevel(logging.ERROR)
            _ENGINE.append(RapidOCR(params={
                "Global.log_level": "error", "Det.limit_side_len": DET_SIDE, "Det.limit_type": "max",
                "EngineConfig.onnxruntime.intra_op_num_threads": threads(),
                "EngineConfig.onnxruntime.inter_op_num_threads": 1}))
        except Exception as e:
            # RUN T17: installed but it does not start (a missing system
            # library, a damaged model): with OCR_ENGINE=auto every page from
            # here on is Tesseract's, and the log says so once
            _AVAILABLE[:] = [False]
            print(f"[OCR] RapidOCR cannot be started ({type(e).__name__}): "
                  + ("Tesseract reads the pages" if setting() == "auto" else "OCR_ENGINE asks for it"), flush=True)
            raise EngineUnavailable(type(e).__name__) from e
    return _ENGINE[0]


def warm() -> bool:
    """Load the models now (at boot, on a thread), so that no page waits for
    them. True when RapidOCR is ready."""
    if not active():
        return False
    try:
        with _LOCK:
            _engine()
        return True
    except EngineUnavailable:
        return False


def _run(arr):
    """[(quad of the line, [(word, score, quad)])]"""
    with _LOCK:
        r = _engine()(arr, return_word_box=True)
    if r is None or r.txts is None:
        return []
    out = []
    for quad, words in zip(r.boxes, r.word_results):
        ws = [(str(w[0]), float(w[1]), [(float(x), float(y)) for x, y in w[2]])
              for w in words if w is not None and len(w) == 3 and str(w[0]).strip() and w[2] is not None]
        if ws:
            out.append(([(float(x), float(y)) for x, y in quad], ws))
    return out


def _angle(lines) -> float:
    """The direction the page's text lines run at, in degrees (weighted
    median over lines at least four times as wide as tall)."""
    a = []
    for q, _w in lines:
        dx, dy = q[1][0] - q[0][0], q[1][1] - q[0][1]
        h = math.hypot(q[3][0] - q[0][0], q[3][1] - q[0][1])
        n = math.hypot(dx, dy)
        if n > 4 * max(h, 1):
            a.append((math.degrees(math.atan2(dy, dx)), n))
    if len(a) < 3:
        return 0.0
    a.sort()
    half, acc = sum(n for _d, n in a) / 2, 0.0
    for d, n in a:
        acc += n
        if acc >= half:
            return d if abs(d) < 20 else 0.0
    return 0.0


def _level(lines, near: float) -> float:
    """The turn at which the page's lines of text fall into the fewest, fullest
    rows: pieces printed on one row stand level only when the page does. A
    detector's boxes round a half-degree slant of a short piece away; the
    pieces of a row, far apart, do not. Searched around `near`."""
    pts = []
    for q, ws in lines:
        x0, y0 = (q[0][0] + q[3][0]) / 2, (q[0][1] + q[3][1]) / 2
        x1, y1 = (q[1][0] + q[2][0]) / 2, (q[1][1] + q[2][1]) / 2
        pts += [(x0, y0), (x1, y1)]
    hs = sorted(math.hypot(q[3][0] - q[0][0], q[3][1] - q[0][1]) for q, _w in lines)
    if len(pts) < 12:
        return near
    bin_h = max(2.0, 0.3 * hs[len(hs) // 2])

    def score(deg):
        t = math.tan(math.radians(deg))
        n = 0.0
        for shift in (0.0, 0.5):
            rows: dict = {}
            for x, y in pts:
                k = math.floor((y - x * t) / bin_h + shift)
                rows[k] = rows.get(k, 0) + 1
            n += sum(c * c for c in rows.values())
        return n
    cand = [near + k * 0.1 for k in range(-20, 21)]
    best = max(cand, key=lambda d: (score(d), -abs(d - near)))
    fine = [best + k * 0.02 for k in range(-5, 6)]
    top = max(score(d) for d in fine)
    good = [d for d in fine if score(d) >= 0.97 * top]
    best = sum(good) / len(good)
    return best if score(best) > 1.06 * score(near) or abs(best - near) < 0.1 else near


def _tight(arr, x0, y0, x1, y1):
    """The word's ink inside the detector's padded box (top, bottom): the
    rows holding dark pixels, a ruled line's row (dark across the box) aside."""
    sub = arr[max(0, int(y0)):int(y1) + 1, max(0, int(x0)):int(x1) + 1]
    if sub.size == 0 or sub.shape[0] < 6:
        return y0, y1
    lo, hi = int(sub.min()), int(sub.max())
    if hi - lo < 40:
        return y0, y1
    frac = (sub < (lo + hi) / 2).mean(axis=1)
    rows = [i for i, f in enumerate(frac) if 0.02 < f < 0.85]
    mid = len(frac) // 2
    rows = [i for i in rows]
    if not rows:
        return y0, y1
    # the run of ink rows around the middle; a gap of up to 15 % is a dot or a comma
    gap = max(2, int(0.15 * len(frac)))
    near = min(rows, key=lambda i: abs(i - mid))
    k = rows.index(near)
    a = b = k
    while a > 0 and rows[a] - rows[a - 1] <= gap:
        a -= 1
    while b < len(rows) - 1 and rows[b + 1] - rows[b] <= gap:
        b += 1
    top, bot = max(0, int(y0)) + rows[a], max(0, int(y0)) + rows[b] + 1
    return (float(top), float(bot)) if bot - top >= 0.3 * (y1 - y0) else (y0, y1)


def _turn_pt(p, c, s, cx, cy):
    x, y = p[0] - cx, p[1] - cy
    return (x * c + y * s + cx, -x * s + y * c + cy)


def _turned(img, rotated, deg):
    """The picture turned upright as `read` turned it."""
    from PIL import Image
    if rotated:
        img = img.rotate(-rotated, expand=True, fillcolor="white")
    if deg:
        # PIL turns anticlockwise for a positive angle; a line whose right end
        # is LOWER (positive deg, y down) is levelled by turning anticlockwise
        img = img.rotate(deg, resample=Image.BICUBIC, expand=False, fillcolor="white")
    return img


def read(image):
    """(image upright, data dict, {"deskewed", "rotated", "upscaled"})."""
    import numpy as np
    from PIL import Image
    if not installed():
        raise EngineUnavailable("OCR_ENGINE is rapidocr and the package is not installed")
    img = image.convert("RGB")
    key = hashlib.sha1(img.tobytes()).hexdigest()
    if key in _CACHE:
        _CACHE.move_to_end(key)
        turn, data, applied = _CACHE[key]
        return _turned(img, *turn), {k: list(v) for k, v in data.items()}, dict(applied)
    applied = {"rotated": 0, "deskewed": 0.0, "upscaled": 1.0}
    up = 1.0
    src = img
    if img.width < MIN_WIDTH:
        up = min(3.0, MIN_WIDTH / img.width)
        src = img.resize((int(img.width * up), int(img.height * up)), Image.LANCZOS)
        applied["upscaled"] = round(up, 2)
    lines = _run(np.asarray(src)[:, :, ::-1])
    tall = sum(1 for q, _w in lines if abs(q[2][1] - q[0][1]) > 1.6 * abs(q[2][0] - q[0][0]))
    if lines and tall > len(lines) / 2:               # fed in sideways
        best = (-1.0, 0, lines)
        for turn in (90, 270):
            t = src.rotate(-turn, expand=True, fillcolor="white")
            got = _run(np.asarray(t)[:, :, ::-1])
            sc = sum(s * len(w) for _q, ws in got for w, s, _b in ws)
            if sc > best[0]:
                best = (sc, turn, got)
        applied["rotated"] = best[1]
        img = img.rotate(-best[1], expand=True, fillcolor="white")
        src = src.rotate(-best[1], expand=True, fillcolor="white")
        lines = best[2]
    deg = _level(lines, _angle(lines))
    if abs(deg) >= MIN_TURN:
        img = _turned(img, 0, deg)
        c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
        cx, cy = src.width / 2, src.height / 2
        lines = [([_turn_pt(p, c, s, cx, cy) for p in q],
                  [(w, sc, [_turn_pt(p, c, s, cx, cy) for p in b]) for w, sc, b in ws]) for q, ws in lines]
        applied["deskewed"] = round(deg, 2)
    grey = np.asarray(img.convert("L"))
    segs = []
    for _q, ws in lines:
        out = []
        for w, sc, b in ws:
            xs, ys = [p[0] / up for p in b], [p[1] / up for p in b]
            x0, x1 = min(xs), max(xs)
            # a quad's own mean edges: turning it never makes the word taller
            y0, y1 = (sum(sorted(ys)[:2]) / 2, sum(sorted(ys)[2:]) / 2)
            y0, y1 = _tight(grey, x0, y0, x1, y1)
            out.append({"text": w, "conf": sc * 100, "x0": x0, "x1": x1, "y0": y0, "y1": y1})
        segs.append(out)
    # one printed line = the segments level with each other
    def mid(seg):
        return sum((w["y0"] + w["y1"]) / 2 for w in seg) / len(seg)

    def tall_of(seg):
        hs = sorted(w["y1"] - w["y0"] for w in seg)
        return hs[len(hs) // 2]
    segs = sorted((s for s in segs if s), key=mid)
    rows: list = []
    for s in segs:
        m, h = mid(s), tall_of(s)
        r = next((r for r in reversed(rows[-4:]) if abs(r["mid"] - m) < 0.45 * min(max(r["h"], h), 2 * min(r["h"], h))
                  and not any(a["x0"] < b["x1"] - 2 and b["x0"] < a["x1"] - 2 for a in s for b in r["words"])), None)
        if r is None:
            rows.append({"mid": m, "h": h, "words": list(s)})
        else:
            n = len(r["words"])
            r["mid"] = (r["mid"] * n + m * len(s)) / (n + len(s))
            r["words"] += s
    rows.sort(key=lambda r: r["mid"])
    for r in rows:
        # RUN T17: a box grown over a ruling above or below its word is as tall
        # as the words beside it, and no taller (it would tear the row in two)
        hs = sorted(w["y1"] - w["y0"] for w in r["words"])
        h = hs[(len(hs) - 1) // 2]
        level = [w for w in r["words"] if w["y1"] - w["y0"] <= 1.4 * h]
        if len(level) < 3 or 2 * len(level) < len(hs):
            continue
        tops, ends = sorted(w["y0"] for w in level), sorted(w["y1"] for w in level)
        top, end = tops[len(tops) // 2], ends[len(ends) // 2]
        for w in r["words"]:
            if w["y1"] - w["y0"] > 1.8 * h and w["y0"] < top + 2 and w["y1"] > end - 2                     and w["x1"] - w["x0"] <= 1.1 * h * len(w["text"]):      # letters as small as theirs: not a stamp
                w["y0"], w["y1"] = top, end
    data = {k: [] for k in ("level", "text", "conf", "left", "top", "width", "height",
                            "block_num", "par_num", "line_num")}
    for n, r in enumerate(rows, 1):
        for w in sorted(r["words"], key=lambda w: w["x0"]):
            for k, v in (("level", 5), ("text", w["text"]), ("conf", round(w["conf"], 1)),
                         ("left", round(w["x0"])), ("top", round(w["y0"])),
                         ("width", max(1, round(w["x1"] - w["x0"]))), ("height", max(1, round(w["y1"] - w["y0"]))),
                         ("block_num", 1), ("par_num", 1), ("line_num", n)):
                data[k].append(v)
    # RUN T17: the TURN is kept, not the turned picture (25-60 MB a page)
    _CACHE[key] = ((applied["rotated"], deg if abs(deg) >= MIN_TURN else 0.0),
                   {k: list(v) for k, v in data.items()}, dict(applied))
    while len(_CACHE) > CACHE_PAGES:
        _CACHE.popitem(last=False)
    return img, data, applied


def read_crop(image) -> tuple:
    """(text, score) of a small crop holding one printed value."""
    import numpy as np
    from PIL import Image
    img = image.convert("RGB")
    if img.height < 64:
        k = 64 / max(1, img.height)
        img = img.resize((max(1, int(img.width * k)), 64), Image.LANCZOS)
    pad = Image.new("RGB", (img.width + 40, img.height + 40), img.getpixel((0, 0)))
    pad.paste(img, (20, 20))
    got = _run(np.asarray(pad)[:, :, ::-1])
    ws = [w for _q, line in sorted(got, key=lambda g: (g[0][0][0])) for w in line]
    if not ws:
        return "", 0.0
    return " ".join(w[0] for w in ws), min(w[1] for w in ws)


def read_lines(images) -> list:
    """[(text, score)] of pictures that each hold ONE printed line, in one
    batch: the recognition model alone, nothing searched for (RUN T21 P4; a
    crop at a time through the whole engine takes many times as long)."""
    import numpy as np
    if not images:
        return []
    try:
        from rapidocr.ch_ppocr_rec.typings import TextRecInput
        arr = [np.asarray(im.convert("RGB"))[:, :, ::-1] for im in images]
        with _LOCK:
            r = _engine()._load_rec_model()(TextRecInput(img=arr, return_word_box=False))
        if r.txts is not None and len(r.txts) == len(images):
            return [(str(t), float(s)) for t, s in zip(r.txts, r.scores)]
    except EngineUnavailable:
        raise
    except Exception:               # another release of the package: the slow way
        pass
    return [read_crop(im) for im in images]
