"""RUN T16 Gemini ledger: docs/t16_gemini_ledger.csv, hard cap USD 5.00.

`Ledger().wrap(live)` wraps the cache's live function: only calls that reach
the API are counted. Above SOFT (USD 4.00) calls are refused unless the
ledger was opened with final=True (the sealed-set scoring).
"""
from __future__ import annotations

import csv
import datetime as dt
import threading
from pathlib import Path

PATH = Path(__file__).resolve().parent.parent / "docs" / "t16_gemini_ledger.csv"
HEAD = ["timestamp", "purpose", "model", "input_tokens", "output_tokens", "estimated_cost_usd"]
SOFT, HARD = 4.00, 5.00
_LOCK = threading.Lock()


class CapReached(RuntimeError):
    pass


def total(path: Path = PATH) -> float:
    if not path.exists():
        return 0.0
    with path.open(encoding="utf-8", newline="") as f:
        return sum(float(r["estimated_cost_usd"] or 0) for r in csv.DictReader(f))


def add(purpose, model, inp, out, cost, path: Path = PATH) -> None:
    with _LOCK:
        new = not path.exists()
        with path.open("a", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            if new:
                w.writerow(HEAD)
            w.writerow([dt.datetime.now().isoformat(timespec="seconds"), purpose, model,
                        inp, out, f"{cost:.6f}"])


class Ledger:
    def __init__(self, purpose: str, final: bool = False, path: Path = PATH):
        self.purpose, self.path, self.refused = purpose, path, 0
        self.limit = HARD - 0.05 if final else SOFT
        self.spent, self.calls = total(path), 0

    def wrap(self, live):
        def capped(router, **kw):
            from connectors.base import LLMResponse
            import llm_contract as C
            if self.spent >= self.limit:
                self.refused += 1
                return LLMResponse(raw_text="", success=False, error="t16 spend cap reached",
                                   error_kind="cap")
            r = live(router, **kw)
            atts = [a for a in getattr(r, "attempts", None) or [] if isinstance(a, dict)]
            inp = sum(a.get("prompt_tokens") or 0 for a in atts)
            out = sum((a.get("output_tokens") or 0) + (a.get("thinking_tokens") or 0) for a in atts)
            # an attempt the price table cannot price is charged as flash
            cost = sum(float(a["cost_estimate"]) if a.get("cost_estimate") is not None else
                       ((a.get("prompt_tokens") or 0) * 0.30 + ((a.get("output_tokens") or 0)
                        + (a.get("thinking_tokens") or 0)) * 2.50) / 1e6 for a in atts)
            self.spent += cost
            self.calls += 1
            add(f"{self.purpose} {C.CALL_SECTION.get() or ''}".strip(),
                getattr(r, "model_used", "") or "", inp, out, cost, self.path)
            return r
        return capped


if __name__ == "__main__":
    print(f"spent so far: ${total():.4f} of ${HARD:.2f}")
