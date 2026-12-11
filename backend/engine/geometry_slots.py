"""RUN T7b (stage 3): template slots read from the page GEOMETRY first, on
pages read by OCR (setting GEOMETRY_SLOT_FILL: off | scans | all, default
scans).

`geometry_fill.py` (RUN T7) reads a slot from the PageModel alone: a field's
value right of its label in its own box, a matrix cell where the row label's
line crosses the heading's column, a table's rows under its headings in one
drawn section. Here those readings are merged with the model's answer:

  * a slot geometry fills with HIGH confidence (its label printed once, every
    value word read by OCR at >= OCR_CONF) is used; the model's value, when it
    says something else, is named in a review flag beside the geometry value
    (the geometry value is kept - it is made of page words);
  * a slot geometry could not fill keeps the model's value - unless that value
    is text the page's words do not print (OCR misreads allowed): then it is
    rejected, flagged, never written;
  * a geometry value read with low OCR confidence is used only where the model
    gave nothing, and is UNVERIFIED with a note (never Low only because the
    page has no text layer);
  * an amount whose first character may be a currency sign read as a digit
    (`51,204.60` printed `$1,204.60`) is flagged UNVERIFIED with a note - not
    corrected, not accepted as exact.

Nothing here calls a model; nothing is guessed: every value is page words.
"""
from __future__ import annotations

import re
import threading

import geometry_fill as GF

MODES = ("off", "scans", "all")
#: an OCR word read at this confidence or more is a confident reading
OCR_CONF = 60.0
REVIEW_DISAGREE = "geometry_model_disagree"
_AMOUNT = re.compile(r"^[(\-]?\d{1,3}(?:,\d{3})*(?:\.\d{2})\)?-?$|^[(\-]?\d+\.\d{2}\)?-?$")


def mode() -> str:
    try:
        from app.config import settings
        m = str(getattr(settings, "GEOMETRY_SLOT_FILL", "scans") or "scans").strip().lower()
    except Exception:
        m = "scans"
    return m if m in MODES else "scans"


def wanted_pages(m, page_origins, page_numbers) -> list:
    """The file pages geometry reads first under mode `m`."""
    if m == "off":
        return []
    nums = list(page_numbers or sorted(page_origins or {}))
    if m == "all":
        return nums
    return [n for n in nums if (page_origins or {}).get(n) in ("ocr", "pre_ocr")]


_CACHE = {}
_CACHE_LOCK = threading.Lock()
_READING = {}                              # file -> the lock its one reader holds


def pages_of(file_path, wanted) -> dict:
    """{file page: PageModel page} for the wanted pages (perception, with OCR
    for the pages that need it; read once per file and kept for the next
    record of the same file).

    The records of one file run on worker threads at once
    (DOCUMENT_CONCURRENCY). The read is single-flight: the first thread to
    miss reads the file, the others for the same file wait for that reading
    and share it. An unguarded check-then-read let every thread miss together
    and OCR the whole file once each (3 readings of every scanned page at the
    default concurrency of 3; docs/CI_SPEED_REPORT.md). The result is the
    same dict either way: the pages are only read by the callers."""
    if not wanted:
        return {}
    # RUN T16: the file's own size and time are part of the key (a temporary
    # name is used again), and the answer is never looked up twice (another
    # job's thread may clear the cache in between)
    import os
    try:
        st = os.stat(file_path)
        key = (str(file_path), st.st_size, st.st_mtime_ns)
    except OSError:                        # no key: never kept, never shared
        return _wanted(_read_pages(file_path), wanted)
    with _CACHE_LOCK:
        got = _CACHE.get(key)
        gate = None if got is not None else _READING.setdefault(key, threading.Lock())
    if got is None:
        with gate:
            with _CACHE_LOCK:
                got = _CACHE.get(key)
            if got is None:
                try:
                    got = _read_pages(file_path)
                    with _CACHE_LOCK:
                        _CACHE.clear()     # one file's pages at a time
                        _CACHE[key] = got
                finally:
                    with _CACHE_LOCK:
                        if _READING.get(key) is gate:
                            del _READING[key]
    return _wanted(got, wanted)


def _read_pages(file_path) -> dict:
    """Every page of the file. The scan worker is taken here, inside the gate
    of `pages_of`: a thread waiting for another's reading holds no worker."""
    import perception as P
    import scan_worker as SW
    with SW.hold(file_path):
        return {p["page"]: p for p in P.read_document(file_path, ocr=True)["pages"]}


def _wanted(got, wanted) -> dict:
    return {n: got[n] for n in wanted if n in got}


def compact(t) -> str:
    return re.sub(r"[^0-9a-z]", "", str(t or "").casefold())


def same(a, b) -> bool:
    """Two readings of one value: equal letters and digits (spacing, case,
    punctuation and currency signs aside)."""
    return compact(a) == compact(b)


def _conf_of(page, word_ids):
    by = {w["id"]: w for w in page.get("words") or []}
    cs = [float(by[i]["conf"]) for i in word_ids if i in by and by[i].get("conf") is not None
          and float(by[i]["conf"]) >= 0]
    return min(cs) if cs else None


