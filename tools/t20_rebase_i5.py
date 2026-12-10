"""RUN T20 P2: re-base ONE invariant of the ratchet after its checker
definition changed - its value becomes what the NEW checker measures on the
PREVIOUS engine (tools/t20_base_measure.py output). Other invariants are not
touched. A value is never raised above that base.

    backend\\.venv\\Scripts\\python.exe tools\\t20_rebase_i5.py docs\\t20_check\\p2_base_measure.json [I5]"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RATCHET = ROOT / "tests" / "fixtures" / "fidelity_ratchet.json"
base = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
inv = sys.argv[2] if len(sys.argv) > 2 else "I5"
want = json.loads(RATCHET.read_text(encoding="utf-8"))
for d, row in want.items():
    b = base[Path(d).name]
    for kind in ("organized", "as_printed"):
        old, new = row[kind].get(inv, 0), b[kind].get(inv, 0)
        if old != new:
            print(f"{Path(d).name} {kind} {inv}: {old} -> {new}")
        row[kind][inv] = new
RATCHET.write_text(json.dumps(want, indent=1, sort_keys=True), encoding="utf-8", newline="\n")
