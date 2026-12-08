"""TWO READERS PER VALUE on a page read by a machine (RUN T16, phase 2).

On a scan nothing on the page is text: one reader is the OCR engine (its
words), the other is the model, which reads the page IMAGE and is not shown
the OCR words (`slot_extractor.OcrText`). A value is believed when the two
readings say the same thing:

  agree      the value is spelled, whole, by a run of the page's OCR words
             (or equals a number they print): written normally, at the level
             a value found on a digital page has;
  settled    they differ by a character or two, and a third reading of that
             spot alone, enlarged, says what the model said: written normally;
  differ     anything else: the model's reading is written, UNVERIFIED, with
             reason `readings_disagree:<what the other reader saw>` so the
             cell says both.

A value that fails another check keeps that reason. Nothing here calls a model.
"""
from __future__ import annotations

import re
from typing import Optional

REASON = "readings_disagree"
ALONE = "one_reading_only"
ORIGIN = {"ocr_origin", "pre_ocr_origin"}
#: reasons that only say "the OCR words do not spell the quoted line"
SUPERSEDED = ORIGIN | {"grounding_failed"}
MACHINE = ("ocr", "pre_ocr")


def norm(s) -> str:
    return re.sub(r"[^0-9a-z]+", "", str(s or "").casefold())


