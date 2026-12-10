"""RUN T20 P4 (attempt 2): every printed line whose compact text contains
TEXT, with its words (text, size, bold, origin) - to see what I6 matched.
python tools/t20_p4b_lineof.py SOURCE "TEXT" """
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fidelity_check as FC  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
FC.boot()
import fidelity_invariants as FI  # noqa: E402

src, text = Path(sys.argv[1]), sys.argv[2]
t = FI.norm(text)
n = 0
for p in FC.pages_of(src):
    ws_ = [w for w in p.get("words") or [] if str(w.get("text") or "").strip()]
    for ln in FI.page_lines(ws_):
        if t in ln["compact"]:
            n += 1
            print(p["page"], [(w["text"], w.get("size"), w.get("bold"), w.get("origin"))
                              for w in ln["words"]][:12])
print("hits", n)
