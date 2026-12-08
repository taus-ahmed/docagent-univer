"""RUN T18 Gemini ledger: docs/t18_gemini_ledger.csv, hard cap USD 3.00.

Same use as t16_ledger. One line per ATTEMPT that reached the API, with the
model the API REPORTS (`model_version`), priced from Google's price page read
2026-12-07. A model that is not in the table is charged three times the
gemini-2.5-flash price."""
from __future__ import annotations

import csv
import datetime as dt
import threading
from pathlib import Path

PATH = Path(__file__).resolve().parent.parent / "docs" / "t18_gemini_ledger.csv"
HEAD = ["timestamp", "purpose", "model_asked", "model_reported", "input_tokens", "output_tokens",
        "thinking_tokens", "cost_usd"]
SOFT, HARD = 2.40, 3.00
#: USD per 1M tokens, paid tier, standard (input, output incl. thinking)
PRICES = {"gemini-3.5-flash-lite": (0.30, 2.50), "gemini-2.5-flash-lite": (0.10, 0.40),
          "gemini-3.8-flash": (0.75, 3.75), "gemini-3.6-flash": (0.75, 3.75)}
UNKNOWN = (0.90, 7.50)
_LOCK = threading.Lock()


def price(model: str):
    m = str(model or "").replace("models/", "")
    hit = max((k for k in PRICES if m.startswith(k)), key=len, default=None)
    return PRICES.get(hit, UNKNOWN)


def total(path: Path = PATH) -> float:
    if not path.exists():
        return 0.0
    with path.open(encoding="utf-8", newline="") as f:
        return sum(float(r["cost_usd"] or 0) for r in csv.DictReader(f))


class Ledger:
    def __init__(self, purpose: str, final: bool = False, path: Path = PATH, limit: float = 0.0):
        self.purpose, self.path, self.refused = purpose, path, 0
        self.spent, self.calls = total(path), 0
        self.limit = min(HARD - 0.05 if final else SOFT, self.spent + limit if limit else HARD)

    def wrap(self, live):
        def capped(router, **kw):
            from connectors.base import LLMResponse
            import llm_contract as C
            if self.spent >= self.limit:
                self.refused += 1
                return LLMResponse(raw_text="", success=False, error="t18 spend cap reached",
                                   error_kind="cap")
            r = live(router, **kw)
            for a in [a for a in getattr(r, "attempts", None) or [] if isinstance(a, dict)]:
                inp, out, th = (int(a.get(k) or 0) for k in ("prompt_tokens", "output_tokens", "thinking_tokens"))
                if not (inp or out or th):
                    continue
                said = a.get("model_version") or ""
                pi, po = price(said)
                cost = (inp * pi + (out + th) * po) / 1e6
                with _LOCK:
                    self.spent += cost
                    new = not self.path.exists()
                    with self.path.open("a", encoding="utf-8", newline="") as f:
                        w = csv.writer(f)
                        if new:
                            w.writerow(HEAD)
                        w.writerow([dt.datetime.now().isoformat(timespec="seconds"),
                                    f"{self.purpose} {C.CALL_SECTION.get() or ''}".strip(),
                                    a.get("model_requested") or "", said, inp, out, th, f"{cost:.6f}"])
            self.calls += 1
            return r
        return capped


if __name__ == "__main__":
    print(f"spent so far: ${total():.4f} of ${HARD:.2f}")
