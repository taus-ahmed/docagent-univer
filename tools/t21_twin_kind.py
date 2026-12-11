"""RUN T21 Phase 4: what kind of page each scan's "digital twin" really is.

    backend\\.venv\\Scripts\\python.exe tools\\t21_twin_kind.py DOUBT_DIR

For every document of DOUBT_DIR (tools/t21_scan_doubt.py) whose twin is on
disk (`t21_spot_try.twin`), print per twin page: the page's quality source as
perception reads it, and its words by origin. A twin page that perception
itself reads as a scan, or whose words were mostly read by OCR, is no digital
original and gives no truth."""
from __future__ import annotations

import collections
import contextlib
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import t21_spot_try as T  # noqa: E402


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    T._boot()
    import perception as P
    for f in sorted(Path(sys.argv[1]).glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        tw = T.twin(d["rel"])
        if not tw:
            continue
        with contextlib.redirect_stdout(io.StringIO()):
            dig = P.read_document(str(tw))
        for q in dig["pages"]:
            o = collections.Counter(w.get("origin") for w in q.get("words") or [])
            src = (q.get("quality") or {}).get("source")
            print(f"{f.stem[:40]:40} twin={tw.name[:34]:34} p{q.get('page')} source={src} {dict(o)} "
                  f"digital={T.digital_page(q)}")


if __name__ == "__main__":
    main()
