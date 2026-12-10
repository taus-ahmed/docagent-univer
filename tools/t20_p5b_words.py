"""RUN T20 P5 attempt 2: the checker's line words around a text (I2 debugging).

usage: python tools/t20_p5b_words.py SOURCE TEXT
"""
import contextlib
import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "backend" / "engine"), str(ROOT)]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    import perception as P
    import fidelity_invariants as FI
    with contextlib.redirect_stdout(io.StringIO()):
        pages = P.read_document(sys.argv[1])["pages"]
    needle = sys.argv[2]
    n = 0
    for p in pages:
        for ln in FI.page_lines(p.get("words") or []):
            ws_ = ln["words"]
            txt = " ".join(str(w["text"]) for w in ws_)
            if needle in txt and n < 40:
                n += 1
                print(f"p{p['page']}: " + " | ".join(
                    f"{w['text']!r}@{w.get('x0', 0):.0f}" for w in ws_)[:300])


if __name__ == "__main__":
    main()
