"""RUN T20 debug: the page lines (top, bottom, baseline, size, x0, text) of one
real document, between two heights of one page, as perception reads them.

    backend\\.venv\\Scripts\\python.exe tools\\t20_lines.py FILE [--page 1] [--top 0] [--bottom 200]"""
from __future__ import annotations

import argparse
import contextlib
import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--page", type=int, default=1)
    ap.add_argument("--top", type=float, default=0)
    ap.add_argument("--bottom", type=float, default=200)
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    from tests.test_fidelity_invariants import _boot
    _boot()
    import perception as P
    with contextlib.redirect_stdout(io.StringIO()):
        perc = P.read_document(Path(a.file))
    page = next(p for p in perc["pages"] if p["page"] == a.page)
    by_id = {w["id"]: w for w in page.get("words") or []}
    n = 0
    for i, ln in enumerate(sorted(page.get("lines") or [], key=lambda ln: (ln["top"], ln["x0"]))):
        if not (a.top <= ln["top"] <= a.bottom):
            continue
        t = " ".join(by_id[w]["text"] for w in ln["word_ids"] if w in by_id)
        print(f"{i:3d} top {ln['top']:7.1f} bot {ln['bottom']:7.1f} base {ln.get('baseline', 0):7.1f} "
              f"size {float(ln.get('size') or 0):5.1f} x {ln['x0']:6.1f}-{ln.get('x1', 0):6.1f} {t[:50]!r}")
        n += 1
        if n >= 40:
            break


if __name__ == "__main__":
    main()
