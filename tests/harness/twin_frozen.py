"""RUN T22 step 1: FROZEN READINGS of the twin pairs (docs/twins.json).

A frozen reading is everything the READING stage handed the layout stage for
one document, captured once at the four seams `structure_result` reads
through:

  * `perception.read_document`   - the text layer (and `needs_ocr` page stubs)
  * `perception.ocr_words`       - each OCR call: words + record (incl. the
                                   scan's ruled lines from `scan_lines`)
  * `picture_text.read`          - pictures on a page of text, read by OCR
  * `two_readers.reconcile_perception` - the second reading's doubts AND the
                                   pages it changed (corrected words, marks
                                   taken off); a page it re-lined is re-lined
                                   live on replay

Replaying them runs everything after reading LIVE - `ocr_pages`' line
builder, letter spacing, tall fields, scan_noise, ruled rows, and both
layout engines - so a layout change is measured on both twins in seconds,
with no OCR, no rendering and no source file (CI has none of the PDFs).

A change to the READING stage itself (ocr_words, scan_lines, the readers)
must re-freeze (`tools/t22_scan_parity.py freeze`) and say so; a layout
change must never need to. The engine never reads these files."""
from __future__ import annotations

import contextlib
import copy
import gzip
import io
import pickle
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
FROZEN = ROOT / "tests" / "fixtures" / "twins"
VERSION = 2
#: page keys the replay rebuilds live, never takes from the capture
_LIVE = ("lines", "side_split", "_by_id")
#: page keys the reader boundary builds live from a captured OCR record
_READER_LIVE = ("rules", "strokes", "jitter")   # jitter: RUN T22 step 6


def _key(page_no, width, height):
    return (int(page_no), round(float(width), 2), round(float(height), 2))


@contextlib.contextmanager
def recording():
    """Run the reading stage live and capture what crosses the four seams.
    Yields the capture dict; it is complete when the block ends."""
    import perception as P
    import picture_text as PT
    import two_readers as TR
    cap = {"version": VERSION, "doc": None, "ocr": {}, "pictures": {}, "doubt": None}
    o_read, o_ocr, o_pic, o_rec = P.read_document, P.ocr_words, PT.read, TR.reconcile_perception

    def read_document(path, *a, **k):
        d = o_read(path, *a, **k)
        cap["doc"] = copy.deepcopy(d)
        return d

    def ocr_words(path, page_no, width, height):
        got = o_ocr(path, page_no, width, height)
        cap["ocr"].setdefault(_key(page_no, width, height), []).append(copy.deepcopy(got))
        return got

    def pic_read(entry, path, reader):
        got = o_pic(entry, path, reader)
        cap["pictures"].setdefault(int(entry["page"]), []).append(copy.deepcopy(got))
        return got

    def reconcile(perc, path, ed):
        # the second reading CHANGES the pages (corrected words, marks taken
        # off, pages re-lined): kept per page, all but the lines, which the
        # replay rebuilds live (`_relined`) so the line builder stays live
        pages = (perc or {}).get("pages") or []
        before = [copy.deepcopy(p.get("lines")) for p in pages]
        got = o_rec(perc, path, ed)
        cap["doubt"] = copy.deepcopy(got)
        cap["reconciled"] = [dict({k: copy.deepcopy(v) for k, v in p.items() if k not in _LIVE},
                                  _relined=p.get("lines") != b) for p, b in zip(pages, before)]
        return got

    P.read_document, P.ocr_words, PT.read, TR.reconcile_perception = read_document, ocr_words, pic_read, reconcile
    try:
        yield cap
    finally:
        P.read_document, P.ocr_words, PT.read, TR.reconcile_perception = o_read, o_ocr, o_pic, o_rec


@contextlib.contextmanager
def replaying(cap):
    """Answer the four seams from a capture. Yields a list of MISSES (a seam
    asked something the capture does not hold): a test must assert it empty,
    because the engine swallows a reading error into a skipped page."""
    import perception as P
    import picture_text as PT
    import two_readers as TR
    misses = []
    used = {"ocr": {}, "pictures": {}}
    o_read, o_ocr, o_pic, o_rec = P.read_document, P.ocr_words, PT.read, TR.reconcile_perception

    def _next(kind, k):
        got = cap[kind].get(k) or []
        i = used[kind].get(k, 0)
        used[kind][k] = i + 1
        if i < len(got):
            return copy.deepcopy(got[i])
        if got:                                   # asked again: the same reading again
            return copy.deepcopy(got[-1])
        misses.append((kind, k))
        return None

    def read_document(path, *a, **k):
        return copy.deepcopy(cap["doc"])

    def ocr_words(path, page_no, width, height):
        got = _next("ocr", _key(page_no, width, height))
        if got is None:
            raise RuntimeError(f"frozen reading has no OCR of page {page_no}")
        return got

    def pic_read(entry, path, reader):
        got = _next("pictures", int(entry["page"]))
        return [] if got is None else got

    def reconcile(perc, path, ed):
        if cap["doubt"] is None:
            misses.append(("doubt", None))
            return {}
        pages = (perc or {}).get("pages") or []
        rec = cap.get("reconciled") or []
        if len(rec) != len(pages):
            misses.append(("reconciled", (len(rec), len(pages))))
            return copy.deepcopy(cap["doubt"])
        for p, r in zip(pages, rec):
            r = copy.deepcopy(r)
            relined = r.pop("_relined")
            # RUN T22 step 3: the capture holds each page's words as the
            # reading stage of the FREEZE left them. Box geometry the live
            # reader boundary set since (perception.level_odd_boxes, before
            # the second reading, which changes texts and marks, never boxes)
            # is carried onto the captured words by id, as the live order
            # (levelling, then reconcile) would give.
            live = {w.get("id"): w for w in p.get("words") or [] if w.get("box_levelled")}
            if live:
                for w in r.get("words") or []:
                    lw = live.get(w.get("id"))
                    if lw is not None:
                        for k in ("top", "bottom", "baseline", "size", "box_levelled"):
                            w[k] = lw[k]
            # RUN T22 step 5: `rules` / `strokes` of a page read by OCR are
            # built live by `_read_by_ocr` from the captured scan_lines
            # record (reconcile never touches them); a capture made before
            # the reader handed them over holds the text layer's empty ones
            # (or none), which must not replace the live ones
            if p.get("ocr") is not None:
                for k in _READER_LIVE:
                    if k in p:
                        r.pop(k, None)
            for k in [k for k in p if k not in _LIVE and k not in r
                      and not (k in _READER_LIVE and p.get("ocr") is not None)]:
                del p[k]
            p.update(r)
            if relined:
                TR._relined(p)
        return copy.deepcopy(cap["doubt"])

    P.read_document, P.ocr_words, PT.read, TR.reconcile_perception = read_document, ocr_words, pic_read, reconcile
    try:
        yield misses
    finally:
        P.read_document, P.ocr_words, PT.read, TR.reconcile_perception = o_read, o_ocr, o_pic, o_rec


def save(cap, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(gzip.compress(pickle.dumps(cap, protocol=4), 9, mtime=0))


def load(path: Path) -> dict:
    return pickle.loads(gzip.decompress(Path(path).read_bytes()))


def build(cap, name: str, renderer: str):
    """One download ("regular" = Organized, "as_printed") from a frozen
    reading, through the same entry point the route calls. Returns
    (workbook, misses)."""
    from app.services.excel_organized import structure_result
    with replaying(cap) as misses, contextlib.redirect_stdout(io.StringIO()):
        wb, _n, _missed = structure_result([(name, None, f"frozen/{name}.pdf")], renderer=renderer)
    return wb, list(misses)
