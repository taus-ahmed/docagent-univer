"""RUN T20: a page reading's summary, to debug a checker result (counts, never a dump).

    backend\\.venv\\Scripts\\python.exe tools\\t20_pageinfo.py SOURCE [--keys]"""
from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fidelity_check as F  # noqa: E402


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    pages = F.pages_of(Path(sys.argv[1]))
    for p in pages:
        q = p.get("quality") or {}
        ws = p.get("words") or []
        print(f"page {p['page']}: words {len(ws)} origins {dict(Counter(w.get('origin') for w in ws))} "
              f"source {q.get('source')} overlay {q.get('overlay')} image_share {q.get('image_share')} "
              f"figures {len(p.get('figures') or [])} removed {len(p.get('removed') or [])} "
              f"needs_ocr {p.get('needs_ocr')} ocr {str(p.get('ocr'))[:80]}")
        if "--keys" in sys.argv and ws:
            print("   word keys:", sorted(ws[0].keys()))
            print("   quality keys:", sorted(q.keys()))


if __name__ == "__main__":
    main()
