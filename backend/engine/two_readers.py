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

#: raised when what `reconcile_perception` writes for a page changes (the
#: checker keeps its result by this number)
READING_VERSION = 7  # 7: the vote replaces a first reading at a majority; the note names the vote (Run T21 P4)
REASON = "readings_disagree"
ALONE = "one_reading_only"
MIXED = "other_row"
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


def mixed_rows(page, rows) -> dict:
    """{index of the row: [columns to doubt]}. RUN T18: each figure and each
    name is on the page, but the page prints the row's figures on the line of
    ANOTHER row's name (the answer slipped a line). The row left without its
    figures is doubted too."""
    if page is None:
        return {}
    if not hasattr(page, "each"):
        page.each = [Page([ln]) for ln in page.lines]
    names, figs = [], []
    for row in rows:
        cells = {c: v for c, v in row.items() if not str(c).startswith("_") and not isinstance(v, dict)
                 and str(v or "").strip()}
        figs.append({c: v for c, v in cells.items() if number(v) is not None})
        names.append({c: v for c, v in cells.items() if c not in figs[-1]
                      and len(re.findall(r"[A-Za-z]", str(v))) >= 4})
    out = {}
    for i, (name, fig) in enumerate(zip(names, figs)):
        if not fig:
            continue
        at = [ln for ln in page.each if all(ln.spells(v) for v in fig.values())]
        if len(at) != 1 or any(at[0].spells(v) for v in name.values()) or (name and not any(
                ln.spells(v) for ln in page.each for v in name.values())):
            continue
        mine = {norm(v) for v in name.values()}
        owners = [j for j in range(len(rows)) if j != i and any(
            norm(v) not in mine and at[0].spells(v) for v in names[j].values())]
        if not owners:
            continue
        out.setdefault(i, []).extend([*name, *fig])
        for j in owners:
            out.setdefault(j, []).extend(names[j])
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
    words = _image_words(file_path)
    rows = {}
    for w in words:
        rows.setdefault(w["line_id"], []).append(w)
    return {1: Page(list(rows.values()))}


def _image_words(file_path) -> list:
    import scan_worker as SW
    if SW.on():
        return SW.call("image_words", file_path, path=file_path)
    from core.preprocessor import open_image_bounded
    import ocr_source as O
    return O.OcrPageSource(open_image_bounded(file_path), page_number=1).words()


def third_reading(file_path, page_no, words, size) -> str:
    """The spot alone, enlarged, read by the OTHER OCR engine ("" when none
    can). `size` is the page (width, height) its word boxes are in."""
    import scan_worker as SW
    if SW.on():
        try:
            return SW.call("third_reading", file_path, page_no, words, size, path=file_path)
        except Exception:           # a tie-break that cannot run decides nothing
            return ""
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
    # RUN T18: the same digits, with a point or a comma lost or misread (`£3.899.76`, `484` for 4.84)
    import third_reader as T
    if T.is_figure(value) and T.well_formed(re.sub(r"(?i)^[a-z]{3}\s*|\s*(?:cr|dr)$", "", str(value).strip())) \
            and T.same_but_marks(near[0], value) and (_malformed(near[0]) or number(near[0]) is None or (
                re.search(r"\.\d{2}\D*$", str(value)) and not re.search(r"[.,]", near[0]))):
        return "settled", near[0]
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
        if what == "differ":                 # RUN T18: a number that proves itself (engine/self_check)
            import self_check
            name = str(label.get(str(ref)) or "")
            if self_check.proves(v, name) and not (other and norm(other) != norm(v) and self_check.proves(other, name)):
                what = "settled"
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
        mixed = {}
        for n in pages:
            here = [r for r in rows if isinstance(r, dict) and r.get("_origin") in MACHINE
                    and r.get("_page") == n]
            mixed.update({id(here[i]): cs for i, cs in mixed_rows(pages[n], here).items()})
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
            for c in mixed.get(id(row), ()):
                cells[c], levels[c] = [MIXED] + [x for x in cells.get(c, ()) if x != MIXED], LOW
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
    """({numbers}, {tokens}, {tokens with their marks}) the model read from
    the page images, and the sums of its columns (a total the page prints)."""
    nums, toks, raw, sums = set(), set(), set(), set()

    def add(v):
        if isinstance(v, (str, int, float)) and not isinstance(v, bool):
            n = number(v)
            if n is not None:
                nums.add(round(abs(n), 6))
            for t in str(v).split():
                toks.add(norm(t))
                raw.add(_bare(t))
                n = number(t)
                if n is not None:
                    nums.add(round(abs(n), 6))
    if isinstance(ed, dict):
        for v in (ed.get("extracted_fields") or {}).values():
            add(v)
        for k, rows in ed.items():
            if str(k).endswith("_rows") and isinstance(rows, list):
                cols: dict = {}
                for row in rows:
                    for c, v in (row.items() if isinstance(row, dict) else ()):
                        if not str(c).startswith("_"):
                            add(v)
                            n = number(v) if isinstance(v, str) else None
                            if n is not None:
                                cols.setdefault(c, []).append(n)
                sums |= {round(abs(sum(x)), 2) for x in cols.values() if len(x) >= 2}
        # RUN T18: a heading or a label the extraction also has is no misreading
        sm = ed.get("slot_map") or {}
        names = [f.get(k) for f in sm.get("fields") or [] for k in ("row_label", "col_header", "section")]
        names += [x for t in sm.get("tables") or [] for x in (
            t.get("name"), t.get("section"), *(c.get("header") or c.get("key") for c in t.get("columns") or []))]
        for x in names:
            toks |= {norm(t) for t in str(x or "").split() if len(norm(t)) >= 3 and not re.search(r"\d", t)}
    nums |= {x for x in sums if x >= 10}
    return nums, toks, raw


def _bare(t) -> str:
    """A word without the marks round it, its own marks kept."""
    return re.sub(r"^\W+|\W+$", "", str(t or "")).casefold()


