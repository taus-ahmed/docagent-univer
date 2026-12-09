"""
DocAgent — Preprocessor
Converts PDFs and images into formats consumable by the LLM.
Strategy:
  1. Try text extraction first (cheaper, faster)
  2. Fall back to image conversion for scanned/image-heavy docs
  3. Always produce both text and image when possible for best accuracy
"""

import io
import os
import re
import base64
import multiprocessing
import tempfile
import time
import weakref
from concurrent.futures import ProcessPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from contextlib import nullcontext
from contextvars import ContextVar
from pathlib import Path
from dataclasses import dataclass, field

from PIL import Image
import pdfplumber
try:                                    # RUN T6 D: a dingbat's code is the mark it prints
    import glyphs as _glyphs
    _glyphs.install()
except ImportError:                     # engine imported without its folder on the path
    pass
from pypdf import PdfReader

from text_layer import (SHARD_SHRED, acroform_field_values, acroform_widgets,
                        read_page)
from log_safety import doc_ref, exc_brief
from cancellation import Cancelled, checkpoint
import external_tools


@dataclass
class ProcessedDocument:
    """Unified representation of a processed document."""
    source_path: str
    filename: str
    file_type: str  # pdf, image
    total_pages: int = 1
    extracted_text: str = ""
    has_meaningful_text: bool = False
    page_images_b64: list[str] = field(default_factory=list)
    page_texts: list[str] = field(default_factory=list)
    # {file page: [value, ...]} of every FILLED form field (AcroForm /Tx, /Ch)
    # — written into page_texts too; kept here for the source inventory.
    widget_values: dict = field(default_factory=dict)
    #: Run B, B1: {file page: [form_fields entry]} - each filled widget with
    #: the label printed above it. Empty for a document with no widgets.
    form_fields: dict = field(default_factory=dict)
    # Positional evidence: one list of words per page, each carrying x0/x1/top,
    # grouped into visual lines. This is what lets validation ask which COLUMN
    # a value sits in — a flat string cannot be asked that. See
    # engine/text_layer.py.
    page_lines: list[list] = field(default_factory=list)
    text_repairs: list[tuple] = field(default_factory=list)
    #: 1-based page numbers whose text layer was SHREDDED — several texts set
    #: at different font sizes over one band of y, their characters interleaved
    #: in x. Separated and rebuilt by `read_page`; listed here so the warning
    #: survives past the log line. NOT a scanned-page signal (I10).
    shredded_pages: list[int] = field(default_factory=list)
    #: Run D, D3: {1-based page: [text of each rotated decoration run removed
    #: before reading]} — exactly what the watermark filter took out.
    watermark_removed: dict = field(default_factory=dict)
    #: 1-based page numbers on which OVERPRINT DETECTION WAS NOT PERFORMED,
    #: because the reader that produced them does not declare
    #: CHARACTER_GEOMETRY (engine/text_layer.py). NOT a claim that those pages
    #: are clean — the check did not run. An empty list means every page was
    #: checked, so the field reads correctly on documents processed before it
    #: existed.
    #:
    #: ⚠ The per-word `overprinted` flag stays TWO-VALUED. A third per-word
    #: value would be swallowed by `overprinted_value`'s negation or would fire
    #: `slot_extractor`'s demotion on every value in the document; the fact
    #: that the check never ran belongs here instead.
    unchecked_overprint_pages: list[int] = field(default_factory=list)
    #: 1-based page numbers on which the SHREDDED-LAYER CHECK WAS NOT
    #: PERFORMED, because the reader cannot tokenise the same page twice (once
    #: size-aware, once size-blind) and `shard_ratio` is the ratio between
    #: those two readings. Again: not a clean result, an absent one.
    unchecked_shred_pages: list[int] = field(default_factory=list)
    #: 1-based page numbers whose text did NOT come from the PDF's own text
    #: layer but from OCR of a rendered image, each with what straightening was
    #: applied: {"page": n, "rotated": deg, "deskewed": deg, "words": n}. A
    #: machine-read page is not the document's own words, and the reader that
    #: produced it declares no capabilities, so this list is what stops "we
    #: OCR'd it" from being invisible downstream.
    ocr_pages: list[dict] = field(default_factory=list)
    #: Pages with no text layer that could NOT be OCR'd (no binary, no render).
    #: Absent and said out loud, rather than an empty page nobody explains.
    ocr_failed_pages: list[int] = field(default_factory=list)
    #: Pages OCR ran on and read ZERO words from. A blank scan is not a
    #: successful reading: nothing says the page is empty rather than
    #: unreadable, so it is a named failure, kept apart from
    #: `ocr_failed_pages` (OCR could not run at all). Such a page still has
    #: its record in `ocr_pages`, words=0, because OCR did run.
    ocr_zero_word_pages: list[int] = field(default_factory=list)
    #: Characters the PDF's OWN text layer yielded on its NATIVE pages — not
    #: OCR's reading, and not a scanner's embedded layer. Kept apart
    #: from `extracted_text` because `has_meaningful_text` decides the document
    #: type, and a document typed `digital_pdf` on the strength of text a
    #: machine read off a picture would claim `high` confidence for values no
    #: text layer ever witnessed.
    native_text_chars: int = 0
    #: Where each page's text came from, one entry per page in file order:
    #:   "native"   the PDF's own text layer — the document's own words
    #:   "ocr"      no usable text layer; read (or attempted) by OCR here
    #:   "pre_ocr"  a text layer that is itself a machine's reading: text drawn
    #:              INVISIBLY (render mode 3) over a page image, which is what
    #:              a scanner or MFP that ran its own OCR writes
    #: Decided per page, so one scan in a file says nothing about its other
    #: pages. Only strong, explainable signals decide (`page_origin`); image
    #: coverage on its own never does — the disclosure forms carry an 86% image on
    #: page 1 and are native. Gate 2c adds one: a page one image covers whose
    #: visible text layer holds under half the words OCR reads is "ocr"
    #: (`_selective_ocr`); the cover only decides which pages are compared.
    page_origins: list[str] = field(default_factory=list)
    #: {file page: (straightened PIL image, dpi)} for every page OCR read —
    #: the image the reader SAW, in the frame its word boxes are in. Kept so
    #: a page holding several cheques can be cut into regions whose crops
    #: match their words (engine/cheque_regions.py). Never serialised.
    ocr_images: dict = field(default_factory=dict)
    #: Gate 2c — pages that qualified for selective OCR (an image covering the
    #: page, a native text layer) where OCR then failed or read nothing, so
    #: the page had to stay native with no way to know how much of it the text
    #: layer carries: [{page, image_cover, native_words, ocr_words, ocr}],
    #: `ocr` = "failed" | "zero_words". Reported as `thin_text_layer`.
    thin_text_pages: list[dict] = field(default_factory=list)
    #: RUN T16: pages whose text layer was not believed (hidden under a
    #: picture of the page, or not what the picture shows) and read by OCR
    distrusted_pages: list[int] = field(default_factory=list)
    processing_notes: str = ""

    @property
    def needs_vision(self) -> bool:
        return not self.has_meaningful_text

    @property
    def preview_text(self) -> str:
        return self.extracted_text[:500] if self.extracted_text else "(no text extracted)"


