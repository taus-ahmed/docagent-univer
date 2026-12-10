"""RUN T20 P5 attempt 2: which Organized code path makes a cell from a text
(prints the text and format each time `structure_engine._cell` sees it, with
the caller).

usage: python tools/t20_p5b_trace.py SOURCE TEXT
"""
import contextlib
import io
import sys
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "backend" / "engine"), str(ROOT)]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    from tests.harness import bootstrap as bs
    bs.bootstrap()
    import structure_engine as S
    from app.services.excel_organized import structure_result
    needle = sys.argv[2]
    orig = S._cell
    seen = []

    def spy(*a, **kw):
        c = orig(*a, **kw)
        if needle in str(c.get("value")) or needle in str(c.get("text") or ""):
            seen.append((c.get("value"), kw.get("text"),
                         [w.get("text") for w in (a[2] if len(a) > 2 else kw.get("words") or [])],
                         traceback.extract_stack(limit=3)[0].name))
        return c
    S._cell = spy
    with contextlib.redirect_stdout(io.StringIO()):
        structure_result([(Path(sys.argv[1]).name, None, sys.argv[1])], renderer="regular")
    for s in seen[:6]:
        print(s)
    print("cells seen:", len(seen))


if __name__ == "__main__":
    main()
