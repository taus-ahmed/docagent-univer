"""The twin table with perception.LEVEL_ODD_BOXES OFF (same harness), for a
per-class before/after of T22 step 3."""
import sys, json
sys.path[:0] = ["backend", "backend/engine", ".", "tools"]
sys.stdout.reconfigure(encoding="utf-8")
import io, contextlib
from tests.harness import bootstrap as bs
with contextlib.redirect_stdout(io.StringIO()):
    bs.bootstrap()
import perception as P
P.LEVEL_ODD_BOXES = False
import t22_scan_parity as TP
out = TP.frozen_counts()
json.dump(out, open(sys.argv[1], "w", encoding="utf-8"), indent=1, default=str)
print("done")