SUPPORTED_EXTENSIONS = {
    "pdf": "pdf",
    "png": "image", "jpg": "image", "jpeg": "image",
    "tiff": "image", "tif": "image", "bmp": "image",
    "webp": "image", "heic": "image",
}

MIN_TEXT_LENGTH = 50

#: GATE 2c — SELECTIVE OCR. A page whose text layer is VISIBLE (so neither
#: `page_needs_ocr` nor the invisible-text test fires) but that is a picture of
#: the page with a few words laid over it. Measured on every image-bearing page
#: in tests/test_pdfs (2026-10-23): bank-statement-sample is one image covering
#: 1.00 of the page and its layer holds 108 words against OCR's 485 (0.22); the
#: disclosure forms' largest image covers 0.86, everything else <= 0.05, and every
#: native/OCR word ratio there is >= 0.94. BOTH conditions are required: the
#: cover decides which pages pay for an OCR pass (1 of 114 corpus pages), the
#: ratio decides the reading. An image alone never decides — a full-page form
#: background under a complete text layer reads ~1.0 and stays native.
SELECTIVE_OCR_COVER = 0.99
SELECTIVE_OCR_RATIO = 0.5

#: What joins page texts into `extracted_text`. `_fix_cross_page_decimals`
#: looks for exactly this, so anything re-joining a subset of pages uses it.
PAGE_BREAK = "\n\n--- PAGE BREAK ---\n\n"


def page_needs_ocr(text: str) -> bool:
    """Would this page's text layer send it to OCR? THE one rule.

    It was written inline in `_process_pdf` and nowhere else, so a caller that
    needed to ask the question BEFORE reading a document — the demo upload gate
    is the first — had no way to ask it without restating the threshold. A
    second statement of a threshold is a second threshold: the two drift and
    nothing fails when they do. This is that rule, named, with both callers
    going through it.
    """
    return len((text or "").strip()) < MIN_TEXT_LENGTH


def _all_widgets(path) -> dict:
    """{page index: checkbox widgets + filled text/choice fields}.

    A fillable form's typed-in values are widget annotations that
    pdfplumber's text does not include (Run A, A1); `read_page` writes both
    kinds into the page's words where they sit."""
    boxes = acroform_widgets(path) or {}
    values = acroform_field_values(path) or {}
    return {p: list(boxes.get(p) or []) + list(values.get(p) or [])
            for p in set(boxes) | set(values)}


def form_field_entries(path) -> dict:
    """{file page: [form_fields entry]} read straight from the file (Run B,
    B1) - for a caller that holds widget values but no labelled entries."""
    from form_fields import entries_for_page
    widgets = _all_widgets(path)
    if not widgets:
        return {}
    out = {}
    with pdfplumber.open(path) as pdf:
        for page_num, ws in widgets.items():
            if 0 <= page_num < len(pdf.pages) and ws:
                out[page_num + 1] = entries_for_page(
                    pdf.pages[page_num].extract_words(), ws, page_num + 1)
    return out


def text_layer_pages(file_path: str | Path) -> tuple[list[int], int]:
    """(the 1-based pages `_process_pdf` would send to OCR, the page count).

    Reads the PDF's own text layer and NOTHING else: it renders no page, runs
    no OCR, and calls no model. It reads each page exactly the way the pipeline
    does (`read_page`, with the file's AcroForm markers) so that the answer is
    the pipeline's answer and not an approximation of it.

    BOTH NUMBERS COME FROM ONE PARSE, because the interesting questions are
    ratios — "is any page a scan" and "is EVERY page a scan" are different
    questions with different answers, and a caller that has to open the file a
    second time to learn the denominator will sooner or later compare two
    readings of two different files.

    Raises whatever pdfplumber raises on a file that is not a readable PDF —
    the caller is deciding whether to accept an upload and must not read "this
    file is corrupt" as "this file is fine".
    """
    path = Path(file_path)
    widgets = _all_widgets(path)
    missing: list[int] = []
    total = 0
    with pdfplumber.open(path) as pdf:
        for page_num, page in enumerate(pdf.pages):
            total += 1
            text, _lines, _repairs = read_page(
                page, widgets.get(page_num) or [], stats={})
            if page_needs_ocr(text):
                missing.append(page_num + 1)
    return missing, total



#: Text show operators, and the operator that changes the text render mode.
_SHOW_OPS = {b"Tj", b"TJ", b"'", b'"'}
#: Render mode 3 paints nothing: neither fill nor stroke, nor a clip.
_INVISIBLE = 3


def invisible_text_shows(page) -> tuple[int, int]:
    """(text shows drawn in render mode 3, all text shows) on one pypdf page.

    Walks the page's content stream AND every form XObject it draws, tracking
    `Tr` through `q`/`Q` the way a renderer does — the render mode is part of
    the graphics state, so it survives `BT`/`ET` and is restored by `Q`, and a
    form starts from the state current at its `Do` and gives it back after.

    pdfplumber's characters do not carry the render mode, which is why this
    reads the stream itself.
    """
    from pypdf.generic import ContentStream

    counts = [0, 0]

    def walk(contents, resources, mode, depth):
        if contents is None or depth > 8:
            return
        stack = []
        for operands, op in ContentStream(contents, page.pdf).operations:
            if op == b"q":
                stack.append(mode)
            elif op == b"Q":
                mode = stack.pop() if stack else mode
            elif op == b"Tr" and operands:
                mode = int(operands[0])
            elif op in _SHOW_OPS:
                counts[1] += 1
                counts[0] += mode == _INVISIBLE
            elif op == b"Do" and operands and resources is not None:
                xobjects = resources.get("/XObject")
                xobj = xobjects.get_object().get(operands[0]) if xobjects else None
                xobj = xobj.get_object() if xobj is not None else None
                if xobj is not None and xobj.get("/Subtype") == "/Form":
                    walk(xobj, xobj.get("/Resources", resources), mode, depth + 1)

    walk(page.get_contents(), page.get("/Resources"), 0, 0)
    return counts[0], counts[1]


def page_origin(plumber_page, pypdf_page, needed_ocr: bool) -> str:
    """"native" | "ocr" | "pre_ocr" for one page. See `ProcessedDocument`.

    THE SIGNALS, strongest first, and why each one is allowed to decide:

      no usable text layer      the page went to OCR: "ocr", whatever OCR
                                then managed (a failure or zero words is a
                                named outcome of its own, not a native page)
      invisible text over an    "pre_ocr". Text that is never painted exists
      image                     only to be searched; drawn over a picture of
                                the page it is a scanner's reading of that
                                picture. Most of the page's text shows must be
                                invisible, so one hidden marker on a digital
                                form does not condemn it.
      otherwise                 "native"

    An image is required as CORROBORATION and is never sufficient: an image
    without hidden text is a digital page with a logo, a seal or a form
    background (the three disclosure-form controls: 86% image cover, 0 hidden shows).
    A page whose text layer is VISIBLE but thin over a full-page image — the
    Photoshop-built bank-statement-sample — is not decided here; telling it
    apart needs an OCR-versus-text-layer comparison (Gate 2c).
    """
    if needed_ocr:
        return "ocr"
    if pypdf_page is None or not plumber_page.images:
        return "native"
    hidden, shows = invisible_text_shows(pypdf_page)
    return "pre_ocr" if shows and hidden * 2 > shows else "native"