def _extraction_says(p, ed, words, raw) -> list:
    """[third_reader.Change] for this page; never fatal, the two readings of
    the page then stand alone."""
    if not isinstance(ed, dict):
        return []
    try:
        import third_reader as T
        out = T.changes(T.match(p, ed))
        used = {w["id"] for c in out for w in c.words}
        # the same digits with other marks, wherever the value is printed
        by = {}
        for t in raw:
            if re.search(r"\d\W\d", t) and len(norm(t)) >= 4:
                by.setdefault(norm(t), set()).add(t)
        for w in words:
            t = str(w["text"])
            hit = by.get(norm(t)) or ()
            if w["id"] not in used and len(hit) == 1 and _malformed(t) and _bare(t) not in raw:
                core = re.escape(_bare(t))
                new = re.sub(core, lambda _m: next(iter(hit)), t, count=1, flags=re.I)
                out.append(T.Change([w], new, "marks"))
        return out
    except Exception as e:
        print(f"[READERS] page {p['page']}: extraction not compared ({type(e).__name__})", flush=True)
        return []


def _write(p, chg, why, other="") -> dict:
    """The words of each change written as the extraction reads them."""
    out = {"doubt": [], "gone": set()}
    for c in chg:
        if not c.words:
            w = {**c.like, "id": f"third{p['page']}_{len(p['words'])}", "text": c.text,
                 "x0": c.box[0], "x1": c.box[2], "top": c.box[1], "bottom": c.box[3]}
            w.pop("read_as", None)
            h = c.like["bottom"] - c.like["top"]
            if c.box[3] - c.box[1] > 1.2 * h:       # on its neighbour's line
                w["top"], w["bottom"] = c.like["top"], c.like["bottom"]
            p["words"].append(w)
            old = ""
        else:
            w, rest = c.words[0], c.words[1:]
            old = " ".join(str(x["text"]) for x in c.words)
            w["read_as"], w["text"] = old, c.text
            if c.like is not None and not re.search(r"\d", old):
                w["top"], w["bottom"] = c.like["top"], c.like["bottom"]     # a stamp's word: on the row's own line
                if c.box:
                    w["x0"], w["x1"] = c.box[0], c.box[2]                   # and in its own column
            if rest:
                w["x1"] = max(x["x1"] for x in c.words)
                gone = {x["id"] for x in rest}
                out["gone"] |= gone
                p["words"] = [x for x in p["words"] if x["id"] not in gone]
        out["doubt"].append({"id": w["id"], "text": old, "other": other, "now": c.text, "why": why})
    return out


def _same_text(a, b) -> bool:
    x, y = number(a), number(b)
    return abs(x - y) < 1e-6 if x is not None and y is not None else bool(norm(b)) and norm(a) == norm(b)


def _given(w, words) -> bool:
    """The page's own running balance or difference gives this figure."""
    import self_check as C
    return C.by_arithmetic(w, words)


def _by_the_extraction(p, chg, bad, junk, said) -> list:
    """Where the extraction reads another value than the OCR did: two readers
    of three decide; when all differ the extraction's is written and flagged
    with every reading."""
    by = {b["id"]: b for b in bad}
    for c in chg:
        ids = [w["id"] for w in c.words]
        hit = [by[i] for i in ids if i in by]
        reads = [r for b in hit for r in b.get("readings") or ()]
        joined = " ".join(b.get("other") or "" for b in hit).strip()
        if hit and any(_same_text(c.text, r) or any(_same_text(c.text, q) for q in str(r).split())
                       for r in reads + [joined]):
            got = _write(p, [c], "confirmed")
        elif hit or any(i in junk for i in ids) or not ids or re.search(
                r"[~^\\`]", "".join(str(w["text"]) for w in c.words)):
            w = c.words[0] if c.words else None
            import third_reader as T
            if c.kind == "figure" and T.well_formed(w["text"]) and float(w.get("conf", 100)) >= 90:
                import self_check as C       # a figure read whole and surely stays, unless the page's sums say no
                if not (C.by_arithmetic(w, p["words"], c.text) or C.part_of_a_sum(w, p["words"], c.text)):
                    for b in hit:
                        b["says"] = c.text
                    continue
            got = _write(p, [c], "extraction", joined)
            w = next(x for x in p["words"] if x["id"] == got["doubt"][0]["id"])
            if c.kind in ("figure", "hole") and _given(w, p["words"]):
                got["doubt"][0]["why"] = "proved"
        elif c.kind in ("word", "code"):     # both readings of the page agree; the extraction does not
            bad.append({"id": ids[0], "text": " ".join(str(w["text"]) for w in c.words), "other": "", "says": c.text})
            continue
        elif c.kind == "figure":
            import self_check as C
            w = c.words[0]
            adds = [x for x in (w["text"], c.text)
                    if C.by_arithmetic(w, p["words"], x) or C.part_of_a_sum(w, p["words"], x)]
            if not re.search(r"\d", str(w["text"])):
                got = _write(p, [c], "extraction")
            elif adds == [c.text]:
                got = _write(p, [c], "proved")
            else:                            # the page's own sum settles it, or a person does
                if adds != [w["text"]]:
                    bad.append({"id": ids[0], "text": str(w["text"]), "other": str(w["text"]), "says": c.text})
                continue
        said["doubt"] += got["doubt"]
        said["gone"] |= got["gone"]
        bad = [b for b in bad if b["id"] not in ids]
    return [b for b in bad if b["id"] not in said["gone"]]