_NUM = re.compile(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?|\.\d+")


def number(s) -> Optional[float]:
    """One printed number with its sign, or None (more or less than one)."""
    t = str(s or "").strip()
    found = _NUM.findall(t)
    if len(found) != 1 or re.search(r"[A-Za-z]{4,}", t):
        return None
    v = float(found[0].replace(",", ""))
    neg = bool(re.search(r"^\W*[-−–]", t) or re.search(r"\d\s*[-−–]\s*$", t)
               or re.search(r"\(.*\d.*\)", t))
    return -v if neg and v else v


class Page:
    """The OCR words of one page, as lines."""

    def __init__(self, lines):
        self.lines = [ln for ln in lines if ln]
        self.tokens = [[norm(w["text"]) for w in ln] for ln in self.lines]
        self.numbers = {}
        for ln in self.lines:
            for i, w in enumerate(ln):
                for j in (i + 1, i + 2):
                    run = ln[i:j]
                    if len(run) == j - i and (j == i + 1 or _joins(run)):
                        n = number("".join(x["text"] for x in run))
                        if n is not None:
                            self.numbers.setdefault(round(n, 6), run)

    def spells(self, value) -> bool:
        """The value, whole, is a run of words (over a line end too)."""
        want = norm(value)
        if not want:
            return True
        n = number(value)
        if n is not None:
            return round(n, 6) in self.numbers
        flat = [t for ts in self.tokens for t in ts if t]
        for seq in self.tokens + [flat]:
            for i in range(len(seq)):
                acc, j = "", i
                while j < len(seq) and len(acc) < len(want):
                    acc += seq[j]
                    j += 1
                if acc == want:
                    return True
        return False

    def near(self, value):
        """(text, words) the OCR reads where the value should be, or None."""
        want = norm(value)
        toks = str(value or "").split()
        if len(want) < 3 or not toks:
            return None
        from reading_agreement import _edits
        digits = bool(re.search(r"\d", want))
        cap = 2 if digits else max(2, len(want) // 5)
        best = None
        for ln, ts in zip(self.lines, self.tokens):
            for size in {len(toks), len(toks) + 1, max(1, len(toks) - 1)}:
                for i in range(len(ln) - size + 1):
                    got = "".join(ts[i:i + size])
                    if digits and not re.search(r"\d", got):
                        continue
                    d = _edits(want, got, cap)
                    if d <= cap and (best is None or d < best[0]):
                        best = (d, " ".join(w["text"] for w in ln[i:i + size]), ln[i:i + size])
        return (best[1], best[2]) if best else None


def _joins(run) -> bool:
    """`1,234` `.56`, `$` `12.00`: two OCR words of one printed number."""
    a, b = run
    gap = b["x0"] - a["x1"]
    h = max(1.0, a["bottom"] - a["top"])
    return gap < 0.6 * h and bool(re.search(r"[.,$£€(\-]$", a["text"]) or re.match(r"[.,)\-]", b["text"]))


def _row_anchor(page, row):
    """(index of the printed line that holds most of the row, all of it?) or
    None. Words weigh double: the same figure is printed in many rows."""
    if page is None:
        return None
    vals = [v for k, v in row.items() if not str(k).startswith("_") and str(v or "").strip()
            and not isinstance(v, dict)]
    if len(vals) < 2:
        return None
    if not hasattr(page, "each"):
        page.each = [Page([ln]) for ln in page.lines]
    wt = [2 if number(v) is None and len(re.findall(r"[A-Za-z]", str(v))) >= 3 else 1 for v in vals]
    got = [sum(w for v, w in zip(vals, wt) if p.spells(v)) for p in page.each]
    k = max(range(len(got)), key=got.__getitem__, default=None)
    if k is None or got[k] * 2 <= sum(wt):
        return None
    return k, got[k] == sum(wt)


def _row_pages(pages, rows) -> dict:
    """{id(row): Page of that row's own printed lines}: its line, and - when
    the line does not hold the whole row - the lines around it that are no
    other row's. A row no line holds most of is looked for on the whole page."""
    at = {id(r): _row_anchor(pages.get(r.get("_page")), r) for r in rows if isinstance(r, dict)}
    taken: dict = {}
    for r in rows:
        if isinstance(r, dict) and at.get(id(r)):
            taken.setdefault(r.get("_page"), set()).add(at[id(r)][0])
    out = {}
    for r in rows:
        a = at.get(id(r)) if isinstance(r, dict) else None
        if a is None:
            continue
        pg, (k, whole) = pages[r.get("_page")], a
        mine = [k] if whole else [i for i in range(max(0, k - 1), min(len(pg.lines), k + 3))
                                  if i == k or i not in taken[r.get("_page")]]
        out[id(r)] = Page([pg.lines[i] for i in mine])
    return out


def pages_for(file_path, wanted) -> dict:
    """{page: Page}; a file that cannot be read again answers nothing."""
    if not wanted:
        return {}
    if str(file_path).lower().endswith(".pdf"):
        import geometry_slots as GS
        got = GS.pages_of(file_path, wanted)
        out = {}
        for n, p in got.items():
            by = {w["id"]: w for w in p["words"]}
            lines = [[by[i] for i in ln.get("word_ids") or ln.get("words") or [] if i in by]
                     for ln in p.get("lines") or []]
            out[n] = Page([sorted(ln, key=lambda w: w["x0"]) for ln in lines] or [p["words"]])
        return out
    from core.preprocessor import open_image_bounded
    import ocr_source as O
    words = O.OcrPageSource(open_image_bounded(file_path), page_number=1).words()
    rows = {}
    for w in words:
        rows.setdefault(w["line_id"], []).append(w)
    return {1: Page(list(rows.values()))}


def third_reading(file_path, page_no, words, size) -> str:
    """The spot alone, enlarged, read by the OTHER OCR engine ("" when none
    can). `size` is the page (width, height) its word boxes are in."""
    try:
        import ocr_rapid
        import ocr_source as O
        if not str(file_path).lower().endswith(".pdf"):
            return ""
        img = O.render_pdf_page(file_path, page_no, dpi=400)
        if ocr_rapid.active():
            # the boxes are in the page as it was turned upright
            base = O.render_pdf_page(file_path, page_no)
            _img, _d, applied = ocr_rapid.read(base)
            if applied.get("rotated"):
                img = img.rotate(-applied["rotated"], expand=True, fillcolor="white")
            if applied.get("deskewed"):
                from PIL import Image
                img = img.rotate(applied["deskewed"], resample=Image.BICUBIC, fillcolor="white")
        sx, sy = img.width / size[0], img.height / size[1]
        h = max(w["bottom"] - w["top"] for w in words)
        box = (max(0, int((min(w["x0"] for w in words) - .5 * h) * sx)),
               max(0, int((min(w["top"] for w in words) - .35 * h) * sy)),
               int((max(w["x1"] for w in words) + .5 * h) * sx),
               int((max(w["bottom"] for w in words) + .35 * h) * sy))
        crop = img.crop(box)
        if ocr_rapid.active():
            pt = O._configure()
            import external_tools
            return external_tools.tesseract(pt.image_to_string, crop, config="--psm 7").strip()
        return ""
    except Exception:               # a tie-break that cannot run decides nothing
        return ""


def judge(value, page: Optional[Page], reread=None):
    """("agree" | "settled" | "differ", what the other reader saw)"""
    if page is None:
        return "differ", ""
    if page.spells(value):
        return "agree", ""
    near = page.near(value)
    if near is None:
        return "differ", ""
    # letters only, and the same letters but for an OCR slip: the same words
    if not re.search(r"\d", str(value)) and len(norm(value)) >= 8:
        from reading_agreement import _edits
        if _edits(norm(value), norm(near[0]), 1) <= 1:
            return "agree", ""
    if reread is not None:
        third = reread(near[1])
        if third and (norm(third) == norm(value) if number(value) is None
                      else number(third) is not None and abs(number(third) - number(value)) < 1e-6):
            return "settled", near[0]
    return "differ", near[0]


def _reason(other) -> str:
    return f"{REASON}:{other}" if other else ALONE


def _keep(reasons):
    return [r for r in reasons or [] if r not in SUPERSEDED]


def apply(results, file_path) -> list:
    """Every machine-read value of every result judged, in place."""
    for r in results or []:
        ed = getattr(r, "extracted_data", None)
        if isinstance(ed, dict) and getattr(r, "success", True):
            try:
                _apply_one(ed, file_path)
            except Exception as e:           # the values stay as they were: unverified
                print(f"[READERS] not compared ({type(e).__name__})", flush=True)
    return results


def _apply_one(ed, file_path) -> None:
    if not (ed.get("validation") or {}).get("independent_readers"):
        return                       # the model was shown the OCR words: one reader
    prov = ed.get("field_provenance") or {}
    tables = [(k, rows) for k, rows in ed.items()
              if isinstance(k, str) and k.endswith("_rows") and isinstance(rows, list)]
    wanted = {p.get("page") for p in prov.values() if isinstance(p, dict) and p.get("origin") in MACHINE}
    wanted |= {row.get("_page") for _k, rows in tables for row in rows
               if isinstance(row, dict) and row.get("_origin") in MACHINE}
    if not wanted:
        return
    origins = (ed.get("validation") or {}).get("page_gates") or {}
    nums = sorted({int(n) for n in wanted if n} | {int(n) for n, g in origins.items()
                  if isinstance(g, dict) and g.get("origin") in MACHINE}) or [1]
    pages = pages_for(file_path, nums)
    if not pages:
        return
    sizes = {}
    if str(file_path).lower().endswith(".pdf"):
        import geometry_slots as GS
        sizes = {n: (p["width"], p["height"]) for n, p in GS.pages_of(file_path, nums).items()}
    budget = [24]                                  # third readings per document

    def verdict(value, pg, spot=None):
        ps = [pg] if pg in pages else list(pages)
        if spot is not None:                 # a table cell: on its own row or nowhere
            ps = [pg]
        best = ("differ", "")
        for n in ps:
            def again(words, n=n):
                if budget[0] <= 0 or n not in sizes:
                    return ""
                budget[0] -= 1
                return third_reading(file_path, n, words, sizes[n])
            v = judge(value, spot or pages[n], again)
            if v[0] != "differ":
                return v
            best = v if v[1] or not best[1] else best
        return best

    from app.core.confidence import GROUNDED, HIGH, LOW, UNVERIFIED
    confident = GROUNDED if ed.get("inferred_template") or ed.get("inferred_grid") else HIGH
    val = ed.setdefault("validation", {})
    cmap = val.setdefault("confidence_map", {})
    by_ref = {e.get("ref"): e for e in (ed.get("extracted_data") or {}).values() if isinstance(e, dict)}
    label = {str(f.get("ref")): f.get("row_label") for f in ((ed.get("slot_map") or {}).get("fields") or [])}
    stats = {"agree": 0, "settled": 0, "differ": 0}
    settled_labels = set()
    for ref, v in (ed.get("extracted_fields") or {}).items():
        p = prov.get(ref)
        if not isinstance(p, dict) or p.get("origin") not in MACHINE or not str(v or "").strip():
            continue
        if p.get("machine_read") == "form_field" or cmap.get(ref) in ("edited", "derived"):
            continue
        what, other = verdict(v, p.get("page"))
        stats[what] += 1
        rest = _keep(p.get("review_reasons"))
        if what == "differ":
            rest.append(_reason(other))
            level = LOW if cmap.get(ref) == LOW and len(rest) > 1 else UNVERIFIED
        else:
            p["grounded"] = True
            level = cmap.get(ref) if rest and cmap.get(ref) == LOW else confident
            settled_labels.add(label.get(str(ref)))
        p["two_readings"] = what
        p["review_reasons"], p["review_required"] = rest, bool(rest)
        cmap[ref] = level
        if ref in by_ref:
            by_ref[ref]["confidence"] = level
    for key, rows in tables:
        spots = _row_pages(pages, rows)
        for row in rows:
            if not isinstance(row, dict) or row.get("_origin") not in MACHINE:
                continue
            rest = _keep(row.get("_review_reasons"))
            cells, levels = {}, {}
            spot = spots.get(id(row))
            for c, v in row.items():
                if str(c).startswith("_") or not str(v or "").strip() or isinstance(v, dict):
                    continue
                what, other = ("agree", "") if spot is not None and spot.spells(v) else                     verdict(v, row.get("_page"), spot)
                stats[what] += 1
                if what == "differ":
                    cells[c], levels[c] = [_reason(other)], UNVERIFIED
            row["_row_reasons"], row["_cell_reasons"], row["_cell_levels"] = rest, cells, levels
            row["_review_required"] = bool(rest or cells)
            row["_review_reasons"] = list(dict.fromkeys(rest + [x for xs in cells.values() for x in xs]))
            if not rest:
                row["_confidence"] = confident
                row["_ungrounded"] = []
            else:
                row["_ungrounded"] = [c for c in row.get("_ungrounded") or [] if c in cells]
    flags = val.get("flagged_fields")
    if isinstance(flags, list):
        stale = re.compile(r"could not be grounded|two readings of the image|not found|quoted", re.I)
        val["flagged_fields"] = [f for f in flags if not (
            isinstance(f, dict) and f.get("ref") in settled_labels and stale.search(str(f.get("reason"))))]
        val["flagged_count"] = len(val["flagged_fields"])
    val["two_readings"] = stats
    if not stats["differ"] and ed.get("overall_confidence") == UNVERIFIED:
        ed["overall_confidence"] = confident
    n = sum(stats.values())
    ed.setdefault("validation_notes", []).append(
        f"scanned page: {n - stats['differ']} of {n} value(s) confirmed by a second reading"
        + (f", {stats['differ']} to check" if stats["differ"] else ""))


# ── a hidden or wrong text layer under a picture of the page ────────────────

def layer_disagrees(layer_texts, ocr_texts, least: int = 4) -> bool:
    """The figures (and, when a page prints few, the words) of the text layer
    are mostly NOT what is seen on the page: under 60 % of them are read by
    OCR from its picture."""
    def bag(texts, pat):
        return {norm(x) for t in texts for x in re.findall(pat, str(t))}
    for pat in (r"\d[\d,.]{2,}\d|\d{3,}", r"[A-Za-z]{4,}"):
        a, b = bag(layer_texts, pat), bag(ocr_texts, pat)
        if len(a) >= least and len(b) >= least:
            return len(a & b) < 0.6 * len(a)
    return False


# ── Organized / As Printed: the words of a scan, read a second time ─────────

#: a word the OCR itself was this unsure of, and nobody else reads, is a mark
JUNK_CONF = 60


def _model_texts(ed) -> tuple:
    """({numbers}, {tokens}) the model read from the page images."""
    nums, toks = set(), set()

    def add(v):
        if isinstance(v, (str, int, float)) and not isinstance(v, bool):
            n = number(v)
            if n is not None:
                nums.add(round(abs(n), 6))
            for t in str(v).split():
                toks.add(norm(t))
                n = number(t)
                if n is not None:
                    nums.add(round(abs(n), 6))
    if isinstance(ed, dict):
        for v in (ed.get("extracted_fields") or {}).values():
            add(v)
        for k, rows in ed.items():
            if str(k).endswith("_rows") and isinstance(rows, list):
                for row in rows:
                    for c, v in (row.items() if isinstance(row, dict) else ()):
                        if not str(c).startswith("_"):
                            add(v)
    return nums, toks


def reconcile_perception(perc, path, ed=None) -> dict:
    """Every figure the OCR read on a scanned page is looked for in the
    model's reading, then in a Tesseract reading of the same picture, then in
    a reading of that spot alone. {page: [{"text", "other"}]} for the figures
    nobody else reads; a low-confidence token nobody else reads is taken off
    the page (`removed`, so the Layout check lists it).

    RUN T17: the answer is kept on the page (`doubt`) and answered again from
    there - the job asks, the download only reads. A page no second reader
    can look at (no file, Tesseract read it itself, the tool failed) is NOT a
    page without doubt: every figure the model did not read is doubtful."""
    import ocr_rapid
    out: dict = {}
    pdf = str(path or "").lower().endswith(".pdf")
    if isinstance(ed, dict) and not (ed.get("validation") or {}).get("independent_readers"):
        ed = None                    # the model was shown the OCR words: no second reader
    nums, toks = _model_texts(ed)
    for p in (perc or {}).get("pages") or []:
        if p.get("_second_read"):
            if p.get("doubt"):
                out[p["page"]] = p["doubt"]
            continue
        words = [w for w in p.get("words") or [] if w.get("origin") == "ocr"
                 and not w.get("unverified_header")]
        if not words:
            continue
        doubt = []
        for w in words:
            t = str(w["text"])
            n = number(t)
            if re.search(r"\d", t):
                known = round(abs(n), 6) in nums if n is not None else norm(t) in toks
                if not known:
                    doubt.append(w)
            elif float(w.get("conf", 100)) < JUNK_CONF and norm(t) not in toks:
                doubt.append(w)
        p["_second_read"], p["doubt"] = True, []
        if not doubt:
            continue
        try:
            if not pdf:
                raise LookupError("no file")
            if not ocr_rapid.active() or (p.get("ocr") or {}).get("reader") == "tesseract":
                raise LookupError("Tesseract read the page itself")
            seen = _tesseract_page(path, p)
        except Exception as e:
            print(f"[READERS] page {p['page']}: no second reading ({type(e).__name__})", flush=True)
            p["doubt"] = out[p["page"]] = [{"id": w["id"], "text": w["text"], "other": ""} for w in doubt
                                           if re.search(r"\d", str(w["text"]))]
            continue
        bad, junk = [], set()
        first = {w["id"]: seen["at"](w) for w in doubt}
        left = [w for w in doubt if not _same_reading(w["text"], first[w["id"]])]
        spots = seen["spots"](left)
        for w in left:
            third = spots.get(w["id"], "")
            if _same_reading(w["text"], third):
                continue
            got = next((x for x in (third, first[w["id"]]) if _readable(x)), "")
            legal = re.search(r"\d", str(w["text"]))
            if not legal or (float(w.get("conf", 100)) < JUNK_CONF and number(w["text"]) is None):
                junk.add(w["id"])
            else:
                bad.append({"id": w["id"], "text": w["text"], "other": got})
        if junk:
            _take_off(p, junk)
        if bad:
            p["doubt"] = out[p["page"]] = bad
    return out


def _readable(t) -> bool:
    """Something a person could compare with the page, not a smear."""
    t = str(t or "").strip()
    return bool(re.search(r"\d", t)) and len(t) <= 30 and (
        sum(ch.isalnum() or ch in " .,$€£%()/:-" for ch in t) >= 0.9 * len(t))


def _same_reading(a, b) -> bool:
    na, nb = number(a), number(b)
    if na is not None and nb is not None:
        return abs(abs(na) - abs(nb)) < 1e-6
    return bool(norm(a)) and norm(a) == norm(b)


def _take_off(p, ids) -> None:
    import perception as P
    p["removed"] = (p.get("removed") or []) + [
        {"id": w["id"], "text": w["text"], "reasons": ["a mark on the scan that is not readable text"],
         "box": [w["x0"], w["top"], w["x1"], w["bottom"]]} for w in p["words"] if w["id"] in ids]
    p["words"] = [w for w in p["words"] if w["id"] not in ids]
    p["side_split"] = P.side_zone(p["words"], p["width"], (p.get("edges") or {}).get("v"))
    p["lines"] = P._lines_for(p["words"], p["page"], p["side_split"])
    p.pop("_by_id", None)


def _tesseract_page(path, p) -> dict:
    """Tesseract's reading of the page as RapidOCR turned it upright:
    {"at": word -> text standing on its box, "crop": word -> text of the spot}."""
    import external_tools
    import ocr_rapid
    import ocr_source as O
    img, _d, _a = ocr_rapid.read(O.render_pdf_page(path, p["page"]))
    sx, sy = p["width"] / img.width, p["height"] / img.height
    img = _without_rules(img)
    pt = O._configure()
    from pytesseract import Output
    d = external_tools.tesseract(pt.image_to_data, img, config="--psm 6", output_type=Output.DICT)
    boxes = [(d["left"][i] * sx, d["top"][i] * sy, (d["left"][i] + d["width"][i]) * sx,
              (d["top"][i] + d["height"][i]) * sy, d["text"][i])
             for i in range(len(d["text"])) if str(d["text"][i]).strip()]

    def at(w):
        mid, h = (w["top"] + w["bottom"]) / 2, w["bottom"] - w["top"]
        hit = [b for b in boxes if b[1] - .2 * h <= mid <= b[3] + .2 * h and b[3] - b[1] < 2.5 * h
               and min(b[2], w["x1"]) - max(b[0], w["x0"]) > 0.4 * min(b[2] - b[0], w["x1"] - w["x0"])]
        return " ".join(b[4] for b in sorted(hit))

    def spots(ws):
        """{word id: the text of its spot alone}: the spots, enlarged, one
        under another on sheets of SPOTS_PER_SHEET, read a sheet at a time."""
        from PIL import Image
        out = {}
        for k in range(0, len(ws), SPOTS_PER_SHEET):
            part, y, put = ws[k:k + SPOTS_PER_SHEET], 20, []
            crops = []
            for w in part:
                h = w["bottom"] - w["top"]
                c = img.crop((max(0, int((w["x0"] - .4 * h) / sx)), max(0, int((w["top"] - .2 * h) / sy)),
                              int((w["x1"] + .4 * h) / sx), int((w["bottom"] + .2 * h) / sy))).convert("L")
                crops.append(c.resize((max(1, c.width * 2), max(1, c.height * 2))))
            sheet = Image.new("L", (max(c.width for c in crops) + 80, sum(c.height + 24 for c in crops) + 40), 255)
            for w, c in zip(part, crops):
                sheet.paste(c, (40, y))
                put.append((w["id"], y, y + c.height))
                y += c.height + 24
            try:
                r = external_tools.tesseract(pt.image_to_data, sheet, config="--psm 6", output_type=Output.DICT)
            except Exception:
                continue
            for i, t in enumerate(r["text"]):
                if str(t).strip():
                    mid = r["top"][i] + r["height"][i] / 2
                    hit = next((wid for wid, t0, t1 in put if t0 - 6 <= mid <= t1 + 6), None)
                    if hit is not None:
                        out[hit] = (out.get(hit, "") + " " + str(t)).strip()
        return out
    return {"at": at, "spots": spots}


#: spots read on one sheet
SPOTS_PER_SHEET = 40


def _without_rules(img):
    """The picture with its long drawn lines painted white: a table's rules
    spoil Tesseract's reading of the figures between them."""
    try:
        import cv2
        import numpy as np
        g = np.array(img.convert("L"))
        ink = (g < 170).astype("uint8")
        n = max(60, img.width // 25)
        for k in ((n, 1), (1, n)):
            rule = cv2.morphologyEx(ink, cv2.MORPH_OPEN, np.ones((k[1], k[0]), "uint8"))
            g[cv2.dilate(rule, np.ones((3, 3), "uint8")) > 0] = 255
        from PIL import Image
        return Image.fromarray(g)
    except Exception:
        return img
