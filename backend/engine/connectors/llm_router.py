"""
DocAgent - LLM Router
Sends each request to the configured providers in order: PRIMARY_LLM first,
then each name in LLM_FALLBACKS, until one succeeds.

Gemini is the only provider implemented, and the fallback list is empty by
default. A provider is a class implementing `connectors.base.LLMProvider`,
registered in PROVIDERS under the name the settings use.
"""
import logging
from typing import Callable, Optional

from connectors.base import LLMProvider, LLMResponse
from connectors.gemini_client import GeminiClient
from config import settings
from log_safety import exc_brief

logger = logging.getLogger("docagent.llm_router")


def _gemini() -> Optional[LLMProvider]:
    if not settings.GEMINI_API_KEY:
        return None
    return GeminiClient(api_key=settings.GEMINI_API_KEY)


#: name → factory returning a ready provider, or None when it is not configured
#: (no API key). The names are what PRIMARY_LLM and LLM_FALLBACKS hold.
def _stub() -> Optional[LLMProvider]:
    # DEV ONLY (connectors/stub_client.py). Refused at startup outside
    # ENVIRONMENT=development; never chosen unless named explicitly.
    from connectors.stub_client import StubClient
    return StubClient()


PROVIDERS: dict[str, Callable[[], Optional[LLMProvider]]] = {
    "gemini": _gemini,
    "stub": _stub,
}

#: providers that are only ever used when NAMED: never a fallback default
EXPLICIT_ONLY = {"stub"}


def provider_order() -> list[str]:
    """PRIMARY_LLM, then LLM_FALLBACKS (comma-separated), without repeats."""
    names = [getattr(settings, "PRIMARY_LLM", "gemini") or "gemini"]
    names += str(getattr(settings, "LLM_FALLBACKS", "") or "").split(",")
    order: list[str] = []
    for n in (n.strip().lower() for n in names):
        if n and n not in order:
            order.append(n)
    return order


def failure_summary(result, name, providers=()) -> str:
    """Run T, 11: one log line saying WHY a provider failed — from its attempt
    records only (status, the provider's error code, a one-word cause, the
    request's shape), never the request's or the answer's text."""
    attempts = [a for a in (getattr(result, "attempts", None) or []) if isinstance(a, dict)]
    bad = [a for a in attempts if a.get("error_kind")]
    a = bad[-1] if bad else (attempts[-1] if attempts else {})
    first = bad[0] if bad else a
    names = [n for n, _p in providers]
    later = names[names.index(name) + 1:] if name in names else []
    parts = [
        f"http={a.get('http_status')}",
        f"api_status={a.get('api_status')}",
        f"api_reason={a.get('api_reason')}",
        f"cause={first.get('cause') or a.get('cause')}",
        f"kind={getattr(result, 'error_kind', None) or a.get('error_kind')}",
        f"model={a.get('model_requested') or getattr(result, 'model_used', '')}",
        f"pages={a.get('images')}",
        f"schema_fields={first.get('schema_fields')}",
        f"schema_sent={bool(first.get('structured_output'))}",
        f"attempts={len(attempts)}",
        f"retried={'yes' if len(attempts) > 1 else 'no'}"
        + (f" ({','.join(sorted({str(x.get('retry_reason')) for x in attempts if x.get('retry_reason')}))})"
           if any(x.get('retry_reason') for x in attempts) else ""),
        f"fallback={'+'.join(later) if later else 'none'}",
        "recovered=no",
    ]
    return " ".join(parts)


_SLOTS = {"n": None, "sem": None}


def _call_slots():
    """The process-wide cap on model calls running at once."""
    import threading
    try:
        import llm_contract as C
        n = max(1, int(C.setting("MODEL_CALL_CONCURRENCY", 8) or 8))
    except Exception:
        n = 8
    if _SLOTS["n"] != n:
        _SLOTS["n"], _SLOTS["sem"] = n, threading.BoundedSemaphore(n)
    return _SLOTS["sem"]


def _rate_limited(resp):
    """False when `resp` is not a rate limit; else the server's Retry-After
    seconds, or True when it named none."""
    atts = [a for a in (getattr(resp, "attempts", None) or []) if isinstance(a, dict)]
    last = atts[-1] if atts else {}
    if last.get("http_status") != 429 or last.get("error_kind") != "transient":
        return False
    ra = last.get("retry_after")
    return float(ra) if isinstance(ra, (int, float)) else True