def _proved(bad, p, words, said) -> list:
    """Without the figures that prove themselves (engine/self_check)."""
    import self_check as C
    out = []
    for b in bad:
        w = next((x for x in p["words"] if x["id"] == b["id"]), None)
        if w is None or b.get("why") == "ink" or not re.search(r"\d", str(b["text"])):
            out.append(b)
            continue
        h = max(1.0, w["bottom"] - w["top"])
        near = " ".join(str(x["text"]) for x in p["words"] if x["id"] != w["id"] and -2.6 * h < x["top"] - w["top"] < 0.6 * h
                        and x["x0"] < w["x1"] + h)
        reads = [r for r in b.get("readings") or [] if r]
        t, sure = C.choose(b["text"], reads, near)
        if not sure and len(re.sub(r"\D", "", str(b["text"]))) == 4:
            run = sorted((x for x in p["words"] if abs(x["top"] - w["top"]) < 0.5 * h), key=lambda x: x["x0"])
            s = "".join(str(x["text"]) for x in run)
            sure = any(C.iban(m) or (C.proves(m, near)) for m in re.findall(r"[A-Z]{2}\d{2}[A-Z0-9]{11,30}|(?<!\d)\d{13,19}(?!\d)", s))
            t = str(b["text"])
        if not sure and _FIGURE.fullmatch(str(b["text"])):
            adds = lambda x: C.by_arithmetic(w, p["words"], x) or C.part_of_a_sum(w, p["words"], x)
            figs = list(dict.fromkeys([str(b["text"])] + [r for r in reads if _FIGURE.fullmatch(str(r).strip())]))
            good = [x for x in figs if adds(x)]
            if len({number(x) for x in good}) == 1:
                t, sure = good[0], True
        if not sure:
            out.append(b)
        elif t != str(b["text"]):
            w["read_as"], w["text"] = str(b["text"]), t
            said["doubt"].append({"id": w["id"], "text": b["text"], "other": "", "now": t, "why": "proved"})
    return out


def reconcile_perception(perc, path, ed=None) -> dict:
    """Every word the OCR read on a scanned page is looked for in the model's
    reading, then in a Tesseract reading of the same picture, then in a
    reading of that spot alone (`_judge_words`). {page: [{"text", "other"}]}
    for what nobody else reads; a low-confidence mark nobody else reads is
    taken off the page (`removed`, so the Layout check lists it).

    RUN T17: the answer is kept on the page (`doubt`) and answered again from
    there - the job asks, the download only reads. A page no second reader
    can look at (no file, Tesseract read it itself, the tool failed) is NOT a
    page without doubt: every figure the model did not read is doubtful."""
    import ocr_rapid
    out: dict = {}
    pdf = str(path or "").lower().endswith(".pdf")
    if isinstance(ed, dict) and not (ed.get("validation") or {}).get("independent_readers"):
        ed = None                    # the model was shown the OCR words: no second reader
    nums, toks, raw = _model_texts(ed)
    for p in (perc or {}).get("pages") or []:
        if p.get("_second_read"):
            if p.get("doubt"):
                out[p["page"]] = p["doubt"]
            continue
        words = [w for w in p.get("words") or [] if w.get("origin") == "ocr"
                 and not w.get("unverified_header")]
        if not words:
            continue
        p["_second_read"], p["doubt"] = True, []

        def model_knows(w):
            t, n = str(w["text"]), number(w["text"])
            if n is not None and round(abs(n), 6) in nums and not _glued(t) and not _malformed(t):
                return True
            # a figure or a code: the same marks too (RUN T18: `2.419.02` is not 2,419.02)
            return _bare(t) in raw if re.search(r"\d", t) else norm(t) in toks
        # RUN T22 step 3: the readings below crop the INK the reader drew,
        # not a box levelled for the line builder (back before re-lining)
        import perception as P
        ink = P.ink_boxes(p.get("words"))
        ink.__enter__()
        _noughts(words)
        # RUN T18: the extraction as a third reader, where its values are printed
        chg = _extraction_says(p, ed, words, raw)
        here = {w["id"]: c for c in chg for w in c.words}
        said = _write(p, [c for c in chg if c.kind == "marks"], "confirmed")
        if nums:                             # a point lost: 100.00 is what the extraction reads
            import third_reader as T
            more = _write(p, [T.Change([w], o, "marks") for w, o in _lost_points(p["words"], nums) if o
                              and w["id"] not in here and round(abs(number(o) or 0), 6) in nums], "confirmed")
            said["doubt"] += more["doubt"]
        words = [w for w in words if w["id"] not in said["gone"]]
        fixed = {x["id"] for x in said["doubt"]}
        figures = [w for w in words if re.search(r"\d", str(w["text"]))]
        lost = {w["id"]: o for w, o in _lost_points(words, nums) if w["id"] not in fixed}
        ask = [w for w in words if norm(w["text"]) and w["id"] not in fixed and (
            not model_knows(w) or w["id"] in here or w["id"] in lost)]
        # RUN T18: a page the extraction reads otherwise in several places is badly read
        p["poor"] = sum(c.kind != "hole" for c in chg) >= 4
        bad, junk, only, alone = [], set(), None, False
        if ask:
            try:
                if not pdf:
                    raise LookupError("no file")
                if not ocr_rapid.active() or (p.get("ocr") or {}).get("reader") == "tesseract":
                    raise LookupError("Tesseract read the page itself")
                bad, junk, only = _second_look_at(path, p, ask, words, lost)
            except Exception as e:
                print(f"[READERS] page {p['page']}: no second reading ({type(e).__name__})", flush=True)
                alone = True
                bad = [{"id": w["id"], "text": w["text"], "other": ""} for w in figures if w in ask]
        bad = _by_the_extraction(p, [c for c in chg if c.kind != "marks"], bad, junk, said)
        bad = _proved(bad, p, words, said)
        bad = _by_the_vote(bad, p, said)
        bad = _signs_restored(p, bad)
        bad = _by_the_ledger(p, bad)
        bad = _by_the_dates(p, bad)
        ink.__exit__(None, None, None)
        if only is not None:
            _seen_by_the_other(p, only)
        junk -= {x["id"] for x in said["doubt"]}
        cut = _cut_line(p)                   # a line of crumbs: text the edge of the picture cuts off
        junk |= cut
        bad = [b for b in bad if b["id"] not in cut]
        if junk and not alone:
            _take_off(p, junk)
        elif said["doubt"] or any(w.get("read_as") for w in ask + words):
            _relined(p)
        for b in bad:
            b.pop("readings", None)
        bad = bad + [x for x in said["doubt"]]
        if bad:
            p["doubt"] = out[p["page"]] = bad
    return out


def _noughts(words) -> None:
    """RUN T21 P4: `00.0` is no figure a page prints: it is `0.00` with the
    point read one digit late (both engines do it, so no second reading
    disputes it). The value is nought either way; written as printed when the
    page prints figures with two decimals."""
    if not any(re.search(r"\d\.\d{2}\D*$", str(w["text"])) for w in words):
        return
    for w in words:
        m = re.fullmatch(r"([-(]*[$£€]?[-(]?)00\.0([)%-]*)", str(w["text"]))
        if m:
            w["read_as"], w["text"] = str(w["text"]), f"{m[1]}0.00{m[2]}"