def sign_as_digit(value) -> str | None:
    """`51,204.60` -> `$1,204.60` when the first character may be a currency
    sign the OCR read as a digit (a 5, 8 or S before a well-formed amount);
    None otherwise."""
    v = str(value or "").strip()
    if len(v) < 5 or v[0] not in "58S" or not _AMOUNT.match(v[1:]):
        return None
    return "$" + v[1:]


#: a value printed this close (x the text size) after a label without a
#: colon is the rest of the label's own phrase (`NET PAY DISTRIBUTION`)
WORD_SPACE = 0.6


def _continues_label(page, label, got) -> bool:
    """The words read as the value follow the printed label at a word space
    and the label has no colon: they continue one phrase (a heading), they
    are not its value."""
    hits = GF.find_phrase(page, label)
    if not hits or not got.get("word_ids"):
        return False
    used = hits[0][1]
    if used[-1]["text"].endswith(":"):
        return False
    by = {w["id"]: w for w in page.get("words") or []}
    first = by.get(got["word_ids"][0])
    if first is None:
        return False
    size = max(float(used[-1].get("size") or 8), 4.0)
    return 0 <= first["x0"] - used[-1]["x1"] <= WORD_SPACE * size


def read_fields(slots, pages) -> dict:
    """{ref: {"value", "page", "word_ids", "high", "conf", "note"}} for every
    field slot whose label geometry finds; a slot whose label is printed
    with nothing beside it is {"value": None, "blank": True, ...}."""
    heads_by_row = {}
    for f in slots.get("fields") or []:
        if f.get("col_header"):
            heads_by_row.setdefault(f.get("row"), []).append(f["col_header"])
    out = {}
    for f in slots.get("fields") or []:
        label = f.get("row_label")
        if not label:
            continue
        hits = []
        for n, p in sorted(pages.items()):
            if f.get("col_header"):
                sib = [h for h in heads_by_row.get(f.get("row"), []) if h != f["col_header"]]
                got = GF.matrix(p, label, f["col_header"], sib)
            else:
                got = GF.field(p, label)
            if got is not None:
                hits.append((n, p, got, len(GF.find_phrase(p, label))))
        if not hits:
            continue
        n, p, got, times = hits[0]
        # printed once: a field's label; a matrix cell is placed by its row
        # label AND its column heading together, so one page is enough
        once = len(hits) == 1 and (times == 1 or bool(f.get("col_header")))
        if not got.get("value"):
            out[f["ref"]] = {"value": None, "blank": True, "page": n, "word_ids": [],
                             "high": False, "conf": None, "note": ""}
            continue
        if not compact(got["value"]):
            continue                   # no letter or digit (`§`, `—`): not a value
        if not f.get("col_header") and _continues_label(p, label, got):
            continue
        # a reading that prints ANOTHER slot's label ran on past its own
        # value into the next box: geometry could not read this slot
        others = [compact(x.get("row_label")) for x in slots.get("fields") or []
                  if x.get("row_label") and compact(x.get("row_label")) != compact(label)]
        if any(len(o) >= 4 and o in compact(got["value"]) for o in others):
            continue
        conf = _conf_of(p, got.get("word_ids") or [])
        note = ""
        alt = sign_as_digit(got["value"].split()[0])
        if alt:
            note = (f"the first character of {got['value'].split()[0]!r} may be a currency "
                    f"sign read as a digit ({alt}) - check the page")
        sure = once and (conf is None or conf >= OCR_CONF)
        high = sure and not alt
        if not sure:
            note = ""                  # an unsure reading carries no claim at all
        out[f["ref"]] = {"value": got["value"], "page": n, "word_ids": got.get("word_ids") or [],
                         "high": high, "conf": conf, "note": note, "blank": False}
    return out


def read_bands(slots, pages, table_headers) -> dict:
    """{band name: [{"cells": {key: value}, "page", "word_ids", "conf"}]} for
    every band whose headings geometry finds in one drawn section."""
    out, seen = {}, {}
    for t in slots.get("tables") or []:
        if t.get("orientation") == "columns":
            continue
        cols = t.get("columns") or []
        heads = [c.get("header") for c in cols]
        keys = table_headers(t)
        if not heads or any(not h for h in heads):
            continue
        k = tuple(heads)
        occ = seen.get(k, 0)
        seen[k] = occ + 1
        for n, p in sorted(pages.items()):
            rows = GF.band(p, heads, occ, title=str(t["name"]).replace("_", " "))
            if rows:
                def ids(r):
                    w = r.get("word_ids") or {}
                    return [i for v in w.values() for i in v] if isinstance(w, dict) else list(w)
                out[t["name"]] = [{"cells": {keys[i]: r["values"].get(h) or ""
                                             for i, h in enumerate(heads)},
                                   "page": n, "word_ids": ids(r), "conf": _conf_of(p, ids(r))}
                                  for r in rows]
                break
    return out


def page_text(pages, n) -> str:
    p = pages.get(n)
    return " ".join(w["text"] for w in (p or {}).get("words") or [])