def valid_pages(pages, total: int):
    """RUN T19: the FILE page numbers of `pages` this `total`-page file has
    (1-based ints, once each, in file order), or None when `pages` is None
    (no selection: every page). `[]` and a selection naming no page of the
    file give an empty set: nothing is read, and the engine fails closed."""
    if pages is None:
        return None
    out = set()
    for n in pages:
        if isinstance(n, bool) or not isinstance(n, int):
            try:
                m = int(n)
            except (TypeError, ValueError):
                continue
            if m != n:
                continue
            n = m
        if 1 <= n <= total:
            out.add(n)
    return out


def preprocess_file(file_path: str | Path, pages=None) -> ProcessedDocument:
    """Main entry point: process any supported file into a ProcessedDocument.

    RUN T19: `pages` (1-based FILE page numbers) are the only pages READ - no
    text layer, no OCR, no render for the others. The lists on the document
    keep one entry per FILE page (an unselected page is an empty text, an
    empty line list, origin "skipped", no image), so every positional reading
    of them downstream is unchanged; `page_texts`/`page_lines`/`page_origins`
    are indexed by file page - 1 as before. None = every page, exactly as
    before this parameter existed."""
    file_path = Path(file_path)
    if not file_path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")

    ext = file_path.suffix.lower().lstrip(".")
    if ext not in SUPPORTED_EXTENSIONS:
        raise ValueError(
            f"Unsupported file type: .{ext}. Supported: {list(SUPPORTED_EXTENSIONS.keys())}"
        )

    file_type = SUPPORTED_EXTENSIONS[ext]
    # The memory guard measures what THIS document adds (Part 3.6): a
    # long-lived server or test process is not a runaway because it is big.
    token = _MEM_BASE.set(memory_mb())
    try:
        return (_process_pdf(file_path, pages) if file_type == "pdf"
                else _process_image(file_path))
    finally:
        _MEM_BASE.reset(token)


def _fix_cross_page_decimals(text: str) -> str:
    """
    Fix decimal numbers split across page breaks by pdfplumber.

    When a PDF renders "$7,513.03" at the bottom of page 1, pdfplumber may
    return "7513.0" on page 1 and "3" at the top of page 2.
    The page break marker is "--- PAGE BREAK ---".

    Pattern: <number ending in incomplete decimal> ... PAGE BREAK ... <1-2 orphan digits>
    Fix:     merge them into the correct number.

    Examples:
      "7513.0\n\n--- PAGE BREAK ---\n\n3\n" -> "7513.03\n\n--- PAGE BREAK ---\n\n"
      "3117.3\n\n--- PAGE BREAK ---\n\n5\n" -> "3117.35\n\n--- PAGE BREAK ---\n\n"
    """
    # Match: number with partial decimal at end of a page, followed by page break,
    # followed by 1-2 stray digits at the start of the next page
    pattern = (
        r'(\d[\d,]*\.\d{0,2})'          # number ending with incomplete decimal
        r'(\s*\n\n--- PAGE BREAK ---\n\n)'  # page break marker
        r'(\d{1,2})\b'                   # 1-2 orphan digits at start of next page
    )

    def merge(m):
        num_part  = m.group(1).replace(',', '')
        separator = m.group(2)
        orphan    = m.group(3)
        # Only merge if the orphan completes the decimal (not a new number)
        decimal_digits = num_part.split('.')[-1] if '.' in num_part else ''
        if len(decimal_digits) < 2:
            merged = num_part + orphan
            return merged + separator
        return m.group(0)  # don't merge if already complete

    return re.sub(pattern, merge, text)


def _fix_within_page_decimals(text: str) -> str:
    """
    Fix decimal numbers split across lines within a single page.
    Pattern: long number followed by 1-3 stray digits on next line.
    Already existed in original code but moved here for clarity.
    """
    return re.sub(
        r'(\d{4,}\.?\d{0,2})\n(\d{1,2})\n',
        lambda m: (
            m.group(1) + m.group(2) + '\n'
            if len(m.group(1).split('.')[-1]) < 2
            else m.group(0)
        ),
        text
    )


# ── parallel OCR (docs/proposals/throughput.md, item 1) ─────────────────────
#
# A file's OCR pages are READ in a process pool and FOLDED serially, in page
# order, by the same code that folds a serial read — so the pool decides only
# when a page is read, never what is recorded about it. `_ocr_read` is the
# reading half (no document is touched, so it can run in another process);
# `_ocr_page` is the folding half and is unchanged in what it records. A pool
# that cannot start, or breaks, is not a failure of the page: the page is read
# again here, serially, and its OCR record says so (`pool_fallback`).

#: (str(file), page) -> a prefetched `_ocr_read` result, for the file being
#: folded on this thread. A ContextVar, because jobs run on threads.
_PREFETCH: ContextVar[dict] = ContextVar("ocr_prefetch", default={})
#: resident MB when the current document's preprocessing began (memory guard)
_MEM_BASE: ContextVar = ContextVar("ocr_mem_base", default=None)


def ocr_workers() -> int:
    """Pool size from `OCR_WORKERS`; default min(4, CPUs); 1 (or less) is serial.

    Railway caps the container's CPU share below `os.cpu_count()`, so set it
    there from a measurement, not from the host's core count."""
    default = min(4, os.cpu_count() or 1)
    raw = (os.environ.get("OCR_WORKERS") or "").strip()
    try:
        return max(1, int(raw)) if raw else default
    except ValueError:
        return default


def _spawn_pool(max_workers):
    # SPAWN on every platform: forking a process that runs request and job
    # threads can copy a lock held by another thread and hang the child.
    # The tool version probes run HERE, once, and every worker is handed the
    # answers (external_tools.seed) — a worker never starts a probe of its own.
    answers = external_tools.snapshot()
    return ProcessPoolExecutor(max_workers=max_workers,
                               mp_context=multiprocessing.get_context("spawn"),
                               initializer=external_tools.seed,
                               initargs=(answers,))


def _stop_pool(pool):
    """Kill a pool's workers and everything they started, without waiting for
    them: a stuck worker must not hold the job, and must not outlive it."""
    procs = list((getattr(pool, "_processes", None) or {}).values())
    external_tools.kill_tree(*(p.pid for p in procs))
    try:
        pool.shutdown(wait=False, cancel_futures=True)
    except Exception:
        pass


def _await(future, limit):
    """`future.result()` within `limit` seconds, noticing a cancel every
    second rather than only when the page is done."""
    end = time.monotonic() + limit
    while True:
        checkpoint()
        try:
            return future.result(timeout=min(1.0, max(0.0, end - time.monotonic())))
        except FutureTimeout:
            if time.monotonic() >= end:
                raise


#: What `_prefetch_ocr` opens a pool with; tests inject executors here.
_POOL_FACTORY = _spawn_pool


#: how the temporary file of a page picture begins
PAGE_FILE = "docagent-page-"


def _remove(name):
    try:
        os.remove(name)
    except OSError:
        pass


def sweep_page_files(older_than_s: float = 86400.0) -> int:
    """At boot: page pictures a killed server left behind."""
    n = 0
    try:
        for f in Path(tempfile.gettempdir()).glob(PAGE_FILE + "*"):
            if time.time() - f.stat().st_mtime > older_than_s:
                f.unlink()
                n += 1
    except OSError:
        pass
    return n