def _second_look(path, p, ask, words, lost) -> tuple:
    """(ask, doubtful, marks, figures only the second reader sees): the page
    read by Tesseract and the words of `ask` judged by it. Drawing the page
    and reading it are the work; RUN T18: done in the reading process."""
    seen = _tesseract_page(path, p)
    bad, junk = _judge_words(ask, seen, lost, bool(p.get("poor")))
    _read_again(bad, ask, words, seen, lost)
    return ask, bad, junk, (list(seen["only"](words)) if seen.get("only") else None)


#: figures of one page read again; the rest keep their mark
AGAIN = 80


def _read_again(bad, ask, words, seen, lost=()) -> None:
    """RUN T21 P4: the spot of every figure still in doubt is read again,
    larger and in other contrasts, by both engines (engine/spot_readings);
    `vote` = (text, support, voices, engines), and the readings heard at least
    twice join `readings`, for the sums to choose from. Never fatal: without
    it the two readings stand as they are."""
    if not seen.get("again"):
        return
    by = {w["id"]: w for w in ask}
    todo = [b for b in bad if re.search(r"\d", str(b["text"])) and b["id"] in by and b.get("why") != "ink"][:AGAIN]
    if not todo:
        return
    try:
        import spot_readings as SR
        got = seen["again"]([by[b["id"]] for b in todo], words)
        for b in todo:
            heard = got.get(b["id"]) or []
            if not heard:
                continue
            # what Tesseract read there before, on the page and on the spot
            heard = heard + [(r, 0.6, "tesseract") for r in b.get("readings") or () if r]
            text, share, voices, engines = SR.settle(by[b["id"]], words, heard)
            # every reader loses a faint point alike: that figure is settled
            # only by a reading that has the point
            if b["id"] not in lost or "." in text:
                b["vote"] = (text, round(share, 3), voices, engines)
            texts = [t for t, *_r in heard]
            b["readings"] = list(dict.fromkeys(list(b.get("readings") or ())
                                               + [t for t in texts if texts.count(t) >= 2]))
    except Exception as e:
        print(f"[READERS] spots not read again ({type(e).__name__})", flush=True)


def _by_the_vote(bad, p, said) -> list:
    """What the readings of the spot settle (`vote`): the figure most of them
    read is written; `bad` keeps only what they do not settle, with the first
    reading beside the one written."""
    import spot_readings as SR
    out = []
    for b in bad:
        text, share, voices, engines = b.pop("vote", None) or ("", 0.0, 0, 0)
        w = next((x for x in p["words"] if x["id"] == b["id"]), None)
        old, sure = str(b["text"]), SR.settled(share, voices, engines)
        # a separator printed against the figure (`2026·`) is no part of it and stays
        a, z = re.match(r"[·•‧∙]*", old)[0], re.search(r"[·•‧∙]*$", old)[0]
        text = text and a + text.strip("·•‧∙") + z
        # nor does the colon of the label a figure ends (`VAT 21%:`)
        if text and w is not None and old.endswith(":") and not text.endswith(":") and any(
                re.search(r"[^\W\d_]", str(v["text"])) and abs(v["top"] - w["top"]) < 0.5 * (w["bottom"] - w["top"])
                and 0 <= w["x0"] - v["x1"] < w["bottom"] - w["top"] for v in p["words"]):
            text += ":"
        if w is None or not text or b.get("says") or (
                text != old and not SR.overrules(old, w.get("conf"), text, share, voices, engines)):
            # the cell keeps its first reading; its note still names what
            # the readings of the spot enlarged say, when that is another text
            if text and text != old and text != str(b.get("other") or ""):
                b = {**b, "voted": text, "k": voices}
            out.append(b)
            continue
        if text != old:
            w["read_as"], w["text"] = old, text
        if sure:
            said["doubt"].append({"id": w["id"], "text": old, "other": "", "now": text, "why": "reread", "k": voices})
        elif text != old:
            out.append({**b, "now": text, "why": "best", "k": voices})
        else:
            out.append(b)
    return out


def _second_look_at(path, p, ask, words, lost) -> tuple:
    import scan_worker as SW
    if not SW.on():
        return _second_look(path, p, ask, words, lost)[1:]
    page = {k: p.get(k) for k in ("page", "width", "height", "poor")}
    got, bad, junk, only = SW.call("second_look", str(path), page, ask, words, lost,
                                   path=path, page=int(p["page"]))
    for w, g in zip(ask, got):            # `_judge_words` writes a figure as it is written
        w.update(g)
    return bad, junk, only


#: a word of letters the OCR was this sure of needs no second reader
SURE = 97
#: a page is badly read when this share of its words (and at least four) is
#: read as another, similar word by the second reader
POOR = 0.06


