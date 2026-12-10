"""RUN T20 P10: DEV documents whose pages print a figure with a typographic minus or dash sign."""
import json
import re
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import fidelity_check as FC
sys.stdout.reconfigure(encoding="utf-8")
ix = json.loads((ROOT / "docs/t20_check/dev/index.json").read_text(encoding="utf-8"))
rx = re.compile(r"^[−–][^\d]{0,2}\d|\d[−–]$|^[−–]$")
hits = []
for k, rel in sorted(ix.items()):
    p = Path(rel) if Path(rel).is_absolute() else ROOT / rel
    n = sum(1 for pg in FC.pages_of(p) for w in pg.get("words") or [] if rx.search(str(w.get("text") or "")))
    if n:
        hits.append(k)
        print(n, k)
print("docs:", len(hits))
print("REGEX:", "|".join(re.escape(h) for h in hits))
