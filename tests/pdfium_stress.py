"""Stress script for tests/test_pdfium_thread_safety.py - run as a SUBPROCESS.

N threads each open their own copy of a PDF and run the engine's real
PDFium-backed code (`perception.not_drawn` at NOT_DRAWN_DPI and
`perception._inks_at` at NOT_DRAWN_CONFIRM_DPI) over every page, ROUNDS times.
PDFium is not thread-safe: without `PDFIUM_LOCK` the process can abort
natively, which would kill pytest itself - hence a subprocess.

    python tests/pdfium_stress.py <pdf> [--threads 4] [--rounds 5] [--unguarded]

`--unguarded` swaps the lock for a no-op (to show the crash on a machine);
`--time` prints the seconds spent in not_drawn per page.
"""
from __future__ import annotations

import argparse
import contextlib
import sys
import threading
import time
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1] / "backend"
sys.path[:0] = [str(BACKEND), str(BACKEND / "engine")]

import pdfplumber  # noqa: E402

import perception  # noqa: E402


def _words(page):
    return [dict(w, origin="text") for w in page.extract_words(extra_attrs=["size"])]


def work(pdf_path, rounds, timings, errors):
    try:
        for _ in range(rounds):
            with pdfplumber.open(pdf_path) as pdf:
                for page in pdf.pages:
                    words = _words(page)
                    t = time.perf_counter()
                    perception.not_drawn(page, words)
                    timings.append(time.perf_counter() - t)
                    for w in words[:3]:
                        perception._inks_at(page, (w["x0"], w["top"], w["x1"], w["bottom"]))
    except Exception as exc:  # a Python error is reported; a native crash kills the process
        errors.append(repr(exc))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf")
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--rounds", type=int, default=5)
    ap.add_argument("--unguarded", action="store_true")
    ap.add_argument("--time", action="store_true")
    a = ap.parse_args(argv)
    if a.unguarded:
        perception.PDFIUM_LOCK = contextlib.nullcontext()
    timings, errors = [], []
    threads = [threading.Thread(target=work, args=(a.pdf, a.rounds, timings, errors))
               for _ in range(a.threads)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    if a.time and timings:
        print(f"pages={len(timings)} mean_not_drawn_s={sum(timings) / len(timings):.4f}")
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