def _judge_words(ask, seen, lost, poor=False) -> tuple:
    """([{"id", "text", "other"}], {ids of marks}) of the words one reader
    alone reads. A figure must be read alike, sign, point and all; a word of
    letters when the OCR was not sure of it, when both other readings say one
    other word, or when the page as a whole is badly read (RUN T17: a garbled
    word is as bad as a garbled figure)."""
    first = {w["id"]: seen["at"](w) for w in ask}
    inked = seen["inked"](ask) if seen.get("inked") else set()
    left = [w for w in ask if w["id"] in lost or w["id"] in inked or not _confirms(w["text"], first[w["id"]])]
    spots = seen["spots"](left) if left else {}
    words = [w for w in ask if not re.search(r"\d", str(w["text"])) and len(norm(w["text"])) >= 4]
    near = sum(1 for w in words if any(_near(w["text"], x) for x in (first[w["id"]], spots.get(w["id"], "")))
               and not _confirms(w["text"], first[w["id"]]) and not _confirms(w["text"], spots.get(w["id"], "")))
    poor = poor or near >= max(4, POOR * len(words))
    bad, junk = [], set()
    for w in left:
        t, third, at = str(w["text"]), spots.get(w["id"], ""), first[w["id"]]
        sure = float(w.get("conf", 100))
        if w["id"] in lost:                  # its neighbours print cents, it does not
            bad.append({"id": w["id"], "text": t, "readings": [third, at], "other": lost[w["id"]] or next(
                (x for x in (third, at) if number(x) is not None and not _same_reading(t, x)), "")})
            continue
        agreed = _confirms(t, third) or _confirms(t, at)
        if w["id"] in inked and not (agreed and len(norm(t)) >= 5 and not re.search(r"\d", t)):
            bad.append({"id": w["id"], "text": t, "other": "" if agreed else next(
                (x for x in (third, at) if _readable(x)), ""), "why": "ink", "readings": [third, at]})
            continue
        if agreed or _faint_point(t, (third, at)):
            continue
        if re.search(r"\d", t):
            fix = _clean_figure(t, (third, at))
            if fix:                          # the same digits, written as a figure is
                w["read_as"], w["text"] = t, fix
                continue
            if sure < JUNK_CONF and number(t) is None and not re.search(r"\d{3}", t) and not _printed(w, ask):
                junk.add(w["id"])
            else:
                bad.append({"id": w["id"], "text": t, "readings": [third, at],
                            "other": next((x for x in (third, at) if _readable(x)), "")})
            continue
        n = norm(t)
        same_other = norm(third) and norm(third) == norm(at) and _near(t, third, 2)
        if sure < JUNK_CONF and (len(n) < 4 or (sure < 50 and not _near(t, third) and not _near(t, at)))                 and not _printed(w, ask):
            junk.add(w["id"])
        elif len(n) >= 2 and (sure < SURE or same_other or (poor and len(n) >= 3)):
            bad.append({"id": w["id"], "text": t, "readings": [third, at], "other": next(
                (x for x in (third, at) if len(x) <= 30 and norm(x) and x.replace(" ", "").isascii()
                 and sum(ch.isalnum() for ch in x) >= 0.8 * len(x.replace(" ", ""))), "")})
    return bad, junk


def _printed(w, words) -> bool:
    """RUN T21 P4 (owner: what the page prints is in the file): a word read
    unsurely is taken off the page as a mark only when it is nothing but one -
    no word or number of four characters, and no word of two or more set close
    beside another on its line. The rest stays, marked."""
    t = str(w["text"])
    n = sum(ch.isalnum() for ch in t)
    if n < 2 or n < 0.7 * len(t):
        return False
    if n >= 4:
        return True
    h = w["bottom"] - w["top"]
    return any(v is not w and abs(v["top"] + v["bottom"] - w["top"] - w["bottom"]) < h
               and max(v["x0"] - w["x1"], w["x0"] - v["x1"]) < h and sum(c.isalnum() for c in str(v["text"])) >= 2
               for v in words)


def _glued(t) -> str:
    """What stands against a figure and is no part of one."""
    return re.sub(r"[\s\d.,()'\u2019\-\u2212\u2013:/|_*\"\u201c\u201d;!~`\[\]%$\u00a3\u20ac#]", "", str(t)).casefold()


def _spelling(t) -> str:
    return re.sub(r"[^0-9a-z.,/:\-]", "", str(t or "").casefold()).strip(".,-:/")


def _confirms(t, other) -> bool:
    """The other reading says this very word: whole, or as one of the words
    it read there. A figure: the same number, nothing glued to it, no sign
    the other saw and this one did not."""
    t, other = str(t), str(other or "")
    if re.match(r"[xX](?=[A-Z][a-z])", t) and re.search(r"[\[({|][xX][\])}|]", other):
        return False                         # a ticked box read as a letter of the word
    if not norm(other):
        return not norm(t)
    for o in [other] + other.split() + [other.replace(" ", "")]:
        if not re.search(r"\d", t):
            if norm(o) == norm(t):
                return True
            continue
        a, b = number(t), number(o)
        if a is not None and b is not None:
            if abs(abs(a) - abs(b)) > 1e-6 or _glued(t) != _glued(o):
                continue
            if b < 0 <= a and not re.search(r"\)\s*$", t):
                continue
            # RUN T21 P4: `00.0` for `0.00` is the same number and not what is
            # printed: a figure with a nought too many needs the same spelling
            if re.match(r"[-($£€]*0\d+\.", t) and _spelling(t) != _spelling(o):
                continue
            # a figure that begins with a digit the other took for a sign
            if re.search(r"[$\u00a3\u20ac]", o) and re.fullmatch(r"\d{5,}", t):
                continue
            return True
        if _malformed(t):
            continue
        if _spelling(t) and _spelling(t).replace(",", ".") == _spelling(o).replace(",", "."):
            return True
    return False


def _faint_point(t, others) -> bool:
    """Another reading has the same digits and no point: a point is lost to a
    bad scan, it is not made by one."""
    return bool(re.fullmatch(r"\d+\.\d{1,2}", str(t))) and any(
        "." not in str(x) and re.sub(r"\W", "", str(x)) == str(t).replace(".", "") for x in others)


