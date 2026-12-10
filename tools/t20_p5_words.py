"""RUN T20 P5: the page lines of a source holding a text (as perception reads them, with x positions).

usage: python tools/t20_p5_words.py SOURCE TEXT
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
    n = 0
    for p in pages:
        for ln in FI.page_lines(p.get("words") or []):
            txt = " ".join(str(w["text"]) for w in ln["words"])
            if sys.argv[2] in txt and n < 6:
                n += 1
                print(f"p{p.get('page')}:", " ".join(f"{w['text']}@{w['x0']:.0f}-{w['x1']:.0f}" for w in ln["words"])[:300])


if __name__ == "__main__":
    main()
