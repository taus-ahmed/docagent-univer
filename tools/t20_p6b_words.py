"""RUN T20 P6 attempt 2: the words of one page between two heights, with
their boxes (from the checker's cached reading; a short list, never a dump).

    backend\.venv\Scripts\python.exe tools\t20_p6b_words.py FILE [--page 1] [--top 0] [--bottom 120]"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fidelity_check as F  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--page", type=int, default=1)
    ap.add_argument("--top", type=float, default=0)
    ap.add_argument("--bottom", type=float, default=120)
    ap.add_argument("--letters", action="store_true", help="only words of 1-2 characters")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    page = next(p for p in F.pages_of(Path(a.file)) if p["page"] == a.page)
    ws = [w for w in page.get("words") or [] if a.top <= w["top"] <= a.bottom]
    if a.letters:
        ws = [w for w in ws if len(str(w["text"]).strip()) <= 2]
    for w in sorted(ws, key=lambda w: (round(w["top"]), w["x0"]))[:40]:
        extra = " ".join(k for k in ("unverified_header", "furniture", "letter_spaced") if w.get(k))
        print(f"{w['id']!s:>6} top {w['top']:6.1f} bot {w['bottom']:6.1f} x {w['x0']:6.1f}-{w['x1']:6.1f} "
              f"size {float(w.get('size') or 0):5.1f} conf {w.get('conf', '')} {w['text']!r} {extra}")


if __name__ == "__main__":
    main()
