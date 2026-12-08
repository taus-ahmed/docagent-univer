"""RUN T18: is the model reachable and paid for? One tiny call, in the ledger.

    backend\.venv\Scripts\python.exe tools\t18_keycheck.py
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from t17_live import live  # noqa: E402

with live("key check", cache_dir=Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / "local_docs" / "t18_keycheck") as led:
    from connectors.llm_router import LLMRouter
    r = LLMRouter().extract(text="hello", prompt='Return {"ok": true} as JSON.', max_output_tokens=50, thinking_budget=0)
    print("success", r.success, "error", (r.error or "")[:200])