def _near(t, other, least=1) -> bool:
    """Another word, spelled almost alike."""
    from reading_agreement import _edits
    n = norm(t)
    for o in [str(other)] + str(other).split():
        m, cap = norm(o), max(least, len(n) // 4)
        if len(n) >= 3 + least and len(m) >= 3 and n != m and _edits(n, m, cap) <= cap:
            return True
    return False


def _malformed(t) -> bool:
    """`1.006.50`, `1,00650`, `13-4.00`: digits and points no figure, date or
    number is printed with."""
    s = re.sub(r"[$\u00a3\u20ac()\s]", "", str(t))
    return bool(re.fullmatch(r"\d{1,3}(?:\.\d{3})+\.\d{2}|\d{1,3}(?:,\d{3})*,\d{4,}|\d+-\d+\.\d{2}"
                             r"|\d{1,3}(?:,\d{3})+,\d{1,2}", s))


_FIGURE = re.compile(r"[-(]?[$\u00a3\u20ac]?\s?-?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?[%)-]?")


def _clean_figure(t, others) -> str:
    """The figure as another reading writes it, when both read the same digits
    and only that one is a figure: `1.006.50` / `1,006.50`, `103.99QR` /
    `103.99`, `S600` / `$600`. "" otherwise."""
    if not (_malformed(t) or (number(t) is not None and _glued(t))):
        return ""
    digits = re.sub(r"\D", "", str(t))
    for o in others:
        for x in [str(o).strip()] + str(o).split():
            if _FIGURE.fullmatch(x) and re.sub(r"\D", "", x) == digits and "." in x + t \
                    and (re.search(r"[.,$\u00a3\u20ac]", x)) \
                    and not (re.search(r"\.\d{2}\W*$", str(t)) and not re.search(r"\.\d{2}\W*$", x)):
                return x
    return ""


def _lost_points(words, nums) -> list:
    """[(word, what it should say or "")]: a whole number standing in a column
    whose other figures all print two decimals has lost its point (`10000`
    under `134.00` and `8.50`). Both readers lose a faint point alike."""
    cents = [w for w in words if re.fullmatch(r"[-($\u00a3\u20ac]*(?:\d{1,3}(?:,\d{3})+|\d+)\.\d{2}[)-]*", str(w["text"]))]
    bare = [w for w in words if re.fullmatch(r"[-($\u00a3\u20ac]*(?:\d{1,3}(?:,\d{3})+|\d{3,})[)-]*", str(w["text"]))
            and len(re.sub(r"\D", "", str(w["text"]))) >= 3]
    out = []
    for w in bare:
        h = max(1.0, w["bottom"] - w["top"])
        col = [c for c in cents if abs(c["x1"] - w["x1"]) < 0.8 * h]
        whole = [b for b in bare if abs(b["x1"] - w["x1"]) < 0.8 * h]
        n = number(w["text"])
        if len(col) >= 3 and len(col) >= 3 * len(whole) and n is not None:
            if round(abs(n), 6) in nums and round(abs(n) / 100, 6) not in nums:
                continue                     # the model reads a whole number too
            out.append((w, f"{abs(n) / 100:,.2f}" if round(abs(n) / 100, 6) in nums else ""))
    # `1.475`, `$4.31875`: money read with a point where its neighbours print
    # a comma. Both readers take a smeared comma for a point alike. A column
    # of unit prices or quantities prints several such figures: none is odd
    odd = [(w, m) for w in words for m in [re.fullmatch(
        r"[-(]*[$£€]?[-(]?([1-9]\d{0,2})\.(\d{3})(\d{2})?[)-]*", str(w["text"]))] if m]
    usual = [w for w in words if re.fullmatch(r"[-($£€]*(?:\d{1,3}(?:,\d{3})+(?:\.\d{2})?|\d+\.\d{2}|\d{2,3})[)-]*", str(w["text"]))]
    if sum("," in str(w["text"]) for w in usual) < 2:
        # no comma on the page to have misread - but `$4.31875` is two points lost
        odd = [(w, m) for w, m in odd if m[3] and re.search(r"[$£€]", str(w["text"]))]
    for w, m in odd:
        h = max(1.0, w["bottom"] - w["top"])

        def beside(ws):
            return sum(abs(x["x1"] - w["x1"]) < 0.8 * h for x in ws)
        money = re.search(r"[$£€]", str(w["text"]))
        if (beside(usual) >= max(3, 1 + beside([x for x, _m in odd])) or (money and len(odd) <= len(usual) // 3))                 and round(float(f"{m[1]}.{m[2]}{m[3] or ''}"), 6) not in nums:
            out.append((w, f"{m[1]},{m[2]}" + (f".{m[3]}" if m[3] else "")))
    return out


#: glyphs a scanned currency sign is read as, when its stroke is taken for a
#: digit (owner S1.3: `$7,187.52` read `87,187.52`; `$6,682.22` read `36,682.22`)
SIGN_AS_DIGIT = "358S"
#: a column "prints its sign" when at least this share of its other figures
#: (and at least three) begin with one
SIGNED_SHARE = 0.8
#: ... and the figure with the extra digit is more than this many times any
#: other figure of the column, while without it it is within this factor of
#: their range (owner S1.3: "ten times its neighbours"; a leading digit
#: multiplies by 10 or more, so 2 leaves a wide margin)
OUTSIZE = 2.0


def _sign_as_digit(words) -> list:
    """RUN T22 step 8 (owner S1.3): [(word, text)] for a figure read WITHOUT
    the currency sign every other figure of its column prints, with one digit
    too many in front where the sign stands, so that it is more than twice
    any other figure of the column while the rest of it is a whole figure of
    the column's size. The digit is the sign: the figure is written with it.
    Shape and column only: no label, no document."""
    money = re.compile(r"([-(]*)([$£€])\s?[-(]?(?:\d{1,3}(?:,\d{3})+|\d+)\.\d{2}[)-]*")
    bare = re.compile(r"([-(]*)([" + SIGN_AS_DIGIT + r"])(\d{1,3}(?:,\d{3})+\.\d{2}|\d{1,3}\.\d{2})([)-]*)")
    signed = [(w, m) for w in words for m in [money.fullmatch(str(w["text"]))] if m]
    out = []
    for w in words:
        m = bare.fullmatch(str(w["text"]))
        if not m:
            continue
        h = max(1.0, w["bottom"] - w["top"])
        # the column's other figures with cents, but not the other candidates
        # (two signs misread in one column do not outvote the rest)
        col = [v for v in words if v is not w and abs(v["x1"] - w["x1"]) < 1.2 * h
               and number(v["text"]) is not None and re.search(r"\d\.\d{2}\W*$", str(v["text"]))
               and not bare.fullmatch(str(v["text"]))]
        mine = [(v, s) for v, s in signed if v is not w and abs(v["x1"] - w["x1"]) < 1.2 * h]
        if len(mine) < 3 or len(mine) < SIGNED_SHARE * len(col):
            continue
        sizes = [abs(number(v["text"]) or 0) for v, _s in mine]
        whole, rest = abs(number(w["text"]) or 0), abs(number(m[3]) or 0)
        if not (whole > OUTSIZE * max(sizes) and min(sizes) / OUTSIZE <= rest <= OUTSIZE * max(sizes)):
            continue
        signs = [s[2] for _v, s in mine]
        out.append((w, f"{m[1]}{max(set(signs), key=signs.count)}{m[3]}{m[4]}"))
    return out


def _signs_restored(p, bad) -> list:
    """`_sign_as_digit` applied to a page: the figure is written with its
    sign and stays MARKED (`best`): the column's shape points to the reading,
    no second reader confirmed it."""
    by = {b["id"]: b for b in bad}
    for w, t in _sign_as_digit([w for w in p.get("words") or [] if w.get("origin") == "ocr"]):
        old = str(w["text"])
        w.setdefault("read_as", old)
        w["text"] = t
        b = by.get(w["id"])
        if b is not None:
            b.update(now=t, why="best")
        else:
            bad.append({"id": w["id"], "text": old, "other": "", "now": t, "why": "best", "k": 0})
    return bad


#: the same figure printed twice: only figures of this many digits and more
#: (a short figure repeats by chance, a long one does not)
SAME_FIGURE_DIGITS = 5
#: RUN T23 R6: a block figure read in several ways enters the ledger with
#: each of its readings (`self_check.by_the_column(values=...)`)
LEDGER_READINGS = True


def _digits(t) -> str:
    return re.sub(r"\D", "", str(t))


def _by_the_ledger(p, bad) -> list:
    """RUN T22 step 8 (owner S1.2, S1.4). A doubtful figure the page's own
    balance-forward block solves (`self_check.by_the_column`) is written as
    solved (`proved`, the arithmetic is the proof). Then a doubtful figure one
    confusable digit from a figure so solved, on the same page, is the same
    figure printed twice: it is written the same way and stays MARKED
    (`same`), because only the repeat, not its own reading, says so."""
    import self_check as C
    words = [w for w in p.get("words") or [] if w.get("origin") == "ocr"]
    by = {b["id"]: b for b in bad}

    def reads(b):
        # a reading of the same figure: as many digits as the word holds
        # (separators and signs a reader drops do not count)
        w = next((x for x in words if x["id"] == b["id"]), None)
        n = len(_digits(w["text"])) if w else 0
        return [str(r) for r in [b.get("text"), b.get("other"), b.get("voted"), b.get("now")]
                + list(b.get("readings") or ()) if r and len(_digits(r)) == n]

    def firm(w):
        b = by.get(w.get("id"))
        return b is None or all(_digits(r) == _digits(w["text"]) for r in reads(b))

    def values(w):
        # RUN T23 R6: a figure read in several ways is each of its readings
        # (its own text first). `reads` keeps readings of as many digits as
        # the figure; a reader that dropped the point still read its cents
        b = by.get(w.get("id"))
        return [int(_digits(r)) / 100 for r in [w["text"]] + (reads(b) if b else []) if _digits(r)]

    solved = []
    for w in words:
        b = by.get(w["id"])
        if b is None or b.get("why") in ("proved", "confirmed"):
            continue
        t = C.by_the_column(w, words, reads(b), firm, values if LEDGER_READINGS else None)
        if t is None:
            continue
        old = str(w["text"])
        w.setdefault("read_as", old)
        w["text"] = t
        b.update(now=t, why="proved")
        solved.append(w)
    for w in words:
        b = by.get(w["id"])
        if b is None or w in solved or b.get("why") in ("proved", "confirmed"):
            continue
        if len(_digits(w["text"])) < SAME_FIGURE_DIGITS:
            continue
        twins = {s["text"] for s in solved if any(C.one_digit_apart(s["text"], r)
                                                  for r in [w["text"]] + reads(b))}
        if len(twins) != 1:
            continue
        t = C.as_figure(number(next(iter(twins))), w["text"]) if number(w["text"]) is not None \
            else next(iter(twins))
        w.setdefault("read_as", str(w["text"]))
        w["text"] = t
        b.update(now=t, why="same")
    return bad


#: RUN T23 R6 (owner S1.3): a doubtful date out of order in its sorted column
#: is put back by one confusable digit (`self_check.by_the_order`)
DATE_ORDER = True


def _by_the_dates(p, bad) -> list:
    """A doubtful date the order of its column places (`self_check.by_the_order`)
    is written so and stays MARKED (`ordered`): the order says which date it
    is, no reader read it."""
    if not DATE_ORDER:
        return bad
    import self_check as C
    words = [w for w in p.get("words") or [] if w.get("origin") == "ocr"]
    by = {b["id"]: b for b in bad}

    def firm(w):
        b = by.get(w.get("id"))
        return b is None or b.get("why") in ("proved", "confirmed")

    for w in words:
        b = by.get(w["id"])
        if b is None or b.get("why") in ("proved", "confirmed"):
            continue
        reads = [r for r in [b.get("other"), b.get("voted"), b.get("now")] + list(b.get("readings") or ()) if r]
        t = C.by_the_order(w, words, reads, firm)
        if t is None:
            continue
        w.setdefault("read_as", str(w["text"]))
        w["text"] = t
        b.update(now=t, why="ordered")
    return bad


def _seen_by_the_other(p, only) -> None:
    """Figures Tesseract reads where RapidOCR read nothing: listed on the
    Layout check, never written into a cell. RUN T21 P4: on a picture on a
    page of text, only those inside the picture (the rest is the page's own
    text, read from its layer)."""
    b = p.get("picture")
    if b:
        only = [(t, x) for t, x in only if b[0] <= (x[0] + x[2]) / 2 <= b[2] and b[1] <= (x[1] + x[3]) / 2 <= b[3]]
    p["removed"] = (p.get("removed") or []) + [
        {"id": f"second{p['page']}_{k}", "text": t, "box": list(box),
         "reasons": ["only the second reading of this picture sees it: compare with the page"]}
        for k, (t, box) in enumerate(only)]


def _relined(p) -> None:
    import perception as P
    p["side_split"] = P.side_zone(p["words"], p["width"], (p.get("edges") or {}).get("v"))
    p["lines"] = P._lines_for(p["words"], p["page"], p["side_split"])
    p.pop("_by_id", None)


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


def _cut_line(p) -> set:
    """The words of a line read as crumbs (`ac t a a t te`): five or more, nearly
    all of one or two letters, no figure. Text the edge of the picture cuts
    through is read so."""
    by = {w["id"]: w for w in p["words"]}
    out = set()
    for ln in p.get("lines") or []:
        ws = [by[i] for i in ln.get("word_ids") or ln.get("words") or [] if i in by]
        few = [w for w in ws if len(norm(w["text"])) <= 2]
        if len(ws) >= 5 and len(few) >= 0.8 * len(ws) and all(w.get("origin") == "ocr" for w in ws) \
                and not any(re.search(r"\d", str(w["text"])) for w in ws) \
                and sum(float(w.get("conf", 100)) for w in ws) < 85 * len(ws):
            out |= {w["id"] for w in ws}
    return out


def _take_off(p, ids) -> None:
    p["removed"] = (p.get("removed") or []) + [
        {"id": w["id"], "text": w["text"], "reasons": ["a mark on the scan that is not readable text"],
         "box": [w["x0"], w["top"], w["x1"], w["bottom"]]} for w in p["words"] if w["id"] in ids]
    p["words"] = [w for w in p["words"] if w["id"] not in ids]
    _relined(p)


def _tesseract_page(path, p) -> dict:
    """Tesseract's reading of the page as RapidOCR turned it upright:
    {"at": word -> text standing on its box, "crop": word -> text of the spot}."""
    import external_tools
    import ocr_rapid
    import ocr_source as O
    img, _d, _a = ocr_rapid.read(O.render_pdf_page(path, int(p["page"])))   # 4.01: a picture on page 4
    sx, sy = p["width"] / img.width, p["height"] / img.height
    colour, img = img, _without_rules(img)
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

    def only(words):
        """[(text, box)]: sure figures standing where the first reader read nothing."""
        for i in range(len(d["text"])):
            t = str(d["text"][i]).strip()
            if float(d["conf"][i] or 0) < 85 or not re.fullmatch(r"[-($]*\d[\d,./-]{2,}[)%]?", t):
                continue
            x0, y0 = d["left"][i] * sx, d["top"][i] * sy
            x1, y1 = x0 + d["width"][i] * sx, y0 + d["height"][i] * sy
            if not any(min(x1, w["x1"]) > max(x0, w["x0"]) and min(y1, w["bottom"]) > max(y0, w["top"])
                       for w in words):
                yield t, (x0, y0, x1, y1)

    def inked(ws):
        return _inked(colour, ws, sx, sy)

    def again(ws, page_words):
        import spot_readings as SR
        return SR.read_spots(colour, ws, sx, sy, page_words)
    return {"at": at, "spots": spots, "only": only, "inked": inked, "again": again}


def _inked(img, words, sx, sy) -> set:
    """Words printed dark that coloured ink runs over - a stamp, a pen, a
    tick. Every reader reads the two together, so agreeing proves nothing.
    (A word on a coloured fill or white on dark is none.) And the stamp's own
    letters, read in pieces (`RECEIVE`, `VED`): the few words of a page that
    are capitals all in colour."""
    import numpy as np
    a, rgb = np.asarray(img.convert("HSV")), np.asarray(img.convert("RGB"))
    out, capitals = set(), []
    for w in words:
        box = (slice(int(w["top"] / sy), int(w["bottom"] / sy) + 1), slice(int(w["x0"] / sx), int(w["x1"] / sx) + 1))
        b = a[box].reshape(-1, 3)
        if len(b):
            colour = ((b[:, 1] > 45) & (b[:, 2] > 110)).mean()
            dark = (b[:, 2] < 110).mean()
            if 0.035 <= colour <= 0.6 and 0.03 <= dark <= 0.3:
                if _ink_apart(rgb[box]) >= INK_APART:
                    out.add(w["id"])
            elif colour >= 0.06 and dark < 0.02 and (b[:, 2] > 200).mean() >= 0.3                     and re.fullmatch(r"[A-Z]{3,}", str(w["text"]).strip(".,:;'`-|/")):
                capitals.append(w["id"])
    return out | set(capitals if len(capitals) <= STAMP_WORDS else ())


#: share of a word's box that ink of another colour must cover on its own
INK_APART = 0.015


def _ink_apart(b) -> float:
    """RUN T21 P4: the share of a word's box (RGB) that is coloured otherwise
    than the paper AND stands apart from the dark print, in strokes. Print
    that is itself in colour, the coloured fringe a screen or a scanner puts
    round black letters and the tint of the paper all have colour over dark
    print; none of them is ink that runs over it."""
    import cv2
    import numpy as np
    h = b.shape[0]
    c = b.astype("int16")
    bright = c.max(axis=2)
    paper = np.median(c[bright >= np.percentile(bright, 60)], axis=0)
    tone = np.stack([c[..., 0] - c[..., 1], c[..., 1] - c[..., 2]], axis=2)
    tone = tone - (paper[0] - paper[1], paper[1] - paper[2])
    other = np.abs(tone).max(axis=2) > 40
    dark = (bright < 110).astype("uint8")
    d = cv2.distanceTransform(1 - dark, cv2.DIST_L2, 3) if dark.any() else np.full(dark.shape, 99.0)
    apart = (other & (bright > 90) & (d > max(1.5, 0.06 * h))).astype("uint8")
    k = max(2, round(h / 16))
    ink = cv2.morphologyEx(apart, cv2.MORPH_OPEN, np.ones((k, k), "uint8"))
    # a fringe is red on one side of a letter and blue on the other, ink is one colour
    t = tone[ink > 0]
    if len(t) and np.abs(t.mean(axis=0)).max() < 0.6 * np.abs(t).mean(axis=0).max():
        return 0.0
    # print that is itself in that colour is no ink over it
    if len(t) and dark.any():
        i, own = t.mean(axis=0), tone[dark > 0].mean(axis=0)
        if np.abs(own).max() > 25 and i @ own > 0.9 * np.linalg.norm(i) * np.linalg.norm(own):
            return 0.0
    return float(ink.mean())


#: more capitals in colour than this on a page are its own printing, no stamp
STAMP_WORDS = 4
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