class PackedImage:
    """A page image held as LOSSLESS PNG bytes and decoded only when used
    (Part 3.6). The straightened image of every OCR page is kept for the whole
    document — cheque regions are cut from it, the review screen shows it —
    and as a bitmap that cost ~30 MB a page: a 100-page scan peaked at 4 GB,
    300 pages would not fit. PNG keeps every pixel, so a crop, a resize and
    anything sent to a model are byte-identical to the bitmap's.

    Offers what the readers use: `width`, `height`, `size`, `mode`, `crop`,
    `resize`, `convert`, `tobytes`, and `image()` for the decoded picture."""

    __slots__ = ("_bytes", "_file", "width", "height", "mode", "__weakref__")

    def __init__(self, image):
        buf = io.BytesIO()
        image.save(buf, "PNG", compress_level=1)
        self._bytes, self._file = buf.getvalue(), None
        self.width, self.height = image.size
        self.mode = image.mode

    def __getstate__(self):
        return self.data, self.width, self.height, self.mode

    def __setstate__(self, state):
        (self._bytes, self.width, self.height, self.mode), self._file = state, None

    @property
    def data(self):
        if self._file is None:
            return self._bytes
        with open(self._file, "rb") as f:
            return f.read()

    def to_disk(self):
        """RUN T18: the bytes in a temporary file, deleted with this object
        (a speckled page is 10-15 MB; ten scans of ten pages would not fit).
        A disk that cannot take it leaves them in memory."""
        if self._file is None:
            name = None
            try:
                fd, name = tempfile.mkstemp(prefix=PAGE_FILE, suffix=".png")
                with os.fdopen(fd, "wb") as f:
                    f.write(self._bytes)
            except OSError:
                if name:
                    _remove(name)
                return self
            weakref.finalize(self, _remove, name)
            self._file, self._bytes = name, None
        return self

    @property
    def size(self):
        return (self.width, self.height)

    def image(self):
        img = Image.open(io.BytesIO(self.data))
        img.load()
        return img

    def crop(self, box):
        return self.image().crop(box)

    def resize(self, size, *a, **k):
        return self.image().resize(size, *a, **k)

    def convert(self, *a, **k):
        return self.image().convert(*a, **k)

    def tobytes(self, *a, **k):
        return self.image().tobytes(*a, **k)


def _ocr_read(file_path, page_number, dpi=None, image=None) -> dict:
    """Render (unless `image` is given) and OCR one page; touches no document.

    The page image is rendered, read and released inside this call, so a
    worker holds one page at a time. Returns {text, lines, repairs, stats,
    applied, image, dpi}, or {error, stats, dpi} when the page could not be
    read — the error text exactly as the serial note prints it.
    """
    import scan_worker as SW
    if SW.on():                  # RUN T18: in the reading process
        try:
            return SW.call("ocr_read", str(file_path), page_number, dpi=dpi, image=image,
                           path=file_path, page=page_number)
        except Exception as exc:
            return {"error": f"{type(exc).__name__}: {exc}", "stats": {}, "dpi": dpi}
    stats: dict = {}
    try:
        from ocr_source import OcrPageSource, OCR_DPI, page_dpi, render_pdf_page
        dpi = dpi or (OCR_DPI if image is not None else page_dpi(file_path, page_number))
        if image is None:
            image = render_pdf_page(file_path, page_number, dpi=dpi)
        if image is None:
            raise RuntimeError("the page could not be rendered")
        source = OcrPageSource(image, page_number=page_number, dpi=dpi)
        text, lines, repairs = read_page(source, stats=stats)
    except Exception as exc:
        return {"error": f"{type(exc).__name__}: {exc}", "stats": stats,
                "dpi": dpi}
    straightened = getattr(source, "_image", None)
    # Packed HERE, in the worker: the pool pickles a few hundred KB back to
    # the parent instead of a bitmap, and the parent never holds one.
    return {"text": text, "lines": lines, "repairs": repairs, "stats": stats,
            "applied": dict(source.applied),
            "image": PackedImage(straightened) if straightened is not None else None,
            "dpi": dpi}


#: What a pool worker runs for one page; tests substitute a slow reader.
_POOL_READER = _ocr_read


def _timed_ocr(fn):
    """RUN T8 (stage 5): the seconds an OCR read takes, as stage `ocr`."""
    import functools

    @functools.wraps(fn)
    def run(*a, **k):
        import time as _time
        t = _time.perf_counter()
        try:
            return fn(*a, **k)
        finally:
            try:
                import timings as TM
                TM.add("ocr", _time.perf_counter() - t)
            except Exception:
                pass
    return run


@_timed_ocr
def _prefetch_ocr(file_path, pages) -> dict:
    """{(str(file), page): read} for `pages`, read in a pool; {} when a pool
    would not help (fewer than two pages, or OCR_WORKERS=1)."""
    workers = min(ocr_workers(), len(pages))
    if workers < 2 or _second_engine():    # RapidOCR uses every core for one page
        return {}
    key = str(file_path)
    reads: dict = {}

    def fallback(n, exc):
        why = f"{type(exc).__name__}: {exc}"
        print(f"[OCR] page {n}: parallel OCR unavailable ({exc_brief(exc)}) — read "
              f"serially instead", flush=True)
        read = _ocr_read(key, n)
        read["pool_fallback"] = why
        return read

    # DEADLINES (external_tools.TIMEOUTS): waiting on any one page is bounded
    # by OCR_PAGE_TIMEOUT_S and the whole file by OCR_POOL_TIMEOUT_S. A page
    # past either stops the pool — its workers and their pdftoppm/tesseract
    # killed — and every page not yet read is read serially, where each tool
    # call has its own deadline, and says so (`pool_fallback`).
    page_limit = external_tools.timeout_s("page")
    deadline = time.monotonic() + external_tools.timeout_s("pool")
    try:
        with _POOL_FACTORY(max_workers=workers) as pool:
            futures = {n: pool.submit(_POOL_READER, key, n) for n in pages}
            try:
                for n in pages:
                    checkpoint()
                    limit = min(page_limit, max(0.0, deadline - time.monotonic()))
                    try:
                        reads[n] = _await(futures[n], limit)
                    except FutureTimeout:
                        stuck = TimeoutError(
                            f"page {n} not read within {limit:g} s "
                            f"(OCR_PAGE_TIMEOUT_S / OCR_POOL_TIMEOUT_S); the "
                            f"pool was stopped")
                        _stop_pool(pool)
                        for m in pages:
                            if m not in reads:
                                reads[m] = fallback(m, stuck)
                        break
                    except Exception as exc:
                        reads[n] = fallback(n, exc)
            except Cancelled:
                for f in futures.values():   # pages not started never start
                    f.cancel()
                _stop_pool(pool)             # pages started are killed
                raise
    except Exception as exc:
        for n in pages:
            if n not in reads:
                reads[n] = fallback(n, exc)
    print(f"[OCR] {len(pages)} page(s) read with {workers} worker(s)",
          flush=True)
    return {(key, n): r for n, r in reads.items()}


