"""RUN T21 7B (run 89): one-off - which lines_of stage joins the test page."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend" / "engine"))
sys.path.insert(0, str(ROOT / "tests"))
import perception as P  # noqa: E402
import test_t21_7b_beside_line_gap as T  # noqa: E402

for bl in (False, True):
    P.BESIDE_LINE_GAP = bl
    for sl in (False, True):
        P.SLOPED_LINES = sl
        ls = P.lines_of(T._page())
        print("BESIDE", bl, "SLOPED", sl, [[w["text"] for w in ln] for ln in ls])
