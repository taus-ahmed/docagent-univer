"""RUN T21 P4: what `spot_readings.vote` hears for given readings, each cleaned,
shaped and weighted, and the digit vote.

    backend\\.venv\\Scripts\\python.exe tools\\t21_vote_debug.py KIND FIRST:CONF READING:WEIGHT ..."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend" / "engine"))
import spot_readings as SR  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
kind = "" if sys.argv[1] == "-" else sys.argv[1]
heard = []
for a in sys.argv[2:]:
    t, w = a.rsplit(":", 1)
    heard.append((t, float(w)))
for t, w in heard:
    c = SR._clean(t)
    print(f"{t!r:20} -> {c!r:12} shape {SR.shape(c)!r}")
print("vote", SR.vote(heard, heard[0][0], kind))
print("digits", SR._digit_vote([(SR._clean(t), w) for t, w in heard]))