#: OCR_MEMORY_LIMIT_MB: past this much memory ADDED while one document is
#: preprocessed, its remaining pages are not read (Part 3.6). Measured on THIS
#: process; each OCR worker holds one page at a time. A 300-page scan peaked
#: at ~1.5 GB for the process and four workers together (OPERATIONS §11).
_MEMORY_DEFAULT_MB = 3072


def memory_mb():
    """This process's resident memory in MB, or None where it cannot be read
    (no dependency: /proc on Linux, the Win32 API on Windows)."""
    try:
        with open("/proc/self/status", encoding="ascii") as f:
            for line in f:
                if line.startswith("VmRSS:"):
                    return int(line.split()[1]) / 1024.0
    except OSError:
        pass
    if os.name == "nt":
        try:
            import ctypes
            from ctypes import wintypes

            class _PMC(ctypes.Structure):
                _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
                            ("PeakWorkingSetSize", ctypes.c_size_t),
                            ("WorkingSetSize", ctypes.c_size_t),
                            ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                            ("QuotaPagedPoolUsage", ctypes.c_size_t),
                            ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                            ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                            ("PagefileUsage", ctypes.c_size_t),
                            ("PeakPagefileUsage", ctypes.c_size_t)]
            pmc = _PMC()
            pmc.cb = ctypes.sizeof(_PMC)
            # declared types: an untyped call truncates the 64-bit handle
            current = ctypes.windll.kernel32.GetCurrentProcess
            current.restype = wintypes.HANDLE
            info = ctypes.windll.psapi.GetProcessMemoryInfo
            info.argtypes = [wintypes.HANDLE, ctypes.POINTER(_PMC), wintypes.DWORD]
            info.restype = wintypes.BOOL
            if info(current(), ctypes.byref(pmc), pmc.cb):
                return pmc.WorkingSetSize / (1024.0 * 1024.0)
        except Exception:
            return None
    return None


def memory_limit_mb() -> float:
    """OCR_MEMORY_LIMIT_MB (default 3072); 0 or less turns the guard off."""
    raw = (os.environ.get("OCR_MEMORY_LIMIT_MB") or "").strip()
    try:
        return float(raw) if raw else float(_MEMORY_DEFAULT_MB)
    except ValueError:
        return float(_MEMORY_DEFAULT_MB)


def _over_memory():
    """A sentence when this process is past OCR_MEMORY_LIMIT_MB, else None."""
    limit = memory_limit_mb()
    if limit <= 0:
        return None
    used, base = memory_mb(), _MEM_BASE.get()
    if used is None:
        return None
    added = used - (base or 0.0)
    if added <= limit:
        return None
    return (f"MemoryGuard: this document has added {added:.0f} MB to the "
            f"process, over OCR_MEMORY_LIMIT_MB={limit:.0f}; the page was not read")


@_timed_ocr
def _ocr_page(file_path: Path, page_number: int, doc: "ProcessedDocument",
              stats: dict, image=None, dpi=None):
    """(text, lines, repairs) for a page with no text layer, read by OCR.

    THROUGH THE SEAM, NOT AROUND IT. `read_page` takes a `PageSource`, so the
    OCR reader is handed to the same function the pdfplumber reader goes
    through: wrapped-value repair, page stamping and the capability gates all
    run exactly as they do for a digital page, and the gates SKIP loudly
    because `OcrPageSource` declares nothing.

    A failure here is recorded, never swallowed: a page that could not be OCR'd
    is listed in `ocr_failed_pages` and comes back as empty as it was before,
    which is the honest answer — but a named one.

    `image` (with its own `dpi`) is a page that is ALREADY a picture — an
    uploaded JPG/PNG — and is read exactly as a rendered page is.

    A page the pool already read (`_prefetch_ocr`) is folded from that read;
    any other page is read here.
    """
    read = None
    if image is None:
        read = _PREFETCH.get().pop((str(file_path), page_number), None)
    # RUNAWAY MEMORY (Part 3.6): past OCR_MEMORY_LIMIT_MB a page is not read
    # — a named failure like any unread page (ocr_failed_pages, a note naming
    # the setting, review) instead of the process being killed mid-job and
    # every page lost. Checked before each page, so a long scan stops early.
    guard = _over_memory()
    if guard:
        read = {"error": guard, "stats": {}, "dpi": dpi}
    if read is None:
        read = _ocr_read(file_path, page_number, dpi=dpi, image=image)
    stats.update(read["stats"])
    dpi = read["dpi"]
    if "error" in read:
        doc.ocr_failed_pages.append(page_number)
        doc.processing_notes += (
            f"page {page_number} has no text layer and could not be OCR'd "
            f"({read['error']}). ")
        print(f"[OCR] page {page_number}: NO TEXT LAYER and OCR unavailable — "
              f"{read['error']}", flush=True)
        return "", [], []

    from ocr_source import reader_identity
    text, lines, repairs = read["text"], read["lines"], read["repairs"]
    applied = read["applied"]
    words = sum(len(ln) for ln in lines)
    straightened = read["image"]
    if straightened is not None:
        doc.ocr_images[page_number] = (straightened.to_disk(), dpi)
    entry = {"page": page_number, "words": words, **applied,
             "dpi": dpi, **reader_identity()}
    if "pool_fallback" in read:
        entry["pool_fallback"] = read["pool_fallback"]
    doc.ocr_pages.append(entry)
    if not words:
        doc.ocr_zero_word_pages.append(page_number)
        doc.processing_notes += (
            f"page {page_number} has no text layer and OCR read zero words "
            f"from it — blank or unreadable; nothing was extracted from this "
            f"page. ")
    print(f"[OCR] page {page_number}: no text layer — read by Tesseract at "
          f"{dpi}dpi, rotated {applied['rotated']}deg, deskewed "
          f"{applied['deskewed']}deg ({applied.get('skew_detector', 'none')}), "
          f"retry {applied.get('retry', 'none')}, {len(text)} chars, "
          f"{sum(len(ln) for ln in lines)} words. These are a MACHINE's "
          f"reading, not the document's own text.", flush=True)
    return text, lines, repairs


def _second_engine() -> bool:
    import ocr_rapid
    return ocr_rapid.active()


def largest_image_cover(page) -> float:
    """The largest single image's share of the page area, clipped to the page."""
    area = float(page.width * page.height) or 1.0
    best = 0.0
    for im in page.images or []:
        w = max(0.0, min(float(im["x1"]), float(page.width)) - max(float(im["x0"]), 0.0))
        h = max(0.0, min(float(im["bottom"]), float(page.height))
                - max(float(im["top"]), 0.0))
        best = max(best, w * h / area)
    return best