def _short_outage(resp) -> bool:
    """RUN T18: the model service said it is down or overloaded (HTTP 500, 502,
    503, 504). A call that ran out of time is none: it is asked smaller."""
    atts = [a for a in (getattr(resp, "attempts", None) or []) if isinstance(a, dict)]
    last = atts[-1] if atts else {}
    return last.get("http_status") in (500, 502, 503, 504) and last.get("error_kind") == "transient"


def _wait(seconds: float, rate: bool = False) -> None:
    """RUN T10 (stage 2.7): seconds a call waited for a slot (`model_call_wait`)
    or for a rate limit (`model_rate_wait`), summed per job."""
    try:
        import timings as TM
        TM.add("model_rate_wait" if rate else "model_call_wait", seconds)
    except Exception:
        pass


class LLMRouter:
    """Routing between configured LLM providers with fallback in order."""

    def __init__(self):
        self.providers: list[tuple[str, LLMProvider]] = []
        names = provider_order()
        unknown = [n for n in names if n not in PROVIDERS]
        if unknown:
            logger.warning(f"Unknown LLM provider(s) ignored: {', '.join(unknown)}; "
                           f"implemented: {', '.join(PROVIDERS)}")
        named = [n for n in names if n in PROVIDERS]
        defaults = [n for n in PROVIDERS if n not in EXPLICIT_ONLY]
        for name in named or defaults:
            try:
                provider = PROVIDERS[name]()
            except Exception as e:
                logger.warning(f"{name} init failed: {exc_brief(e)}")
                continue
            if provider is not None:
                self.providers.append((name, provider))
        self.stats = {f"{name}_calls": 0 for name in PROVIDERS}
        self.stats["failures"] = 0

        if not self.providers:
            raise ValueError("No LLM provider available. Set GEMINI_API_KEY.")

    @property
    def primary(self) -> LLMProvider:
        return self.providers[0][1]

    # ── Classification ────────────────────────────────────────────────────────

    def classify(self, text: str = "", image_b64: str = "",
                 prompt: str = "") -> LLMResponse:
        use_vision = bool(image_b64) and not text
        for name, provider in self.providers:
            try:
                result = (
                    provider.classify_document_vision(image_b64, prompt)
                    if use_vision else
                    provider.classify_document(text, prompt)
                )
                if result.success:
                    self._track(name)
                    return result
            except Exception as e:
                logger.warning(f"Classification {name} failed: {exc_brief(e)}")
        self.stats["failures"] += 1
        return LLMResponse(raw_text="", success=False,
                           error="All providers failed for classification")

    # ── Extraction ────────────────────────────────────────────────────────────

    def extract(self, text: str = "", image_b64: str = "",
                prompt: str = "",
                system_instruction: str = "", model: str = None,
                temperature: float = 0.1, **options) -> LLMResponse:
        """
        Route an extraction request, falling back in order.

        options (all optional, passed to the provider untouched):
          response_schema   — structured-output schema (llm_contract)
          max_output_tokens — output cap for this call
          thinking_budget   — thinking budget for this call

        system_instruction: the registry expert persona (stable, doc-type specific).
          Passed to Gemini as system_instruction — billed at reduced rate and
          cached server-side. Same for all documents of the same type in a batch.

        prompt: template fields + doc text (variable per document).

        model: optional Gemini model override tried FIRST (e.g. "gemini-2.5-flash"
          to pin accuracy-critical calls to a stronger tier than the default -lite).

        temperature: sampling temperature. Extraction calls keep the 0.1 default;
          shape INFERENCE passes 0, because it decides what the columns are
          CALLED and a near-tie there ("Doc No" vs "Document Number") renames a
          column between runs. A fallback provider may select its own; if a run
          ever falls back mid-batch the naming can still move.
        """
        use_vision = bool(image_b64) and not text
        import time as _time
        _t0 = _time.perf_counter()
        # RUN T9 (stage 7.4): the same request answered once per process
        # (engine/response_cache.py); never for the offline stub provider
        names = [n for n, _p in getattr(self, "providers", [])]
        ck = None
        if names and names[0] != "stub":
            import response_cache as RC
            ck = RC.key_of(names, text, image_b64, prompt, system_instruction, model,
                           temperature, options)
            hit = RC.get(ck)
            if hit is not None:
                return hit
        try:
            # RUN T9 (stage 7.2) / T10 (stage 2.1): at most MODEL_CALL_CONCURRENCY
            # calls at once in this process (files x documents x pages x plans
            # are each parallel). A 429 rate limit is waited out OUTSIDE the
            # slot (Retry-After, else exponential with jitter) and asked again,
            # up to RATE_LIMIT_TRIES; the answer is the same request's answer.
            r = self._extract_limited(use_vision, text, image_b64, prompt,
                                      system_instruction, model, temperature, **options)
            if ck is not None and getattr(r, "success", False):
                RC.put(ck, r)
            return r
        finally:
            # RUN T8 (stage 5): every model call's seconds, summed per job
            try:
                import timings as TM
                TM.add("model_calls", _time.perf_counter() - _t0, count=1)
            except Exception:
                pass

    def _extract_limited(self, use_vision, text, image_b64, prompt, system_instruction,
                         model, temperature, **options):
        import random
        import time as _time
        import job_progress
        import llm_contract as C
        tries = max(1, int(C.setting("RATE_LIMIT_TRIES", 5) or 1))
        base = float(C.setting("LLM_BACKOFF_BASE_S", 1.0) or 1.0)
        cap = float(C.setting("RATE_LIMIT_MAX_WAIT_S", 60.0) or 60.0)
        earlier: list = []
        r, outages = None, 0
        for n in range(tries):
            t = _time.perf_counter()
            slots = _call_slots()
            slots.acquire()
            _wait(_time.perf_counter() - t)
            tok = C.RATE_LIMIT_BY_ROUTER.set(True)
            try:
                r = self._extract(use_vision, text, image_b64, prompt, system_instruction,
                                  model, temperature, **options)
            finally:
                C.RATE_LIMIT_BY_ROUTER.reset(tok)
                slots.release()
            if getattr(r, "success", False) or n + 1 >= tries:
                break
            after = _rate_limited(r)
            if after is False:
                # RUN T18: a short outage is waited out too (the provider has
                # asked a few times already, seconds apart)
                if not _short_outage(r) or outages >= int(C.setting("OUTAGE_TRIES", 3) or 0):
                    break
                outages += 1
                after = True
                delay = min(cap, base * 5 * 2 ** outages)
            else:
                delay = min(cap, base * (2 ** n) + random.uniform(0, base))
            if isinstance(after, float):
                delay = max(delay, min(cap, float(after)))
            earlier += list(getattr(r, "attempts", None) or [])
            logger.warning(f"Extraction {'stopped by an outage' if outages else 'rate-limited (HTTP 429)'}: "
                           f"waiting {delay:.1f}s outside the call slot, try {n + 2} of {tries}")
            _wait(delay, rate=True)
            from cancellation import checkpoint
            checkpoint()
            job_progress.say(job_progress.RETRYING, "Waiting for the reader, retrying")
            try:
                _time.sleep(delay)
            finally:
                job_progress.hush()
        if earlier and r is not None:
            try:
                r.attempts = earlier + list(getattr(r, "attempts", None) or [])
            except Exception:
                pass
        return r

    def _extract(self, use_vision, text, image_b64, prompt, system_instruction, model,
                 temperature, **options):
        last = None

        for name, provider in self.providers:
            try:
                result = (
                    provider.extract_data_vision(
                        image_b64, prompt, system_instruction, model=model,
                        temperature=temperature, **options)
                    if use_vision else
                    provider.extract_data(
                        text, prompt, system_instruction, model=model,
                        temperature=temperature, **options)
                )

                if result.success:
                    self._track(name)
                    if last is not None:
                        logger.warning(f"Extraction recovered: fallback provider "
                                       f"{name} answered after an earlier provider failed")
                    return result

                logger.warning(f"Extraction {name} failed: {failure_summary(result, name, self.providers)}")
                last = result

            except Exception as e:
                logger.warning(f"Extraction {name} exception: {exc_brief(e)}")

        self.stats["failures"] += 1
        # The provider's typed failure travels on: a MAX_TOKENS answer and a
        # quota error are handled differently by the caller.
        return LLMResponse(raw_text="", success=False,
                           error="All providers failed for extraction",
                           error_kind=getattr(last, "error_kind", None),
                           finish_reason=getattr(last, "finish_reason", None),
                           model_used=getattr(last, "model_used", "") or "",
                           tokens_used=getattr(last, "tokens_used", 0) or 0,
                           attempts=list(getattr(last, "attempts", None) or []))

    def _track(self, name: str):
        self.stats[f"{name}_calls"] = self.stats.get(f"{name}_calls", 0) + 1
