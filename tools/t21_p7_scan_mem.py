"""RUN T21 P7 item 3: the job-time reading of a scan (T19's
docs/t19_golden/_p4_scan_mem.py) with the pages the user ticked, in a fresh
process: seconds and peak memory. No model call.

    backend\\.venv\\Scripts\\python.exe tools\\t21_p7_scan_mem.py PDF [PAGES]

PAGES is a 1-based list as the picker sends it (`1-3,5`); none = every page.
OCR runs in-process (SCAN_PROCESS=false) so this process's peak is the whole
of it. Prints one JSON line."""
import contextlib
import io
import json
import os
import sys
import threading
import time
from pathlib import Path

os.environ["SCAN_PROCESS"] = "false"
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tests.harness import bootstrap as bs  # noqa: E402

bs.bootstrap()
from core import preprocessor as PP  # noqa: E402
from app.services import perception_store as PS  # noqa: E402


def parse(spec):
    out = []
    for part in spec.split(","):
        a, _, b = part.partition("-")
        out += list(range(int(a), int(b or a) + 1))
    return out


pdf = sys.argv[1]
pages = parse(sys.argv[2]) if len(sys.argv) > 2 else None
base = PP.memory_mb() or 0.0
peak = [base]
stop = threading.Event()


def sample():
    while not stop.is_set():
        m = PP.memory_mb()
        if m and m > peak[0]:
            peak[0] = m
        time.sleep(0.2)


threading.Thread(target=sample, daemon=True).start()
t0 = time.perf_counter()
with contextlib.redirect_stdout(io.StringIO()):
    doc = PP.preprocess_file(pdf, pages=pages)
    t_engine = time.perf_counter() - t0
    perc = PS.read(pdf, {}, pages=pages)
secs = time.perf_counter() - t0
stop.set()
print(json.dumps({"pages": sys.argv[2] if len(sys.argv) > 2 else "all", "seconds": round(secs, 1),
                  "engine_seconds": round(t_engine, 1), "base_mb": round(base), "peak_mb": round(peak[0]),
                  "added_mb": round(peak[0] - base), "ocr": len(doc.ocr_pages), "total": doc.total_pages,
                  "stored_pages": len((perc or {}).get("pages", []))}))