def _selective_ocr(file_path: Path, page_number: int, doc: "ProcessedDocument",
                   lines, cover: float):
    """Gate 2c for one native page whose largest image covers it: OCR it, and
    return (text, lines, repairs, stats) when the text layer holds under
    SELECTIVE_OCR_RATIO of OCR's words — the page is then read through the
    OCR seam — else None, the page staying native.

    OCR runs into a scratch record, so a page that stays native is never
    reported as one with "no text layer" (`ocr_failed_pages`) or as a blank
    scan; only the outcome is copied across. A failed or empty OCR is not a
    pass: the page is listed in `thin_text_pages`, whose reason is
    `thin_text_layer`.
    """
    scratch = ProcessedDocument(source_path=str(file_path), filename=doc.filename,
                                file_type="pdf", total_pages=doc.total_pages)
    stats: dict = {}
    text, olines, repairs = _ocr_page(file_path, page_number, scratch, stats)
    native = sum(len(ln) for ln in lines or [])
    words = sum(len(ln) for ln in olines or [])
    measured = {"image_cover": round(cover, 3), "native_words": native,
                "ocr_words": words}
    if scratch.ocr_failed_pages or not words:
        doc.thin_text_pages.append({
            "page": page_number, **measured,
            "ocr": "failed" if scratch.ocr_failed_pages else "zero_words"})
        doc.processing_notes += (
            f"page {page_number}: an image covers the page and its text layer "
            f"could not be compared with an OCR reading (OCR "
            f"{'failed' if scratch.ocr_failed_pages else 'read zero words'}); "
            f"the text layer may carry only part of what the page shows. ")
        print(f"[OCR] page {page_number}: THIN TEXT LAYER UNCHECKED — image "
              f"cover {cover:.2f}, {native} native word(s), OCR unavailable",
              flush=True)
        return None
    ratio = round(native / words, 3)
    import two_readers
    wrong = _second_engine() and two_readers.layer_disagrees(
        [w["text"] for ln in lines or [] for w in ln],
        [w["text"] for ln in olines or [] for w in ln])
    if wrong:                          # RUN T16: the layer is not what is shown
        doc.distrusted_pages.append(page_number)
    elif ratio >= SELECTIVE_OCR_RATIO:
        return None
    entry = dict(scratch.ocr_pages[-1])
    entry["selective_ocr"] = {**measured, "ratio": ratio,
                              "cover_threshold": SELECTIVE_OCR_COVER,
                              "ratio_threshold": SELECTIVE_OCR_RATIO}
    doc.ocr_pages.append(entry)
    doc.ocr_images.update(scratch.ocr_images)
    print(f"[OCR] page {page_number}: SELECTIVE OCR — image cover {cover:.2f}, "
          f"text layer {native} word(s) against OCR's {words} ({ratio}); read "
          f"through the OCR seam, origin ocr", flush=True)
    return text, olines, repairs, stats


#: RUN T19: the origin recorded for a page the user did not select. It was
#: not read: no text layer, no OCR, no image. Never a page origin of a value.
SKIPPED = "skipped"


