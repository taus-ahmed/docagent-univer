"""RUN T8 (stage 5): seconds per stage of one extraction, for the job log and
the result JSON (`extracted_data["timings"]`, admin-visible; numbers and
stage names only - never document text, never a secret).

    timings.begin()                 # at the start of one file's extraction
    with timings.stage("ingest"):   # any stage, any depth, any thread that
        ...                         # carries the context (copy_context)
    timings.add("model_calls", s)   # a measured span added by hand
    timings.snapshot()              # {stage: seconds, ...} rounded

Stages used: ingest (reading the file, OCR excluded), ocr, inference (the
no-template design call, model time included), extraction (slot extraction,
model time included), model_calls (sum over calls - calls run in parallel,
so this can exceed the wall time), model_call_count, checks (extraction
minus model time, at least 0), total.
"""
from __future__ import annotations

import contextlib
import threading
import time
from contextvars import ContextVar

_CUR: ContextVar = ContextVar("t8_timings", default=None)
_LOCK = threading.Lock()


def begin() -> dict:
    d = {}
    _CUR.set(d)
    return d


def current():
    return _CUR.get()


def add(name: str, seconds: float, count: int = 0) -> None:
    d = _CUR.get()
    if d is None:
        return
    with _LOCK:
        d[name] = d.get(name, 0.0) + float(seconds)
        if count:
            d[name + "_count"] = d.get(name + "_count", 0) + count


@contextlib.contextmanager
def stage(name: str):
    t = time.perf_counter()
    try:
        yield
    finally:
        add(name, time.perf_counter() - t)


def snapshot(d=None) -> dict:
    d = _CUR.get() if d is None else d
    if not d:
        return {}
    out = {k: (round(v, 3) if isinstance(v, float) else v) for k, v in d.items()}
    if "ingest" in out and "ocr" in out:
        out["ingest"] = round(max(0.0, d["ingest"] - d["ocr"]), 3)
    if "extraction" in out:
        out["checks"] = round(max(0.0, d.get("extraction", 0.0) + d.get("inference", 0.0)
                                  - d.get("model_calls", 0.0)), 3)
    return out
