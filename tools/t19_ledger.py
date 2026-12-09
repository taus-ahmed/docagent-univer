"""RUN T19 Gemini ledger: docs/t19_gemini_ledger.csv, hard cap USD 0.50.

The same ledger as tools/t18_ledger.py (one line per attempt that reached the
API, with the model the API REPORTS), writing to this run's file and stopping
at this run's cap. `install()` makes tools/t17_live.py use it, so every tool of
the earlier runs (t18_golden, t17_realdocs, blindset/run) is charged here when
run through tools/t19_golden.py or with `python -m tools.t19_ledger <tool>`.

    backend\\.venv\\Scripts\\python.exe tools\\t19_ledger.py          # spent so far
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import t18_ledger as _L  # noqa: E402

PATH = Path(__file__).resolve().parent.parent / "docs" / "t19_gemini_ledger.csv"
SOFT, HARD = 0.40, 0.50


class Ledger(_L.Ledger):
    def __init__(self, purpose: str, final: bool = False, path: Path = PATH, limit: float = 0.0):
        super().__init__(purpose, final=final, path=path, limit=limit)
        self.limit = min(HARD - 0.02 if final else SOFT, self.spent + limit if limit else HARD)


def total() -> float:
    return _L.total(PATH)


def install():
    """Every `from t18_ledger import Ledger` after this gets T19's ledger."""
    _L.Ledger, _L.PATH, _L.SOFT, _L.HARD = Ledger, PATH, SOFT, HARD


if __name__ == "__main__":
    print(f"spent so far: ${total():.4f} of ${HARD:.2f}")