def _process_pdf(file_path: Path, pages=None) -> ProcessedDocument:
    """Process a PDF file: extract text from the pages (all, or `pages` - RUN
    T19) and convert them to images."""
    doc = ProcessedDocument(
        source_path=str(file_path),
        filename=file_path.name,
        file_type="pdf",
    )

    # Step 1: Extract text from the pages using pdfplumber
    reader = None
    wanted_pages = None
    try:
        with __import__("pdf_cache").opened(file_path) as pdf:
            doc.total_pages = len(pdf.pages)
            wanted_pages = valid_pages(pages, doc.total_pages)
            if wanted_pages is not None:
                left = [n for n in range(1, doc.total_pages + 1) if n not in wanted_pages]
                print(f"[PREPROCESS] {doc_ref(file_path)}: pages "
                      f"{', '.join(map(str, sorted(wanted_pages))) or 'none'} of "
                      f"{doc.total_pages} selected; "
                      f"{len(left)} page(s) not read", flush=True)
            # A fillable form's checkboxes are widget annotations carrying no
            # text at all, so the selection state — the whole content of the
            # field — never reaches the model. It is in the file; read it.
            widgets = _all_widgets(file_path)
            if widgets and wanted_pages is not None:
                # a field on a page nobody selected is not read either
                widgets = {p: v for p, v in widgets.items() if p + 1 in wanted_pages}
            if widgets:
                n_val = sum(1 for v in widgets.values() for w in v if "value" in w)
                n_box = sum(len(v) for v in widgets.values()) - n_val
                print(f"[TEXTLAYER] {n_box} form checkbox(es) and {n_val} "
                      f"filled form field(s) found — writing them into "
                      f"the text", flush=True)
                doc.widget_values = {p + 1: [w["value"] for w in v if "value" in w]
                                     for p, v in widgets.items()
                                     if any("value" in w for w in v)}
            # PASS 1 — the text layer, every page. Nothing is recorded on
            # `doc` yet: the fold below records each page in order, so the
            # pages needing OCR can be read in between, all at once.
            plans = []
            unread = None
            try:
                for page_num, page in enumerate(pdf.pages):
                    checkpoint()          # a cancelled job stops between pages
                    if wanted_pages is not None and page_num + 1 not in wanted_pages:
                        plans.append(None)        # RUN T19: not selected, not read
                        continue
                    # Read the page WITH its geometry. A page whose values the
                    # PDF wrapped inside a table cell comes back reassembled; a
                    # page that needed nothing comes back exactly as
                    # extract_text() produced it, so the prompt for an
                    # untouched document does not change.
                    stats = {}
                    text, lines, repairs = read_page(
                        page, widgets.get(page_num) or [], stats=stats)
                    if stats.get("watermark_removed"):
                        doc.watermark_removed[page_num + 1] = list(
                            stats["watermark_removed"])
                    if widgets.get(page_num):
                        # Labels come from the page's PRINTED words, read
                        # separately so `lines` and `text` stay as they were.
                        from form_fields import entries_for_page
                        try:
                            doc.form_fields[page_num + 1] = entries_for_page(
                                page.extract_words(), widgets[page_num], page_num + 1)
                        except Exception as e:      # a label is a hint, never fatal
                            print(f"[TEXTLAYER] form field labels unreadable on "
                                  f"page {page_num + 1}: {type(e).__name__}", flush=True)
                    needed_ocr = page_needs_ocr(text)
                    # The pypdf reader is opened only for a page that could be
                    # a pre-OCR'd scan (a usable text layer AND an image), so a
                    # plain digital document pays nothing for the question.
                    if reader is None and not needed_ocr and page.images:
                        reader = PdfReader(str(file_path))
                    note = ""
                    try:
                        origin = page_origin(
                            page, reader.pages[page_num] if reader else None,
                            needed_ocr)
                    except Exception as exc:
                        # Said out loud. A page whose stream cannot be walked
                        # is left native — calling it a scan on no evidence
                        # would put a digital form under the OCR floor.
                        origin = "native"
                        note = (f"page {page_num + 1}: could not check for an "
                                f"embedded OCR layer ({type(exc).__name__}: "
                                f"{exc}). ")
                    # GATE 2c. Only a native page with an image covering it
                    # pays for the OCR pass; every other page is untouched.
                    cover = None
                    if origin == "native" and page.images:
                        c = largest_image_cover(page)
                        if c >= SELECTIVE_OCR_COVER:
                            cover = c
                    # RUN T16: a hidden text layer under a picture of the page
                    # is somebody else's OCR, possibly of another picture: the
                    # page is read from what it SHOWS.
                    if origin == "pre_ocr" and _second_engine():
                        origin, needed_ocr = "ocr", True
                        doc.distrusted_pages.append(page_num + 1)
                    plans.append((text, lines, repairs, stats, needed_ocr,
                                  origin, note, cover))
            except Exception as exc:
                # Raised after the pages before it are folded, which is
                # exactly where a page-by-page loop would have stopped.
                unread = exc

            # PASS 2 — OCR every page that will ask for it, in a pool when
            # there are several (`_prefetch_ocr`). PASS 3 folds in page order.
            wanted = [n + 1 for n, p in enumerate(plans)
                      if p is not None and (p[4] or p[7] is not None)]
            token = _PREFETCH.set(_prefetch_ocr(file_path, wanted))
            turn = __import__("scan_worker").hold(file_path, wanted) if wanted else nullcontext()
            turn.__enter__()
            try:
                for page_num, plan in enumerate(plans):
                    checkpoint()
                    if plan is None:
                        # RUN T19: a page the user did not select. One empty
                        # entry keeps the lists indexed by file page; the
                        # engine drops it before anything reads it.
                        doc.page_origins.append(SKIPPED)
                        doc.page_lines.append([])
                        doc.page_texts.append("")
                        continue
                    text, lines, repairs, stats, needed_ocr, origin, note, cover = plan
                    doc.processing_notes += note
                    if cover is not None:
                        read = _selective_ocr(file_path, page_num + 1, doc,
                                              lines, cover)
                        if read is not None:
                            text, lines, repairs, ocr_stats = read
                            stats.clear()
                            stats.update(ocr_stats)
                            origin = "ocr"
                    doc.page_origins.append(origin)
                    if origin == "native":
                        doc.native_text_chars += len((text or "").strip())
                    elif origin == "pre_ocr":
                        print(f"[TEXTLAYER] page {page_num+1}: EMBEDDED OCR LAYER "
                              f"— its text is drawn invisibly over a page image, "
                              f"so it is a machine's reading of that image, not "
                              f"the document's own words.", flush=True)
                    # A PAGE WITH NO TEXT LAYER IS NOT A PAGE WITH NOTHING ON IT.
                    # pdfplumber returns nothing for a scan, and everything
                    # downstream — the prompt, grounding, placement, row identity —
                    # then has nothing to work with and says so only by being
                    # empty. Render it and read it with OCR instead, through the
                    # SAME seam: `read_page` takes a PageSource, so nothing below
                    # this line learns that a different reader ran.
                    if needed_ocr:
                        text, lines, repairs = _ocr_page(
                            file_path, page_num + 1, doc, stats)
                    doc.page_lines.append(lines)
                    # I10 — SHREDDED TEXT LAYER, said BEFORE the model is asked.
                    # Several texts set at different sizes over one band of y have
                    # their characters interleaved in x, and a size-blind reading
                    # shatters all of them. `read_page` now separates them; this
                    # says that it had to, because a page that needed separating is
                    # a page worth checking by hand.
                    #
                    # ⚠ THIS DOES NOT DETECT A SCANNED DOCUMENT. A thin OCR text
                    # layer scores 1.00 here — `round2/bank-statement-sample.pdf` is
                    # 108 words over 66 images and looks perfectly clean by this
                    # measure. Two different failures, two different signals, and
                    # treating this one as the OCR canary would give false
                    # assurance.
                    #
                    # A reader that cannot perform the two-pass comparison at all
                    # is recorded as UNCHECKED rather than passing the test it was
                    # never able to sit. `stats` carries no `shard_ratio` in that
                    # case, and defaulting it to 1.0 here would read as a clean
                    # page.
                    if stats.get("shard_checked", True) is False:
                        doc.unchecked_shred_pages.append(page_num + 1)
                    elif stats.get("shard_ratio", 1.0) >= SHARD_SHRED:
                        doc.shredded_pages.append(page_num + 1)
                        print(
                            f"[TEXTLAYER] page {page_num+1}: SHREDDED TEXT LAYER — "
                            f"{stats['shard_ratio']:.2f}x more words read without "
                            f"font size than with it. Several texts are set at "
                            f"different sizes over the same lines and their "
                            f"characters interleave; they have been separated and "
                            f"this page's text rebuilt. CHECK THIS PAGE BY HAND. "
                            f"(This check does NOT detect scanned pages or thin "
                            f"OCR text layers.)",
                            flush=True
                        )
                    # OVERPRINT DETECTION: performed, or recorded as not performed.
                    # Never silently absent — an absent per-word flag already means
                    # "this word is clean", so a reader that cannot look would
                    # otherwise report a clean document.
                    if stats.get("overprint_checked", True) is False:
                        doc.unchecked_overprint_pages.append(page_num + 1)
                    if repairs:
                        doc.text_repairs.extend(repairs)
                        print(
                            f"[TEXTLAYER] page {page_num+1}: reassembled "
                            f"{len(repairs)} value(s) the PDF wrapped inside a "
                            f"cell",
                            flush=True
                        )
                    # Fix within-page decimal splits
                    text = _fix_within_page_decimals(text)
                    doc.page_texts.append(text)
                    if text.strip():
                        print(
                            f"[PREPROCESS] page {page_num+1}/{doc.total_pages}: "
                            f"{len(text)} chars extracted",
                            flush=True
                        )
                    else:
                        print(
                            f"[PREPROCESS] page {page_num+1}/{doc.total_pages}: "
                            f"no text (scanned/image page)",
                            flush=True
                        )

            finally:
                turn.__exit__(None, None, None)
                _PREFETCH.reset(token)
            if unread is not None:
                raise unread

            # Join all pages with clear separator
            doc.extracted_text = PAGE_BREAK.join(doc.page_texts)

            # Fix cross-page decimal splits AFTER joining all pages
            doc.extracted_text = _fix_cross_page_decimals(doc.extracted_text)

    except Exception as e:
        doc.processing_notes += f"Text extraction failed: {e}. "
    if pages is not None and wanted_pages is None:
        # the file could not be opened for text: still, only selected pages
        # are rendered
        wanted_pages = valid_pages(pages, doc.total_pages)

    # Determine if text extraction was meaningful — FROM THE DOCUMENT'S OWN
    # TEXT LAYER, counted over NATIVE pages only. Text that OCR read here, or
    # that a scanner embedded (pre_ocr), gives the model something to read and
    # grounding something to check against; it does not make a machine's
    # reading into the document's own words. Per-value confidence is decided
    # by each value's PAGE origin (`page_origins`), so a mixed file is no
    # longer a scan because one of its pages is.
    doc.has_meaningful_text = doc.native_text_chars > MIN_TEXT_LENGTH

    # Step 2: Convert pages to images (for vision or scanned docs)
    try:
        _pdf_pages_to_images(file_path, doc, wanted_pages)
    except Exception as e:
        doc.processing_notes += f"Image conversion failed: {e}. "

    if not doc.has_meaningful_text and not doc.page_images_b64:
        doc.processing_notes += "WARNING: Neither text nor images could be extracted. "

    print(
        f"[PREPROCESS] {doc_ref(file_path)}: {doc.total_pages} pages, "
        f"{len(doc.extracted_text)} chars total, "
        f"{len(doc.page_images_b64)} images",
        flush=True
    )

    return doc


