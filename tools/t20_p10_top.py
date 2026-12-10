"""RUN T20 P10: per invariant, the documents with the most breaches and examples (counts only)."""
import json
import sys
from pathlib import Path

d = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
invs = sys.argv[2].split(",")
sys.stdout.reconfigure(encoding="utf-8")
for inv in invs:
    for kind in ("as_printed", "organized"):
        rows = sorted(((r.get(inv, {}).get("breaches", 0), k, r.get(inv, {}).get("examples", []))
                       for k, r in d["files"].items() if k.endswith(kind)), reverse=True)
        tot = sum(n for n, _k, _e in rows)
        docs = sum(1 for n, _k, _e in rows if n)
        print(f"{inv} {kind}: {tot} in {docs} docs")
        for n, k, e in rows[:4]:
            if n:
                print(f"   {n:4} {k[:45]}  {' ; '.join(e[:3])[:140]}")
