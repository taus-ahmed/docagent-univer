"""RUN T9 (stage 7.4): re-extracting the same file costs no model call.

A model answer is kept in this process, keyed by EVERYTHING the request
carries (provider order, model, prompt, system instruction, text, a hash of
every page image, temperature, the options - schema, output cap, thinking
budget) plus CACHE_VERSION and the firm the job belongs to (`SCOPE`, set by
the job thread). The prompt embeds the page text and every rule that
shapes it, so a changed file, template or engine asks again by itself; a
change of the answer CONTRACT bumps CACHE_VERSION.

Only successful answers are kept; a hit carries no attempts (it cost
nothing) and says so (`cached=True`). Bounded: MODEL_RESPONSE_CACHE_SIZE
answers (0 = off), least recently used dropped first. Never on disk: an
answer repeats account numbers and SSNs (RAW_RESPONSE_RETENTION_DAYS rules
anything stored), and a restart empties it.
"""
from __future__ import annotations

import contextvars
import copy
import hashlib
import json
import threading
from collections import OrderedDict

CACHE_VERSION = "t9.1"
#: the firm of the running job; answers never cross firms
SCOPE: contextvars.ContextVar = contextvars.ContextVar("docagent_cache_scope", default="")

#: off while the accuracy harness's record/replay/live cache is installed
#: (a `--repeat` live run measures the model's variance; serving it a kept
#: answer would hide it)
ENABLED = True
_lock = threading.Lock()
_store: "OrderedDict[str, object]" = OrderedDict()
stats = {"hits": 0, "misses": 0, "stored": 0}


def _size() -> int:
    if not ENABLED:
        return 0
    try:
        import llm_contract as C
        return max(0, int(C.setting("MODEL_RESPONSE_CACHE_SIZE", 256) or 0))
    except Exception:
        return 0


def _img_hash(image_b64) -> list:
    imgs = image_b64 if isinstance(image_b64, (list, tuple)) else [image_b64]
    return [hashlib.sha256(str(i or "").encode("utf-8")).hexdigest()[:24] for i in imgs]


def key_of(providers, text, image_b64, prompt, system, model, temperature, options) -> str:
    opts = {k: v for k, v in (options or {}).items() if not str(k).startswith("_")}
    blob = json.dumps({"v": CACHE_VERSION, "scope": SCOPE.get(), "providers": providers,
                       "model": model or "", "text": text or "", "img": _img_hash(image_b64),
                       "prompt": prompt or "", "system": system or "",
                       "t": temperature, "opts": opts}, sort_keys=True, default=str)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def get(key):
    if not _size():
        return None
    with _lock:
        r = _store.get(key)
        if r is None:
            stats["misses"] += 1
            return None
        _store.move_to_end(key)
        stats["hits"] += 1
    out = copy.deepcopy(r)
    try:
        out.attempts = []
        out.tokens_used = 0
        out.latency_ms = 0
        out.cached = True
    except AttributeError:
        pass
    return out


def put(key, resp) -> None:
    n = _size()
    if not n or not getattr(resp, "success", False):
        return
    with _lock:
        _store[key] = copy.deepcopy(resp)
        _store.move_to_end(key)
        stats["stored"] += 1
        while len(_store) > n:
            _store.popitem(last=False)


def clear() -> None:
    with _lock:
        _store.clear()
