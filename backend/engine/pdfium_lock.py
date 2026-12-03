"""One process-wide lock around every PDFium call.

PDFium (through pypdfium2, which pdfplumber's ``page.to_image`` uses) is not
thread-safe: two renders running at once in one process can abort it
(``Fatal Python error: Aborted`` / exit 139). Extraction runs documents and
pages on worker threads (``DOCUMENT_CONCURRENCY``, page pools), so every
PDFium-backed call must hold ``PDFIUM_LOCK`` for the render itself and do the
PIL work on the returned image after releasing it.

``tests/test_pdfium_thread_safety.py`` fails the suite when a ``to_image(``
call under ``backend/`` is not inside ``with PDFIUM_LOCK:``.
"""
from __future__ import annotations

import sys
import threading

# the engine imports its modules by bare name (`pdfium_lock`) and, from some
# callers, as `engine.pdfium_lock`: two module objects. Both must hand out the
# SAME lock, or two renders could still overlap
_twin = sys.modules.get("pdfium_lock") or sys.modules.get("engine.pdfium_lock")
PDFIUM_LOCK = getattr(_twin, "PDFIUM_LOCK", None) or threading.Lock()

__all__ = ["PDFIUM_LOCK"]
