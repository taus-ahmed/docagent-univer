"""RUN T20 P9 attempt 2: page 1 lines as segments (x0-x1 text), at most 30 lines.

    backend\\.venv\\Scripts\\python.exe tools\\t20_p9b_lines.py SOURCE
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import fidelity_check as F  # noqa: E402

F.boot()
import fidelity_invariants as FI  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
p = F.pages_of(Path(sys.argv[1]))[0]
words = [w for w in p["words"] if str(w.get("text") or "").strip()]
cw = FI.char_width(words)
for ln in FI.page_lines(words)[:30]:
    print(round(ln["top"]), " || ".join(f"{round(s['x0'])}-{round(s['x1'])} {s['text'][:22]}" for s in FI.segments(ln, cw)))
