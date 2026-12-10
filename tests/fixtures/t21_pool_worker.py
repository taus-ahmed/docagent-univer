"""Worker for tests/test_t21_pool.py: square a number, or misbehave on purpose."""
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "tools"))
from t21_pool import worker_loop  # noqa: E402


def handle(t):
    n, do = t["n"], t["do"]
    if do == "raise":
        raise ValueError("on purpose")
    if do == "die":
        os._exit(3)
    if do == "hang":
        time.sleep(600)
    if do == "noisy":
        print("engine chatter on stdout")
    if do == "eat":
        hog = [bytearray(50 * 2 ** 20) for _ in range(40)]   # 2 GB > the 400 MB cap
        return {"value": len(hog)}
    return {"value": n * n}


if __name__ == "__main__":
    worker_loop(handle)
