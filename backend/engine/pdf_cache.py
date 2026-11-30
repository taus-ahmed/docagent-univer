"""RUN T8 (stage 5): one parse of a PDF per extraction, shared.

The extraction read the same file with pdfplumber five times (the text pass,
the redaction-bar check, the picture-only check and two outline checks), and
each `pdfplumber.open` parses every page's content stream again - on an
8-page vendor list that was about 17 of its 32 seconds. `opened(path)` hands
every caller ONE open `pdfplumber.PDF` for the file, whose pages keep their
parsed objects (pdfplumber caches them per page), so a page's stream is
parsed once.

    with pdf_cache.opened(path) as pdf:   # never closes the shared object
        ...
    pdf_cache.release(path)               # at the end of the file's extraction

Per THREAD (jobs run on threads; pdfplumber objects are not thread-safe),
and at most MAX_OPEN files per thread. A file is keyed by its path, size and
modification time, so a changed file is parsed again. Callers must not mutate
the pages (they read only: chars, rects, curves, images, extract_words).
"""
from __future__ import annotations

import contextlib
import os
import threading

MAX_OPEN = 2
_LOCAL = threading.local()


def _key(path):
    p = str(path)
    try:
        st = os.stat(p)
        return (os.path.abspath(p), st.st_size, st.st_mtime_ns)
    except OSError:
        return (os.path.abspath(p), None, None)


def _cache() -> dict:
    c = getattr(_LOCAL, "files", None)
    if c is None:
        c = _LOCAL.files = {}
    return c


@contextlib.contextmanager
def opened(path):
    import pdfplumber
    if os.environ.get("PDF_CACHE_OFF") == "1":      # verification: the old per-call open
        with pdfplumber.open(str(path)) as pdf:
            yield pdf
        return
    c = _cache()
    k = _key(path)
    pdf = c.get(k)
    if pdf is None:
        pdf = pdfplumber.open(str(path))
        while len(c) >= MAX_OPEN:
            _close(c.pop(next(iter(c))))
        c[k] = pdf
    yield pdf


def release(path=None) -> None:
    """Close the shared object of `path` (every file when None)."""
    c = _cache()
    if path is None:
        for k in list(c):
            _close(c.pop(k))
        return
    k = _key(path)
    for kk in [x for x in c if x[0] == k[0]]:
        _close(c.pop(kk))


def _close(pdf):
    try:
        pdf.close()
    except Exception:
        pass