def _pdf_pages_to_images(file_path: Path, doc: ProcessedDocument, pages=None):
    """Convert PDF pages to base64 images.

    RUN T19: with `pages` (a set of FILE page numbers) only those are
    rendered; the list still has one entry per file page, an empty string
    for a page not rendered, and the image cap counts rendered pages."""
    if pages is not None:
        try:
            from config import settings as _s
            cap = int(getattr(_s, "PAGE_IMAGE_LIMIT", 40) or 40)
        except Exception:
            cap = 40
        done: list = []
        rendered = 0
        try:
            for n in range(1, doc.total_pages + 1):
                if n not in pages or rendered >= cap:
                    done.append("")
                    continue
                images = external_tools.render(file_path, dpi=200, fmt="jpeg",
                                               first_page=n, last_page=n)
                done += [_image_to_base64(_optimize_image(img)) for img in images]
                rendered += 1
            if len(pages) > cap:
                doc.processing_notes += (f"only the first {cap} of the {len(pages)} "
                                         f"selected pages were rendered as images. ")
            doc.page_images_b64 += done
        except ImportError:
            doc.processing_notes += "pdf2image not available, using text-only mode. "
        except Exception as e:
            doc.processing_notes += f"pdf2image conversion error: {e}. "
        return
    try:
        # Run A, A7: every page of a long scan needs its image (the model
        # cannot read OCR'd small print from text alone). Was a fixed 20, so
        # pages 21+ of a 26-page scan reached the model as OCR text only.
        try:
            from config import settings as _s
            cap = int(getattr(_s, "PAGE_IMAGE_LIMIT", 40) or 40)
        except Exception:
            cap = 40
        last = min(doc.total_pages, cap)
        if doc.total_pages > cap:
            doc.processing_notes += (f"only the first {cap} of {doc.total_pages} "
                                     f"pages were rendered as images. ")
        # RUN T18: one page at a time (the whole file at once held 11 MB a
        # page); all of them or none, as before
        done: list = []
        for n in range(1, last + 1):
            images = external_tools.render(file_path, dpi=200, fmt="jpeg",
                                           first_page=n, last_page=n)
            done += [_image_to_base64(_optimize_image(img)) for img in images]
        doc.page_images_b64 += done
    except ImportError:
        doc.processing_notes += "pdf2image not available, using text-only mode. "
    except Exception as e:
        doc.processing_notes += f"pdf2image conversion error: {e}. "


class ImageTooLarge(ValueError):
    """An image whose header declares more pixels than MAX_IMAGE_PIXELS."""


def _pixel_limit() -> int:
    try:
        from config import settings
        return int(getattr(settings, "MAX_IMAGE_PIXELS", 0) or 50_000_000)
    except Exception:
        return 50_000_000


def open_image_bounded(path, limit=None):
    """`Image.open(path)`, refused BEFORE anything is decoded when the header
    declares more than `limit` pixels (default MAX_IMAGE_PIXELS).

    `Image.open` is lazy: it reads the header, so the declared size is known
    without decompressing a byte. A PNG of a few hundred bytes can declare
    40,000 x 40,000 pixels — 4.8 GB once converted — and nothing between
    storage and `convert()` would have stopped it. PIL's own bomb check (twice
    its global limit) also fires at open time and is reported the same way.
    The global limit is not touched: other threads open images too."""
    import warnings
    limit = int(limit or _pixel_limit())
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", Image.DecompressionBombWarning)
            img = Image.open(path)
    except Image.DecompressionBombError as exc:
        m = re.search(r"\((\d+) pixels\)", str(exc))
        declared = f"{m.group(1)} pixels" if m else "more pixels than allowed"
        raise ImageTooLarge(_too_large(declared, limit)) from None
    w, h = img.size
    if w * h > limit:
        img.close()
        raise ImageTooLarge(_too_large(f"{w} x {h} = {w * h} pixels", limit))
    return img


def _too_large(declared, limit) -> str:
    return (f"This image declares {declared}; the limit is {limit} pixels "
            f"(MAX_IMAGE_PIXELS). It was not decoded.")


def _process_image(file_path: Path) -> ProcessedDocument:
    """Process an image file."""
    doc = ProcessedDocument(
        source_path=str(file_path),
        filename=file_path.name,
        file_type="image",
        total_pages=1,
        has_meaningful_text=False,
    )

    img = open_image_bounded(file_path)       # ImageTooLarge: named, raised
    try:
        if img.mode == "RGBA":
            img = img.convert("RGB")
        page = img if img.mode in ("RGB", "L") else img.convert("RGB")
        dpi = _image_dpi(img)
        doc.page_images_b64.append(_image_to_base64(_optimize_image(img)))
    except Exception as e:
        doc.processing_notes += f"Image processing failed: {e}. "
        raise

    # AN IMAGE IS A SCANNED PAGE. It used to reach the engine as a picture
    # alone — no text, no geometry, no origin — so nothing could be grounded
    # and every value was floored to `unverified` without one check having
    # run. It is now read through the SAME seam a scanned PDF page is, at
    # full resolution (the model's copy above is downscaled; the reader's is
    # not): origin "ocr", OCR metadata, the per-page floor and every check.
    # Only the first frame of a multi-frame TIFF is read, as before.
    stats = {}
    with __import__("scan_worker").hold(file_path, [1]):
        text, lines, repairs = _ocr_page(file_path, 1, doc, stats, image=page,
                                         dpi=dpi)
    doc.page_origins.append("ocr")
    doc.page_lines.append(lines)
    if stats.get("shard_checked", True) is False:
        doc.unchecked_shred_pages.append(1)
    if stats.get("overprint_checked", True) is False:
        doc.unchecked_overprint_pages.append(1)
    if repairs:
        doc.text_repairs.extend(repairs)
    text = _fix_within_page_decimals(text)
    doc.page_texts.append(text)
    doc.extracted_text = text
    return doc


def _image_dpi(img) -> float:
    """The resolution the image says it was scanned at, or the OCR default.

    A file's own dpi is trusted only inside a plausible scanning range; many
    encoders write 72 (a screen default, not a measurement) or nothing.
    """
    from ocr_source import OCR_DPI
    try:
        d = float((img.info.get("dpi") or (0, 0))[0])
    except (TypeError, ValueError, IndexError):
        d = 0.0
    return d if 100.0 <= d <= 1200.0 else float(OCR_DPI)


def _optimize_image(img: Image.Image, max_size: int = 2048) -> Image.Image:
    """Resize and optimize image for API consumption."""
    w, h = img.size
    if max(w, h) > max_size:
        ratio = max_size / max(w, h)
        img = img.resize((int(w * ratio), int(h * ratio)), Image.LANCZOS)
    return img


def _image_to_base64(img: Image.Image, format: str = "JPEG", quality: int = 85) -> str:
    """Convert PIL Image to base64 string."""
    buffer = io.BytesIO()
    img.save(buffer, format=format, quality=quality, optimize=True)
    return base64.b64encode(buffer.getvalue()).decode("utf-8")


def get_supported_files(folder: str | Path) -> list[Path]:
    """Scan a folder and return all supported document files."""
    folder = Path(folder)
    if not folder.exists():
        return []

    files = []
    seen = set()
    for ext in SUPPORTED_EXTENSIONS:
        for f in folder.glob(f"*.{ext}"):
            resolved = f.resolve()
            if resolved not in seen:
                seen.add(resolved)
                files.append(f)
        for f in folder.glob(f"*.{ext.upper()}"):
            resolved = f.resolve()
            if resolved not in seen:
                seen.add(resolved)
                files.append(f)
    return sorted(files)
