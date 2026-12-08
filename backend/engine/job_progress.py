"""RUN T18: what a running job is doing, in plain words, for the job list.

In memory: jobs run in this process. The engine says what it is doing
(`say`), from whichever of the job's threads; the routes ask (`text`). Page
counts and waiting only - never a file name, never a document's words. Nothing
here can change or fail an extraction."""
from __future__ import annotations

import threading

_LOCK = threading.Lock()
#: {job id: {thread: (how much it matters, text or a callable giving it)}}
_NOW: dict = {}
READING, RETRYING, WAITING = 3, 2, 1


def job_id():
    """The job this thread works for (None outside a job)."""
    try:
        import llm_contract as C
        return (C.CALL_CONTEXT.get() or {}).get("job_id")
    except Exception:
        return None


def say(weight: int, what) -> None:
    j = job_id()
    if j is not None:
        with _LOCK:
            _NOW.setdefault(j, {})[threading.get_ident()] = (weight, what)


def hush() -> None:
    """This thread has nothing to say any more."""
    j = job_id()
    if j is not None:
        with _LOCK:
            _NOW.get(j, {}).pop(threading.get_ident(), None)


def clear(j) -> None:
    with _LOCK:
        _NOW.pop(j, None)


def text(j) -> str:
    """What job `j` is doing now ("" when it has said nothing)."""
    with _LOCK:
        said = list((_NOW.get(j) or {}).values())
    if not said:
        return ""
    what = max(said, key=lambda s: s[0])[1]
    try:
        return what() if callable(what) else what
    except Exception:
        return ""
