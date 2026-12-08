"""RUN T17: the response cache and the spend ledger around anything that calls
the model. `with live("purpose"):` - one request is never paid twice, and every
attempt that reaches the API is written to docs/t17_gemini_ledger.csv.

    backend\.venv\Scripts\python.exe tools\t17_live.py precheck --folder C:\t17\pre --max-usd 0.5
"""
from __future__ import annotations

import contextlib
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "backend" / "engine", ROOT / "backend", ROOT, ROOT / "tools", ROOT / "tools" / "blindset"):
    sys.path.insert(0, str(p))
CACHE = ROOT / "local_docs" / "blindset_cache"


@contextlib.contextmanager
def live(purpose, mode="record", final=False, cache_dir=CACHE, limit=0.0):
    from tests.harness import bootstrap as bs
    bs.bootstrap()
    from tests.harness.llm_cache import LLMCache
    from t17_ledger import Ledger
    cache_dir = Path(cache_dir)
    cache_dir.mkdir(parents=True, exist_ok=True)
    fp = ROOT / "tests" / "llm_cache" / "_render_fingerprint.json"
    if fp.exists() and not (cache_dir / fp.name).exists():
        shutil.copy(fp, cache_dir / fp.name)
    cache = LLMCache(mode=mode, cache_dir=cache_dir)
    cache.install()
    led = Ledger(purpose, final=final, limit=limit)
    orig = cache._orig["extract"]
    cache._orig["extract"] = led.wrap(orig)
    try:
        yield led
    finally:
        cache._orig["extract"] = orig
        cache.uninstall()
        print("cache", cache.stats, "live", led.calls, "refused", led.refused, f"spent ${led.spent:.4f}", flush=True)


if __name__ == "__main__":
    import importlib
    name = sys.argv.pop(1)
    with live(name):
        importlib.import_module(name).main()
